from mock_cli.path import ActualPath


def test_relative_path_is_made_absolute(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    path = ActualPath("subdir")

    assert path.is_absolute()
    assert path.name == "subdir"


def test_user_path_is_expanded(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))

    path = ActualPath("~/somefile")

    assert path.name == "somefile"
    assert path.parent == tmp_path


def test_create_makes_directory(tmp_path):
    path = ActualPath(tmp_path / "newdir", create=True)

    assert path.is_dir()


def test_create_with_filename_touches_file(tmp_path):
    path = ActualPath(tmp_path / "newdir", "file.txt", create=True)

    assert path.is_file()
    assert path.read_bytes() == b""
