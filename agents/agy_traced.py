"""Repo-local Harbor agent subclass for traced Antigravity CLI runs.

Fixes four blind spots in Harbor 0.20.0's built-in ``antigravity-cli`` agent
without modifying global Harbor site-packages:
1. Copies Harbor ``--skill`` dirs into ``~/.gemini/antigravity-cli/skills/``.
2. Runs ``agy`` with ``--output-format stream-json --print-timeout 24h --add-dir "$PWD"``.
3. Collects ``transcript_full.jsonl`` (falling back to ``transcript.jsonl`` and
   legacy ``~/.agy`` session files) and converts step transcripts to ATIF.
4. Populates input, output, and cached token usage from ``antigravity-stream.jsonl``.
"""

from __future__ import annotations

import json
import os
import shlex
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, override

from harbor.agents.installed.antigravity_cli import AntigravityCli
from harbor.agents.installed.base import with_prompt_template
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from harbor.models.agent.name import AgentName
from harbor.models.trajectories import (
    Agent,
    FinalMetrics,
    Observation,
    ObservationResult,
    Step,
    ToolCall,
    Trajectory,
)

_CURRENT_TRANSCRIPT_TYPES = frozenset(("USER_INPUT", "PLANNER_RESPONSE"))
_INTERNAL_TRANSCRIPT_TYPES = frozenset(
    ("CHECKPOINT", "CONVERSATION_HISTORY", "EPHEMERAL_MESSAGE")
)
_STREAM_LOG_FILENAME = "antigravity-stream.jsonl"
_STDERR_LOG_FILENAME = "antigravity-cli.err"
_FINAL_TEXT_FILENAME = "antigravity-cli.txt"
_RUN_MARKER = "/tmp/.antigravity-run-start"
_PRINT_TIMEOUT = "24h"
_STDERR_REPLAY_BYTES = 256 * 1024


