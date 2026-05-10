"""Tests for the backup system."""

import json
from datetime import datetime
from pathlib import Path

import pytest

from app.backups import BackupInfo, BackupManager
from app.config_io import ConfigIO, ConfigPathManager


@pytest.fixture
def backup_manager(temp_config_dir):
    """Provide a BackupManager with a temp config directory."""
    path_manager = ConfigPathManager(override=temp_config_dir / "opencode.json")
    config_io = ConfigIO(path_manager)
    return BackupManager(config_io)


def test_create_backup(backup_manager, valid_opencode_json):
    """Creating a backup writes a timestamped file to the backup dir."""
    result = backup_manager.create()
    assert isinstance(result, Path)
    assert result.exists()
    assert result.name.startswith("opencode.json.backup_")

    # Verify the backup content matches the config
    loaded = json.loads(result.read_text(encoding="utf-8"))
    assert loaded == valid_opencode_json


def test_create_backup_permission_error(backup_manager, monkeypatch):
    """Permission errors are caught and returned as exceptions."""
    # Make the backup dir write-protected
    backup_dir = backup_manager.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)

    def fake_write_text(*args, **kwargs):
        raise PermissionError("Simulated permission denied")

    monkeypatch.setattr("pathlib.Path.write_text", fake_write_text)
    result = backup_manager.create()
    assert isinstance(result, Exception)


def test_list_backups_sorted_newest_first(backup_manager):
    """list() returns backups sorted newest-first."""
    # Create three backups
    backup_dir = backup_manager.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamps = ["20250101_120000", "20250101_130000", "20250101_140000"]
    for ts in timestamps:
        (backup_dir / f"opencode.json.backup_{ts}").write_text("{}", encoding="utf-8")

    backups = backup_manager.list()
    assert len(backups) == 3
    assert backups[0].timestamp > backups[1].timestamp > backups[2].timestamp


def test_list_backups_empty_dir(backup_manager):
    """list() returns empty list when no backups exist."""
    backups = backup_manager.list()
    assert backups == []


def test_restore_backup(backup_manager, valid_opencode_json):
    """restore() returns the config dict from a backup file."""
    backup_path = backup_manager.create()
    assert isinstance(backup_path, Path)

    restored = backup_manager.restore(backup_path)
    assert isinstance(restored, dict)
    assert restored == valid_opencode_json


def test_restore_nonexistent(backup_manager):
    """restore() returns FileNotFoundError for missing backup."""
    fake_path = Path("/nonexistent/backup.json")
    result = backup_manager.restore(fake_path)
    assert isinstance(result, FileNotFoundError)


def test_rotate_respects_max_keep(backup_manager):
    """rotate() deletes oldest backups when count exceeds max_keep."""
    backup_dir = backup_manager.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)

    # Create 55 backups with unique timestamps
    for i in range(55):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        (backup_dir / f"opencode.json.backup_{ts}_{i:03d}").write_text("{}", encoding="utf-8")

    deleted = backup_manager.rotate(max_keep=50)
    assert deleted == 5

    remaining = backup_manager.list()
    assert len(remaining) == 50


def test_rotate_noop_when_under_limit(backup_manager):
    """rotate() returns 0 when count is at or under max_keep."""
    backup_dir = backup_manager.backup_dir
    backup_dir.mkdir(parents=True, exist_ok=True)

    for i in range(30):
        ts = datetime.now().strftime("%Y%m%d_%H%M%S")
        (backup_dir / f"opencode.json.backup_{ts}").write_text("{}", encoding="utf-8")

    deleted = backup_manager.rotate(max_keep=50)
    assert deleted == 0


def test_backup_info_properties(backup_manager):
    """BackupInfo exposes correct path, timestamp, size_bytes, filename, age_hours."""
    backup_path = backup_manager.create()
    assert isinstance(backup_path, Path)

    backups = backup_manager.list()
    assert len(backups) >= 1

    info = backups[0]
    assert info.path == backup_path
    assert info.filename == backup_path.name
    assert info.size_bytes > 0
    assert info.age_hours >= 0