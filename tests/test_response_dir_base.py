import json
from pathlib import Path

import pytest

from mock_cli.responses import (
    CommandInvocation,
    ResponseDirectory,
    ResponseDirectoryException
)

# A fresh registry created without response_dir_base must be byte-for-byte
# identical to what the library produced before the feature existed: the
# default_directory template gains no new key.
FRESH_REGISTRY_GOLDEN = (
    '{\n'
    '  "meta": {\n'
    '    "response_dir": "responses",\n'
    '    "input_dir": "input"\n'
    '  },\n'
    '  "commands": {},\n'
    '  "commands_with_input": {}\n'
    '}'
)


def write_registry(tmp_path, meta):
    json_path = tmp_path / "responses.json"
    json_path.write_text(json.dumps({
        "meta": meta,
        "commands": {},
        "commands_with_input": {}
    }))
    return json_path


def make_directory(tmp_path, **kwargs):
    return ResponseDirectory(
        tmp_path / "responses.json",
        create=True,
        response_dir="responses",
        **kwargs
    )


def make_invocation(args, stdout=b"stdout", stderr=b"stderr", returncode=0,
                    name="invocation", changes_state=False, input=None):
    return CommandInvocation(args, stdout, stderr, returncode, name,
                             changes_state, input=input)


MALFORMED_BASE = [
    pytest.param("up", id="unknown-string"),
    pytest.param(1, id="not-a-string"),
    pytest.param(["registry"], id="list-not-string"),
    pytest.param(True, id="bool-not-string"),
]


@pytest.mark.parametrize("base", MALFORMED_BASE)
def test_malformed_response_dir_base_raises_naming_key(tmp_path, base):
    json_path = write_registry(tmp_path, {
        "response_dir": "responses",
        "response_dir_base": base,
    })

    with pytest.raises(ResponseDirectoryException) as excinfo:
        ResponseDirectory(json_path)

    assert "response_dir_base" in str(excinfo.value)


def test_registry_mode_create_writes_base_to_meta(tmp_path):
    make_directory(tmp_path, response_dir_base="registry")

    data = json.loads((tmp_path / "responses.json").read_text())
    assert data["meta"]["response_dir_base"] == "registry"


def test_cwd_mode_create_writes_base_to_meta(tmp_path):
    make_directory(tmp_path, response_dir_base="cwd")

    data = json.loads((tmp_path / "responses.json").read_text())
    assert data["meta"]["response_dir_base"] == "cwd"


def test_no_base_kwarg_leaves_registry_json_unchanged(tmp_path):
    make_directory(tmp_path)

    content = (tmp_path / "responses.json").read_text()
    assert content == FRESH_REGISTRY_GOLDEN
    assert "response_dir_base" not in json.loads(content)["meta"]


def test_conflicting_response_dir_base_on_load_raises(tmp_path):
    make_directory(tmp_path, response_dir_base="registry")

    with pytest.raises(ResponseDirectoryException) as excinfo:
        ResponseDirectory(tmp_path / "responses.json", response_dir_base="cwd")

    assert "response_dir_base" in str(excinfo.value)


def test_matching_response_dir_base_on_load_ok(tmp_path):
    make_directory(tmp_path, response_dir_base="registry")

    ResponseDirectory(tmp_path / "responses.json",
                      response_dir_base="registry")

    data = json.loads((tmp_path / "responses.json").read_text())
    assert data["meta"]["response_dir_base"] == "registry"


def test_response_dir_property_stays_raw_in_registry_mode(tmp_path):
    config = tmp_path / "project" / "config"
    config.mkdir(parents=True)
    registry_json = config / "responses.json"

    directory = ResponseDirectory(
        registry_json, create=True, response_dir="responses",
        response_dir_base="registry"
    )

    # the raw property is untouched (list-cmds --verbose prints it); only
    # resolved_response_dir() knows about the registry base
    assert directory.response_dir == "responses"


def test_resolved_response_dir_registry_mode(tmp_path):
    config = tmp_path / "project" / "config"
    config.mkdir(parents=True)
    registry_json = config / "responses.json"

    directory = ResponseDirectory(
        registry_json, create=True, response_dir="responses",
        response_dir_base="registry"
    )

    expected = (config / "responses").resolve()
    assert Path(directory.resolved_response_dir()) == expected


def test_resolved_response_dir_cwd_mode_uses_cwd(tmp_path, monkeypatch):
    project = tmp_path / "project"
    project.mkdir()
    registry_json = project / "responses.json"

    directory = ResponseDirectory(
        registry_json, create=True, response_dir="responses")
    monkeypatch.chdir(project)

    expected = (project / "responses").resolve()
    assert Path(directory.resolved_response_dir()) == expected


def test_registry_mode_record_then_lookup_from_other_cwd(tmp_path, monkeypatch):
    config = tmp_path / "project" / "config"
    config.mkdir(parents=True)
    registry_json = config / "responses.json"

    directory = ResponseDirectory(
        registry_json, create=True, response_dir="responses",
        response_dir_base="registry"
    )
    directory.add_command_invocation(
        make_invocation(["--x"], stdout=b"out", name="x"), save=True)

    other = tmp_path / "elsewhere"
    other.mkdir()
    monkeypatch.chdir(other)

    reloaded = ResponseDirectory(registry_json)
    assert reloaded.response_lookup(["--x"]).output == b"out"


def test_registry_mode_absolute_response_dir_unaffected(tmp_path):
    config = tmp_path / "project" / "config"
    config.mkdir(parents=True)
    registry_json = config / "responses.json"
    abs_responses = tmp_path / "abs-responses"

    directory = ResponseDirectory(
        registry_json, create=True, response_dir=str(abs_responses),
        response_dir_base="registry"
    )

    assert Path(directory.resolved_response_dir()) == abs_responses.resolve()


def test_registry_mode_response_dir_with_dotdot(tmp_path):
    project = tmp_path / "project"
    config = project / "config"
    config.mkdir(parents=True)
    registry_json = config / "responses.json"

    directory = ResponseDirectory(
        registry_json, create=True, response_dir="../responses",
        response_dir_base="registry"
    )

    expected = (project / "responses").resolve()
    assert Path(directory.resolved_response_dir()) == expected
    assert ".." not in directory.resolved_response_dir()


def test_registry_mode_symlinked_registry_uses_real_dir(tmp_path):
    real_config = tmp_path / "real" / "config"
    real_config.mkdir(parents=True)
    registry_json = real_config / "responses.json"

    directory = ResponseDirectory(
        registry_json, create=True, response_dir="responses",
        response_dir_base="registry"
    )
    directory.add_command_invocation(
        make_invocation(["--x"], stdout=b"out", name="x"), save=True)

    link_dir = tmp_path / "links"
    link_dir.mkdir()
    link = link_dir / "responses.json"
    link.symlink_to(registry_json)

    reloaded = ResponseDirectory(link)
    expected = (real_config / "responses").resolve()
    assert Path(reloaded.resolved_response_dir()) == expected
    assert reloaded.response_lookup(["--x"]).output == b"out"
