"""Backup system: timestamped backups with rotation for opencode.json."""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from app.config_io import ConfigIO, ConfigPathManager


@dataclass
class BackupInfo:
    """Metadata for a single backup."""

    path: Path
    timestamp: datetime
    size_bytes: int

    @property
    def filename(self) -> str:
        return self.path.name

    @property
    def age_hours(self) -> float:
        delta = datetime.now() - self.timestamp
        return delta.total_seconds() / 3600


class BackupManager:
    """Manage timestamped backups of opencode.json with rotation."""

    BACKUP_PREFIX = "opencode.json.backup_"

    def __init__(self, config_io: ConfigIO) -> None:
        self._config_io = config_io

    @property
    def backup_dir(self) -> Path:
        """Return the backup directory path."""
        return self._config_io.backup_path()

    def create(self) -> Path | Exception:
        """Create a timestamped backup of the current config.

        Returns the Path on success, or an Exception on failure.
        """
        config = self._config_io.read()
        if isinstance(config, Exception):
            return config

        backup_dir = self.backup_dir
        if not backup_dir.exists():
            try:
                backup_dir.mkdir(parents=True, exist_ok=True)
            except PermissionError as exc:
                return exc

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_file = backup_dir / f"{self.BACKUP_PREFIX}{timestamp}"

        try:
            import json as _json

            backup_file.write_text(_json.dumps(config, indent=2), encoding="utf-8")
        except PermissionError as exc:
            return exc
        except OSError as exc:
            return exc

        return backup_file

    def list(self) -> list[BackupInfo]:
        """Return all backups, newest first."""
        backup_dir = self.backup_dir
        if not backup_dir.exists():
            return []

        backups: list[BackupInfo] = []
        for path in backup_dir.iterdir():
            if not path.name.startswith(self.BACKUP_PREFIX):
                continue
            try:
                # Extract just the timestamp portion: prefix + YYYYMMDD_HHMMSS
                after_prefix = path.name[len(self.BACKUP_PREFIX) :]
                ts_str = after_prefix[:15]  # "YYYYMMDD_HHMMSS" = 15 chars
                timestamp = datetime.strptime(ts_str, "%Y%m%d_%H%M%S")
                backups.append(
                    BackupInfo(
                        path=path,
                        timestamp=timestamp,
                        size_bytes=path.stat().st_size,
                    )
                )
            except ValueError:
                continue

        backups.sort(key=lambda b: b.timestamp, reverse=True)
        return backups

    def restore(self, backup_path: Path) -> dict | Exception:
        """Restore config from a backup file.

        Returns the restored config dict on success, or an Exception on failure.
        """
        if not backup_path.exists():
            return FileNotFoundError(f"Backup not found: {backup_path}")

        try:
            text = backup_path.read_text(encoding="utf-8")
            import json

            return json.loads(text)
        except json.JSONDecodeError as exc:
            return exc
        except PermissionError as exc:
            return exc
        except OSError as exc:
            return exc

    def rotate(self, max_keep: int = 50) -> int:
        """Delete oldest backups exceeding max_keep. Returns number deleted."""
        backups = self.list()
        if len(backups) <= max_keep:
            return 0

        to_delete = backups[max_keep:]
        deleted = 0
        for backup in to_delete:
            try:
                backup.path.unlink()
                deleted += 1
            except OSError:
                continue

        return deleted

    def auto_backup(self) -> Path | Exception:
        """Create a backup before config write. Calls create()."""
        return self.create()