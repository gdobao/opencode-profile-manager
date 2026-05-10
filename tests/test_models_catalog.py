"""Tests for the Model Catalog."""

import pytest
import tempfile
import shutil
from pathlib import Path

from app.models_catalog import (
    ModelCatalog,
    ModelEntry,
    BUILTIN_MODELS,
    CHEAP,
    MEDIUM,
    EXPENSIVE,
    VERY_EXPENSIVE,
    cost_badge_class,
    cost_badge_label,
)


@pytest.fixture
def temp_catalog_dir(tmp_path):
    """Provide a temp directory for catalog.json."""
    yield tmp_path
    # No cleanup needed — tmp_path auto-cleans


class TestModelCatalog:
    def test_all_models_contains_builtin(self):
        catalog = ModelCatalog()
        models = catalog.all_models()
        ids = [m.id for m in models]
        assert "opencode/gpt-4.1-mini" in ids
        assert "openai/gpt-4o" in ids
        assert "anthropic/claude-sonnet-4-20250514" in ids

    def test_all_models_includes_cost_tier(self):
        catalog = ModelCatalog()
        models = catalog.all_models()
        tiers = {m.cost_tier for m in models}
        assert CHEAP in tiers
        assert MEDIUM in tiers
        assert EXPENSIVE in tiers
        assert VERY_EXPENSIVE in tiers

    def test_get_cost_tier_returns_correct_tier(self):
        assert ModelCatalog.get_cost_tier("openai/gpt-4o-mini") == CHEAP
        assert ModelCatalog.get_cost_tier("openai/gpt-4o") == MEDIUM
        assert ModelCatalog.get_cost_tier("openai/o3-pro") == VERY_EXPENSIVE
        assert ModelCatalog.get_cost_tier("openai/o3-pro-mini") == EXPENSIVE
        assert ModelCatalog.get_cost_tier("opencode/o3-pro") == EXPENSIVE

    def test_get_cost_tier_unknown_returns_unknown(self):
        assert ModelCatalog.get_cost_tier("nonexistent/model") == "unknown"

    def test_get_model_returns_correct_entry(self):
        catalog = ModelCatalog()
        entry = catalog.get_model("openai/gpt-4o")
        assert entry is not None
        assert entry.id == "openai/gpt-4o"
        assert entry.provider == "OpenAI"
        assert entry.cost_tier == MEDIUM
        assert entry.is_custom is False

    def test_get_model_returns_none_for_unknown(self):
        catalog = ModelCatalog()
        assert catalog.get_model("unknown/model") is None

    def test_by_provider_filters_correctly(self):
        catalog = ModelCatalog()
        opencode = catalog.by_provider("OpenCode Go")
        assert all(m.provider == "OpenCode Go" for m in opencode)

    def test_by_cost_tier_filters_correctly(self):
        catalog = ModelCatalog()
        cheap = catalog.by_cost_tier(CHEAP)
        assert all(m.cost_tier == CHEAP for m in cheap)

    def test_add_custom_model(self, temp_catalog_dir):
        catalog = ModelCatalog(catalog_dir=temp_catalog_dir)
        entry = catalog.add_custom("my/model", "Custom", MEDIUM)
        assert entry.id == "my/model"
        assert entry.provider == "Custom"
        assert entry.cost_tier == MEDIUM
        assert entry.is_custom is True

        # Persists after re-creation
        catalog2 = ModelCatalog(catalog_dir=temp_catalog_dir)
        found = catalog2.get_model("my/model")
        assert found is not None
        assert found.is_custom is True

    def test_add_custom_invalid_tier_raises(self, temp_catalog_dir):
        catalog = ModelCatalog(catalog_dir=temp_catalog_dir)
        with pytest.raises(ValueError):
            catalog.add_custom("bad/tier", "Custom", "invalid_tier")

    def test_remove_custom_model(self, temp_catalog_dir):
        catalog = ModelCatalog(catalog_dir=temp_catalog_dir)
        catalog.add_custom("temp/model", "Custom", CHEAP)
        assert catalog.get_model("temp/model") is not None
        removed = catalog.remove_custom("temp/model")
        assert removed is True
        assert catalog.get_model("temp/model") is None

    def test_remove_custom_returns_false_when_missing(self, temp_catalog_dir):
        catalog = ModelCatalog(catalog_dir=temp_catalog_dir)
        removed = catalog.remove_custom("does/not-exist")
        assert removed is False


class TestCostBadgeHelpers:
    def test_cost_badge_class(self):
        assert cost_badge_class(CHEAP) == "badge-green"
        assert cost_badge_class(MEDIUM) == "badge-purple"
        assert cost_badge_class(EXPENSIVE) == "badge-orange"
        assert cost_badge_class(VERY_EXPENSIVE) == "badge-red"
        assert cost_badge_class("unknown") == "badge-gray"

    def test_cost_badge_label(self):
        assert cost_badge_label(CHEAP) == "Cheap"
        assert cost_badge_label(MEDIUM) == "Medium"
        assert cost_badge_label(EXPENSIVE) == "Expensive"
        assert cost_badge_label(VERY_EXPENSIVE) == "Very Expensive"


class TestModelEntry:
    def test_from_dict(self):
        data = {"id": "test/model", "provider": "Test", "cost_tier": CHEAP, "is_custom": True}
        entry = ModelEntry.from_dict(data)
        assert entry.id == "test/model"
        assert entry.provider == "Test"
        assert entry.cost_tier == CHEAP
        assert entry.is_custom is True

    def test_to_dict_roundtrip(self):
        entry = ModelEntry(id="roundtrip/model", provider="RT", cost_tier=MEDIUM, is_custom=True)
        restored = ModelEntry.from_dict(entry.to_dict())
        assert restored.id == entry.id
        assert restored.provider == entry.provider
        assert restored.cost_tier == entry.cost_tier
        assert restored.is_custom == entry.is_custom
