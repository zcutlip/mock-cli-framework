# AGENTS.md

## What this is

Single-package Python library (`mock_cli/`) for mocking CLI tools. It records real command
responses (stdout, stderr, exit status) into a JSON index + on-disk output files, then
plays them back so code that shells out to a tool can be tested without the tool.

- Pure stdlib: `install_requires=[]`. Don't add third-party runtime dependencies.
- Requires Python >=3.12 (`python_requires` in setup.py). No compatibility shims for older
  interpreters; the pathlib subclassing hack was removed when the floor was raised.
- No console entry points. Consumers write their own small scripts that import `mock_cli`
  (see the `mock-md5sum.py` example in README.md).
- **Tests:** pytest, configured in `setup.cfg`, tests live in `tests/`. Run the suite with
  `pytest`; one test with `pytest tests/test_responses.py::test_add_and_lookup_roundtrip`.
  There is no CI. Verification is `pytest` plus `pre-commit run --all-files`.

## Workflow

Project lifecycle (maintainer-driven; agents participate as directed):

1. Work on the feature in a dedicated worktree off `main`, never in the main checkout.
   Shell: `git worktree add ../mock-cli-framework-<topic> -b dev/<topic> main`.
   In OpenCode, `worktree_create` leaves a detached HEAD — move the session to the returned
   directory, then run `git switch -c dev/<topic>` there.
   In the new worktree, disable signing so commits don't prompt for the SSH key:
   `git config --worktree commit.gpgsign false` (`extensions.worktreeConfig` is already enabled).
2. Bump `__version__` in `mock_cli/__about__.py` to the next `X.Y.Z.dev0` and commit it by
   itself as the first commit on the branch.
3. Test first. Write tests for only the next small chunk — not the whole feature — and run
   `pytest`. They must fail because the behavior is missing: an assertion failure, not a broken
   test, collection error, or typo.
4. Commit the failing tests via the commit subagent (scope: the test files).
5. Implement that chunk; keep the library pure-stdlib. Update README.md and this file when public
   behavior or guidance changes.
6. Verify with `pytest` and `pre-commit run --all-files`, then commit the implementation via the
   commit subagent. Repeat steps 3–6 for each remaining chunk.
7. Maintainer only, after verification passes and the branch is handed off: merge `dev/*`
   into `main` from the main checkout, then remove the worktree. OpenCode worktrees live under
   `~/.local/share/opencode/worktree/`; remove with `git worktree remove <path>` or
   `worktree_remove`. Signing is enabled in the main checkout, so
   `git merge --no-ff dev/<topic>` produces a signed merge commit.

Agent rules:

- Every commit goes through the commit subagent; never run `git commit` yourself.
- Only commit when the maintainer asks, except during feature work in a worktree, where the
  test-first loop above runs without asking. Do not start the commit subagent or commit from
  the main checkout unless explicitly prompted.
- Work in the session's feature worktree; never edit feature code from the main checkout or
  check out a feature branch there.
- Commits in a feature worktree should not prompt: signing is disabled per-worktree. Never
  change signing config globally or in the main checkout.
- Inspect the relevant module before editing; make the smallest correct change.
- Release version bumps, merges, tags, and releases are the maintainer's job — don't do them
  unless explicitly asked. The `.dev0` bump at the start of a feature branch is part of the
  loop above, not a release bump.
- Do not change the `|` command-key separator.

Task sizing: feature work may run on a slower, less capable local model. Break a feature into
small chunks that each change one behavior. For each chunk: write the failing tests, commit
them, implement, verify with `pytest` plus `pre-commit run --all-files`, commit — then start
the next chunk. If a request spans multiple modules or needs design decisions, write the steps
out first and keep each one independently checkable.

## Setup

```
pip install -r dev-reqs.txt   # linters, pytest, build tools + editable install of .
git submodule update --init   # release/tag scripts live in submodules/repo-mgmt-scripts
```

