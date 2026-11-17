import json
from pathlib import Path

# Save files live at the project root, next to main.py
DATA_DIR = Path(__file__).resolve().parent.parent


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
