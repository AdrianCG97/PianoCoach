import time
from midi.events import NoteEvent
from theory.chords import Chord, random_chord
from .base import Exercise

# Minimum time feedback stays up; the next chord also waits until every key is released
_CORRECT_HOLD_SECS  = 1.5
_TIMEOUT_HOLD_SECS  = 1.0
MAX_LIVES = 3

_STREAK_MULT = [(12, 10), (8, 5), (5, 3), (3, 2), (0, 1)]


def _multiplier(streak: int) -> int:
    for threshold, mult in _STREAK_MULT:
        if streak >= threshold:
            return mult
    return 1


class ChordQuiz(Exercise):
    def __init__(
        self,
        qualities:   list[str] | None = None,
        base_points: int   = 100,
        time_limit:  float = 10.0,
    ) -> None:
        self._qualities   = qualities
        self._base_points = base_points
        self._time_limit  = time_limit
        self.hints_enabled = True
        self._target: Chord | None = None
        self._held:   set[int]     = set()
        self._reset_game()
        self._reset_prompt()

    def start(self) -> None:
        self._reset_game()
        self._total = 1
        self._reset_prompt()
        self._target = random_chord(self._qualities)

    def handle_note_event(self, event: NoteEvent) -> None:
        if self._game_over:
            return
        if event.is_on:
            self._held.add(event.pitch)
        else:
            self._held.discard(event.pitch)
        self._evaluate()

    def tick(self) -> None:
        if self._game_over:
            return
        now = time.time()
        # Advance after showing "correct" or "timeout", once all keys are up
        if self._hold_elapsed(now):
            if not self._held:
                self._next_prompt()
        # Detect time running out (only while actively waiting)
        elif self._result in ("waiting", "wrong") and not self._timeout_at:
            if now - self._prompt_started_at >= self._time_limit:
                self._do_timeout()

    def _hold_elapsed(self, now: float) -> bool:
        """True once "correct" / "timeout" has been shown for its minimum time."""
        if self._correct_at is not None:
            return now - self._correct_at >= _CORRECT_HOLD_SECS
        if self._timeout_at is not None:
            return now - self._timeout_at >= _TIMEOUT_HOLD_SECS
        return False

    def _time_remaining(self) -> float:
        """Fraction of the time limit still left on the current prompt (1.0 → 0.0)."""
        return max(0.0, 1.0 - (time.time() - self._prompt_started_at) / self._time_limit)

    def _evaluate(self) -> None:
        if self._result in ("correct", "timeout"):
            return
        target_pcs = self._target.pitch_classes()
        played_pcs = frozenset(n % 12 for n in self._held)
        if played_pcs == target_pcs:
            speed_frac    = self._time_remaining()
            mult          = _multiplier(self._streak)
            hints_mult    = 0.5 if self.hints_enabled else 1.0
            speed_bonus   = int(self._base_points * 0.5 * speed_frac)
            self._last_multiplier = mult
            self._last_points     = max(1, int((self._base_points + speed_bonus) * mult * hints_mult))
            self._frozen_fraction = speed_frac
            self._score          += self._last_points
            self._streak         += 1
            self._result          = "correct"
            self._correct_at      = time.time()
        elif len(played_pcs) >= len(target_pcs):
            if self._result != "wrong" and not self._wrong_this_chord:
                self._frozen_fraction = self._time_remaining()
                self._lose_life()
            self._result = "wrong"
        else:
            self._result = "waiting"

    def _lose_life(self) -> None:
        """Charge at most one life per chord and break the streak."""
        if self._wrong_this_chord:
            return
        self._wrong_this_chord = True
        self._streak           = 0
        self._lives            = max(0, self._lives - 1)
        self._game_over        = self._lives == 0

    def _do_timeout(self) -> None:
        self._lose_life()
        self._frozen_fraction = 0.0
        self._result          = "timeout"
        self._timeout_at      = time.time()

    def _reset_game(self) -> None:
        self._lives:           int  = MAX_LIVES
        self._score:           int  = 0
        self._total:           int  = 0
        self._streak:          int  = 0
        self._last_points:     int  = 0
        self._last_multiplier: int  = 1
        self._game_over:       bool = False

    def _reset_prompt(self) -> None:
        self._wrong_this_chord: bool         = False
        self._result:           str          = "waiting"
        self._correct_at:       float | None = None
        self._timeout_at:       float | None = None
        self._frozen_fraction:  float        = 1.0
        self._prompt_started_at: float       = time.time()
        self._held.clear()

    def _next_prompt(self) -> None:
        self._reset_prompt()
        self._total  += 1
        self._target  = random_chord(self._qualities)

    def get_state(self) -> dict:
        time_frac = self._time_remaining() if self._result == "waiting" else self._frozen_fraction
        return {
            "type":             "chord_quiz",
            "target":           self._target,
            "target_name":      str(self._target) if self._target else "",
            "held_notes":       set(self._held),
            "awaiting_release": bool(self._held) and self._hold_elapsed(time.time()),
            "result":           self._result,
            "score":            self._score,
            "total":            self._total,
            "lives":            self._lives,
            "max_lives":        MAX_LIVES,
            "streak":           self._streak,
            "multiplier":       _multiplier(self._streak),
            "last_points":      self._last_points,
            "last_multiplier":  self._last_multiplier,
            "game_over":        self._game_over,
            "time_fraction":    time_frac,
            "time_limit":       self._time_limit,
        }
