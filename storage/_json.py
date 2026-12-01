import json
import os
from pathlib import Path
from appenv import is_android


def data_dir() -> Path:
    """Where save files live: the project root (next to main.py) on desktop, or the
    app's private storage on Android, which survives app updates."""
    if is_android():
        path = Path(os.environ.get("ANDROID_PRIVATE") or os.environ["ANDROID_ARGUMENT"])
    else:
        path = Path(__file__).resolve().parent.parent
    path.mkdir(parents=True, exist_ok=True)
    return path


DATA_DIR = data_dir()


def read_json(path: Path) -> dict:
    """Return the file's JSON object, or {} if it's missing or unreadable."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def write_json(path: Path, data: dict) -> None:
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2))
    tmp.replace(path)   # atomic, so a crash mid-write can't corrupt the file
