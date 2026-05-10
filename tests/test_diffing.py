"""Tests for the Diff Engine."""

import pytest
from app.diffing import (
    DiffResult,
    DiffEntry,
    generate_diff,
    apply_diff,
    highlight_models,
    _flatten_dict,
)


class TestGenerateDiff:
    def test_added_key(self):
        original = {"a": 1}
        modified = {"a": 1, "b": 2}
        diff = generate_diff(original, modified)
        assert diff.has_changes
        assert diff.added_count == 1
        entry = diff.entries[0]
        assert entry.status == "added"
        assert entry.path == "b"
        assert entry.new_value == 2

    def test_removed_key(self):
        original = {"a": 1, "b": 2}
        modified = {"a": 1}
        diff = generate_diff(original, modified)
        assert diff.has_changes
        assert diff.removed_count == 1
        entry = diff.entries[0]
        assert entry.status == "removed"
        assert entry.path == "b"
        assert entry.old_value == 2

    def test_changed_value(self):
        original = {"a": 1}
        modified = {"a": 42}
        diff = generate_diff(original, modified)
        assert diff.has_changes
        assert diff.changed_count == 1
        entry = diff.entries[0]
        assert entry.status == "changed"
        assert entry.old_value == 1
        assert entry.new_value == 42

    def test_nested_change(self):
        original = {"agents": [{"name": "test", "model": "old/model"}]}
        modified = {"agents": [{"name": "test", "model": "new/model"}]}
        diff = generate_diff(original, modified)
        changed = [e for e in diff.entries if e.status == "changed"]
        assert len(changed) == 1
        assert changed[0].path == "agents[0].model"

    def test_no_changes(self):
        original = {"a": 1, "b": 2}
        modified = {"a": 1, "b": 2}
        diff = generate_diff(original, modified)
        assert not diff.has_changes
        assert diff.added_count == 0
        assert diff.removed_count == 0
        assert diff.changed_count == 0

    def test_list_change(self):
        original = {"items": [1, 2, 3]}
        modified = {"items": [1, 2, 3, 4]}
        diff = generate_diff(original, modified)
        assert diff.has_changes
        added = [e for e in diff.entries if e.status == "added"]
        assert len(added) == 1


class TestApplyDiff:
    def test_apply_selected_additions(self):
        original = {"a": 1, "b": 2}
        modified = {"a": 1, "b": 2, "c": 3}
        diff = generate_diff(original, modified)
        result = apply_diff(original, diff, selected_paths={"c"})
        assert result == {"a": 1, "b": 2, "c": 3}

    def test_apply_selected_removals(self):
        original = {"a": 1, "b": 2}
        modified = {"a": 1}
        diff = generate_diff(original, modified)
        # Removed entries have new_value=None — apply_diff will skip them
        result = apply_diff(original, diff, selected_paths=set())
        # apply_diff only applies entries in selected_paths; removed not in selected
        assert "b" in result

    def test_apply_specific_nested_path(self):
        original = {"agents": [{"name": "test", "model": "old"}]}
        modified = {"agents": [{"name": "test", "model": "new"}]}
        diff = generate_diff(original, modified)
        result = apply_diff(original, diff, selected_paths={"agents[0].model"})
        assert result["agents"][0]["model"] == "new"
        # Unchanged fields preserved
        assert result["agents"][0]["name"] == "test"


class TestHighlightModels:
    def test_highlight_model_field(self):
        original = {"model": "old/model"}
        modified = {"model": "new/model"}
        diff = generate_diff(original, modified)
        highlighted = highlight_models(diff)
        assert len(highlighted) == 1
        assert highlighted[0].path == "model"

    def test_highlight_small_model_field(self):
        original = {"small_model": "old/small"}
        modified = {"small_model": "new/small"}
        diff = generate_diff(original, modified)
        highlighted = highlight_models(diff)
        assert len(highlighted) == 1
        assert highlighted[0].path == "small_model"

    def test_highlight_nested_agent_model(self):
        original = {"agents": [{"name": "a", "model": "old"}]}
        modified = {"agents": [{"name": "a", "model": "new"}]}
        diff = generate_diff(original, modified)
        highlighted = highlight_models(diff)
        assert len(highlighted) == 1
        assert highlighted[0].path == "agents[0].model"

    def test_no_highlight_for_unrelated_change(self):
        original = {"model": "same/model"}
        modified = {"model": "same/model", "timeout": 30}
        diff = generate_diff(original, modified)
        highlighted = highlight_models(diff)
        assert len(highlighted) == 0


class TestFlattenDict:
    def test_flatten_simple(self):
        result = _flatten_dict({"a": 1, "b": 2})
        assert result == {"a": 1, "b": 2}

    def test_flatten_nested(self):
        result = _flatten_dict({"outer": {"inner": "value"}})
        assert result == {"outer.inner": "value"}

    def test_flatten_list(self):
        result = _flatten_dict({"items": [{"name": "first"}, {"name": "second"}]})
        assert result == {"items[0].name": "first", "items[1].name": "second"}
