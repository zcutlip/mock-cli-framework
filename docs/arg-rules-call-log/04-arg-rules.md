# 02 — Argument rules

Spec: `01-spec.md` in this directory, "Part 1: Argument Rules".

A registry's `meta` may hold `arg_rules`, a list of `{"pattern", "replace"}` objects.
Each argument is processed on its own, rules applied in list order, via
`re.sub(pattern, replace_fn, arg)` where `replace_fn` returns `replace` as literal
text — backslashes and group references in `replace` get no special meaning.
Processed args are joined with the existing `|` separator; the result is the
registry key. Applies everywhere a key is built from arguments. Stdin hashing
(`commands_with_input`) ignores the rules and hashes raw bytes. A registry with no
`arg_rules` key (or an empty list) behaves exactly as today.

## Tests first — `tests/test_arg_rules.py`

New-behavior tests (must fail because the behavior is missing, not a collection
error):

1. **Rewrite a volatile path.** Rule `{"pattern": "/tmp/\\S+/data\\.json",
   "replace": "<DATA_FILE>"}`. Record an invocation whose args include
   `/tmp/run-a/data.json`; look up with `/tmp/run-b/data.json`; same response.
2. **Order + chaining.** Two rules where the later rule matches the earlier rule's
   output; record and lookup keys use the final output.
3. **Literal replacement.** `replace` values `"\1"` and `"\g<0>"` appear verbatim
   in the recorded/lookup key — no group substitution.
4. **Malformed `arg_rules`** — write the registry JSON to a tmp file, construct
   `ResponseDirectory`, expect `ResponseDirectoryException` naming the rule's index:
   - `arg_rules` is not a list
   - an element is not an object
   - an element has keys other than exactly `pattern` and `replace` (missing or extra)
   - `pattern` is not a string; separately, `replace` is not a string
   - `pattern` does not compile
5. **Collision.** Two different raw arg lists that process to the same key: second
   `add_command_invocation` raises `ResponseAddException`; with `overwrite=True` the
   first is replaced.
6. **Stdin hashing ignores rules.** Command recorded with input under a registry
   that has arg_rules still looks up by raw-input md5; arg rules are not applied to
   the input path.
7. **No state leak.** Two registries created in one process: A with `arg_rules` +
   custom `response_dir`, B without — B's meta has neither of A's values.
8. **Miss message, raw differs.** With a rule, a miss for an arg that matches the
   rule shows the processed args and, because raw differs, also the raw args.
9. **`arg_rules` keyword.** `create=True` with the `arg_rules` keyword → the saved
   on-disk JSON's `meta` contains `arg_rules`. Loading an existing registry whose
   `meta` holds different rules while passing the keyword →
   `ResponseDirectoryException`. Passing the keyword with a value equal to
   `meta`'s → no error.

Regression tests (may pass before implementation — they pin existing behavior):

10. A registry with no `arg_rules` records, looks up, and plays back exactly as
    before.
11. Miss message without rules keeps the current format:
    `No response for command args: <shlex-joined args>`.

## Implementation

`mock_cli/argv_conversion.py`:

- `apply_arg_rules(argv, rules)` — `rules` is a list of `(compiled_pattern,
  replace)`. For each arg, apply the rules in order:
  `arg = re.sub(pattern, lambda m: replace, arg)`. The lambda (not a replacement
  string) is what keeps `replace` literal. Returns the new list.

`mock_cli/responses.py`:

- `ResponseDirectory.__init__(..., arg_rules=None)`:
  - resolve the effective rules: `arg_rules` kwarg passed AND `meta` has
    `arg_rules` AND the two differ → `ResponseDirectoryException`. `meta` lacks the
    key and the kwarg was passed → the kwarg value applies in memory only (no
    write-back to the on-disk file). Neither differs → `meta` governs.
  - create path (`create=True`): write the kwarg value into
    `directory["meta"]["arg_rules"]` before `_save_to_disk` — same spot where
    `response_dir` is set.
  - validate the effective rules (from `meta` or kwarg): must be a list; each
    element an object whose keys are exactly `pattern` and `replace`; both strings;
    `pattern` compiles. Any violation → `ResponseDirectoryException` naming the
    rule's index.
  - store as `self._arg_rules`: list of `(re.compile(pattern), replace)`.
- Key building: add `def key_from_args(self, args)` →
  `argv_to_string(apply_arg_rules(args, self._arg_rules))`. Replace the direct
  `argv_to_string` calls in `response_lookup` and `add_command_invocation` —
  confirmed the only two call sites in the package. Keep the method name public
  (no leading underscore): chunk 05's call log reuses it for the `matched` field.
- Miss message in `response_lookup`: keep
  `No response for command args: <shlex-processed>`; when the raw args
  (shlex-joined) differ from the processed form, add a second line
  `raw args: <shlex raw>`.
- Do not change `argv_to_string` itself or the `|` separator.

Note: `copy.deepcopy(self.default_directory)` already protects the create path
from shared default state (commit `5d96c5c`); test 7 is a regression guard for the
new rules code path, not a new fix.

## Verify & commit

- `.venv/bin/pytest` green; `pre-commit run --all-files` clean.
- Commit via the commit subagent. Scope: `tests/test_arg_rules.py`,
  `mock_cli/argv_conversion.py`, `mock_cli/responses.py`.
