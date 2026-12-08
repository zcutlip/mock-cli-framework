import json

import pytest

from mock_cli.responses import ResponseDirectory, ResponseDirectoryException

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
