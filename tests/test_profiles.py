"""Tests for the profile system."""

import json
from pathlib import Path

import pytest

from app.config_io import ConfigIO, ConfigPathManager
from app.profiles import ProfileManager


def _deep_merge(base: dict, overlay: dict) -> dict:
    """Deep merge — same logic as ProfileManager internal."""
    result = dict(base)
    for key, val in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = val
    return result


@pytest.fixture
def profile_manager(temp_config_dir):
    """Provide a ProfileManager with a temp config directory."""
    path_manager = ConfigPathManager(override=temp_config_dir / "opencode.json")
    config_io = ConfigIO(path_manager)
    return ProfileManager(config_io)


class TestDeepMerge:
    def test_merge_simple(self):
        base = {"a": 1, "b": 2}
        overlay = {"b": 3, "c": 4}
        result = _deep_merge(base, overlay)
        assert result == {"a": 1, "b": 3, "c": 4}

    def test_merge_nested(self):
        base = {"model": {"temperature": 0.7, "top_p": 0.9}}
        overlay = {"model": {"temperature": 1.0}}
        result = _deep_merge(base, overlay)
        assert result == {"model": {"temperature": 1.0, "top_p": 0.9}}

    def test_merge_does_not_mutate_overlay(self):
        base = {}
        overlay = {"key": {"nested": 1}}
        _deep_merge(base, overlay)
        assert overlay == {"key": {"nested": 1}}


class TestProfileManagerPredefined:
    def test_load_predefined_profiles(self, profile_manager):
        """load() reads profiles.example.json."""
        profile_manager.load()
        names = [p["name"] for p in profile_manager.list_profiles()]
        assert "cheap" in names
        assert "balanced" in names

    def test_get_predefined_profile(self, profile_manager):
        """get_profile() returns a copy of a predefined profile."""
        profile_manager.load()
        profile = profile_manager.get_profile("balanced")
        assert profile is not None
        assert profile["name"] == "balanced"
        assert profile["model"] == "openai/gpt-4o"

    def test_get_nonexistent_profile(self, profile_manager):
        """get_profile() returns None for unknown profiles."""
        profile_manager.load()
        assert profile_manager.get_profile("nonexistent") is None


class TestProfileManagerApply:
    def test_apply_string_model_assigns_directly(self, profile_manager):
        """apply() assigns string model values directly."""
        profile_manager.load()
        profile = profile_manager.get_profile("balanced")
        assert isinstance(profile["model"], str)

        config = {"other_field": "preserved"}
        result = profile_manager.apply(profile, config)
        # String model values are assigned directly
        assert result["model"] == "openai/gpt-4o"
        assert result["small_model"] == "openai/gpt-4o-mini"
        assert result["other_field"] == "preserved"

    def test_apply_dict_model_deep_merges(self, profile_manager):
        """apply() deep-merges dict model values."""
        profile_manager.load()
        # Simulate a profile with dict model values
        profile = {
            "name": "dict-test",
            "model": {"temperature": 1.0, "top_p": 0.9},
            "small_model": {"temperature": 0.5},
        }
        config = {"model": {"temperature": 0.7}}
        result = profile_manager.apply(profile, config)
        assert result["model"]["temperature"] == 1.0
        assert result["model"]["top_p"] == 0.9
        assert result["small_model"]["temperature"] == 0.5

    def test_apply_creates_fields_if_missing(self, profile_manager):
        """apply() creates model/small_model if not in config."""
        profile_manager.load()
        profile = profile_manager.get_profile("balanced")
        config = {}
        result = profile_manager.apply(profile, config)
        assert "model" in result
        assert "small_model" in result


