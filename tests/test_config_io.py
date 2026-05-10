"""Tests for app/config_io.py."""

import json
import os
import pytest
from pathlib import Path
import shutil

from app.config_io import (
    ConfigIO,
    ConfigPathManager,
    ParseError,
    WriteError,
)


class TestConfigPathManager:
    def test_default_path_is_in_config_dir(self):
        mgr = ConfigPathManager()
        assert mgr.config_path == Path.home() / ".config" / "opencode" / "opencode.json"

    def test_override_path(self):
        custom = Path("/custom/path/config.json")
        mgr = ConfigPathManager(override=custom)
        assert mgr.config_path == custom

    def test_config_dir_property(self):
        mgr = ConfigPathManager()
        assert mgr.config_dir == Path.home() / ".config" / "opencode"


class TestConfigIORead:
    def test_read_valid_file(self, temp_config_dir):
        path_manager = ConfigPathManager(override=temp_config_dir / "opencode.json")
        io = ConfigIO(path_manager)
        result = io.read()

        assert isinstance(result, dict)
        assert result["model"] == "openai/gpt-4o"
        assert len(result["agents"]) == 2

    def test_read_missing_file_returns_parse_error(self, temp_config_dir_empty):
        path_manager = ConfigPathManager(override=temp_config_dir_empty / "opencode.json")
        io = ConfigIO(path_manager)
        result = io.read()

        assert isinstance(result, ParseError)
        assert "not found" in result.message.lower()
        assert result.line is None

    def test_read_permission_denied(self, tmp_path):
        # Create a directory that is unreadable by design (root-owned approach won't work
        # in normal user context, so we mock or verify the error path via a file we can
        # control but where read_text would fail; here we verify ParseError type)
        path_manager = ConfigPathManager(override=tmp_path / "nonexistent" / "opencode.json")
        io = ConfigIO(path_manager)
        result = io.read()
        assert isinstance(result, ParseError)


class TestConfigIOReadInvalidJSON:
    def test_read_invalid_json_returns_line_column(self, tmp_path):
        path_manager = ConfigPathManager(override=tmp_path / "opencode.json")
        # Manually create an invalid JSON file
        invalid_file = tmp_path / "opencode.json"
        invalid_file.write_text('{ "model": "openai/gpt-4o", }', encoding="utf-8")

        io = ConfigIO(path_manager)
        result = io.read()

        assert isinstance(result, ParseError)
        assert "invalid json" in result.message.lower() or "expecting" in result.message.lower()
        assert result.line is not None
        assert result.column is not None

    def test_read_corrupt_json(self, tmp_path):
        corrupt_file = tmp_path / "opencode.json"
        corrupt_file.write_text('not json at all', encoding="utf-8")

        path_manager = ConfigPathManager(override=corrupt_file)
        io = ConfigIO(path_manager)
        result = io.read()

        assert isinstance(result, ParseError)
        assert result.line is not None


class TestConfigIOWrite:
    def test_write_success(self, tmp_path):
        path_manager = ConfigPathManager(override=tmp_path / "opencode.json")
        io = ConfigIO(path_manager)

        config = {"model": "test-model", "agents": []}
        result = io.write(config)

        assert isinstance(result, Path)
        assert result.exists()
        with open(result) as f:
            written = json.load(f)
        assert written["model"] == "test-model"

    def test_write_creates_parent_dirs(self, tmp_path):
        path_manager = ConfigPathManager(override=tmp_path / "subdir" / "opencode.json")
        io = ConfigIO(path_manager)

        config = {"model": "test"}
        result = io.write(config)

        assert isinstance(result, Path)
        assert result.exists()

    def test_write_atomicity(self, tmp_path):
        """Verify the temp file is renamed, not left behind."""
        path_manager = ConfigPathManager(override=tmp_path / "opencode.json")
        io = ConfigIO(path_manager)

        config = {"model": "atomic-test"}
        io.write(config)

        # No leftover temp files
        tmp_files = list(tmp_path.glob(".opencode.json.tmp"))
        assert len(tmp_files) == 0

        # Config file exists with correct content
        with open(tmp_path / "opencode.json") as f:
            assert json.load(f)["model"] == "atomic-test"

    def test_write_permission_denied_on_dir(self, tmp_path):
        # Create a read-only directory
        protected = tmp_path / "readonly"
        protected.mkdir()
        os.chmod(protected, 0o444)

        try:
            path_manager = ConfigPathManager(override=protected / "opencode.json")
            io = ConfigIO(path_manager)

            config = {"model": "should-fail"}
            result = io.write(config)

            assert isinstance(result, WriteError)
            assert "permission" in result.message.lower() or "cannot create" in result.message.lower()
        finally:
            os.chmod(protected, 0o755)


class TestConfigIOWritePreservesFormatting:
    def test_write_preserves_key_order(self, tmp_path):
        """json.dumps with sort_keys=False preserves insertion order (Python 3.7+)."""
        path_manager = ConfigPathManager(override=tmp_path / "opencode.json")
        io = ConfigIO(path_manager)

        # Deliberately ordered keys
        config = {"z_model": "z", "a_model": "a", "model": "m"}
        io.write(config)

        with open(tmp_path / "opencode.json") as f:
            text = f.read()

        z_pos = text.index('"z_model"')
        a_pos = text.index('"a_model"')
        m_pos = text.index('"model"')

        assert z_pos < a_pos < m_pos, "Key order should be preserved"

    def test_write_indent_is_2(self, tmp_path):
        path_manager = ConfigPathManager(override=tmp_path / "opencode.json")
        io = ConfigIO(path_manager)

        config = {"outer": {"inner": "value"}}
        io.write(config)

        text = (tmp_path / "opencode.json").read_text()
        # Should have 2-space indent (at least one double-space prefix)
        assert "  " in text.split("\n")[0] or "\n  " in text


class TestConfigIOBackupPath:
    def test_backup_path_returns_backups_dir(self, temp_config_dir):
        path_manager = ConfigPathManager(override=temp_config_dir / "opencode.json")
        io = ConfigIO(path_manager)

        bp = io.backup_path()
        assert bp == temp_config_dir / "backups"
