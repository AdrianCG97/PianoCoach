from midi.events import NoteEvent
from theory.scales import Scale, SCALE_PATTERNS, random_scale
from theory.notes import pitch_class_to_name
from .base import Exercise


class ScalePractice(Exercise):
    """Play the notes of a scale ascending, one at a time, in order."""

    def __init__(self, scale_types: list[str] | None = None) -> None:
        self._scale_types = scale_types
        self._scale: Scale | None = None
        self._expected_pcs: list[int] = []   # pitch classes to play in order
        self._index: int = 0
        self._result: str = "waiting"        # "waiting" | "correct_note" | "wrong_note" | "complete"
        self._correct: int = 0               # notes hit correctly in this round
        self._errors: int = 0                # wrong notes in this round

    def start(self) -> None:
        self._scale = random_scale(self._scale_types)
        self._expected_pcs = self._build_sequence()
        self._index = 0
        self._result = "waiting"
        self._correct = 0
        self._errors = 0

    def _build_sequence(self) -> list[int]:
        intervals = SCALE_PATTERNS[self._scale.name]
        # One ascending octave: each scale tone + octave (root repeated at top)
        pcs = [(self._scale.root + i) % 12 for i in intervals]
        pcs.append(self._scale.root)
        return pcs

    def handle_note_event(self, event: NoteEvent) -> None:
        if event.is_off or self._result == "complete":
            return
        played_pc = event.pitch % 12
        if played_pc == self._expected_pcs[self._index]:
            self._correct += 1
            self._index += 1
            self._result = "complete" if self._index >= len(self._expected_pcs) else "correct_note"
        else:
            self._errors += 1
            self._result = "wrong_note"

    def get_state(self) -> dict:
        return {
            "type": "scale_practice",
            "scale": self._scale,
            "scale_name": str(self._scale) if self._scale else "",
            "expected_pcs": list(self._expected_pcs),
            "expected_note_names": [pitch_class_to_name(pc) for pc in self._expected_pcs],
            "current_index": self._index,
            "result": self._result,
            "correct": self._correct,
            "errors": self._errors,
        }
