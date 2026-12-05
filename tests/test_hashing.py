import hashlib

from mock_cli.hashing import digest_input


def test_none_returns_none():
    assert digest_input(None) is None


def test_empty_string_returns_none():
    assert digest_input("") is None


def test_str_and_bytes_produce_same_digest():
    expected = hashlib.md5(b"payload").hexdigest()

    assert digest_input("payload") == expected
    assert digest_input(b"payload") == expected
