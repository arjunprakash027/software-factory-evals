---
name: auto-herdr
description: "Read this skill before fixing bugs across separate packages, comparing several independent candidates, or starting a long build with multiple milestones. Use interactive Herdr helpers for independent work or a separate review. Handle one small fix directly."
---

# Herdr delegation

1. Decide before implementation whether the work has two or more substantial independent parts.
2. If packages have separate source files and tests, assign at least two packages to interactive helpers before editing or waiting.
3. For a long ordered build (four or more milestones, or ten or more requirements in one module), start one interactive helper to write or run an independent edge-case review and check early milestones before you finish. Keep dependent implementation edits in order.
4. For a small focused fix, work directly.

## Start and verify helpers

- Check that `HC_TERMINAL_ID` is set and that `hc get "$HC_TERMINAL_ID"` succeeds. If either check fails, work directly and report that Herdr is unavailable.
- Give each helper a distinct name and a bounded task. Assign different files to helpers that edit in the same repository.
- Use an interactive command. For Antigravity CLI, use `hc run --bg --name <name> --cwd "$PWD" -- agy -i "<task>"`.
- Keep ownership of the plan and integration. For research, ask each helper for source paths, observations, and reproducible checks.
- Use `hc wait <name>` for each helper. If the helper is blocked, read its terminal and report the blocker. A blocked or idle terminal does not show task completion.
- After each helper completes its task, use `hc get <name> --json` and `hc read <name> --lines 100`.
- Verify each result against its assigned scope and run the integration checks.
- Use `hc kill <name>` and then `hc rm <name>` for each helper you own after you collect its work. Report only work you can verify.
