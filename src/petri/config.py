"""Local paths. Everything writable lives under one data directory."""

import os
import sys
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path

    @property
    def workspace(self) -> Path:
        """Database and managed originals. Never safe to clear."""
        return self.data_dir / "workspace"

    @property
    def cache(self) -> Path:
        """Regenerable previews."""
        return self.data_dir / "cache"

    @classmethod
    def from_environment(cls) -> Settings:
        return cls(Path(os.environ.get("PETRI_DATA_DIR") or _default_data_dir()))


def _default_data_dir() -> Path:
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        return (Path(base) if base else Path.home() / "AppData" / "Local") / "Petri"
    base = os.environ.get("XDG_DATA_HOME")
    return (Path(base) if base else Path.home() / ".local" / "share") / "petri"
