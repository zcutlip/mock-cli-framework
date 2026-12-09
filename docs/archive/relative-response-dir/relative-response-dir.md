Task: add an opt-in way for a mock-cli-framework registry to resolve a relative `response_dir` against the registry file instead of the current working directory. Read AGENTS.md first and follow its workflow (dedicated worktree off main, a `.dev0` version bump as the first commit, failing tests first and committed, then the implementation, `pytest` plus `pre-commit run --all-files`, commits through the commit subagent). The previous feature on this repo, argument rules and the call log, is a good model for how to add an optional `meta` key and constructor keyword.

## The problem

Today a relative `meta.response_dir` is resolved against the process's current working directory. It is never resolved against the registry file. I confirmed this with a registry whose `response_dir` I rewrote by hand:

| `response_dir` written as                               | Working directory            | Result            |
| ------------------------------------------------------- | ---------------------------- | ----------------- |
| `tests/config/responses` (relative to the project root) | the project root             | works             |
| `tests/config/responses`                                | somewhere else               | FileNotFoundError |
| `responses` (relative to the registry file)             | the project root             | FileNotFoundError |
| `responses`                                             | the registry's own directory | works             |

Existing registries depend on this behavior (for example pyonepassword's `tests/config/mock-op/response-directory.json` uses `tests/config/mock-op/responses`), so the default must not change.

It bites when a mocked tool runs from a different working directory than the registry's project, which is what happens when a mock is launched as a subprocess by the program under test. The registry then cannot be committed with a portable relative path.

## Behavior to add

- A new optional key in `meta`. Suggested name `response_dir_base`, but the name is your choice. Values: `"cwd"` (the default, today's behavior) or `"registry"`. A registry without the key behaves exactly as today.
- In `"registry"` mode a relative `response_dir` resolves against the directory that holds the registry JSON file. An absolute `response_dir` is unaffected, and `~` expansion still applies.
- Validate at load. Any other value, or a non-string, raises `ResponseDirectoryException` naming the key, the way `arg_rules` and `log_env` are validated.
- `ResponseDirectory.__init__` gains an optional keyword with the same name. With `create=True` it writes the value into `meta`. Loading an existing registry with a conflicting keyword raises `ResponseDirectoryException`, as `arg_rules` and `log_env` do.
- Both lookup and recording read `ResponseDirectory.response_dir`, so resolving it there should cover `response_lookup` and `add_command_invocation`. Check that nothing else reads `meta["response_dir"]` directly.
- Pure standard library, Python 3.12 or later, and do not change the `|` command-key separator.

## Tests, written first

- In registry mode, record and look up from a working directory other than the registry's, and get the same response.
- With the key absent, and with `"cwd"`, behavior is unchanged. The whole existing suite must pass untouched.
- An absolute `response_dir` ignores the setting.
- An invalid value (not a string, and an unknown string) raises and names the key.
- The keyword writes to `meta` on create, and a conflicting keyword on load raises.
- A relative `response_dir` containing `..` segments.
- A registry reached through a symlink. Decide whether "the registry's directory" means the real directory or the symlink's directory. I would choose the real one, because `ActualPath` already resolves symlinks everywhere else. Document the choice and test it.

## Two things I did not check, so you should

- `input_dir`. In the code I read it is only a constructor keyword and is not read from `meta`. Decide whether registry mode should cover it too, and say what you decided.
- Downstream callers. `mock-op` (github.com/zcutlip/mock-op) has `list-cmds` and a response generator that read the directory's `response_dir`. Confirm that resolving it does not change what they print or write when the key is absent.

## Docs and release

Add a README section with a before and after example, update AGENTS.md if guidance changes, and bump to the next minor version as AGENTS.md describes. Releases, merges, and tags are the maintainer's job. Do not do them.
