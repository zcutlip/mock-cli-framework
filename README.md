# Mock CLI Framework

## Description

This is a framework that can be called from a short Python console script to simulate the responses of an actual command-line tool.

`mock-cli-framework` provides API for two purposes:

- Playing back canned responses based on a provided list of command-line arguments in order to simulate an actual command-line tool's behavior
- Generating a directory of canned responses from invocations of the actual tool

A command "invocation" is a unique list of arguments to that command. A "response" is the output the command wrote to `stdout`, `stderr`, as well as the numerical exit status of the command.

## Why?

This is useful in cases where the real command-line tool can't be used. For example you might have a script or other program that shells out to a command. You want to verify that your code processes that command's output and handles its errors properly, such as in automated tests. But the tests can't provide things the real command requires like human interaction or online account access that would be needed by the real tool. You can use `mock-cli-work` to "record" the responses of the real command-line tool as well as use `mock-cli-framework` to create a fake version of the command. You can then have your code shell out to the "fake" command (using symlinks, PATH variable, etc.) to play back those reponses in your testing environment.

## Usage

### Response Directory

To use `mock-cli-framework` to simulate a real command, it requires a few things:

- A JSON-encoded "response directory" listing all the command-line argument variations and a response dictionary for each
- An on-disk repository of "responses" that can be read and then written to `stdout` & `stderr`

The response directory is designed to be easily hand generated (or easily scripted), but there is also API to automate creation of it.

Before discussing the Response Generator API, let's look at the response directory's anatomy.

As an example, the JSON response directory for the `md5sum` command might look like:

```JSON
{
  "meta": {
    "response_dir": "./responses"
  },
  "commands": {
    "--binary|big-file.bin": {
      "exit_status": 0,
      "stdout": "output",
      "stderr": "error_output",
      "name": "binary-big-file-bin"
    },
    "--text|missing-file.txt": {
      "exit_status": 1,
      "stdout": "output",
      "stderr": "error_output",
      "name": "text-missing-file-txt"
    },
    "--check|file-list.txt": {
      "exit_status": 0,
      "stdout": "output",
      "stderr": "error_output",
      "name": "check-file-list-txt"
    }
  }
}
```

In the example above, each "command" dictionary is keyed by an encoded argument string, and contains:

- Numerical exit status
- Filename of `stdout` written to disk
- Filename of `stderr` written to disk
- An arbitary, unique name for this invocation which serves as the parent directory for the output files.

Then the "responses" directory looks like:

```
responses
├── binary-big-file-bin
│   ├── error_output
│   └── output
├── check-file-list-txt
│   ├── error_output
│   └── output
└── text-missing-file-txt
    ├── error_output
    └── output
```

The names of the response output files and their containing directories don't especially matter, but it is recommended to use names that relate to what the command is intended to simulate.

### Command Mock-up

Given the above response directory, you can programmatically use `mock_cli` API to make a short script that pretends to be the real command:

```Python
#!/usr/bin/env python3
# mock-md5sum.py

from mock_cli import MockCommand

def build_arg_parser():
  parser = argparse.ArgumentParser()
  # add arguments you want your command to be aware of
  return parser

def main():
    # We parse args in order to fail on args we don't understand
    # even though we don't actually use them
    # Ideally we should fail in the same way the real command would fail
    parser = build_arg_parser()
    parser.parse_args()
    responsedir_json_file = "./response-directory.json"
    cmd = MockCommand(responsedir_json_file)
    args = sys.argv[1:]
    exit_status = cmd.respond(args)
    return exit_status


if __name__ == "__main__":
    exit(main())
```

Now you can run your `mock-md5sum.py`, and it should play back responses from disk without having to actually md5 anything, or requiring the original input files:

```console
$ mock-md5sum.py --binary big-file.bin
f4c014ae60f420d90c2b52f4969f8d99 *big-file.bin
```

If your code shells out to `md5sum` to hash really large files that you don't want to have in your testing harness, you can substitute `mock-md5sum.py` which will behave the same way as the real thing (or similarly enough). Presumably you can trust that `md5sum` hashes `big-file.bin` properly, so there's no need to replicate that part.

### Response Generation API

To generate responses, there are two classes to know about;

- `CommandInvocation`
- `ResponseDirectory`

The `ResponseDirectory` class takes one required argument and several optional ones:

