"""Diff Engine: JSON diff generation, highlighting, and partial apply."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class DiffEntry:
    """A single changed path in the diff."""

    path: str          # dot-notation path, e.g. "agents[0].model"
    old_value: Any
    new_value: Any
    status: str        # "added" | "removed" | "changed"

    def __repr__(self) -> str:
        return (
            f"DiffEntry(path={self.path!r}, status={self.status!r}, "
            f"old={self.old_value!r}, new={self.new_value!r})"
        )


@dataclass
class DiffResult:
    """Result of a diff between two config objects."""

    entries: list[DiffEntry]
    original: dict
    modified: dict

    @property
    def has_changes(self) -> bool:
        return len(self.entries) > 0

    @property
    def added_count(self) -> int:
        return sum(1 for e in self.entries if e.status == "added")

    @property
    def removed_count(self) -> int:
        return sum(1 for e in self.entries if e.status == "removed")

    @property
    def changed_count(self) -> int:
        return sum(1 for e in self.entries if e.status == "changed")


# ---------------------------------------------------------------------------
# Core diff algorithm
# ---------------------------------------------------------------------------

def _to_key_path(path: str, index: int | None = None) -> str:
    """Build a dot-notation key path with optional list index."""
    if index is not None:
        return f"{path}[{index}]"
    return path


def _flatten_dict(d: dict, prefix: str = "") -> dict[str, Any]:
    """Flatten a nested dict into dot-notation key paths."""
    result: dict[str, Any] = {}
    for key, value in d.items():
        full_key = f"{prefix}.{key}" if prefix else key
        if isinstance(value, dict):
            result.update(_flatten_dict(value, full_key))
        elif isinstance(value, list):
            for i, item in enumerate(value):
                item_key = f"{full_key}[{i}]"
                if isinstance(item, dict):
                    result.update(_flatten_dict(item, item_key))
                else:
                    result[item_key] = item
        else:
            result[full_key] = value
    return result


def generate_diff(original: dict, modified: dict) -> DiffResult:
    """Generate a structured diff between two config dicts.

    Returns a DiffResult with a list of DiffEntry objects describing
    added, removed, and changed keys.
    """
    flat_orig = _flatten_dict(original)
    flat_mod = _flatten_dict(modified)

    all_keys: set[str] = set(flat_orig.keys()) | set(flat_mod.keys())
    entries: list[DiffEntry] = []

    for key in sorted(all_keys):
        old_val = flat_orig.get(key)
        new_val = flat_mod.get(key)
        if key not in flat_orig:
            entries.append(DiffEntry(path=key, old_value=None, new_value=new_val, status="added"))
        elif key not in flat_mod:
            entries.append(DiffEntry(path=key, old_value=old_val, new_value=None, status="removed"))
        elif old_val != new_val:
            entries.append(DiffEntry(path=key, old_value=old_val, new_value=new_val, status="changed"))

    return DiffResult(entries=entries, original=original, modified=modified)


# ---------------------------------------------------------------------------
# Partial apply (apply only selected diff entries to original)
# ---------------------------------------------------------------------------

def apply_diff(original: dict, diff: DiffResult, selected_paths: set[str]) -> dict:
    """Apply only the selected paths from the diff to the original config.

    Creates a copy of original and applies only those entries whose path
    is in ``selected_paths``.
    """
    result = _deep_copy(original)
    for entry in diff.entries:
        if entry.path in selected_paths:
            _set_by_path(result, entry.path, entry.new_value)
    return result


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _deep_copy(d: dict) -> dict:
    """Simple deep copy for dicts (assumes no circular refs)."""
    import copy
    return copy.deepcopy(d)


def _set_by_path(d: dict, path: str, value: Any) -> None:
    """Set a value in a nested dict by dot-notation path.

    Supports list indexing via ``[n]`` syntax.
    """
    keys = path.split(".")
    current = d
    for key in keys[:-1]:
        # Handle list index
        if "[" in key:
            head, idx_str = key.split("[", 1)
            idx = int(idx_str.rstrip("]"))
            current = current[head][idx]
        else:
            current = current[key]

    last_key = keys[-1]
    if "[" in last_key:
        head, idx_str = last_key.split("[", 1)
        idx = int(idx_str.rstrip("]"))
        current[head][idx] = value
    else:
        current[last_key] = value


def highlight_models(diff: DiffResult) -> list[DiffEntry]:
    """Return diff entries that affect model/small_model fields."""
    model_paths = {"model", "small_model"}
    return [
        e for e in diff.entries
        if any(p in model_paths for p in e.path.split("."))
    ]