`requirements.txt` is empty on purpose. `pre-commit` itself is not in `dev-reqs.txt`; install it
separately (`pipx install pre-commit`) and run `pre-commit install` once per clone to wire the
git hook. Style config lives in `setup.cfg` (flake8 ignores E501, W504, E302, E221; F401 allowed
in `__init__.py`; isort `multi_line_output = 3`).

Each worktree needs its own venv/editable install inside it (`pip install -r dev-reqs.txt`, or
just `pip install -e . pytest` for a quick test run).
The main checkout's `.venv` has an editable finder pinned to the main path, so reusing it in a
worktree silently imports the main checkout's `mock_cli` instead of the worktree's.

## Key APIs

- **Recording:** `ResponseDirectory` + `CommandInvocation` (`mock_cli/responses.py`).
  The JSON index keys commands by args joined with `|` (`argv_to_string` in
  `mock_cli/argv_conversion.py`). Commands with stdin are stored under `commands_with_input`,
  keyed by md5 of the input.
- **Response dir base:** a relative `meta.response_dir` resolves against the current working
  directory by default; `response_dir_base: "registry"` (constructor kwarg or `meta` key)
  anchors it at the registry JSON file's real directory instead, making the registry portable
  across working directories. `ResponseDirectory.resolved_response_dir()` is the single
  path-resolution entry point, called by both record and playback; the `response_dir`
  property stays raw.
- **Playback:** `MockCommand(response_directory).respond(args)` writes stdout then stderr
  as raw bytes and returns the exit code.
- **Stateful playback** (optional): set `MOCK_CMD_STATE_DIR` or pass `state_dir=` to
  `MockCommand`. A `config.json` in that dir holds an iteration counter and a state list;
  each state points at a response directory and sets/pops env vars. Responses flagged
  `"changes_state": true` advance the iteration automatically.

## Gotchas

- **README.md is partly stale.** The `MockCommand` state feature is undocumented. Trust the
  signatures in `mock_cli/responses.py` and `mock_cli/mock_cmd.py` over the README.
- The `|` join in command keys is load-bearing: args containing `|` collide/lookup fails.
  Don't change the separator without auditing every generated response directory.
- `ActualPath` resolves only its `dirname` argument (`expanduser`/`abspath`/`realpath`) and
  optionally creates the path, all in `__init__`; a `fname` is appended via
  `Path(dirname, fname)` without further resolution, so a symlinked file is not resolved.
  On 3.12+ pathlib re-parses constructor args in `__init__`, so don't move the resolution to
  `__new__` — it gets overwritten.
- The `response_dir` property must stay raw (the `meta` string): `list-cmds --verbose` prints
  it and it documents the registry's on-disk layout. All I/O path resolution goes through
  `resolved_response_dir()`, which both record and playback call. In registry mode it applies
  `os.path.realpath` to the registry file itself (a symlinked file isn't resolved by
  `ActualPath`), then joins and re-resolves the relative `response_dir`.
- `MockCommand.respond()` writes through `sys.stdout.fileno()`, so tests must capture with
  pytest's `capfd`, not `capsys`.

## Releases (maintainer only)

Agents must not tag or release. This section is reference for the maintainer.

- Version lives only in `mock_cli/__about__.py` (`__version__`); git tags are `v<version>`.
- On `main` with a clean tree: set the final `X.Y.Z` (drop the `.dev0`), commit
  `bump version to X.Y.Z`, then run `submodules/repo-mgmt-scripts/src/release`. It tags
  `v<version>`, builds sdist+wheel (`python -m build`), and uploads to PyPI when
  `TWINE_UPLOAD_ENABLED="1"` in `scripts/project_settings.sh`. Push the commit and tag afterward.
- `git submodule update --init` first if `submodules/repo-mgmt-scripts` is empty. The PyPI
  token comes from 1Password via `scripts/pypi_password.py`.
- PyPI distribution name is **`mock_cli_framework`** (underscores), not `mock-cli-framework`.
