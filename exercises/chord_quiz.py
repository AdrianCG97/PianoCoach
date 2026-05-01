import time
from midi.events import NoteEvent
from theory.chords import Chord, random_chord
from .base import Exercise

_CORRECT_HOLD_SECS  = 1.5
_TIMEOUT_HOLD_SECS  = 1.0   # display "timeout" before auto-advancing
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
        self._held: set[int]       = set()
        self._result: str          = "waiting"
        self._correct_at:  float | None = None
        self._timeout_at:  float | None = None
        self._prompt_started_at: float  = 0.0
        self._frozen_fraction:   float  = 1.0
        self._wrong_this_chord:  bool   = False
        self._lives:           int  = MAX_LIVES
        self._score:           int  = 0
        self._total:           int  = 0
        self._streak:          int  = 0
        self._last_points:     int  = 0
        self._last_multiplier: int  = 1
        self._game_over:       bool = False

    def start(self) -> None:
        self._lives            = MAX_LIVES
        self._score            = 0
        self._total            = 1
        self._streak           = 0
        self._last_points      = 0
        self._last_multiplier  = 1
        self._game_over        = False
        self._wrong_this_chord = False
        self._held.clear()
        self._result          = "waiting"
        self._correct_at      = None
        self._timeout_at      = None
        self._frozen_fraction = 1.0
        self._target          = random_chord(self._qualities)
        self._prompt_started_at = time.time()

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
        # Auto-advance after showing "correct"
        if self._correct_at and now - self._correct_at >= _CORRECT_HOLD_SECS:
            self._next_prompt()
            return
        # Auto-advance after showing "timeout"
        if self._timeout_at and now - self._timeout_at >= _TIMEOUT_HOLD_SECS:
            self._next_prompt()
            return
        # Detect time running out (only while actively waiting)
        if self._result in ("waiting", "wrong") and not self._timeout_at:
            if now - self._prompt_started_at >= self._time_limit:
                self._do_timeout()

    def _evaluate(self) -> None:
        if self._result in ("correct", "timeout"):
            return
        target_pcs = self._target.pitch_classes()
        played_pcs = frozenset(n % 12 for n in self._held)
        if played_pcs == target_pcs:
            elapsed       = time.time() - self._prompt_started_at
            speed_frac    = max(0.0, 1.0 - elapsed / self._time_limit)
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
                elapsed               = time.time() - self._prompt_started_at
                self._frozen_fraction = max(0.0, 1.0 - elapsed / self._time_limit)
                self._lives           -= 1
                self._streak           = 0
                self._wrong_this_chord = True
                if self._lives <= 0:
                    self._lives     = 0
                    self._game_over = True
            self._result = "wrong"
        else:
            self._result = "waiting"

    def _do_timeout(self) -> None:
        if not self._wrong_this_chord:
            self._lives           -= 1
            self._streak           = 0
            self._wrong_this_chord = True
            if self._lives <= 0:
                self._lives     = 0
                self._game_over = True
        self._frozen_fraction = 0.0
        self._result          = "timeout"
        self._timeout_at      = time.time()

    def _next_prompt(self) -> None:
        self._wrong_this_chord  = False
        self._held.clear()
        self._result            = "waiting"
        self._correct_at        = None
        self._timeout_at        = None
        self._frozen_fraction   = 1.0
        self._total            += 1
        self._target            = random_chord(self._qualities)
        self._prompt_started_at = time.time()

    def get_state(self) -> dict:
        if self._result == "waiting":
            elapsed   = time.time() - self._prompt_started_at
            time_frac = max(0.0, 1.0 - elapsed / self._time_limit)
        else:
            time_frac = self._frozen_fraction
        return {
            "type":             "chord_quiz",
            "target":           self._target,
            "target_name":      str(self._target) if self._target else "",
            "held_notes":       set(self._held),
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
