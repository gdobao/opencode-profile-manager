"""Pytest fixtures for opencode-profile-manager tests."""

import json
from pathlib import Path
import pytest
import tempfile
import shutil

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def valid_opencode_json():
    """Parse the valid opencode.json fixture."""
    return json.loads((FIXTURES / "valid-opencode.json").read_text())


@pytest.fixture
def invalid_json():
    """Raw text of the invalid JSON fixture."""
    return (FIXTURES / "invalid-json.txt").read_text()


@pytest.fixture
def broken_refs_json():
    """Parse the broken-refs fixture."""
    return json.loads((FIXTURES / "broken-refs.json").read_text())


@pytest.fixture
def no_agents_json():
    """Parse the no-agents fixture."""
    return json.loads((FIXTURES / "no-agents.json").read_text())


@pytest.fixture
def temp_config_dir(tmp_path):
    """Provide a temporary config directory with a valid opencode.json."""
    config_dir = tmp_path / ".config" / "opencode"
    config_dir.mkdir(parents=True, exist_ok=True)
    opencode_file = config_dir / "opencode.json"
    fixture = json.loads((FIXTURES / "valid-opencode.json").read_text())
    opencode_file.write_text(json.dumps(fixture, indent=2), encoding="utf-8")
    yield config_dir
    shutil.rmtree(tmp_path, ignore_errors=True)


@pytest.fixture
def temp_config_dir_empty(tmp_path):
    """Provide an empty temporary config directory (no opencode.json)."""
    config_dir = tmp_path / ".config" / "opencode"
    config_dir.mkdir(parents=True, exist_ok=True)
    yield config_dir
    shutil.rmtree(tmp_path, ignore_errors=True)


@pytest.fixture
def app_client(temp_config_dir):
    """Provide a Flask test client against the temp config directory."""
    from app.config_io import ConfigIO, ConfigPathManager
    from app import create_app

    path_manager = ConfigPathManager(override=temp_config_dir / "opencode.json")
    app = create_app(path_manager)
    app.config["TESTING"] = True
    with app.test_client() as client:
        yield client
