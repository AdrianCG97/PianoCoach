from pathlib import Path
from ._json import DATA_DIR, read_json, write_json

_FILE = DATA_DIR / "scores.json"


def load_high_score(difficulty: str, path: Path = _FILE) -> int:
    return read_json(path).get(difficulty, 0)


def save_high_score(difficulty: str, score: int, path: Path = _FILE) -> int:
    """Save if new high. Returns the current high score (updated or existing)."""
    scores = read_json(path)
    if score > scores.get(difficulty, 0):
        scores[difficulty] = score
        write_json(path, scores)
    return scores.get(difficulty, 0)
