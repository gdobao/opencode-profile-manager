"""Profile system: predefined + custom profiles with apply/merge logic."""

import json
import shutil
from pathlib import Path

from app.config_io import ConfigIO


def _deep_merge(base: dict, overlay: dict) -> dict:
    """Deep merge overlay into base, modifying base in place and returning it."""
    result = dict(base)
    for key, val in overlay.items():
        if key in result and isinstance(result[key], dict) and isinstance(val, dict):
            result[key] = _deep_merge(result[key], val)
        else:
            result[key] = val
    return result


class ProfileManager:
    """Manage predefined and custom profiles with apply/merge logic.

    Supports two APIs:
    - New: load(), list_profiles(), get_profile(name), apply(profile_dict, config)
    - Old (routes): predefined(), custom(), get(name), apply(profile_name, config),
      save_custom(profile), delete(name), duplicate(src, new), export_all(), import_profiles(list)
    """

    CUSTOM_PROFILES_FILE = "profiles.json"

    def __init__(self, config_io: ConfigIO, app_dir: Path | None = None) -> None:
        self._config_io = config_io
        self._app_dir = app_dir or Path(__file__).parent.parent
        self._predefined: list[dict] = []
        self._custom: list[dict] = []
        self._loaded = False

    @property
    def custom_profiles_path(self) -> Path:
        return self._config_io.path.parent / self.CUSTOM_PROFILES_FILE

    # -------------------------------------------------------------------------
    # New API
    # -------------------------------------------------------------------------

    def load(self) -> None:
        """Load both predefined and custom profiles."""
        self._load_predefined()
        self._load_custom()
        self._loaded = True

    def _load_predefined(self) -> None:
        path = self._app_dir / "profiles.example.json"
        if not path.exists():
            self._predefined = []
            return
        try:
            text = path.read_text(encoding="utf-8")
            self._predefined = json.loads(text)
        except (json.JSONDecodeError, OSError):
            self._predefined = []

    def _load_custom(self) -> None:
        path = self.custom_profiles_path
        if not path.exists():
            self._custom = []
            return
        try:
            text = path.read_text(encoding="utf-8")
            data = json.loads(text)
            if not isinstance(data, list):
                self._custom = []
                return
            self._custom = data
        except (json.JSONDecodeError, OSError):
            self._custom = []

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    def list_profiles(self) -> list[dict]:
        """Return all profiles with source indicated."""
        self._ensure_loaded()
        result = []
        for p in self._predefined:
            result.append({**p, "source": "predefined"})
        for p in self._custom:
            result.append({**p, "source": "custom"})
        return result

    def get_profile(self, name: str) -> dict | None:
        """Return profile by name, or None if not found."""
        self._ensure_loaded()
        for p in self._predefined:
            if p.get("name") == name:
                return dict(p)
        for p in self._custom:
            if p.get("name") == name:
                return dict(p)
        return None

    def apply(self, profile: dict, config: dict) -> dict:
        """Apply profile to config via deep merge of model and small_model fields.

        If the profile value is a string, assign it directly.
        If it's a dict, deep-merge it into the config.
        """
        result = dict(config)
        for key in ("model", "small_model"):
            if key in profile:
                val = profile[key]
                if isinstance(val, dict):
                    if key not in result or not isinstance(result[key], dict):
                        result[key] = {}
                    result[key] = _deep_merge(dict(result[key]), val)
                else:
                    result[key] = val
        return result

    def save_custom(self, profile: dict) -> Path | Exception:
        """Save a custom profile (create or update). Requires name field."""
        self._ensure_loaded()
        name = profile.get("name")
        if not name:
            return ValueError("Profile must have a name")

        existing = None
        for i, p in enumerate(self._custom):
            if p.get("name") == name:
                existing = i
                break

        if existing is not None:
            self._custom[existing] = dict(profile)
        else:
            self._custom.append(dict(profile))

        return self._write_custom()

    def delete_custom(self, name: str) -> bool:
        """Delete a custom profile by name. Returns True if deleted."""
        self._ensure_loaded()
        for i, p in enumerate(self._custom):
            if p.get("name") == name:
                self._custom.pop(i)
                self._write_custom()
                return True
        return False

    def duplicate(self, name: str, new_name: str) -> dict | Exception:
        """Duplicate an existing profile with a new name."""
        self._ensure_loaded()
        original = self.get_profile(name)
        if original is None:
            return ValueError(f"Profile not found: {name}")

        duplicate = dict(original)
        duplicate["name"] = new_name
        duplicate.pop("source", None)

        result = self.save_custom(duplicate)
        if isinstance(result, Exception):
            return result
        return duplicate

    def export_profile(self, name: str) -> dict | None:
        """Return a profile dict (without source field) for export."""
        profile = self.get_profile(name)
        if profile is None:
            return None
        exported = dict(profile)
        exported.pop("source", None)
        return exported

    def import_profile(self, profile: dict) -> Path | Exception:
        """Import a profile. Requires name field."""
        if "name" not in profile:
            return ValueError("Imported profile must have a name")
        return self.save_custom(profile)

    # -------------------------------------------------------------------------
    # Old API (used by routes)
    # -------------------------------------------------------------------------

    def predefined(self) -> list[dict]:
        """Return list of predefined profiles (old API)."""
        self._ensure_loaded()
        return list(self._predefined)

    def custom(self) -> list[dict]:
        """Return list of custom profiles (old API)."""
        self._ensure_loaded()
        return list(self._custom)

    def get(self, name: str) -> dict | None:
        """Return profile by name (old API)."""
        self._ensure_loaded()
        for p in self._predefined:
            if p.get("name") == name:
                return dict(p)
        for p in self._custom:
            if p.get("name") == name:
                return dict(p)
        return None

    def delete(self, name: str) -> bool:
        """Delete a custom profile by name (old API)."""
        return self.delete_custom(name)

    def export_all(self) -> list[dict]:
        """Return all profiles without source field (old API)."""
        self._ensure_loaded()
        result = []
        for p in self._predefined:
            d = dict(p)
            d.pop("source", None)
            result.append(d)
        for p in self._custom:
            d = dict(p)
            d.pop("source", None)
            result.append(d)
        return result

    def import_profiles(self, profiles: list[dict]) -> int:
        """Import a list of profiles (old API)."""
        self._ensure_loaded()
        imported = 0
        for p in profiles:
            if isinstance(p, dict) and "name" in p:
                name = p["name"]
                existing = None
                for i, cp in enumerate(self._custom):
                    if cp.get("name") == name:
                        existing = i
                        break
                if existing is not None:
                    self._custom[existing] = dict(p)
                else:
                    self._custom.append(dict(p))
                imported += 1
        if imported:
            self._write_custom()
        return imported

    # -------------------------------------------------------------------------
    # Internal
    # -------------------------------------------------------------------------

    def _write_custom(self) -> Path | Exception:
        """Write custom profiles to disk atomically."""
        path = self.custom_profiles_path
        parent = path.parent
        if not parent.exists():
            try:
                parent.mkdir(parents=True, exist_ok=True)
            except PermissionError:
                return PermissionError(f"Cannot create directory: {parent}")

        tmp = parent / f".{path.name}.tmp"
        try:
            tmp.write_text(json.dumps(self._custom, indent=2), encoding="utf-8")
        except PermissionError as exc:
            return exc
        except OSError as exc:
            return exc

        try:
            shutil.move(tmp, path)
        except PermissionError:
            tmp.unlink(missing_ok=True)
            return PermissionError("Permission denied during rename")
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            return OSError(f"Rename error: {exc}")

        return path
