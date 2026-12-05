# 01 — Bump version to 0.9.0.dev0

First commit on the branch, by itself.

- `mock_cli/__about__.py`: `__version__ = "0.8.0"` → `"0.9.0.dev0"`.
- Commit via the commit subagent. Scope: `mock_cli/__about__.py` only.
- Verify: `.venv/bin/pytest` green (nothing else changes).

This is the dev-branch bump per AGENTS.md, not a release. The final `0.9.0` is set
on `main` by the maintainer only, at release time.
