import pytest

from mock_cli import read_call_log
from mock_cli.call_log import write_call_log_line


def test_missing_file_returns_empty_list(tmp_path):
    assert read_call_log(tmp_path / "nope.log") == []


def test_returns_records_in_file_order(tmp_path):
    log_path = tmp_path / "calls.log"
    write_call_log_line(log_path, {"argv": ["first"], "n": 1})
    write_call_log_line(log_path, {"argv": ["second"], "n": 2})

    records = read_call_log(log_path)

    assert [record["n"] for record in records] == [1, 2]
    assert records[0]["argv"] == ["first"]


def test_not_valid_json_names_line_number(tmp_path):
    log_path = tmp_path / "calls.log"
    write_call_log_line(log_path, {"n": 1})
    with open(log_path, "a", encoding="utf-8") as f:
        f.write("not json at all\n")

    with pytest.raises(ValueError) as excinfo:
        read_call_log(log_path)

    assert "2" in str(excinfo.value)


def test_valid_json_non_object_names_line_number(tmp_path):
    log_path = tmp_path / "calls.log"
    write_call_log_line(log_path, {"n": 1})
    with open(log_path, "a", encoding="utf-8") as f:
        f.write("42\n")

    with pytest.raises(ValueError) as excinfo:
        read_call_log(log_path)

    assert "2" in str(excinfo.value)


def test_valid_json_non_object_on_first_line(tmp_path):
    log_path = tmp_path / "calls.log"
    with open(log_path, "w", encoding="utf-8") as f:
        f.write("42\n")

    with pytest.raises(ValueError) as excinfo:
        read_call_log(log_path)

    assert "1" in str(excinfo.value)
