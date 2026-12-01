import time
from midi.events import NoteEvent
from theory.melody import Passage
from theory.notation import Step, steps
from .base import Exercise

# Accuracy needed for 1, 2 and 3 stars; one star passes the level
STAR_THRESHOLDS = (0.90, 0.95, 1.0)


def stars_for(accuracy: float) -> int:
    return sum(accuracy >= t for t in STAR_THRESHOLDS)


class SightReading(Exercise):
    """Wait mode: the music waits for the player at each step (no tempo).

    A step is played once every one of its pitches has been pressed since the
    step began and is still held — one rule for single notes, chords and both
    hands. A pressed key that isn't in the step is a mistake (at most one per
    step); the step still has to be played to move on. The exact pitch is
    required: the right letter in the wrong octave is a mistake too.
    """

    def __init__(self, passage: Passage) -> None:
        self.passage = passage
        self._steps: list[Step] = steps(passage)
        self.start()

    def start(self) -> None:
        self._index    = 0
        self._results: list[bool | None] = [None] * len(self._steps)   # True = clean
        self._held:    set[int] = set()
        self._pressed: set[int] = set()   # step pitches pressed since the step began, still held
        self._mistake: str | None = None  # "wrong" / "wrong_octave", for the current step
        self._wrong_pitch: int | None = None
        self.wrong_presses = 0              # every wrong key pressed, for feedback effects
        self._started_at: float | None = None   # first key press
        self._ended_at:   float | None = None

    @property
    def complete(self) -> bool:
        return self._index >= len(self._steps)

    @property
    def current_step(self) -> Step | None:
        return None if self.complete else self._steps[self._index]

    def handle_note_event(self, event: NoteEvent) -> None:
        if event.is_off:
            self._held.discard(event.pitch)
            self._pressed.discard(event.pitch)
            return
        self._held.add(event.pitch)
        step = self.current_step
        if step is None:
            return
        if self._started_at is None:
            self._started_at = time.monotonic()
        if event.pitch in step.pitches:
            self._pressed.add(event.pitch)
            if step.pitches <= self._pressed:
                self._advance()
        else:
            self._wrong(event.pitch, step)

    def _wrong(self, pitch: int, step: Step) -> None:
        same_letter = any(p % 12 == pitch % 12 for p in step.pitches)
        self._mistake     = "wrong_octave" if same_letter else "wrong"
        self._wrong_pitch = pitch
        self.wrong_presses += 1

    def _advance(self) -> None:
        self._results[self._index] = self._mistake is None
        self._index  += 1
        self._pressed = set()
        self._mistake = None
        self._wrong_pitch = None
        if self.complete:
            self._ended_at = time.monotonic()

    def pitch_results(self) -> list[tuple[int, bool]]:
        """(pitch, played cleanly) for every note of every finished step."""
        return [(p, ok) for step, ok in zip(self._steps, self._results) if ok is not None
                for p in step.pitches]

    def _accuracy(self) -> float:
        done = [r for r in self._results if r is not None]
        return sum(done) / len(done) if done else 1.0

    def _per_minute(self) -> float:
        """Steps played per minute, from the first key press to the last step."""
        if self._started_at is None or self._index < 2:
            return 0.0
        end = self._ended_at or time.monotonic()
        return (self._index - 1) / max(end - self._started_at, 1e-6) * 60

    def get_state(self) -> dict:
        step = self.current_step
        accuracy = self._accuracy()
        return {
            "type":         "sight_reading",
            "passage":      self.passage,
            "steps":        self._steps,
            "index":        self._index,
            "total":        len(self._steps),
            "results":      list(self._results),
            "target":       step.pitches if step else frozenset(),
            "held_notes":   set(self._held),
            "mistake":      self._mistake,
            "wrong_pitch":  self._wrong_pitch,
            "accuracy":     accuracy,
            "per_minute":   self._per_minute(),
            "complete":     self.complete,
            "stars":        stars_for(accuracy) if self.complete else 0,
        }
