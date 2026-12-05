import hashlib
import json

import pytest

from mock_cli.responses import (
    CommandInvocation,
    ResponseAddException,
    ResponseDirectory,
    ResponseDirectoryException,
    ResponseLookupException
)

PATH_RULE = {"pattern": "/tmp/\\S+/data\\.json", "replace": "<DATA_FILE>"}


def make_invocation(args, stdout=b"stdout", stderr=b"stderr", returncode=0,
                    name="invocation", changes_state=False, input=None):
    return CommandInvocation(args, stdout, stderr, returncode, name,
                             changes_state, input=input)


def make_directory(tmp_path, **kwargs):
    return ResponseDirectory(
        tmp_path / "responses.json",
        create=True,
        response_dir=str(tmp_path / "responses"),
        **kwargs
    )


def write_registry(tmp_path, meta):
    json_path = tmp_path / "responses.json"
    json_path.write_text(json.dumps({
        "meta": meta,
        "commands": {},
        "commands_with_input": {}
    }))
    return json_path


def test_rule_rewrites_volatile_path(tmp_path):
    directory = make_directory(tmp_path, arg_rules=[PATH_RULE])
    directory.add_command_invocation(
        make_invocation(["process", "/tmp/run-a/data.json"],
                        stdout=b"out", name="proc"),
        save=True
    )

    data = json.loads((tmp_path / "responses.json").read_text())
    assert "process|<DATA_FILE>" in data["commands"]

    response = directory.response_lookup(["process", "/tmp/run-b/data.json"])
    assert response.output == b"out"


def test_rules_apply_in_order_and_chain(tmp_path):
    rules = [{"pattern": "alpha", "replace": "beta"},
             {"pattern": "beta", "replace": "gamma"}]
    directory = make_directory(tmp_path, arg_rules=rules)
    directory.add_command_invocation(
        make_invocation(["alpha"], name="one"), save=True)

    # the second rule sees the first rule's output, so the key is the
    # final result of the chain
    data = json.loads((tmp_path / "responses.json").read_text())
    assert "gamma" in data["commands"]

    assert directory.response_lookup(["alpha"]).return_code == 0


def test_replacement_text_is_literal(tmp_path):
    directory = make_directory(
        tmp_path,
        arg_rules=[{"pattern": "x\\d+", "replace": "\\1 \\g<0>"}]
    )
    directory.add_command_invocation(
        make_invocation(["x42"], name="lit"), save=True)

    # no group substitution: the replacement text appears verbatim
    data = json.loads((tmp_path / "responses.json").read_text())
    assert "\\1 \\g<0>" in data["commands"]


MALFORMED_ARG_RULES = [
    pytest.param("not-a-list", "arg_rules", id="not-a-list"),
    pytest.param(["not-an-object"], "0", id="element-not-an-object"),
    pytest.param([{"pattern": "a"}], "0", id="missing-key"),
    pytest.param([{"pattern": "a", "replace": "b", "extra": "c"}],
                 "0", id="extra-key"),
    pytest.param([{"pattern": 1, "replace": "b"}], "0", id="pattern-not-str"),
    pytest.param([{"pattern": "a", "replace": 2}], "0", id="replace-not-str"),
    pytest.param([{"pattern": "([unclosed", "replace": "b"}],
                 "0", id="pattern-does-not-compile"),
    pytest.param([{"pattern": "ok", "replace": "ok"},
                  {"pattern": 1, "replace": "b"}],
                 "1", id="second-rule-bad-names-its-index"),
]


@pytest.mark.parametrize("arg_rules, expected_in_message", MALFORMED_ARG_RULES)
def test_malformed_arg_rules_raise_naming_index(tmp_path, arg_rules,
                                                expected_in_message):
    json_path = write_registry(tmp_path, {
        "response_dir": "responses",
        "input_dir": "input",
        "arg_rules": arg_rules
    })

    with pytest.raises(ResponseDirectoryException) as excinfo:
        ResponseDirectory(json_path)

    assert expected_in_message in str(excinfo.value)


def test_processed_key_collision(tmp_path):
    directory = make_directory(tmp_path, arg_rules=[PATH_RULE])
    directory.add_command_invocation(
        make_invocation(["p", "/tmp/a/data.json"], stdout=b"one", name="one"))

    with pytest.raises(ResponseAddException):
        directory.add_command_invocation(
            make_invocation(["p", "/tmp/b/data.json"], stdout=b"two",
                            name="two"))

    directory.add_command_invocation(
        make_invocation(["p", "/tmp/b/data.json"], stdout=b"two", name="two"),
        overwrite=True)

    assert (directory.response_lookup(
        ["p", "/tmp/c/data.json"]).output == b"two")


