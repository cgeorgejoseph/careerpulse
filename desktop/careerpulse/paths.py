"""Where the app finds its bundled data and keeps its own files."""
import os
import sys
from pathlib import Path


def resource_dir() -> Path:
    """Folder that holds sectors.json and clusters.json."""
    if getattr(sys, "frozen", False):
        return Path(getattr(sys, "_MEIPASS", Path(sys.executable).parent)) / "data"
    return Path(__file__).resolve().parents[2] / "data"


def app_data_dir() -> Path:
    """%LOCALAPPDATA%\\CareerPulse on Windows (overridable for tests)."""
    override = os.environ.get("CAREERPULSE_DATA_DIR")
    if override:
        d = Path(override)
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
        d = Path(base) / "CareerPulse"
    d.mkdir(parents=True, exist_ok=True)
    return d


def db_path() -> Path:
    return app_data_dir() / "careerpulse.sqlite3"


def log_dir() -> Path:
    d = app_data_dir() / "logs"
    d.mkdir(parents=True, exist_ok=True)
    return d
