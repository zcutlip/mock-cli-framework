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


def test_create_writes_default_index(tmp_path):
    json_path = tmp_path / "responses.json"

    ResponseDirectory(json_path, create=True,
                      response_dir=str(tmp_path / "responses"))

    data = json.loads(json_path.read_text())
    assert data["meta"]["response_dir"] == str(tmp_path / "responses")
    assert data["commands"] == {}
    assert data["commands_with_input"] == {}


def test_new_directories_do_not_share_state(tmp_path):
    first = make_directory(tmp_path / "a")
    first.add_command_invocation(make_invocation(["-a"], name="a"))

    second = ResponseDirectory(
        tmp_path / "b" / "responses.json",
        create=True,
        response_dir=str(tmp_path / "b" / "responses")
    )

    assert second.commands == {}
    assert second.response_dir == str(tmp_path / "b" / "responses")


def test_corrupt_registry_raises_even_with_create(tmp_path):
    json_path = tmp_path / "responses.json"
    json_path.write_text("{ not valid json ]")

    with pytest.raises(ResponseDirectoryException) as excinfo:
        ResponseDirectory(json_path, create=True,
                          response_dir=str(tmp_path / "responses"))

    assert "not valid JSON" in str(excinfo.value)
    # a corrupt registry is never silently replaced with a fresh default
    assert json_path.read_text() == "{ not valid json ]"


def test_corrupt_registry_without_create_names_invalid_json(tmp_path):
    json_path = tmp_path / "responses.json"
    json_path.write_text("{ not valid json ]")

    with pytest.raises(ResponseDirectoryException) as excinfo:
        ResponseDirectory(json_path)

    assert "not valid JSON" in str(excinfo.value)


def test_missing_registry_without_create_still_raises_not_found(tmp_path):
    with pytest.raises(ResponseDirectoryException) as excinfo:
        ResponseDirectory(tmp_path / "absent.json")

    assert "not found" in str(excinfo.value)


def test_add_and_lookup_roundtrip(tmp_path):
    directory = make_directory(tmp_path)
    directory.add_command_invocation(
        make_invocation(["--flag", "value"], stdout=b"out", stderr=b"err",
                        returncode=7, name="flag-value"),
        save=True
    )

    data = json.loads((tmp_path / "responses.json").read_text())
    entry = data["commands"]["--flag|value"]
    assert entry["exit_status"] == 7
    assert entry["name"] == "flag-value"
    assert entry["stdout"] == "output"
    assert entry["stderr"] == "error_output"

    response = directory.response_lookup(["--flag", "value"])
    assert response.return_code == 7
    assert response.output == b"out"
    assert response.error_output == b"err"


def test_lookup_unknown_args_raises(tmp_path):
    directory = make_directory(tmp_path)

    with pytest.raises(ResponseLookupException) as excinfo:
        directory.response_lookup(["--missing", "a b"])

    assert "'a b'" in str(excinfo.value)


def test_duplicate_add_raises_unless_overwrite(tmp_path):
    directory = make_directory(tmp_path)
    directory.add_command_invocation(
        make_invocation(["-x"], stdout=b"one", name="one"))

    with pytest.raises(ResponseAddException):
        directory.add_command_invocation(
            make_invocation(["-x"], stdout=b"two", name="two"))

    directory.add_command_invocation(
        make_invocation(["-x"], stdout=b"two", name="two"), overwrite=True)

    assert directory.response_lookup(["-x"]).output == b"two"


def test_input_is_stored_and_looked_up_by_hash(tmp_path):
    directory = ResponseDirectory(
        tmp_path / "responses.json",
        create=True,
        response_dir=str(tmp_path / "responses"),
        input_dir=tmp_path / "input"
    )
    directory.add_command_invocation(
        make_invocation(["--read"], input=b"payload", name="read"), save=True)

    digest = hashlib.md5(b"payload").hexdigest()
    data = json.loads((tmp_path / "responses.json").read_text())
    assert "--read" in data["commands_with_input"][digest]
    assert (tmp_path / "input" / digest /
            "input.bin").read_bytes() == b"payload"

    response = directory.response_lookup(["--read"], input=b"payload")
    assert response.output == b"stdout"

    with pytest.raises(ResponseLookupException):
        directory.response_lookup(["--read"])
