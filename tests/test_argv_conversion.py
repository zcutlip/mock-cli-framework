from mock_cli.argv_conversion import (
    arg_shlex_from_string,
    argv_from_string,
    argv_to_string
)


def test_argv_to_string_joins_with_pipe():
    assert argv_to_string(["a", "b", "c"]) == "a|b|c"


def test_argv_to_string_pops_leading_args():
    argv = ["prog", "--flag", "value"]

    assert argv_to_string(argv, args_to_pop=1) == "--flag|value"
    assert argv == ["--flag", "value"]


def test_argv_from_string_splits():
    assert argv_from_string("a|b|c") == ["a", "b", "c"]


def test_argv_from_string_prepends_popped_args():
    assert argv_from_string("b|c", popped_args=["a"]) == ["a", "b", "c"]


def test_arg_shlex_from_string_quotes_args_with_spaces():
    assert arg_shlex_from_string("a|hello world") == "a 'hello world'"