class TestProfileManagerCustomCRUD:
    def test_save_custom_creates_file(self, profile_manager):
        """save_custom() writes profiles.json."""
        profile_manager.load()
        new_profile = {"name": "my-profile", "model": "test/model", "small_model": "test/small"}
        result = profile_manager.save_custom(new_profile)
        assert isinstance(result, Path)
        assert profile_manager.custom_profiles_path.exists()

    def test_save_custom_updates_existing(self, profile_manager):
        """save_custom() updates an existing custom profile."""
        profile_manager.load()
        profile_manager.save_custom({"name": "my-profile", "model": "v1"})
        profile_manager.save_custom({"name": "my-profile", "model": "v2"})

        loaded = json.loads(profile_manager.custom_profiles_path.read_text())
        assert len(loaded) == 1
        assert loaded[0]["model"] == "v2"

    def test_delete_custom_removes_profile(self, profile_manager):
        """delete_custom() removes the profile from disk."""
        profile_manager.load()
        profile_manager.save_custom({"name": "to-delete", "model": "test"})
        assert profile_manager.get_profile("to-delete") is not None

        deleted = profile_manager.delete_custom("to-delete")
        assert deleted is True
        assert profile_manager.get_profile("to-delete") is None

    def test_delete_custom_returns_false_for_missing(self, profile_manager):
        """delete_custom() returns False when profile doesn't exist."""
        profile_manager.load()
        result = profile_manager.delete_custom("nonexistent")
        assert result is False

    def test_duplicate_predefined_profile(self, profile_manager):
        """duplicate() copies a profile with a new name."""
        profile_manager.load()
        result = profile_manager.duplicate("balanced", "my-balanced-copy")
        assert isinstance(result, dict)
        assert result["name"] == "my-balanced-copy"
        assert "source" not in result

    def test_duplicate_custom_profile(self, profile_manager):
        """duplicate() works on custom profiles too."""
        profile_manager.load()
        profile_manager.save_custom({"name": "original", "model": "test/model"})
        result = profile_manager.duplicate("original", "copy-of-original")
        assert isinstance(result, dict)
        assert result["name"] == "copy-of-original"

    def test_duplicate_nonexistent_returns_error(self, profile_manager):
        """duplicate() returns ValueError for unknown profile."""
        profile_manager.load()
        result = profile_manager.duplicate("nonexistent", "new-name")
        assert isinstance(result, Exception)


class TestProfileManagerImportExport:
    def test_export_profile_removes_source(self, profile_manager):
        """export_profile() returns a clean dict without source."""
        profile_manager.load()
        exported = profile_manager.export_profile("balanced")
        assert exported is not None
        assert "source" not in exported
        assert "name" in exported

    def test_import_profile_adds_to_custom(self, profile_manager):
        """import_profile() saves an imported profile as custom."""
        profile_manager.load()
        imported = {"name": "imported-profile", "model": "test/model", "small_model": "test/small"}
        result = profile_manager.import_profile(imported)
        assert isinstance(result, Path)

        stored = profile_manager.get_profile("imported-profile")
        assert stored is not None

    def test_import_profile_requires_name(self, profile_manager):
        """import_profile() returns ValueError when name is missing."""
        profile_manager.load()
        result = profile_manager.import_profile({"model": "test"})
        assert isinstance(result, Exception)


class TestProfileManagerListProfiles:
    def test_list_profiles_includes_source_field(self, profile_manager):
        """list_profiles() returns all profiles with source indicated."""
        profile_manager.load()
        profiles = profile_manager.list_profiles()
        assert len(profiles) >= 6  # At least the predefined ones
        predefined = [p for p in profiles if p["source"] == "predefined"]
        assert len(predefined) >= 6
        assert all("source" in p for p in profiles)

    def test_list_profiles_does_not_leak_internal_state(self, profile_manager):
        """Each listed profile should be a clean copy, not a reference."""
        profile_manager.load()
        profiles = profile_manager.list_profiles()
        for p in profiles:
            p["mutated"] = True
        # Mutating list items should not affect internal state
        profiles2 = profile_manager.list_profiles()
        for p in profiles2:
            assert "mutated" not in p