def test_stdin_hashing_ignores_rules(tmp_path):
    directory = ResponseDirectory(
        tmp_path / "responses.json",
        create=True,
        response_dir=str(tmp_path / "responses"),
        input_dir=tmp_path / "input",
        arg_rules=[PATH_RULE]
    )
    directory.add_command_invocation(
        make_invocation(["read", "/tmp/a/data.json"], input=b"payload",
                        name="r"),
        save=True
    )

    # input is hashed as raw stdin bytes; rules don't touch it
    digest = hashlib.md5(b"payload").hexdigest()
    data = json.loads((tmp_path / "responses.json").read_text())
    assert "read|<DATA_FILE>" in data["commands_with_input"][digest]

    # a different raw path with the same input finds the same recording
    response = directory.response_lookup(["read", "/tmp/b/data.json"],
                                         input=b"payload")
    assert response.output == b"stdout"


def test_new_directories_do_not_share_rules(tmp_path):
    make_directory(tmp_path / "a", arg_rules=[PATH_RULE])
    make_directory(tmp_path / "b")

    data_a = json.loads((tmp_path / "a" / "responses.json").read_text())
    assert data_a["meta"]["arg_rules"] == [PATH_RULE]

    data_b = json.loads((tmp_path / "b" / "responses.json").read_text())
    assert "arg_rules" not in data_b["meta"]
    assert data_b["meta"]["response_dir"] == str(tmp_path / "b" / "responses")


def test_miss_message_shows_processed_and_raw(tmp_path):
    directory = make_directory(tmp_path, arg_rules=[PATH_RULE])

    with pytest.raises(ResponseLookupException) as excinfo:
        directory.response_lookup(["process", "/tmp/run-a/data.json"])

    message = str(excinfo.value)
    assert "<DATA_FILE>" in message
    assert "/tmp/run-a/data.json" in message


def test_create_writes_arg_rules_to_meta(tmp_path):
    make_directory(tmp_path, arg_rules=[PATH_RULE])

    data = json.loads((tmp_path / "responses.json").read_text())
    assert data["meta"]["arg_rules"] == [PATH_RULE]


def test_conflicting_arg_rules_on_load_raises(tmp_path):
    make_directory(tmp_path, arg_rules=[PATH_RULE])

    with pytest.raises(ResponseDirectoryException):
        ResponseDirectory(tmp_path / "responses.json",
                          arg_rules=[{"pattern": "other", "replace": "x"}])


def test_matching_arg_rules_on_load_ok(tmp_path):
    directory = make_directory(tmp_path, arg_rules=[PATH_RULE])
    directory.add_command_invocation(
        make_invocation(["p", "/tmp/a/data.json"], name="p"),
        save=True
    )

    reloaded = ResponseDirectory(tmp_path / "responses.json",
                                 arg_rules=[PATH_RULE])
    assert reloaded.response_lookup(["p", "/tmp/b/data.json"]).return_code == 0


def test_kwarg_applies_when_meta_lacks_key(tmp_path):
    make_directory(tmp_path)

    directory = ResponseDirectory(tmp_path / "responses.json",
                                  arg_rules=[PATH_RULE])
    directory.add_command_invocation(
        make_invocation(["p", "/tmp/a/data.json"], name="p"))
    assert directory.response_lookup(
        ["p", "/tmp/b/data.json"]).return_code == 0

    # the kwarg applies in memory only; it is not written back to disk
    data = json.loads((tmp_path / "responses.json").read_text())
    assert "arg_rules" not in data["meta"]


def test_no_rules_behaves_as_before(tmp_path):
    directory = make_directory(tmp_path)
    directory.add_command_invocation(
        make_invocation(["--flag", "value"], stdout=b"out", name="f"),
        save=True
    )

    data = json.loads((tmp_path / "responses.json").read_text())
    assert "--flag|value" in data["commands"]
    assert "arg_rules" not in data["meta"]

    assert directory.response_lookup(["--flag", "value"]).output == b"out"


def test_empty_rules_behave_as_before(tmp_path):
    directory = make_directory(tmp_path, arg_rules=[])
    directory.add_command_invocation(make_invocation(["x"], name="x"))

    assert directory.response_lookup(["x"]).return_code == 0
    with pytest.raises(ResponseLookupException):
        directory.response_lookup(["y"])


def test_miss_message_without_rules_unchanged(tmp_path):
    directory = make_directory(tmp_path)

    with pytest.raises(ResponseLookupException) as excinfo:
        directory.response_lookup(["--missing", "a b"])

    assert str(excinfo.value) == "No response for command args: --missing 'a b'"
