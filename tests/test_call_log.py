import hashlib
import json
import os
import subprocess
import sys

import pytest

from mock_cli import (
    CommandInvocation,
    MockCommand,
    ResponseDirectory,
    ResponseDirectoryException,
    ResponseLookupException
)

PATH_RULE = {"pattern": "/tmp/\\S+/data\\.json", "replace": "<DATA_FILE>"}


@pytest.fixture(autouse=True)
def clear_log_env(monkeypatch):
    monkeypatch.delenv("MOCK_CLI_CALL_LOG", raising=False)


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


def read_records(log_path):
    return [json.loads(line) for line in log_path.read_text().splitlines()]


def test_hit_logs_one_line_with_fields(tmp_path, monkeypatch):
    log_path = tmp_path / "calls.log"
    directory = make_directory(
        tmp_path, log_env=["ALLOWED_VAR", "UNSET_VAR"])
    directory.add_command_invocation(
        make_invocation(["--flag", "value"], returncode=7, name="f",
                        input=b"payload"),
        save=True
    )

    monkeypatch.setenv("ALLOWED_VAR", "allowed-value")
    monkeypatch.delenv("UNSET_VAR", raising=False)
    monkeypatch.setenv("NOT_ALLOWED_VAR", "must-not-appear")

    mock = MockCommand(directory, call_log=log_path)
    response = mock.get_response(["--flag", "value"], input=b"payload")

    assert response.return_code == 7
    records = read_records(log_path)
    assert len(records) == 1
    record = records[0]
    assert record["argv"] == ["--flag", "value"]
    assert record["cwd"] == os.getcwd()
    assert record["env"] == {"ALLOWED_VAR": "allowed-value"}
    assert record["matched"] == "--flag|value"
    assert record["exit_status"] == 7
    assert record["stdin_md5"] == hashlib.md5(b"payload").hexdigest()


def test_logs_raw_argv_next_to_processed_matched(tmp_path):
    log_path = tmp_path / "calls.log"
    directory = make_directory(tmp_path, arg_rules=[PATH_RULE])
    directory.add_command_invocation(
        make_invocation(["p", "/tmp/a/data.json"], name="p"), save=True)

    MockCommand(directory, call_log=log_path).get_response(
        ["p", "/tmp/b/data.json"])

    record = read_records(log_path)[0]
    assert record["argv"] == ["p", "/tmp/b/data.json"]
    assert record["matched"] == "p|<DATA_FILE>"


def test_miss_is_logged_then_raises(tmp_path):
    log_path = tmp_path / "calls.log"
    directory = make_directory(tmp_path)

    mock = MockCommand(directory, call_log=log_path)
    with pytest.raises(ResponseLookupException):
        mock.get_response(["--missing"])

    record = read_records(log_path)[0]
    assert record["argv"] == ["--missing"]
    assert record["matched"] is None
    assert record["exit_status"] is None
    assert record["stdin_md5"] is None


def test_respond_logs_once(tmp_path, capfd):
    log_path = tmp_path / "calls.log"
    directory = make_directory(tmp_path)
    directory.add_command_invocation(
        make_invocation(["go"], stdout=b"out\n", name="go"), save=True)

    mock = MockCommand(directory, call_log=log_path)
    status = mock.respond(["go"])
    capfd.readouterr()

    assert status == 0
    assert len(read_records(log_path)) == 1


def test_env_var_selects_log_path(tmp_path, monkeypatch):
    log_path = tmp_path / "env.log"
    directory = make_directory(tmp_path)
    directory.add_command_invocation(make_invocation(["x"], name="x"),
                                     save=True)
    monkeypatch.setenv("MOCK_CLI_CALL_LOG", str(log_path))

    MockCommand(directory).get_response(["x"])

    assert len(read_records(log_path)) == 1


def test_kwarg_wins_over_env_var(tmp_path, monkeypatch):
    env_log = tmp_path / "env.log"
    kwarg_log = tmp_path / "kwarg.log"
    directory = make_directory(tmp_path)
    directory.add_command_invocation(make_invocation(["x"], name="x"),
                                     save=True)
    monkeypatch.setenv("MOCK_CLI_CALL_LOG", str(env_log))

    MockCommand(directory, call_log=kwarg_log).get_response(["x"])

    assert len(read_records(kwarg_log)) == 1
    assert not env_log.exists()


