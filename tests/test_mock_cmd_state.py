import json
import os

import pytest

from mock_cli.mock_cmd_state import (
    MockCMDState,
    MockCMDStateDirException,
    MockCMDStateMaxIterationException,
    MockCMDStateNoDirectoryException
)

STATE_DIR_ENV_NAME = "MOCK_CMD_STATE_DIR"


def state_entry(response_dir, set_vars=None, pop_vars=None):
    return {
        "response-directory": str(response_dir),
        "env-vars": {
            "set": set_vars or {},
            "pop": pop_vars or []
        }
    }


def write_config(tmp_path, state_list, iteration=0, max_iterations=None):
    if max_iterations is None:
        max_iterations = len(state_list)
    config = {
        "iteration": iteration,
        "max-iterations": max_iterations,
        "state-list": state_list
    }
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config))
    return config_path


def test_no_state_dir_raises(monkeypatch):
    monkeypatch.delenv(STATE_DIR_ENV_NAME, raising=False)

    with pytest.raises(MockCMDStateNoDirectoryException):
        MockCMDState()


def test_state_dir_from_environment(tmp_path, monkeypatch):
    write_config(tmp_path, [state_entry(tmp_path / "r0")])
    monkeypatch.setenv(STATE_DIR_ENV_NAME, str(tmp_path))

    state = MockCMDState()

    assert state.response_directory_path() == str(tmp_path / "r0")


def test_invalid_state_dir_raises(tmp_path):
    with pytest.raises(MockCMDStateDirException):
        MockCMDState(tmp_path / "missing")


def test_iterate_advances_and_saves(tmp_path):
    config_path = write_config(
        tmp_path,
        [state_entry(tmp_path / "r0"), state_entry(tmp_path / "r1")]
    )
    state = MockCMDState(tmp_path)
    assert state.response_directory_path() == str(tmp_path / "r0")

    state.iterate_config()

    assert state.response_directory_path() == str(tmp_path / "r1")
    saved = json.loads(config_path.read_text())
    assert saved["iteration"] == 1


def test_iterate_past_max_raises(tmp_path):
    write_config(
        tmp_path,
        [state_entry(tmp_path / "r0"), state_entry(tmp_path / "r1")],
        max_iterations=1
    )
    state = MockCMDState(tmp_path)

    state.iterate_config()

    with pytest.raises(MockCMDStateMaxIterationException):
        state.iterate_config()


def test_add_state_appends_and_saves(tmp_path):
    config_path = write_config(tmp_path, [state_entry(tmp_path / "r0")])
    config = MockCMDState(tmp_path)._config

    config.add_state(tmp_path / "r1", 1)

    saved = json.loads(config_path.read_text())
    assert saved["max-iterations"] == 2
    assert saved["state-list"][1]["response-directory"] == str(tmp_path / "r1")


def test_add_state_invalid_iteration_raises(tmp_path):
    write_config(tmp_path, [state_entry(tmp_path / "r0")])
    config = MockCMDState(tmp_path)._config

    with pytest.raises(ValueError):
        config.add_state(tmp_path / "r9", 5)


def test_add_state_overwrites_existing_iteration(tmp_path):
    config_path = write_config(tmp_path, [state_entry(tmp_path / "r0")])
    config = MockCMDState(tmp_path)._config

    config.add_state(tmp_path / "rnew", 0, overwrite_iteration=True)

    saved = json.loads(config_path.read_text())
    assert saved["state-list"][0]["response-directory"] == str(
        tmp_path / "rnew")


def test_iterate_applies_environment_changes(tmp_path, monkeypatch):
    monkeypatch.setenv("KEEP_ME", "1")
    monkeypatch.setenv("SET_ME", "original")
    monkeypatch.setenv("POP_ME", "remove")

    write_config(
        tmp_path,
        [
            state_entry(tmp_path / "r0", set_vars={"SET_ME": "zero"},
                        pop_vars=["POP_ME"]),
            state_entry(tmp_path / "r1", set_vars={"SET_ME": "one"})
        ]
    )
    state = MockCMDState(tmp_path)

    assert os.environ["SET_ME"] == "zero"
    assert "POP_ME" not in os.environ
    assert os.environ["KEEP_ME"] == "1"

    state.iterate_config()

    assert os.environ["SET_ME"] == "one"
    assert os.environ["KEEP_ME"] == "1"

    state._config._env_config.restore_env()
