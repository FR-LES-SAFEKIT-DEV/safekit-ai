---
name: rt
description: Run the safekit_mcpserver pytest suite with uv and report the results. Use when the user asks to run tests, "rt", or to check that changes did not break anything. Accepts an optional test file, test node id or -k keyword.
---

# rt — run tests

Runs the pytest suite of the `safekit_mcpserver` uv workspace (tests live in `safekit_mcpserver/tests/`).

## Steps

1. Pick the pytest arguments from the user's request:
   - nothing specified → run everything (no extra args)
   - a file or tool name → `tests/test_<tool_name>.py`
   - a single test → `tests/test_<file>.py::test_<name>`
   - a keyword → `-k "<keyword>"`
   - extra pytest flags given by the user (e.g. `-x`, `-W error`) → pass them through

2. Run from the repository root with the PowerShell tool (sync mode, `initial_wait` of at least 300 seconds; the full suite takes about 1–2 minutes):

   ```powershell
   Set-Location safekit_mcpserver; uv run pytest -q <ARGS> 2>&1 | ForEach-Object { "$_" } | Select-Object -Last 80; "pytest exit code: $LASTEXITCODE"
   ```

   - `ForEach-Object { "$_" }` turns stderr lines into plain text. Without it, Windows PowerShell 5.1 reports uv's build messages on stderr as a `NativeCommandError`.
   - Trust the printed `pytest exit code`, not the PowerShell tool's own exit status.

3. Interpret the exit code:

   | Code | Meaning                                 |
   | ---- | --------------------------------------- |
   | 0    | all selected tests passed               |
   | 1    | some tests failed                       |
   | 2    | run interrupted or collection errors    |
   | 4    | pytest usage error (bad arguments)      |
   | 5    | no tests collected (check the selector) |

4. If tests failed, re-run only the failing ones with more detail before reporting:

   ```powershell
   Set-Location safekit_mcpserver; uv run pytest -q --tb=long <failing node ids> 2>&1 | ForEach-Object { "$_" } | Select-Object -Last 150; "pytest exit code: $LASTEXITCODE"
   ```

## Reporting

- Give the pass/fail/skip counts and the duration.
- For each failure: test node id, a one-line cause, and the relevant file location.
- Tests that call a live SafeKit instance (`SAFEKIT_URL`, default `http://localhost:9010`; `SAFEKIT_APIKEY`) fail with connection errors when no instance is reachable. Report those as environment-related, not as code regressions.
- Mention warnings only if they come from project code (`safekit_mcpserver/src`, `safekit_*` workspace members); ignore warnings from third-party packages in `.venv`.
- The HTML report is copied to `safekit_mcpserver/reports/report.html` and opens automatically when the run ends; link it in the summary.

## Don't

- Don't use `pip`, run pytest outside `uv run`, or start the MCP server — tests use the in-memory FastMCP client.
- Don't fix failing code unless the user asks; this skill only runs and reports.