def test_no_log_configured_writes_nothing(tmp_path):
    directory = make_directory(tmp_path)
    directory.add_command_invocation(make_invocation(["x"], name="x"),
                                     save=True)
    before = {p.name for p in tmp_path.iterdir()}

    MockCommand(directory).get_response(["x"])

    assert before == {p.name for p in tmp_path.iterdir()}


def test_creates_missing_parent_dirs(tmp_path):
    log_path = tmp_path / "deep" / "er" / "calls.log"
    directory = make_directory(tmp_path)
    directory.add_command_invocation(make_invocation(["x"], name="x"),
                                     save=True)

    MockCommand(directory, call_log=log_path).get_response(["x"])

    assert len(read_records(log_path)) == 1


def test_concurrent_processes_write_whole_lines(tmp_path):
    registry_dir = tmp_path / "registry"
    directory = ResponseDirectory(
        registry_dir / "responses.json",
        create=True,
        response_dir=str(registry_dir / "responses"))
    directory.add_command_invocation(make_invocation(["go"], name="go"),
                                     save=True)
    json_path = registry_dir / "responses.json"
    log_path = tmp_path / "shared.log"

    worker = tmp_path / "worker.py"
    worker.write_text(
        "import sys\n"
        "from mock_cli import MockCommand, ResponseDirectory\n"
        "directory = ResponseDirectory(sys.argv[1])\n"
        "mock = MockCommand(directory, call_log=sys.argv[2])\n"
        "for _ in range(25):\n"
        "    mock.get_response(['go'])\n"
    )

    processes = [
        subprocess.Popen([sys.executable, str(worker), str(json_path),
                          str(log_path)])
        for _ in range(8)
    ]
    for process in processes:
        assert process.wait(timeout=60) == 0

    lines = log_path.read_text().splitlines()
    assert len(lines) == 200
    for line in lines:
        json.loads(line)


def test_log_write_failure_raises(tmp_path):
    directory = make_directory(tmp_path)
    directory.add_command_invocation(make_invocation(["x"], name="x"),
                                     save=True)
    # a log path that is an existing directory: the write must raise,
    # not be swallowed
    block = tmp_path / "block"
    block.mkdir()

    mock = MockCommand(directory, call_log=block)
    with pytest.raises(OSError):
        mock.get_response(["x"])


def test_no_log_env_records_empty_env(tmp_path, monkeypatch):
    log_path = tmp_path / "calls.log"
    directory = make_directory(tmp_path)
    directory.add_command_invocation(make_invocation(["x"], name="x"),
                                     save=True)
    monkeypatch.setenv("SOME_VAR", "present")

    MockCommand(directory, call_log=log_path).get_response(["x"])

    assert read_records(log_path)[0]["env"] == {}


def test_line_format_sorted_keys_utf8(tmp_path):
    log_path = tmp_path / "calls.log"
    directory = make_directory(tmp_path)
    directory.add_command_invocation(
        make_invocation(["café"], name="c"), save=True)

    MockCommand(directory, call_log=log_path).get_response(["café"])

    raw = log_path.read_bytes()
    expected = json.dumps(
        {"argv": ["café"], "cwd": os.getcwd(), "env": {}, "matched": "café",
         "exit_status": 0, "stdin_md5": None},
        sort_keys=True, ensure_ascii=False).encode("utf-8") + b"\n"
    assert raw == expected


def test_create_writes_log_env_to_meta(tmp_path):
    make_directory(tmp_path, log_env=["A", "B"])

    data = json.loads((tmp_path / "responses.json").read_text())
    assert data["meta"]["log_env"] == ["A", "B"]


def test_conflicting_log_env_on_load_raises(tmp_path):
    make_directory(tmp_path, log_env=["A"])

    with pytest.raises(ResponseDirectoryException):
        ResponseDirectory(tmp_path / "responses.json", log_env=["B"])


@pytest.mark.parametrize("log_env", ["not-a-list", ["A", 1]],
                         ids=["not-a-list", "non-string-name"])
def test_malformed_log_env_raises(tmp_path, log_env):
    with pytest.raises(ResponseDirectoryException):
        make_directory(tmp_path, log_env=log_env)
