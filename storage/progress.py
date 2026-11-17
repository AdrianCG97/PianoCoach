from pathlib import Path
from ._json import DATA_DIR, read_json, write_json

_FILE = DATA_DIR / "progress.json"


class Progress:
    """Completed chord levels per hand and inversion, saved to disk on every change.

    File format: {"chord_levels": {"<hand>": {"<inversion>": [level_idx, ...]}}}
    Older files without hands ({"chord_levels": {"<inversion>": [...]}}) load as right hand.
    """

    def __init__(self, path: Path = _FILE) -> None:
        self._path = path
        self._completed: dict[tuple[str, int], set[int]] = {}
        self._load()

    def completed(self, inversion: int, hand: str = "right") -> set[int]:
        return set(self._completed.get((hand, inversion), ()))

    def is_complete(self, level_idx: int, inversion: int, hand: str = "right") -> bool:
        return level_idx in self._completed.get((hand, inversion), ())

    def mark_complete(self, level_idx: int, inversion: int, hand: str = "right") -> None:
        levels = self._completed.setdefault((hand, inversion), set())
        if level_idx not in levels:
            levels.add(level_idx)
            self._save()

    def _load(self) -> None:
        data = read_json(self._path).get("chord_levels", {})
        if data and all(isinstance(v, list) for v in data.values()):
            data = {"right": data}   # pre-hands format: everything was played right-handed
        try:
            self._completed = {
                (hand, int(inv)): {int(i) for i in lvls}
                for hand, by_inv in data.items()
                for inv, lvls in by_inv.items()
            }
        except (AttributeError, TypeError, ValueError):
            self._completed = {}   # malformed file — start fresh rather than crash

    def _save(self) -> None:
        data: dict[str, dict[str, list[int]]] = {}
        for (hand, inv), lvls in sorted(self._completed.items()):
            data.setdefault(hand, {})[str(inv)] = sorted(lvls)
        write_json(self._path, {"chord_levels": data})
