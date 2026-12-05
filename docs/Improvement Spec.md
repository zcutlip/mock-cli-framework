---
Created: 2026-12-03 16:05
Updated: 2026-12-03 16:06
---

## Spec: Argument Rules and a Call Log for Mock-cli-framework

Audience: an engineer or agent working only in the `mock-cli-framework` repository. Everything needed is in this document and that repo.

### Background

`mock-cli-framework` plays back recorded responses for a command-line tool. A registry (`response-directory.json`) maps an argument string to an exit status and the names of two recorded output files. `MockCommand.respond(args, input)` looks the arguments up and writes the recorded stdout and stderr. `ResponseDirectory.add_command_invocation` records a real run.

Two gaps stop it from testing a program that launches the mocked command as a subprocess:

1. **Arguments that change every run.** A program under test often passes a temporary path, a generated ID, or a timestamp inside an argument. Lookup matches the exact argument list, so a recording made in one run never matches the next run.
2. **No record of how the mock was called.** Tests need to check that the program launched the command correctly: the arguments it passed, its working directory, and selected environment variables. Today the mock only plays back, so nothing is recorded about the call itself.

This change adds two optional features that close those gaps. A registry that uses neither behaves exactly as it does today.

### Part 1: Argument Rules

#### Registry Format

`meta` may hold `arg_rules`, a list of objects with exactly two string fields:

```json
{
  "meta": {
    "response_dir": "responses",
    "arg_rules": [
      { "pattern": "/tmp/\\S+/data\\.json", "replace": "<DATA_FILE>" },
      { "pattern": "^--config=\\{.*\\}$",   "replace": "--config=<CONFIG>" }
    ]
  },
  "commands": {
    "run|--config=<CONFIG>|Process <DATA_FILE> now": { "...": "..." }
  }
}
```

#### Behavior

- Each argument is processed on its own. For each rule, in list order, the argument becomes `re.sub(pattern, replace_fn, argument)`, where `replace_fn` returns `replace` as literal text. Backslashes and group references in `replace` get no special meaning.
- The processed arguments are joined with the existing separator and the result is the registry key. Apply the rules everywhere a key is built from arguments: `response_lookup`, `add_command_invocation`, and any other site that calls `argv_to_string`. A recording made through `add_command_invocation` therefore stores the processed key, and a later lookup of the raw arguments finds it.
- Input hashing (`commands_with_input`) ignores the rules. It hashes the raw stdin bytes as before.
- A registry with no `arg_rules` key, or an empty list, behaves as before.
- Validation happens when the registry loads. `arg_rules` must be a list. Each element must be an object whose keys are exactly `pattern` and `replace`, both strings, and `pattern` must compile. Any violation raises `ResponseDirectoryException` whose message names the rule's index.
- Two raw argument lists that process to the same key collide. Recording the second raises `ResponseAddException` as it already does for duplicate keys, unless `overwrite=True`.
- The `ResponseLookupException` message for a miss shows the processed arguments. When the raw arguments differ from them, it shows those too.
- `ResponseDirectory.__init__` gains an optional `arg_rules` keyword. When it creates a new registry (`create=True`) it writes the value into `meta`. When it loads an existing registry, a conflicting `arg_rules` argument raises `ResponseDirectoryException`.

#### Existing Issue to Handle

`ResponseDirectory.default_directory` is a class-level dict. When creating a registry, `_load_or_create_directory` assigns it to a local variable and then mutates it (it sets `meta.response_dir`). Two registries created in one process share that state, and adding `arg_rules` to it would leak rules from one registry into the next. Take a `copy.deepcopy` of the default before any mutation. This is part of the change.

### Part 2: Call Log

#### Behavior

