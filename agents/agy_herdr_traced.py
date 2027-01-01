"""Traced Antigravity CLI Harbor agent wrapped inside a real headless herdr-core terminal.

Extends ``agents.agy_traced:TracedAntigravityCli`` without changing its default
behavior. When ``HERDR_ENV=on`` (default for this adapter):
1. Installs ``scripts/hc_shim.py`` at ``/usr/local/bin/hc`` (real binary at
   ``/usr/local/libexec/hc-real``) with spawn/depth/concurrency caps.
2. Starts an isolated ``hc server`` inside the container and runs the top-level
   ``agy`` invocation inside a real ``eval-parent`` terminal with
   ``herdr.space=eval`` so ``HC_TERMINAL_ID`` is real.
3. Collects ``hc-calls.jsonl``, ``hc-ls-final.json``, per-terminal snapshots,
   and all ``brain/*/transcript_full.jsonl`` files into ``/logs/agent/herdr/``
   and ``/logs/agent/sessions/brain/`` before cleaning up leftover terminals.

When ``HERDR_ENV=off``, skips starting ``hc server`` and unsets
``HC_TERMINAL_ID`` so the unavailable-env control can run cleanly.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
from pathlib import Path
from typing import override

from agents.agy_traced import (
    _PRINT_TIMEOUT,
    _RUN_MARKER,
    _STDERR_LOG_FILENAME,
    _STDERR_REPLAY_BYTES,
    _STREAM_LOG_FILENAME,
    TracedAntigravityCli,
)
from harbor.agents.installed.base import with_prompt_template
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from scripts.hc_shim import AGY_PERMISSION_FLAG
from scripts.herdr_metrics import stream_conversation_id

_SHIM_SOURCE = Path(__file__).resolve().parent.parent / "scripts" / "hc_shim.py"
_HERDR_LOG_DIR = "/logs/agent/herdr"
_PARENT_NAME = "eval-parent"
_PARENT_WRAPPER = "/tmp/run-eval-parent.sh"
_PARENT_RC = "/tmp/eval-parent.rc"
_WAIT_SLICE_SEC = 180


class TracedHerdrAntigravityCli(TracedAntigravityCli):
    """Runs ``agy`` inside headless ``hc`` with audit logging and child trace capture."""

    @staticmethod
    def _herdr_env_enabled() -> bool:
        raw = os.environ.get("HERDR_ENV", "on").strip().lower()
        return raw not in {"0", "false", "no", "off"}

    def _build_herdr_skill_setup_command(self) -> str | None:
        if not self.skills_dir:
            return None
        use_intake = os.environ.get("HERDR_SMOKE_INTAKE") == "1"
        return (
            f"python3 - {shlex.quote(self.skills_dir)} {int(use_intake)} <<'PY'\n"
            "import hashlib, json, sys\n"
            "from pathlib import Path\n"
            "root = Path(sys.argv[1]).resolve(strict=True)\n"
            "skills = sorted(root.glob('*/SKILL.md'))\n"
            "if not skills:\n"
            "    raise SystemExit(f'No skill instructions found in {root}')\n"
            "manifest = Path('.agents/skills.json')\n"
            "manifest.parent.mkdir(exist_ok=True)\n"
            "config = json.loads(manifest.read_text()) if manifest.is_file() else {}\n"
            "entries = config.setdefault('entries', [])\n"
            "entry = {'path': str(root)}\n"
            "if entry not in entries:\n"
            "    entries.append(entry)\n"
            "manifest.write_text(json.dumps(config, indent=2), encoding='utf-8')\n"
            "intake = sys.argv[2] == '1'\n"
            "if intake:\n"
            "    rule = (root / 'auto-herdr/references/smoke-intake.md').read_text()\n"
            "    rules_path = Path.home() / '.gemini' / 'GEMINI.md'\n"
            "    rules_path.parent.mkdir(parents=True, exist_ok=True)\n"
            "    existing = rules_path.read_text() if rules_path.is_file() else ''\n"
            "    if rule not in existing:\n"
            "        rules_path.write_text(existing + '\\n\\n' + rule, encoding='utf-8')\n"
            f"audit = Path({_HERDR_LOG_DIR!r}) / 'skill-setup.json'\n"
            "audit.parent.mkdir(parents=True, exist_ok=True)\n"
            "audit.write_text(json.dumps({\n"
            "    'manifest': str(manifest.resolve()), 'smoke_intake': intake,\n"
            "    'skills': {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in skills},\n"
            "}, indent=2), encoding='utf-8')\n"
            "PY\n"
        )

    @staticmethod
    def _build_child_setup_command() -> str:
        # Copy only completed onboarding flags. Scope workspace trust to the task directory.
        source = Path.home() / ".gemini" / "antigravity-cli" / "cache" / "onboarding.json"
        try:
            onboarding = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            onboarding = {}
        flag_names = ("consumerOnboardingComplete", "enterpriseOnboardingComplete", "onboardingComplete")
        flags = {
            name: onboarding[name]
            for name in flag_names
            if isinstance(onboarding, dict) and type(onboarding.get(name)) is bool
        }
        return (
            f"python3 - {shlex.quote(json.dumps(flags))} <<'PY'\n"
            "import json, sys\n"
            "from pathlib import Path\n"
            "home = Path.home() / '.gemini'\n"
            "cache = home / 'antigravity-cli' / 'cache'\n"
            "cache.mkdir(parents=True, exist_ok=True)\n"
            "flags = json.loads(sys.argv[1])\n"
            "if flags.get('onboardingComplete') is True:\n"
            "    (cache / 'onboarding.json').write_text(json.dumps(flags), encoding='utf-8')\n"
            "settings_path = cache.parent / 'settings.json'\n"
            "settings = json.loads(settings_path.read_text()) if settings_path.is_file() else {}\n"
            "workspace = str(Path.cwd().resolve())\n"
            "trusted = settings.setdefault('trustedWorkspaces', [])\n"
            "if workspace not in trusted:\n"
            "    trusted.append(workspace)\n"
            "settings_path.write_text(json.dumps(settings, indent=2), encoding='utf-8')\n"
            f"audit = Path({_HERDR_LOG_DIR!r}) / 'child-setup.json'\n"
            "audit.parent.mkdir(parents=True, exist_ok=True)\n"
            "audit.write_text(json.dumps({\n"
            "    'trusted_workspace': workspace, 'settings': str(settings_path),\n"
            "    'onboarding_seeded': flags.get('onboardingComplete') is True,\n"
            "}, indent=2), encoding='utf-8')\n"
            "PY\n"
        )

    @staticmethod
    def _build_install_shim_command() -> str:
        return (
            f"mkdir -p {_HERDR_LOG_DIR} {_HERDR_LOG_DIR}/terminals /usr/local/libexec && "
            f": > {_HERDR_LOG_DIR}/hc-calls.jsonl && "
            "if [ ! -x /usr/local/libexec/hc-real ]; then "
            "  hc_path=$(command -v hc 2>/dev/null || true); "
            '  if [ -n "$hc_path" ]; then '
            '    hc_real=$(readlink -f "$hc_path" 2>/dev/null || echo "$hc_path"); '
            '    cp -aL "$hc_real" /usr/local/libexec/hc-real || mv "$hc_path" /usr/local/libexec/hc-real; '
            "  fi; "
            "fi && "
            "cat >/usr/local/bin/hc <<'EOF'\n"
            "#!/usr/bin/env bash\n"
            "exec python3 /usr/local/bin/hc_shim.py \"$@\"\n"
            "EOF\n"
            "chmod 755 /usr/local/bin/hc /usr/local/bin/hc_shim.py /usr/local/libexec/hc-real"
        )

    @staticmethod
    def _build_collect_all_traces_command(scoped: bool) -> str:
        newer = f"-newer {_RUN_MARKER} " if scoped else ""
        return (
            "rm -rf /logs/agent/sessions/brain; "
            f"mkdir -p /logs/agent/sessions/brain {_HERDR_LOG_DIR}/terminals; "
            "while IFS= read -r src; do "
            '  [ -n "$src" ] || continue; '
            '  rel="${src#"$HOME/.gemini/antigravity-cli/"}"; '
            '  dst="/logs/agent/sessions/$rel"; '
            '  mkdir -p "${dst%/*}" && cp -- "$src" "$dst"; '
            "done < <(find \"$HOME/.gemini/antigravity-cli/brain\" -type f "
            f"\\( -name 'transcript_full.jsonl' -o -name 'transcript.jsonl' \\) {newer}2>/dev/null)"
        )

    @staticmethod
    def _build_collect_herdr_state_command() -> str:
        return (
            f"mkdir -p {_HERDR_LOG_DIR}/terminals; "
            "if command -v hc >/dev/null 2>&1; then "
            f"  HC_SHIM_BYPASS=1 hc ls --all --json > {_HERDR_LOG_DIR}/hc-ls-final.json 2>/dev/null || true; "
            "  python3 - <<'PY'\n"
            "import json, os, subprocess\n"
            "from pathlib import Path\n"
            f"ls_path = Path({_HERDR_LOG_DIR!r}) / 'hc-ls-final.json'\n"
            f"out_dir = Path({_HERDR_LOG_DIR!r}) / 'terminals'\n"
            "if not ls_path.is_file():\n"
            "    raise SystemExit(0)\n"
            "try:\n"
            "    raw = json.loads(ls_path.read_text(encoding='utf-8'))\n"
            "except Exception:\n"
            "    raise SystemExit(0)\n"
            "items = raw if isinstance(raw, list) else (raw.get('terminals') or [])\n"
            "for item in items:\n"
            "    if not isinstance(item, dict):\n"
            "        continue\n"
            "    tid = str(item.get('id') or item.get('address') or '').strip()\n"
            "    name = str(item.get('name') or '')\n"
            f"    if not tid or name == {_PARENT_NAME!r}:\n"
            "        continue\n"
            "    safe = tid.replace('/', '__')\n"
            "    env = dict(os.environ, HC_SHIM_BYPASS='1')\n"
            "    g = subprocess.run(['hc', 'get', tid, '--json'], capture_output=True, text=True, env=env, timeout=15)\n"
            "    if g.returncode == 0:\n"
            "        (out_dir / f'{safe}.json').write_text(g.stdout, encoding='utf-8')\n"
            "    r = subprocess.run(['hc', 'read', tid, '--lines', '200'], capture_output=True, text=True, env=env, timeout=15)\n"
            "    if r.returncode == 0:\n"
            "        (out_dir / f'{safe}.txt').write_text(r.stdout, encoding='utf-8')\n"
            "    # Cleanup leftover live terminals after snapshot.\n"
            "    st = str(item.get('state') or '').lower()\n"
            "    if st not in {'exited', 'finished', 'dead', 'stopped', 'removed'}:\n"
            "        subprocess.run(['hc', 'kill', tid], capture_output=True, env=env, timeout=10)\n"
            "PY\n"
            "fi; true"
        )

    @staticmethod
    def _build_parent_script(
        model_flag: str,
        effort_flag: str,
        extra_flags: str,
        escaped_instruction: str,
        env_exports: dict[str, str],
    ) -> str:
        exports = "\n".join(
            f"export {k}={shlex.quote(v)}" for k, v in env_exports.items()
        )
        return (
            "#!/usr/bin/env bash\n"
            "set +e\n"
            "unset HC_SHIM_BYPASS\n"
            f"{exports}\n"
            "cd \"$1\"\n"
            "{\n"
            "  python3 - <<'PY'\n"
            "import json, os, subprocess\n"
            "from pathlib import Path\n"
            "tid = os.environ.get('HC_TERMINAL_ID', '')\n"
            "info = None\n"
            "if tid:\n"
            "    env = os.environ.copy()\n"
            "    env['HC_SHIM_BYPASS'] = '1'\n"
            "    p = subprocess.run(['hc', 'get', tid, '--json'], capture_output=True, text=True, env=env, timeout=10)\n"
            "    if p.returncode == 0:\n"
            "        try: info = json.loads(p.stdout)\n"
            "        except Exception: info = {'raw': p.stdout}\n"
            f"Path({_HERDR_LOG_DIR + '/parent-context.json'!r}).write_text(\n"
            f"    json.dumps({{'HC_TERMINAL_ID': tid, 'hc_get': info, 'agy_permission_flag': {AGY_PERMISSION_FLAG!r}}}, indent=2),\n"
            "    encoding='utf-8',\n"
            ")\n"
            "PY\n"
            "} 2>/dev/null || true\n"
            f"$HOME/.local/bin/agy {AGY_PERMISSION_FLAG} "
            f"--print-timeout {_PRINT_TIMEOUT} "
            f"--output-format stream-json "
            f'--add-dir "$PWD" '
            f"{model_flag}{effort_flag}{extra_flags}--prompt={escaped_instruction} "
            f">/logs/agent/{_STREAM_LOG_FILENAME} "
            f"2>/logs/agent/{_STDERR_LOG_FILENAME} </dev/null\n"
            f"echo $? > {_PARENT_RC}\n"
        )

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
        herdr_enabled = self._herdr_env_enabled()

        env: dict[str, str] = {"GEMINI_CLI_TRUST_WORKSPACE": "true"}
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

        for var in (
            "HC_SHIM_MAX_DEPTH",
            "HC_SHIM_MAX_SPAWNS",
            "HC_SHIM_MAX_CONCURRENT",
        ):
            if var in os.environ:
                env[var] = os.environ[var]

        env["HC_AUDIT_LOG"] = f"{_HERDR_LOG_DIR}/hc-calls.jsonl"
        env["HC_DEPTH_MAP"] = f"{_HERDR_LOG_DIR}/hc-depth.json"
        env["HC_REAL_BIN"] = "/usr/local/libexec/hc-real"
        env["HERDR_CHILD_MODEL"] = model
        if herdr_enabled:
            env["HC_SHIM_AGY_AUTO_APPROVE"] = "1"

        skills_command = self._build_register_skills_command()
        if skills_command:
            await self.exec_as_agent(environment, command=skills_command, env=env)
        herdr_skills_command = self._build_herdr_skill_setup_command()
        if herdr_skills_command:
            await self.exec_as_agent(environment, command=herdr_skills_command, env=env)

        settings_command, _ = self._build_settings_command(model)
        if settings_command:
            await self.exec_as_agent(environment, command=settings_command, env=env)
        if herdr_enabled:
            await self.exec_as_agent(environment, command=self._build_child_setup_command(), env=env)

        cli_flags = self.build_cli_flags()
        extra_flags = (cli_flags + " ") if cli_flags else ""
        model_flag = f"--model {shlex.quote(model)} " if model else ""
        effort_flag = (
            f"--effort {shlex.quote(self._reasoning_effort)} "
            if self._reasoning_effort
            else ""
        )

        # Install the hc shim in both modes so any attempted hc call is logged.
        await environment.upload_file(_SHIM_SOURCE, "/usr/local/bin/hc_shim.py")
        await self.exec_as_agent(
            environment,
            command=self._build_install_shim_command(),
            env=env,
        )

        marker_created = False
        try:
            await self.exec_as_agent(
                environment,
                command=f"mkdir -p /logs/agent/sessions {_HERDR_LOG_DIR}; touch {_RUN_MARKER}",
            )
            marker_created = True
        except Exception:
            self.logger.debug("run marker creation failed; collecting unscoped")

        try:
            if not herdr_enabled:
                parent_ctx = json.dumps(
                    {"HC_TERMINAL_ID": "", "herdr_env": "off", "agy_permission_flag": AGY_PERMISSION_FLAG},
                    indent=2,
                )
                await self.exec_as_agent(
                    environment,
                    command=(
                        f"printf %s {shlex.quote(parent_ctx)} > {_HERDR_LOG_DIR}/parent-context.json; "
                        "set -o pipefail; "
                        "unset HC_TERMINAL_ID HERDR_ENV HERDR_WORKSPACE_ID HERDR_TAB_ID HERDR_PANE_ID; "
                        f"$HOME/.local/bin/agy {AGY_PERMISSION_FLAG} "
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
            else:
                wrapper_body = self._build_parent_script(
                    model_flag=model_flag,
                    effort_flag=effort_flag,
                    extra_flags=extra_flags,
                    escaped_instruction=escaped_instruction,
                    env_exports=env,
                )
                await self.exec_as_agent(
                    environment,
                    command=(
                        f"rm -f {_PARENT_RC}; "
                        f"cat >{_PARENT_WRAPPER} <<'WRAPPER_EOF'\n"
                        f"{wrapper_body}"
                        "WRAPPER_EOF\n"
                        f"chmod 755 {_PARENT_WRAPPER} && "
                        "HC_SHIM_BYPASS=1 hc server start >/dev/null 2>&1 || true; "
                        "HC_SHIM_BYPASS=1 hc server status >/dev/null 2>&1; "
                        f'HC_SHIM_BYPASS=1 hc run --bg --name {_PARENT_NAME} --cwd "$PWD" '
                        "--label herdr.space=eval --no-notify --no-parent -- "
                        f'bash {_PARENT_WRAPPER} "$PWD" >/dev/null && '
                        "while true; do "
                        f"  if [ -f {_PARENT_RC} ]; then break; fi; "
                        f"  HC_SHIM_BYPASS=1 hc wait {_PARENT_NAME} --timeout {_WAIT_SLICE_SEC} >/dev/null 2>&1 || true; "
                        f"  st=$(HC_SHIM_BYPASS=1 hc get {_PARENT_NAME} --json 2>/dev/null "
                        "| python3 -c \"import json,sys; d=json.load(sys.stdin) if not sys.stdin.isatty() else {}; print(str(d.get('status') or d.get('state') or '').lower())\" 2>/dev/null || echo ''); "
                        '  case "$st" in exited|finished|dead|stopped|removed) break;; esac; '
                        "done; "
                        f"if [ -f {_PARENT_RC} ]; then rc=$(cat {_PARENT_RC}); else rc=1; fi; "
                        f"if [ \"$rc\" -ne 0 ] && [ -f /logs/agent/{_STDERR_LOG_FILENAME} ]; then "
                        f"  tail -c {_STDERR_REPLAY_BYTES} /logs/agent/{_STDERR_LOG_FILENAME} >&2; "
                        "fi; "
                        "exit $rc"
                    ),
                    env=env,
                )
        finally:
            if herdr_enabled:
                try:
                    await self.exec_as_agent(
                        environment,
                        command=self._build_collect_herdr_state_command(),
                    )
                except Exception:
                    self.logger.debug("Herdr state collection failed", exc_info=True)
            try:
                await self.exec_as_agent(
                    environment,
                    command=self._build_collect_all_traces_command(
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
            # Clean harness-only .agents/skills.json so strict stray-file verifiers stay clean.
            if self.skills_dir:
                try:
                    await self.exec_as_agent(
                        environment,
                        command=(
                            "if [ -f .agents/skills.json ]; then "
                            "rm -f .agents/skills.json && rmdir .agents 2>/dev/null || true; "
                            "fi"
                        ),
                    )
                except Exception:
                    pass

    @override
    def populate_context_post_run(self, context: AgentContext) -> None:
        brain = self.logs_dir / "sessions" / "brain"
        parent_id = stream_conversation_id(self.logs_dir / _STREAM_LOG_FILENAME)
        sessions = sorted(path for path in brain.glob("*") if path.is_dir())
        parent = next((path for path in sessions if path.name == parent_id), None)
        if parent_id is None and len(sessions) == 1:
            parent = sessions[0]
        if parent is not None:
            for name in ("transcript_full.jsonl", "transcript.jsonl"):
                transcript = next(iter(sorted(parent.rglob(name))), None)
                if transcript is not None:
                    shutil.copyfile(transcript, self.logs_dir / "antigravity-cli.trajectory.jsonl")
                    break
        super().populate_context_post_run(context)
        # Ensure antigravity-cli.txt is present if stream log exists.
        if not (self.logs_dir / "antigravity-cli.txt").exists():
            self._apply_stream_usage(context, None)
