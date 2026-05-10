"""Model Catalog: built-in models (OpenCode Go, OpenAI) with cost tiers."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import json


# ---------------------------------------------------------------------------
# Cost tiers
# ---------------------------------------------------------------------------

CHEAP = "cheap"
MEDIUM = "medium"
EXPENSIVE = "expensive"
VERY_EXPENSIVE = "very_expensive"

COST_TIERS = frozenset({CHEAP, MEDIUM, EXPENSIVE, VERY_EXPENSIVE})

# ---------------------------------------------------------------------------
# Built-in catalog
# ---------------------------------------------------------------------------

BUILTIN_MODELS: list[dict] = [
    # OpenCode Go models
    {"id": "opencode/gpt-4.1-mini", "provider": "OpenCode Go", "cost_tier": CHEAP},
    {"id": "opencode/gpt-4.1-flash", "provider": "OpenCode Go", "cost_tier": CHEAP},
    {"id": "opencode/gpt-4o-mini", "provider": "OpenCode Go", "cost_tier": CHEAP},
    {"id": "opencode/gpt-4o-mini-high", "provider": "OpenCode Go", "cost_tier": CHEAP},
    {"id": "opencode/gpt-4o-flash", "provider": "OpenCode Go", "cost_tier": MEDIUM},
    {"id": "opencode/gpt-4o", "provider": "OpenCode Go", "cost_tier": MEDIUM},
    {"id": "opencode/o3-pro", "provider": "OpenCode Go", "cost_tier": EXPENSIVE},
    {"id": "opencode/o3-pro-mini", "provider": "OpenCode Go", "cost_tier": EXPENSIVE},
    {"id": "opencode/o4-mini", "provider": "OpenCode Go", "cost_tier": MEDIUM},
    # OpenAI models
    {"id": "openai/gpt-4o-mini", "provider": "OpenAI", "cost_tier": CHEAP},
    {"id": "openai/gpt-4o-flash", "provider": "OpenAI", "cost_tier": CHEAP},
    {"id": "openai/gpt-4o", "provider": "OpenAI", "cost_tier": MEDIUM},
    {"id": "openai/o3-pro-mini", "provider": "OpenAI", "cost_tier": EXPENSIVE},
    {"id": "openai/o3-pro", "provider": "OpenAI", "cost_tier": VERY_EXPENSIVE},
    {"id": "openai/o4-mini", "provider": "OpenAI", "cost_tier": MEDIUM},
    # Anthropic models (for completeness)
    {"id": "anthropic/claude-3-5-haiku-20241022", "provider": "Anthropic", "cost_tier": CHEAP},
    {"id": "anthropic/claude-sonnet-4-20250514", "provider": "Anthropic", "cost_tier": EXPENSIVE},
    {"id": "anthropic/claude-opus-4-20250514", "provider": "Anthropic", "cost_tier": VERY_EXPENSIVE},
    {"id": "anthropic/claude-sonnet-4-20250514", "provider": "Anthropic", "cost_tier": EXPENSIVE},
    # Google models
    {"id": "google/gemini-2.0-flash", "provider": "Google", "cost_tier": CHEAP},
    {"id": "google/gemini-2.5-pro", "provider": "Google", "cost_tier": EXPENSIVE},
    {"id": "google/gemini-3-pro", "provider": "Google", "cost_tier": VERY_EXPENSIVE},
]


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class ModelEntry:
    """A single model entry in the catalog."""

    id: str
    provider: str
    cost_tier: str
    is_custom: bool = False

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "provider": self.provider,
            "cost_tier": self.cost_tier,
            "is_custom": self.is_custom,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ModelEntry":
        return cls(
            id=data["id"],
            provider=data["provider"],
            cost_tier=data["cost_tier"],
            is_custom=data.get("is_custom", False),
        )


# ---------------------------------------------------------------------------
# Model Catalog
# ---------------------------------------------------------------------------

class ModelCatalog:
    """In-memory model catalog with built-in models and persistent custom additions.

    Custom models are stored in ``catalog.json`` next to the app.
    """

    CATALOG_FILENAME = "catalog.json"

    def __init__(self, catalog_dir: Path | None = None) -> None:
        self._catalog_dir = catalog_dir or Path(__file__).parent.parent.parent
        self._custom: dict[str, ModelEntry] = {}
        self._load_custom()

    # ------------------------------------------------------------------
    # Cost tier lookup
    # ------------------------------------------------------------------

    @staticmethod
    def get_cost_tier(model_id: str) -> str:
        """Return the cost tier for a model id, or 'unknown' if not found."""
        for model in BUILTIN_MODELS:
            if model["id"] == model_id:
                return model["cost_tier"]
        # Check custom models
        # (Caller can also query the catalog directly.)
        return "unknown"

    # ------------------------------------------------------------------
    # Accessors
    # ------------------------------------------------------------------

    def all_models(self) -> list[ModelEntry]:
        """Return all models (built-in + custom) as ModelEntry objects."""
        entries = []
        for data in BUILTIN_MODELS:
            entries.append(ModelEntry(
                id=data["id"],
                provider=data["provider"],
                cost_tier=data["cost_tier"],
                is_custom=False,
            ))
        entries.extend(self._custom.values())
        return entries

    def get_model(self, model_id: str) -> ModelEntry | None:
        """Return a model entry by id, or None if not found."""
        for data in BUILTIN_MODELS:
            if data["id"] == model_id:
                return ModelEntry(
                    id=data["id"],
                    provider=data["provider"],
                    cost_tier=data["cost_tier"],
                    is_custom=False,
                )
        return self._custom.get(model_id)

    def by_provider(self, provider: str) -> list[ModelEntry]:
        """Return all models for a given provider."""
        return [m for m in self.all_models() if m.provider == provider]

    def by_cost_tier(self, tier: str) -> list[ModelEntry]:
        """Return all models in a given cost tier."""
        return [m for m in self.all_models() if m.cost_tier == tier]

    # ------------------------------------------------------------------
    # Custom model management
    # ------------------------------------------------------------------

    def add_custom(self, model_id: str, provider: str, cost_tier: str) -> ModelEntry:
        """Add a custom model entry, replacing any existing entry."""
        if cost_tier not in COST_TIERS:
            raise ValueError(f"Invalid cost tier: {cost_tier!r}")
        entry = ModelEntry(
            id=model_id,
            provider=provider,
            cost_tier=cost_tier,
            is_custom=True,
        )
        self._custom[model_id] = entry
        self._save_custom()
        return entry

    def remove_custom(self, model_id: str) -> bool:
        """Remove a custom model entry. Returns True if it existed."""
        if model_id not in self._custom:
            return False
        del self._custom[model_id]
        self._save_custom()
        return True

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    def _catalog_path(self) -> Path:
        return self._catalog_dir / self.CATALOG_FILENAME

    def _load_custom(self) -> None:
        path = self._catalog_path()
        if not path.exists():
            return
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(data, list):
                return
            for item in data:
                if not isinstance(item, dict):
                    continue
                entry = ModelEntry.from_dict(item)
                self._custom[entry.id] = entry
        except (OSError, json.JSONDecodeError):
            pass

    def _save_custom(self) -> None:
        path = self._catalog_path()
        try:
            data = [m.to_dict() for m in self._custom.values()]
            path.write_text(json.dumps(data, indent=2, sort_keys=True), encoding="utf-8")
        except OSError:
            pass  # Non-fatal; catalog remains in memory


# ---------------------------------------------------------------------------
# Badge helpers (used in templates)
# ---------------------------------------------------------------------------

COST_BADGE_COLORS: dict[str, str] = {
    CHEAP: "badge-green",
    MEDIUM: "badge-purple",
    EXPENSIVE: "badge-orange",
    VERY_EXPENSIVE: "badge-red",
}


def cost_badge_class(tier: str) -> str:
    """Return the CSS class for a cost tier badge."""
    return COST_BADGE_COLORS.get(tier, "badge-gray")


def cost_badge_label(tier: str) -> str:
    """Return a human-readable label for a cost tier."""
    labels = {
        CHEAP: "Cheap",
        MEDIUM: "Medium",
        EXPENSIVE: "Expensive",
        VERY_EXPENSIVE: "Very Expensive",
    }
    return labels.get(tier, tier.title())
