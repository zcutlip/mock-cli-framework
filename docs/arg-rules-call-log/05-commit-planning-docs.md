# 05 — Commit planning docs

The spec is kept on disk for posterity and committed in this final chunk.

1. Copy this chunk directory (`docs/arg-rules-call-log/`, `00` through `05`) from
   the main checkout into the worktree — it was written there before the worktree
   existed.
2. One docs-only commit via the commit subagent: `docs/Improvement Spec.md` plus
   `docs/arg-rules-call-log/*.md`.
3. Final pass: `.venv/bin/pytest` and `pre-commit run --all-files`.
4. Hand the branch to the maintainer. Merge (`dev/arg-rules-call-log` → `main`),
   the worktree removal, and the `0.9.0` release are maintainer-only.
