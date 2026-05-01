import json
from pathlib import Path

_FILE = Path(__file__).parent / "scores.json"


def load_high_score(difficulty: str) -> int:
    if _FILE.exists():
        try:
            return json.loads(_FILE.read_text()).get(difficulty, 0)
        except Exception:
            pass
    return 0


def save_high_score(difficulty: str, score: int) -> int:
    """Save if new high. Returns the current high score (updated or existing)."""
    scores: dict = {}
    if _FILE.exists():
        try:
            scores = json.loads(_FILE.read_text())
        except Exception:
            pass
    if score > scores.get(difficulty, 0):
        scores[difficulty] = score
    _FILE.write_text(json.dumps(scores, indent=2))
    return scores.get(difficulty, 0)
