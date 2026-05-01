import time
from midi.events import NoteEvent
from theory.chords import Chord, random_chord
from .base import Exercise

_CORRECT_HOLD_SECS = 1.5   # seconds to display "correct" before auto-advancing


class ChordQuiz(Exercise):
    """Show a chord name; user plays it; score tracks correct / total prompts."""

    def __init__(self, qualities: list[str] | None = None) -> None:
        # qualities: restrict quiz to a subset of chord types (e.g. ['maj', 'min'])
        self._qualities = qualities
        self._target: Chord | None = None
        self._held: set[int] = set()          # MIDI numbers currently pressed
        self._result: str = "waiting"         # "waiting" | "correct" | "wrong"
        self._score: int = 0
        self._total: int = 0
        self._correct_at: float | None = None

    def start(self) -> None:
        self._held.clear()
        self._result = "waiting"
        self._correct_at = None
        self._total += 1
        self._target = random_chord(self._qualities)

    def handle_note_event(self, event: NoteEvent) -> None:
        if event.is_on:
            self._held.add(event.pitch)
        else:
            self._held.discard(event.pitch)
        self._evaluate()

    def tick(self) -> None:
        if self._correct_at and time.time() - self._correct_at >= _CORRECT_HOLD_SECS:
            self._next_prompt()

    def _evaluate(self) -> None:
        if self._result == "correct":
            return
        target_pcs = self._target.pitch_classes()
        played_pcs = frozenset(n % 12 for n in self._held)
        if played_pcs == target_pcs:
            self._result = "correct"
            self._score += 1
            self._correct_at = time.time()
        elif len(played_pcs) >= len(target_pcs):
            # Right number of distinct pitch classes but wrong notes
            self._result = "wrong"
        else:
            # User released back below threshold — clear wrong and let them retry
            self._result = "waiting"

    def _next_prompt(self) -> None:
        self._held.clear()
        self._result = "waiting"
        self._correct_at = None
        self._total += 1
        self._target = random_chord(self._qualities)

    def get_state(self) -> dict:
        return {
            "type": "chord_quiz",
            "target": self._target,
            "target_name": str(self._target) if self._target else "",
            "held_notes": set(self._held),
            "result": self._result,
            "score": self._score,
            "total": self._total,
        }
