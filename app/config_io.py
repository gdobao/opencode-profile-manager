"""Config I/O: read, validate, and atomic write for opencode.json."""

from dataclasses import dataclass
from pathlib import Path
import json
import os
import shutil


class ParseError(Exception):
    """Represents a JSON parse failure."""

    def __init__(self, message: str, path: Path, line: int | None = None, column: int | None = None) -> None:
        self.message = message
        self.path = path
        self.line = line
        self.column = column

    def __str__(self) -> str:
        loc = ""
        if self.line is not None:
            loc = f" at line {self.line}"
            if self.column is not None:
                loc += f", column {self.column}"
        return f"ParseError{loc}: {self.message} ({self.path})"


class WriteError(Exception):
    """Represents a write failure."""

    def __init__(self, message: str, path: Path) -> None:
        self.message = message
        self.path = path

    def __str__(self) -> str:
        return f"WriteError: {self.message} ({self.path})"


ReadResult = dict | ParseError
WriteResult = Path | WriteError


class ConfigPathManager:
    """Resolve opencode.json path, with env-var override."""

    DEFAULT_FILENAME = "opencode.json"
    CONFIG_DIR = Path.home() / ".config" / "opencode"

    def __init__(self, override: Path | None = None) -> None:
        self._override = override

    @property
    def config_dir(self) -> Path:
        """Return the config directory (always ~/.config/opencode)."""
        return self.CONFIG_DIR

    @property
    def config_path(self) -> Path:
        """Return the opencode.json path."""
        if self._override is not None:
            return self._override
        return self.config_dir / self.DEFAULT_FILENAME


class ConfigIO:
    """Read/write opencode.json with atomic save via temp file + rename."""

    def __init__(self, path_manager: ConfigPathManager) -> None:
        self._path_manager = path_manager

    @property
    def path(self) -> Path:
        return self._path_manager.config_path

    def read(self) -> ReadResult:
        """Parse opencode.json and return the dict, or a ParseError on failure."""
        path = self.path
        if not path.exists():
            return ParseError(message="File not found", path=path)

        try:
            text = path.read_text(encoding="utf-8")
        except PermissionError as exc:
            return ParseError(message=f"Permission denied: {exc}", path=path)
        except OSError as exc:
            return ParseError(message=f"Read error: {exc}", path=path)

        try:
            return json.loads(text)
        except json.JSONDecodeError as exc:
            return ParseError(
                message=f"Invalid JSON: {exc.msg}",
                path=path,
                line=exc.lineno,
                column=exc.colno,
            )

    def write(self, config: dict) -> WriteResult:
        """Atomic write: dump to temp file in same dir, then rename."""
        path = self.path
        parent = path.parent

        if not parent.exists():
            try:
                parent.mkdir(parents=True, exist_ok=True)
            except PermissionError:
                return WriteError(message="Cannot create config directory", path=parent)

        tmp = parent / f".{path.name}.tmp"
        try:
            tmp.write_text(json.dumps(config, indent=2, sort_keys=False), encoding="utf-8")
        except PermissionError:
            return WriteError(message=f"Cannot write to temp file: {tmp}", path=path)
        except OSError as exc:
            return WriteError(message=f"Write error: {exc}", path=path)

        try:
            shutil.move(tmp, path)
        except PermissionError:
            tmp.unlink(missing_ok=True)
            return WriteError(message="Permission denied during rename", path=path)
        except OSError as exc:
            tmp.unlink(missing_ok=True)
            return WriteError(message=f"Rename error: {exc}", path=path)

        return path

    def backup_path(self) -> Path:
        """Return the backup directory path (same directory as the config file)."""
        return self.path.parent / "backups"
