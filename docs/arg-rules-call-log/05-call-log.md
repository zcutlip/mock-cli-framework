# 03 — Call log

Spec: `01-spec.md` in this directory, "Part 2: Call Log".

`MockCommand.__init__` gains an optional `call_log` keyword (a path). When `None`,
the constructor reads `MOCK_CLI_CALL_LOG`. Both absent → nothing logged. When
logging is on, `get_response` appends exactly one line per call — for a hit, for a
miss (logged, then `ResponseLookupException` re-raised as today), and via
`respond` (which calls `get_response`). Other exceptions from the lookup propagate
unlogged. Each line is a JSON object with sorted keys and `ensure_ascii=False`,
UTF-8, followed by `\n`, written with a single `os.write` on a descriptor opened
`O_APPEND | O_CREAT | O_WRONLY`; missing parent directories are created. A failure
to write the log raises — the mock must not hide a broken log.

Fields: `argv` (args exactly as passed to `get_response`), `cwd`
(`os.getcwd()` at call time), `env` (each variable named in `meta.log_env` that is
set in `os.environ`, unset names omitted, no other variables), `matched`
(processed registry key on a hit, `null` on a miss), `exit_status` (recorded status
on a hit, `null` on a miss), `stdin_md5` (`digest_input` result, `null` when no
input). `meta.log_env` is an optional list of strings — an allowlist, because a
process environment often holds credentials.

## Tests first — `tests/test_call_log.py`

Setup: tmp registry (plain, and one with an arg rule to contrast raw `argv` with
processed `matched`), tmp log path.

1. **Hit via `get_response`.** Exactly one line, a JSON object with:
   - `argv`: exactly the list passed in
   - `cwd`: `os.getcwd()` at call time
   - `env`: only allowlisted names that are set — set an allowlisted var and a
     non-allowlisted var: allowlisted present with its value, non-allowlisted
     absent; an unset allowlisted name omitted
   - `matched`: the processed registry key
   - `exit_status`: the recorded status
   - `stdin_md5`: `digest_input(input)` — hex for given input, `null` for `None`
2. **Raw vs processed.** Registry with a rule: pass raw args; the line's `argv` is
   the raw list, `matched` is the processed key.
3. **Miss.** One line with `matched: null`, `exit_status: null`, then
   `ResponseLookupException` propagates.
4. **`respond()`.** Exactly one line for the call (via `get_response`).
5. **Enablement.** `call_log` kwarg used when given (wins over the env var);
   `call_log=None` + `MOCK_CLI_CALL_LOG` set → logs to that path; neither → no
   file created.
6. **Parent dirs.** Log path under a non-existent tmp dir → parents created, line
   written.
7. **Concurrency.** Eight `subprocess`-launched Python processes each perform N
   lookups against a shared registry and shared log path; afterwards every line
   parses as a JSON object and the total line count is 8×N (no interleaved
   partial lines).
8. **Failure raises.** `call_log` points at an existing directory → `get_response`
   raises; the write failure is not swallowed.
9. **No `log_env`.** A registry without `log_env` logs `"env": {}`.
10. **Line format.** The raw line on disk is exactly
    `json.dumps(record, sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n"`;
    an argument containing non-ASCII (e.g. `"café"`) is stored as raw UTF-8, not a
    `\u` escape.
11. **`log_env` keyword.** `create=True` with the keyword → the on-disk `meta`
    contains `log_env`; loading an existing registry with a conflicting keyword →
    `ResponseDirectoryException` (same semantics as `arg_rules`).

## Implementation

New module `mock_cli/call_log.py`:

- `write_call_log_line(path, record)`: create the parent dir when the path has a
  non-empty dirname (`os.makedirs(dirname, exist_ok=True)`);
  `fd = os.open(str(path), os.O_APPEND | os.O_CREAT | os.O_WRONLY, 0o644)`;
  `os.write(fd, json.dumps(record, sort_keys=True, ensure_ascii=False).encode("utf-8")
  + b"\n")`; close in `finally`. Let OS errors propagate.

`mock_cli/responses.py`:

- `ResponseDirectory.__init__(..., log_env=None)` — same semantics as `arg_rules`
  (chunk 04): create → written into `meta` before saving; load → conflicting
  kwarg raises `ResponseDirectoryException`, absent from `meta` → kwarg value in
  memory only. Validate: a list of strings. Store as `self._log_env`.

`mock_cli/mock_cmd.py`:

- `MockCommand.__init__(..., call_log=None)`:
  `self._call_log = call_log if call_log is not None else
  os.environ.get("MOCK_CLI_CALL_LOG")` — `None`/empty means no logging.
- `get_response`: wrap the lookup —
  on `ResponseLookupException`: if logging, write a line with
  `matched=None, exit_status=None`, then re-raise. On success: write a line with
  `matched=self.response_directory.key_from_args(args)` (the public method added in
  chunk 04) and `exit_status=response.return_code`.
- Log record builder: `argv=list(args)`, `cwd=os.getcwd()`,
  `env={n: os.environ[n] for n in log_env if n in os.environ}`, `matched`,
  `exit_status`, `stdin_md5=digest_input(input)`.

## Verify & commit

- `.venv/bin/pytest` green; `pre-commit run --all-files` clean.
- Commit via the commit subagent. Scope: `tests/test_call_log.py`,
  `mock_cli/call_log.py`, `mock_cli/responses.py`, `mock_cli/mock_cmd.py`.
