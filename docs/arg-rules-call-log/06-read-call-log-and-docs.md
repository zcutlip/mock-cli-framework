# 04 — `read_call_log` + README

## Tests first — `tests/test_read_call_log.py`

1. **Missing file** → `[]`.
2. **Valid file.** Two or more lines (written with the call-log writer from
   chunk 05) → list of dicts, in file order.
3. **Not valid JSON** on a line → `ValueError` naming the line number.
4. **Valid JSON, not an object** (e.g. `42` or `"str"`) → `ValueError` naming the
   line number.

## Implementation

- `mock_cli/call_log.py`: `read_call_log(path) -> list[dict]` — return `[]` when
  the file does not exist; otherwise read lines in order, `json.loads` each, keep
  dicts, and raise `ValueError` with the 1-based line number for any line that is
  not a JSON object.
- `mock_cli/__init__.py`: export `read_call_log`.

## README

- **Argument rules** section: the point (args that change every run), the
  `meta.arg_rules` JSON example from the spec, rules applied per argument in list
  order, replacement text is literal, the registry key is built from processed
  args at both record and lookup time, validation on load.
- **Call log** section: how to enable it (`call_log` keyword or
  `MOCK_CLI_CALL_LOG`), the field table from the spec (`argv`, `cwd`, `env`,
  `matched`, `exit_status`, `stdin_md5`), the `log_env` rationale (process
  environments often hold credentials; the allowlist keeps them out of the log),
  and the `read_call_log` helper.
- **Example:** a short pytest-style test that launches a small script through
  `MockCommand.respond` (the script calls the mock) and then asserts on
  `read_call_log` output (e.g. the `argv` and `cwd` of the call).

## Verify & commit

- `.venv/bin/pytest` green; `pre-commit run --all-files` clean.
- Commit via the commit subagent. Scope: `tests/test_read_call_log.py`,
  `mock_cli/call_log.py`, `mock_cli/__init__.py`, `README.md`.

## Hand-off (no commit)

- Final pass: `.venv/bin/pytest` and `pre-commit run --all-files`.
- Hand the branch to the maintainer. Merging `dev/arg-rules-call-log` → `main`,
  the worktree removal, and the `0.9.0` release are maintainer-only.