class TracedAntigravityCli(AntigravityCli):
    """Harbor 0.20.0 Antigravity CLI agent with stream-json tokens and ATIF traces."""

    @staticmethod
    @override
    def name() -> str:
        return AgentName.ANTIGRAVITY_CLI.value

    def _build_register_skills_command(self) -> str | None:
        if not self.skills_dir:
            return None
        quoted = shlex.quote(self.skills_dir)
        return (
            "mkdir -p ~/.gemini/antigravity-cli/skills && "
            f"cp -r {quoted}/* ~/.gemini/antigravity-cli/skills/ 2>/dev/null || true"
        )

    def _build_settings_command(
        self, model: str | None = None
    ) -> tuple[str | None, str | None]:
        config, model_alias = self._build_settings_config(model)
        if config is None:
            return None, model_alias
        escaped = shlex.quote(json.dumps(config, indent=2))
        command = (
            "mkdir -p ~/.gemini/antigravity-cli && "
            f"printf %s {escaped} > ~/.gemini/antigravity-cli/settings.json"
        )
        return command, model_alias

    @staticmethod
    def _build_collect_trajectory_command(scoped: bool) -> str:
        newer = f"-newer {_RUN_MARKER} " if scoped else ""
        return (
            "rm -rf /logs/agent/sessions/brain; "
            'src=$(find "$HOME/.gemini/antigravity-cli/brain" -type f '
            f"-name 'transcript_full.jsonl' {newer}"
            "-printf '%T@\\t%p\\n' 2>/dev/null | sort -nr | head -n1 | cut -f2-); "
            'if [ -z "$src" ]; then '
            'src=$(find "$HOME/.gemini/antigravity-cli/brain" -type f '
            f"-name 'transcript.jsonl' {newer}"
            "-printf '%T@\\t%p\\n' 2>/dev/null | sort -nr | head -n1 | cut -f2-); "
            "fi; "
            'if [ -n "$src" ]; then '
            'cp -- "$src" /logs/agent/antigravity-cli.trajectory.jsonl; '
            'native="/logs/agent/sessions/${src#"$HOME/.gemini/antigravity-cli/"}"; '
            'mkdir -p "${native%/*}" && cp -- "$src" "$native"; '
            "else "
            'src=$(find "$HOME/.agy/antigravity-cli/tmp" -type f '
            "\\( -name 'session-*.jsonl' -o -name 'session-*.json' \\) "
            f"{newer}"
            "-printf '%T@\\t%p\\n' 2>/dev/null | sort -nr | head -n1 | cut -f2-); "
            'if [ -n "$src" ]; then '
            'cp -- "$src" "/logs/agent/antigravity-cli.trajectory.${src##*.}"; '
            "fi; fi; true"
        )

    @staticmethod
    def _load_step_transcript(path: Path) -> list[dict[str, Any]] | None:
        entries: list[tuple[int, int, dict[str, Any]] | None] = []
        last_by_key: dict[tuple[int, str, str], int] = {}
        for line_number, line in enumerate(
            path.read_text(encoding="utf-8", errors="replace").splitlines()
        ):
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(record, dict):
                continue
            step_index = record.get("step_index")
            if not isinstance(step_index, int) or isinstance(step_index, bool):
                continue
            record_type = str(record.get("type") or "").upper()
            source = str(record.get("source") or "").upper()
            key = (step_index, record_type, source)
            matching_pos = last_by_key.get(key)
            if matching_pos is not None:
                prev_entry = entries[matching_pos]
                if prev_entry is not None:
                    prev = prev_entry[2]
                    prev_status = str(prev.get("status") or "").upper()
                    if prev == record or prev_status not in {
                        "DONE",
                        "ERROR",
                        "FAILED",
                    }:
                        entries[matching_pos] = None
            entries.append((step_index, line_number, record))
            last_by_key[key] = len(entries) - 1

        records = [entry for entry in entries if entry is not None]
        if not any(
            str(record.get("type") or "").upper() in _CURRENT_TRANSCRIPT_TYPES
            for _, _, record in records
        ):
            return None
        return [record for _, _, record in sorted(records)]

    @staticmethod
    def _transcript_text(value: Any) -> str:
        if value is None:
            return ""
        if isinstance(value, str):
            return value
        if isinstance(value, (dict, list)):
            return json.dumps(value, ensure_ascii=False)
        return str(value)

    @staticmethod
    def _transcript_timestamp(value: Any) -> str | None:
        if isinstance(value, bool) or value is None:
            return None
        if isinstance(value, (int, float)):
            seconds = value / 1000 if abs(value) >= 100_000_000_000 else value
            try:
                return datetime.fromtimestamp(seconds, tz=timezone.utc).isoformat()
            except (OSError, OverflowError, ValueError):
                return None
        if isinstance(value, str):
            try:
                return datetime.fromisoformat(value.replace("Z", "+00:00")).isoformat()
            except ValueError:
                return None
        return None

    def _convert_step_transcript_to_atif(
        self, records: list[dict[str, Any]]
    ) -> Trajectory | None:
        steps: list[Step] = []
        pending_calls: list[tuple[Step, str]] = []

        for record in records:
            record_type = str(record.get("type") or "").upper()
            if record_type in _INTERNAL_TRANSCRIPT_TYPES:
                continue

            timestamp = self._transcript_timestamp(record.get("created_at"))
            content = self._transcript_text(record.get("content"))

            if record_type == "USER_INPUT":
                steps.append(
                    Step(
                        step_id=len(steps) + 1,
                        timestamp=timestamp,
                        source="user",
                        message=content,
                    )
                )
                continue

            if record_type == "PLANNER_RESPONSE":
                tool_calls: list[ToolCall] = []
                step_index = record.get("step_index")
                for call_index, raw_call in enumerate(record.get("tool_calls") or []):
                    if not isinstance(raw_call, dict):
                        continue
                    call_id = f"antigravity-{step_index}-{call_index}"
                    raw_arguments = raw_call.get("args")
                    arguments = (
                        raw_arguments
                        if isinstance(raw_arguments, dict)
                        else {"value": raw_arguments}
                    )
                    tool_calls.append(
                        ToolCall(
                            tool_call_id=call_id,
                            function_name=str(raw_call.get("name") or "unknown"),
                            arguments=arguments,
                        )
                    )
                step = Step(
                    step_id=len(steps) + 1,
                    timestamp=timestamp,
                    source="agent",
                    model_name=self.model_name,
                    message=content,
                    reasoning_content=self._transcript_text(record.get("thinking"))
                    or None,
                    tool_calls=tool_calls or None,
                )
                steps.append(step)
                pending_calls = [(step, call.tool_call_id) for call in tool_calls]
                continue

            error = self._transcript_text(record.get("error"))
            status = str(record.get("status") or "").upper()
            if pending_calls:
                step, call_id = pending_calls.pop(0)
                result_extra = {
                    key: record[key]
                    for key in ("type", "status", "exit_code", "exitCode", "error")
                    if record.get(key) is not None
                }
                result = ObservationResult(
                    source_call_id=call_id,
                    content=content or error or None,
                    extra=result_extra or None,
                )
                if step.observation is None:
                    step.observation = Observation(results=[result])
                else:
                    step.observation.results.append(result)
                continue

            if content or error or status in {"ERROR", "FAILED"}:
                steps.append(
                    Step(
                        step_id=len(steps) + 1,
                        timestamp=timestamp,
                        source="system",
                        message=content or error or f"{record_type} failed",
                        extra={
                            "antigravity_type": record_type,
                            "status": record.get("status"),
                        },
                    )
                )

        if not steps:
            return None

        return Trajectory(
            schema_version="ATIF-v1.7",
            session_id=self.session_id,
            agent=Agent(
                name=AgentName.ANTIGRAVITY_CLI.value,
                version=self.version() or "unknown",
                model_name=self.model_name,
            ),
            steps=steps,
            final_metrics=FinalMetrics(total_steps=len(steps)),
        )

    @staticmethod
    def _parse_stream_usage(path: Path) -> tuple[int, int, int] | None:
        if not path.is_file():
            return None

        def _as_int(value: Any) -> int:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return 0
            return int(value)

        def _totals(usage: dict[str, Any]) -> tuple[int, int, int]:
            cached = _as_int(usage.get("cache_read_tokens"))
            return (
                _as_int(usage.get("input_tokens")) + cached,
                _as_int(usage.get("output_tokens")),
                cached,
            )

        def _largest(
            seen: tuple[int, int, int] | None, totals: tuple[int, int, int]
        ) -> tuple[int, int, int]:
            if seen is None:
                return totals
            return (
                max(seen[0], totals[0]),
                max(seen[1], totals[1]),
                max(seen[2], totals[2]),
            )

        def _sum(values: Iterable[tuple[int, int, int]]) -> tuple[int, int, int]:
            p = c = k = 0
            for vp, vc, vk in values:
                p += vp
                c += vc
                k += vk
            return p, c, k

        result_total: tuple[int, int, int] | None = None
        step_totals: dict[int, tuple[int, int, int]] = {}
        unkeyed_totals: list[tuple[int, int, int]] = []

        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("event") == "result":
                usage = (event.get("result") or {}).get("usage")
                if isinstance(usage, dict):
                    result_total = _largest(result_total, _totals(usage))
            elif event.get("event") == "step_update":
                payload = event.get("step_update") or {}
                usage = payload.get("usage")
                if isinstance(usage, dict):
                    usage_totals = _totals(usage)
                    step_index = payload.get("step_index")
                    if isinstance(step_index, bool) or not isinstance(step_index, int):
                        unkeyed_totals.append(usage_totals)
                        continue
                    step_totals[step_index] = _largest(
                        step_totals.get(step_index), usage_totals
                    )

        if result_total is not None:
            return result_total
        if step_totals or unkeyed_totals:
            return _sum([*step_totals.values(), *unkeyed_totals])
        return None

    @staticmethod
    def _extract_final_text(path: Path) -> str | None:
        if not path.is_file():
            return None
        last_text: str | None = None
        for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                event = json.loads(line)
            except json.JSONDecodeError:
                continue
            if not isinstance(event, dict):
                continue
            if event.get("event") == "result":
                res = event.get("result") or {}
                text = res.get("response") or res.get("text") or res.get("output")
                if isinstance(text, str) and text.strip():
                    last_text = text
        return last_text

    def _apply_stream_usage(
        self, context: AgentContext, trajectory: Trajectory | None
    ) -> None:
        stream_path = self.logs_dir / _STREAM_LOG_FILENAME
        totals = self._parse_stream_usage(stream_path)
        if totals is not None:
            prompt, completion, cached = totals
            context.n_input_tokens = prompt
            context.n_output_tokens = completion
            context.n_cache_tokens = cached
            context.cost_usd = self._compute_cost_from_pricing(
                prompt, completion, cached
            )
            if trajectory is not None and trajectory.final_metrics is not None:
                trajectory.final_metrics.total_prompt_tokens = prompt
                trajectory.final_metrics.total_completion_tokens = completion
                trajectory.final_metrics.total_cached_tokens = cached
                trajectory.final_metrics.total_cost_usd = context.cost_usd

        final_txt_path = self.logs_dir / _FINAL_TEXT_FILENAME
        if not final_txt_path.exists():
            final_text = self._extract_final_text(stream_path)
            if final_text is not None:
                final_txt_path.write_text(final_text, encoding="utf-8")

    @override
    def populate_context_post_run(self, context: AgentContext) -> None:
        gemini_path: Path | None = None
        for candidate in (
            "antigravity-cli.trajectory.jsonl",
            "antigravity-cli.trajectory.json",
        ):
            p = self.logs_dir / candidate
            if p.exists():
                gemini_path = p
                break

        if gemini_path is None:
            self._apply_stream_usage(context, None)
            return

        step_records = self._load_step_transcript(gemini_path)
        if step_records is not None:
            try:
                trajectory = self._convert_step_transcript_to_atif(step_records)
                if trajectory is not None:
                    self._apply_stream_usage(context, trajectory)
                    (self.logs_dir / "trajectory.json").write_text(
                        json.dumps(trajectory.to_json_dict(), indent=2),
                        encoding="utf-8",
                    )
                    return
            except Exception as exc:
                self.logger.debug(
                    f"Error converting Antigravity step transcript to ATIF: {exc}"
                )

        super().populate_context_post_run(context)
        if context.n_input_tokens is None and context.n_output_tokens is None:
            self._apply_stream_usage(context, None)

    @with_prompt_template
    async def run(
        self,
        instruction: str,
        environment: BaseEnvironment,
        context: AgentContext,
    ) -> None:
        escaped_instruction = shlex.quote(instruction)
        if not self.model_name or "/" not in self.model_name:
            raise ValueError("Model name must be in the format provider/model_name")

        model = self.model_name.split("/")[-1]
        env = {"GEMINI_CLI_TRUST_WORKSPACE": "true"}
        for var in (
            "GEMINI_API_KEY",
            "GOOGLE_APPLICATION_CREDENTIALS",
            "GOOGLE_CLOUD_PROJECT",
            "GOOGLE_CLOUD_LOCATION",
            "GOOGLE_GENAI_USE_VERTEXAI",
            "GOOGLE_API_KEY",
        ):
            if var in os.environ:
                env[var] = os.environ[var]

        skills_command = self._build_register_skills_command()
        if skills_command:
            await self.exec_as_agent(environment, command=skills_command, env=env)

        settings_command, _ = self._build_settings_command(model)
        if settings_command:
            await self.exec_as_agent(environment, command=settings_command, env=env)

        cli_flags = self.build_cli_flags()
        extra_flags = (cli_flags + " ") if cli_flags else ""
        model_flag = f"--model {shlex.quote(model)} " if model else ""
        effort_flag = (
            f"--effort {shlex.quote(self._reasoning_effort)} "
            if self._reasoning_effort
            else ""
        )

        marker_created = False
        try:
            await self.exec_as_agent(
                environment,
                command=f"mkdir -p /logs/agent/sessions; touch {_RUN_MARKER}",
            )
            marker_created = True
        except Exception:
            self.logger.debug("run marker creation failed; collecting unscoped")

        try:
            await self.exec_as_agent(
                environment,
                command=(
                    f"$HOME/.local/bin/agy --dangerously-skip-permissions "
                    f"--print-timeout {_PRINT_TIMEOUT} "
                    f"--output-format stream-json "
                    f'--add-dir "$PWD" '
                    f"{model_flag}{effort_flag}{extra_flags}--prompt={escaped_instruction} "
                    f"2>/logs/agent/{_STDERR_LOG_FILENAME} </dev/null "
                    f"| tee /logs/agent/{_STREAM_LOG_FILENAME}; "
                    f"rc=$?; if [ $rc -ne 0 ]; then "
                    f"tail -c {_STDERR_REPLAY_BYTES} "
                    f"/logs/agent/{_STDERR_LOG_FILENAME} >&2; fi; "
                    f"exit $rc"
                ),
                env=env,
            )
        finally:
            try:
                await self.exec_as_agent(
                    environment,
                    command=self._build_collect_trajectory_command(
                        scoped=marker_created
                    ),
                )
            except Exception:
                pass
            if self._seeded_token:
                try:
                    await self.exec_as_agent(
                        environment,
                        command=f'rm -f "{self._REMOTE_TOKEN_PATH}"',
                    )
                except Exception:
                    pass
