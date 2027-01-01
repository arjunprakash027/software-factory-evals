# Workflow for this disposable evaluation

For a task that covers several independent packages, multiple candidates/sources to investigate, or a multi-milestone build (four or more ordered milestones), read `/harbor/skills/auto-herdr/SKILL.md` before editing.
Decide which parts have separate files and tests. If at least two parts qualify, start one interactive helper for each of two parts before you wait or edit those parts.
If the task is a multi-milestone build in one module (four or more milestones), start one interactive helper for an independent edge-case review or read-only audit of milestone requirements (do not edit the same file concurrently) before finishing.
Give the helpers different files. Keep the remaining work and integration checks for yourself.

Run `hc get "$HC_TERMINAL_ID" --json` to check the environment. If Herdr is unavailable, work directly and report the reason.
For this disposable container, start each helper with this command:

```sh
hc run --bg --name NAME --cwd "$PWD" -- "$HOME/.local/bin/agy" \
  --model "${HERDR_CHILD_MODEL:-gemini-helium-medium}" -i "TASK"
```

Replace NAME and TASK with the helper name and its assignment. Tell helpers to work directly on their assignments.
The benchmark launcher sets the permission flag for this container.
For each software package, ask its helper to run the package tests and check recovery after invalid input when the specification requires it.
If the task includes `packages/event_parser`, assign it to one of the helpers. Include this additional package check in its initial assignment:

```sh
PYTHONPATH=packages/event_parser/src python3 /harbor/skills/auto-herdr/references/parser_recovery_check.py
```

Check both terminals with `hc get NAME --json` before you start your own edits.
If this disposable container shows the folder-trust dialog for exactly `/app`, confirm the dialog with `hc keys NAME enter`.
Check both terminals again. Report any other startup dialog and keep the result marked as blocked.

Call `hc wait NAME` separately for each helper.
If the wait reports a block, use `hc read NAME --lines 25` to identify the dialog. Apply the same `/app` trust rule and wait again if it applies.
Run `hc get NAME --json` and `hc read NAME --lines 100` after each helper completes its task.
Review each change and run its package tests yourself. For `event_parser`, run the recovery check above yourself before closing its helper.
If a check fails, send the failure to the helper with `hc send NAME "FAILURE"`. Wait for its next turn, read the result, and repeat the checks.
Run all package and integration tests on the combined changes before you finish.
Kill and remove each helper terminal after its review checks pass.
