from pathlib import Path
from ._json import DATA_DIR, read_json, write_json

_FILE = DATA_DIR / "sight_reading.json"


class SightReadingProgress:
    """Best result per sight-reading level, and how often each note is misread.

    File format:
        {"levels": {"<level_idx>": {"accuracy": 0.96, "stars": 2, "per_minute": 31.5}},
         "notes":  {"<midi pitch>": [hits, misses]}}
    Kept apart from progress.json, which Progress rewrites as a whole.
    """

    def __init__(self, path: Path = _FILE) -> None:
        self._path = path
        data = read_json(path)
        try:
            self._levels: dict[int, dict] = {int(k): dict(v) for k, v in data.get("levels", {}).items()}
            self._notes: dict[int, list[int]] = {int(k): [int(v[0]), int(v[1])]
                                                 for k, v in data.get("notes", {}).items()}
        except (AttributeError, TypeError, ValueError, IndexError):
            self._levels, self._notes = {}, {}   # malformed file — start fresh rather than crash

    def best(self, level_idx: int) -> dict | None:
        """{"accuracy", "stars", "per_minute"} of the best run, or None if never finished."""
        best = self._levels.get(level_idx)
        return dict(best) if best else None

    def stars(self, level_idx: int) -> int:
        return self._levels.get(level_idx, {}).get("stars", 0)

    def record(self, level_idx: int, accuracy: float, stars: int, per_minute: float,
               pitch_results: list[tuple[int, bool]]) -> bool:
        """Save a finished run. Returns True if it's a new best (by accuracy, then speed)."""
        for pitch, clean in pitch_results:
            counts = self._notes.setdefault(pitch, [0, 0])
            counts[0 if clean else 1] += 1
        old = self._levels.get(level_idx)
        new_best = old is None or (accuracy, per_minute) > (old["accuracy"], old["per_minute"])
        if new_best:
            self._levels[level_idx] = {"accuracy": round(accuracy, 4), "stars": stars,
                                       "per_minute": round(per_minute, 1)}
        self._save()
        return new_best

    def miss_weights(self) -> dict[int, float]:
        """MIDI pitch → how much more often a drill should show it (1 = normal).
        Notes missed often come up more, up to 5×."""
        return {p: 1 + 4 * misses / (hits + misses + 2)
                for p, (hits, misses) in self._notes.items()}

    def _save(self) -> None:
        write_json(self._path, {
            "levels": {str(k): v for k, v in sorted(self._levels.items())},
            "notes":  {str(k): v for k, v in sorted(self._notes.items())},
        })