- `MockCommand.__init__` gains an optional `call_log` keyword (a path). When it is `None`, the constructor reads the environment variable `MOCK_CLI_CALL_LOG`. When both are absent, nothing is logged.
- When logging is on, `MockCommand.get_response` appends exactly one line per call, before any exception from the lookup propagates. A lookup miss is logged and then raises as it does today. Because `respond` calls `get_response`, both entry points log once.
- Each line is a JSON object encoded with sorted keys and `ensure_ascii=False`, UTF-8, followed by `\n`. Write it with a single `os.write` on a descriptor opened with `O_APPEND | O_CREAT | O_WRONLY`, so concurrent mock invocations cannot interleave their lines. Create missing parent directories of the log file.
- A failure to write the log raises. The mock must not hide a broken log, because a test that reads the log would then fail for a confusing reason.

#### Fields

| Field | Value |
| --- | --- |
| `argv` | The arguments exactly as passed to `get_response`, a list of strings. |
| `cwd` | `os.getcwd()` at the time of the call. |
| `env` | An object holding each variable named in `meta.log_env` that is set in `os.environ`, with its value. Names that are unset are omitted. No other variable is recorded. |
| `matched` | The processed registry key on a hit, `null` on a miss. |
| `exit_status` | The recorded exit status on a hit, `null` on a miss. |
| `stdin_md5` | The `digest_input` result for the input, or `null`. |

`meta.log_env` is an optional list of strings. The allowlist exists because a process environment often holds credentials, and a log that copied all of it would write them to disk. A registry without `log_env` records `"env": {}`. `ResponseDirectory.__init__` gains an optional `log_env` keyword that works like `arg_rules` above.

#### Helper

Export `read_call_log(path) -> list[dict]` from `mock_cli`. It returns one dict per line in file order, returns `[]` when the file does not exist, and raises `ValueError` naming the line number for a line that is not a JSON object.

### Compatibility

- Every existing registry loads and plays back unchanged.
- New parameters are optional keywords. Existing call signatures keep working.
- Python versions follow whatever `setup.cfg` declares today, and the code runs on 3.13.
- No new runtime dependencies. Use the standard library.
- Bump the minor version and add a changelog note if the repo keeps one.

### Tests

The repo has no test suite as of the copy this spec was written from. Check `dev-reqs.txt` for the test tooling, add `pytest` there if it is missing, and add a `tests/` directory. Cover at least:

- A registry with no `arg_rules` plays back and records exactly as before.
- A rule rewrites a temporary path inside a longer argument. Record with one path, look up with a different path, and get the same response.
- Rules apply in list order, and a later rule sees an earlier rule's output.
- The replacement text is literal: a `replace` containing `\1` or `\g<0>` appears unchanged in the key.
- Each malformed `arg_rules` shape in Behavior raises `ResponseDirectoryException` naming the rule index.
- Two raw lists that process to one key collide on record, and `overwrite=True` replaces the first.
- Stdin hashing ignores the rules.
- Two registries created in one process do not share `arg_rules` or `response_dir`.
- A miss message shows processed and raw arguments when they differ.
- The call log: one line per call for a hit, a miss, and `respond`; fields as specified, including `env` limited to the allowlist, an unset allowlisted name omitted, and a non-allowlisted variable absent; raw `argv` kept next to a processed `matched`.
- Several mock processes appending to one log at once produce only whole lines. Use `subprocess` to start at least eight and check every line parses.
- A log failure raises, for example a log path that is a directory.
- `read_call_log` on a missing file, a valid file, and a bad line.

### Documentation

Add to the README: a section on argument rules with the example above, a section on the call log with the field table and the `log_env` rationale, and a short example of a test that launches a script through the mock and asserts on `read_call_log`.

### Deferred, not part of This Change

Keep each in a separate later change. Leave room for them: `CommandResponse` is a `dict` subclass, so extra keys in a response entry pass through unharmed.

- **Behaviors.** A per-response `behavior` object such as `{"sleep_seconds": N}`, `{"hang": true}`, or a child process that outlives its parent, for testing timeout and process-group handling. The README lists timing as a limit today.
- **Record-time scrubbing.** Replacement rules applied to recorded stdout and stderr bytes as they are written, so values such as session IDs and local paths never reach disk.
- **Per-command multiple outcomes.** Choosing among several recordings for one argument list. Separate registry files selected by an environment variable already cover this.
