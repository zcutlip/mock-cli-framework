# 00 — Table of contents

Argument rules + call log for `mock-cli-framework` (issue #1). `01-spec.md` is the
authoritative requirements document; the numbered chunks that follow are executed
in order, each as a test-first loop (failing tests → commit → implement →
`pytest` + `pre-commit run --all-files` → commit).

| # | Doc |
|---|---|
| 01 | [Spec](01-spec.md) — full requirements |
| 02 | [Setup](02-setup.md) — worktree + venv, no commit |
| 03 | [Version bump](03-version-bump.md) — `0.8.0` → `0.9.0.dev0`, first solo commit |
| 04 | [Argument rules](04-arg-rules.md) |
| 05 | [Call log](05-call-log.md) |
| 06 | [read_call_log + README](06-read-call-log-and-docs.md) — includes final verify and hand-off |

This directory, plus the spec inside it, is committed to `main` by the maintainer
before work starts; it travels with the branch from the worktree.