- `responsedir_json_file` is the path and filename of the response JSON dictionary that either exists or is to be created.
- `create` Is an optional boolean flag to create the JSON dictionary if it doesn't already exist, defaulting to `False`
- `response_dir` Is an optional path to a directory on disk that will contain recorded response output files.
  - It is required if `create` is true, so that it can be stored in the response dictionary for later use
- `arg_rules` is an optional list of argument rules (see [Argument Rules](#argument-rules)). When creating a new registry the value is written into `meta`.
- `log_env` is an optional list of environment variable names to record in the call log (see [Call Log](#call-log)). When creating a new registry the value is written into `meta`.
- `response_dir_base` is an optional string, `"cwd"` (the default) or `"registry"`, that controls how a relative `response_dir` is resolved (see [Response Directory Base](#response-directory-base)). When creating a new registry the value is written into `meta`.

`ResponseDirectory` provides a method to record a command invocation: `add_command_invocation()`. It takes one required argument and several optional ones:

- `cmd` is a `CommandInvocation` object (discussed next)
- `overwrite` is an optional boolean flag to replace an existing response for the same command, defaulting to False.
  - When False, adding a second response for the same arguments raises `ResponseAddException`
- `save` is an optional boolean flag to write the response dictionary to disk for later use, defaulting to False.
  - If the response directory is not saved to disk it will be held in memory and discarded when not in use.
  - If the response directory is to be used later or by a different program, pass `save=True`

The `CommandInvocation` class serves to bundle up a set of command-line arguments as well as command response context, including normal and error output and exit status. It takes several required arguments:

- `cmd_args` is a list of strings represengting command-line arguments
- `output` is a `bytes` object read from the command's standard output.
- `error_output` is a `bytes` object read from the command's standard error.
- `returncode` is the command's numerical exit status when executed with the provided command-line arguments
- `invocation_name` is a unique, arbitrary name given to this particular invocation
  - It is recommended that the name be related to the command's arguments and intended action
  - The name should be filesystem-safe as it will be used as the directory name on disk to hold the output files
- `changes_state` a boolean flag indicating if this command should trigger a state iteration
- `input` is an optional bytes-like object that will be hashed if provided.
  - The command invocation will be added under "commands_with_input" using its hash as a key
  - Since more than one command may work with the same input, the invocations will be further keyed by their command-line arguments

Here's an example:

```Python
import subprocess
from mock_cli import ResponseDirectory, CommandInvocation


def main():
    directory = ResponseDirectory("./response-directory.json", create=True, response_dir="./responses")
    argv = ["md5sum", "--binary", "big-file.bin"]
    p = subprocess.run(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    stdout = p.stdout
    stderr = p.stderr
    returncode = p.returncode

    # something to hint at what this command was doing
    invocation_name = "md5sum-[binary]-[big-file-bin]"

    # omit argv[0] program name. Only args to program are necessary
    # e.g., ["--binary", "big-file.bin"]
    cmd_args = argv[1:]

    # this command doesn't trigger a state iteration
    changes_state = False

    invocation = CommandInvocation(cmd_args, stdout, stderr, returncode, invocation_name, changes_state)


    # When adding a command invocation, the following happens:
    # - The command context (args, output, & exit status) is added to the dictionary of responses
    # - The invocation name is used to create a subdirectory under the top-level responses directory
    # - The normal and error output bytes are written to files inside the invocation subdirectory
    # - The response dictionary is optionally written to disk as JSON
    directory.add_command_invocation(invocation, save=True)
```

## Response Directory Base

The `response_dir` value in `meta` names the directory that holds the recorded response output files. When it is a relative path, it is resolved against the **current working directory** at the time of recording or playback. That is fine as long as you always record and play back from the same directory, but it makes the registry non-portable: a mock invoked as a subprocess from a different working directory looks for the output files in the wrong place.

Setting `response_dir_base` to `"registry"` resolves a relative `response_dir` against the **directory containing the registry JSON file** instead, so the registry stays self-contained and works no matter which directory the mock runs from. A symlinked registry file is resolved to its real location first, and an absolute `response_dir` is unaffected in either mode.

The mode is a property of the registry: pass `response_dir_base="registry"` (or `"cwd"`) when creating it, or add the key to the registry's `meta`. A registry with no `response_dir_base` key behaves exactly as before (`"cwd"`).

```JSON
{
  "meta": {
    "response_dir": "responses",
    "response_dir_base": "registry"
  },
  "commands": { "...": "..." }
}
```

With that layout the output files live in `responses/` next to the registry file, and both recording and playback find them from any working directory.

## Argument Rules

Arguments that change every run — a temporary path, a generated ID, a timestamp — break exact-match lookup: a recording made with one value never matches the next run. Optional argument rules rewrite volatile arguments to placeholders before the registry key is built, so a recording made with one value is found by a lookup with another.

`meta` may hold `arg_rules`, a list of objects with exactly two string fields, `pattern` and `replace`:

```JSON
{
  "meta": {
    "response_dir": "responses",
    "arg_rules": [
      { "pattern": "/tmp/\\S+/data\\.json", "replace": "<DATA_FILE>" },
      { "pattern": "^--config=\\{.*\\}$", "replace": "--config=<CONFIG>" }
    ]
  },
  "commands": {
    "run|--config=<CONFIG>|Process <DATA_FILE> now": { "...": "..." }
  }
}
```

Each argument is processed on its own, and the rules are applied in list order, so a later rule sees an earlier rule's output. The replacement text is literal: backslashes and group references in `replace` get no special meaning. The processed arguments are joined with the usual separator to form the registry key, at both record time and lookup time. Input hashing is not affected by the rules.

Rules are validated when the registry loads; a malformed rule raises `ResponseDirectoryException` naming the rule's index. Two raw argument lists that process to the same key collide on record, as duplicate keys already do. A lookup miss shows the processed arguments, and the raw ones too when they differ. A registry with no `arg_rules` key, or an empty list, behaves exactly as before.

## Call Log

The mock can also record how it was called — the arguments a program under test passed, its working directory, and selected environment variables — so a test can assert on the call itself, not just on the output that was played back.

`MockCommand` takes an optional `call_log` keyword (a path); when it is not given, the `MOCK_CLI_CALL_LOG` environment variable is used. When both are absent, nothing is logged. Every call to `get_response()` (and therefore `respond()`) appends exactly one line; a lookup miss is logged and then raises as usual. Each line is a JSON object, written with a single append so concurrent mock invocations cannot interleave their lines. A failure to write the log raises.

| Field | Value |
| --- | --- |
| `argv` | The arguments exactly as passed to `get_response()`, a list of strings |
| `cwd` | The working directory at the time of the call |
| `env` | Each variable named in `meta.log_env` that is set, with its value; unset names are omitted, no other variables are recorded |
| `matched` | The processed registry key on a hit, `null` on a miss |
| `exit_status` | The recorded exit status on a hit, `null` on a miss |
| `stdin_md5` | The md5 digest of the input, or `null` when there is no input |

`meta.log_env` is an optional list of strings, and it is an allowlist on purpose: a process environment often holds credentials, and a log that copied the whole environment would write them to disk. A registry without `log_env` records `"env": {}`.

`read_call_log(path)` returns one dict per line in file order, `[]` when the file does not exist, and raises `ValueError` naming the line number for a line that is not a JSON object.

Example: a test that launches a script through the mock and asserts on the log. The script shells out to the mocked command (a `mock-md5sum.py`-style stand-in), which plays back a recording and appends one line to the log named by `MOCK_CLI_CALL_LOG`:

```Python
import os
import subprocess

from mock_cli import read_call_log


def test_program_calls_tool_correctly(tmp_path):
    log_path = tmp_path / "calls.log"
    env = dict(os.environ, MOCK_CLI_CALL_LOG=str(log_path))
    subprocess.run(["./my-script.py", "do", "thing"], env=env, check=True)

    records = read_call_log(log_path)
    assert [record["argv"] for record in records] == [["--do", "thing"]]
    assert records[0]["cwd"] == os.getcwd()
    assert records[0]["exit_status"] == 0
```

## Limitations

There are a number of limitations to be aware of that prevent `mock-cli-framework` from fully simulating some commands:

- Environment variables aren't processed, so behavior that is affected by them isn't simulated
- Normal and error output can't be interleaved on the console
  - Standard output, if any, is written first
  - Standard error, if any, is written next
- Timing/performance can't be simulated, and will usually be virtually instaneous
  - A command's typical run-time for a given input/workload can't be simulated
  - No assumptions can be made about one workload being faster/slower than another
- Commands that run interactively can't be simulated
- No side effects such as data written to disk can be simulated
- If the output contains any time-sensitive details such as time-stamped logs, those details will reflect whatever was recorded and may not be current
