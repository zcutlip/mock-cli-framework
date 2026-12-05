import pytest

from mock_cli import CommandInvocation, MockCommand, ResponseDirectory
from mock_cli.mock_cmd import MockCommandResponseDirException


@pytest.fixture(autouse=True)
def clear_state_env(monkeypatch):
    monkeypatch.delenv("MOCK_CMD_STATE_DIR", raising=False)


def build_command(tmp_path, args, stdout=b"", stderr=b"", returncode=0,
                  changes_state=False):
    directory = ResponseDirectory(
        tmp_path / "responses.json",
        create=True,
        response_dir=str(tmp_path / "responses")
    )
    directory.add_command_invocation(
        CommandInvocation(args, stdout, stderr, returncode, "invocation",
                          changes_state),
        save=True
    )
    return MockCommand(tmp_path / "responses.json")


def test_respond_writes_output_and_returns_exit_status(tmp_path, capfd):
    command = build_command(tmp_path, ["--x"], stdout=b"hello\n",
                            stderr=b"oops\n", returncode=3)

    exit_status = command.respond(["--x"])
    captured = capfd.readouterr()

    assert exit_status == 3
    assert captured.out == "hello\n"
    assert captured.err == "oops\n"


def test_changes_state_without_state_dir_is_noop(tmp_path):
    command = build_command(tmp_path, ["--x"], changes_state=True)

    assert command.respond(["--x"]) == 0


def test_write_binary_output(tmp_path):
    output_path = tmp_path / "out.bin"

    with open(output_path, "wb") as output:
        MockCommand.write_binary_output(output, b"\x00binary")

    assert output_path.read_bytes() == b"\x00binary"


def test_no_response_directory_raises(monkeypatch):
    monkeypatch.delenv("MOCK_CMD_STATE_DIR", raising=False)

    with pytest.raises(MockCommandResponseDirException):
        MockCommand()
