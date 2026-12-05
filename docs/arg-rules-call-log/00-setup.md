# 00 — Setup (no commit)

Feature: argument rules + call log for `mock-cli-framework`.
Spec: `docs/Improvement Spec.md` (untracked — see step 4).

1. Create the worktree off `main`:
   `git worktree add ../mock-cli-framework-arg-rules-call-log -b dev/arg-rules-call-log main`
   (OpenCode path: `worktree_create`, move the session to the returned directory,
   then `git switch -c dev/arg-rules-call-log` — the OpenCode path leaves a detached HEAD.)
2. In the worktree: `git config --worktree commit.gpgsign false` so commits don't
   prompt for the SSH key.
3. The worktree needs its own venv — the main checkout's `.venv` has an editable
   `mock_cli` pinned to the main path and would be silently imported instead:
   `python3 -m venv .venv && .venv/bin/pip install -r dev-reqs.txt`
   (`dev-reqs.txt` already includes `pytest`; nothing to add.)
   Use the 3.13 interpreter (`python3.13` if available) — the spec's compatibility
   clause requires the code to run on 3.13.
4. Copy `docs/Improvement Spec.md` from the main checkout into the worktree's `docs/`.
   Leave it untracked until chunk 05 commits it.
5. Move the session's working directory into the worktree.
6. Verify: `.venv/bin/pytest` is green on the clean tree.
