import random
import time
from midi.events import NoteEvent
from theory.chords import Chord, detect_inversion
from .base import Exercise

MAX_LIVES = 3
# Minimum time feedback stays up; the next chord also waits until every key is released
_CORRECT_HOLD  = 2.0
_FEEDBACK_HOLD = 1.0  # wrong / timeout
# Level indices 0-7 (the triads) require previous chords correct twice; 8+ only once
_PREV_REQ_THRESHOLD = 8

# Each phase lists its levels; each level is its new chords as (Chord, compact name).
# Compact names use standard jazz/pop notation (G7, Am, Cmaj7, etc.)
_PHASES: list[tuple[str, list[list[tuple[Chord, str]]]]] = [
    ("Major Triads", [
        [(Chord(0,'maj'),'C'),   (Chord(7,'maj'),'G'),    (Chord(5,'maj'),'F')],
        [(Chord(2,'maj'),'D'),   (Chord(9,'maj'),'A'),    (Chord(4,'maj'),'E')],
        [(Chord(10,'maj'),'Bb'), (Chord(3,'maj'),'Eb'),   (Chord(8,'maj'),'Ab')],
        [(Chord(11,'maj'),'B'),  (Chord(6,'maj'),'F#'),   (Chord(1,'maj'),'Db')],
    ]),
    ("Minor Triads", [
        [(Chord(9,'min'),'Am'),  (Chord(2,'min'),'Dm'),   (Chord(4,'min'),'Em')],
        [(Chord(11,'min'),'Bm'), (Chord(7,'min'),'Gm'),   (Chord(0,'min'),'Cm')],
        [(Chord(6,'min'),'F#m'), (Chord(1,'min'),'C#m'),  (Chord(8,'min'),'G#m')],
        [(Chord(5,'min'),'Fm'),  (Chord(10,'min'),'Bbm'), (Chord(3,'min'),'Ebm')],
    ]),
    ("Dominant 7ths", [
        [(Chord(7,'dom7'),'G7'),  (Chord(0,'dom7'),'C7'),   (Chord(5,'dom7'),'F7')],
        [(Chord(2,'dom7'),'D7'),  (Chord(9,'dom7'),'A7'),   (Chord(4,'dom7'),'E7')],
        [(Chord(10,'dom7'),'Bb7'),(Chord(3,'dom7'),'Eb7'),  (Chord(8,'dom7'),'Ab7')],
        [(Chord(11,'dom7'),'B7'), (Chord(6,'dom7'),'F#7'),  (Chord(1,'dom7'),'Db7')],
    ]),
    ("Major 7ths", [
        [(Chord(0,'maj7'),'Cmaj7'), (Chord(5,'maj7'),'Fmaj7'), (Chord(7,'maj7'),'Gmaj7')],
        [(Chord(2,'maj7'),'Dmaj7'), (Chord(9,'maj7'),'Amaj7'), (Chord(4,'maj7'),'Emaj7')],
        [(Chord(10,'maj7'),'Bbmaj7'),(Chord(3,'maj7'),'Ebmaj7'),(Chord(8,'maj7'),'Abmaj7')],
    ]),
    ("Minor 7ths", [
        [(Chord(9,'min7'),'Am7'),  (Chord(2,'min7'),'Dm7'),   (Chord(4,'min7'),'Em7')],
        [(Chord(11,'min7'),'Bm7'), (Chord(7,'min7'),'Gm7'),   (Chord(0,'min7'),'Cm7')],
        [(Chord(5,'min7'),'Fm7'),  (Chord(10,'min7'),'Bbm7'), (Chord(3,'min7'),'Ebm7')],
    ]),
    ("Sus4", [
        [(Chord(0,'sus4'),'Csus4'),(Chord(7,'sus4'),'Gsus4'),(Chord(2,'sus4'),'Dsus4')],
    ]),
    ("Sus2", [
        [(Chord(0,'sus2'),'Csus2'),(Chord(7,'sus2'),'Gsus2'),(Chord(2,'sus2'),'Dsus2')],
    ]),
    ("Diminished", [
        [(Chord(11,'dim'),'Bdim'), (Chord(4,'dim'),'Edim'),  (Chord(9,'dim'),'Adim')],
        [(Chord(2,'dim'),'Ddim'),  (Chord(7,'dim'),'Gdim'),  (Chord(0,'dim'),'Cdim')],
    ]),
    ("Augmented", [
        [(Chord(0,'aug'),'Caug'),  (Chord(2,'aug'),'Daug'),  (Chord(3,'aug'),'Ebaug')],
    ]),
]

_LEVEL_DATA: list[list[tuple[Chord, str]]] = [lvl for _, lvls in _PHASES for lvl in lvls]
LEVELS:      list[list[Chord]]             = [[c for c, _ in lvl] for lvl in _LEVEL_DATA]
LEVEL_PHASES: list[str]                    = [phase for phase, lvls in _PHASES for _ in lvls]

# Compact display names, keyed by Chord
CHORD_NAMES: dict[Chord, str] = {c: n for lvl in _LEVEL_DATA for c, n in lvl}

INVERSION_NAMES: list[str] = ["Root Position", "1st Inversion", "2nd Inversion"]
# Every level can be played with either hand. The hand isn't checked (MIDI can't
# tell which hand pressed a key) — the prompt just tells the player which to use.
HANDS: tuple[str, ...] = ("right", "left")
HAND_NAMES: dict[str, str] = {"right": "Right Hand", "left": "Left Hand"}
# Phases whose levels can be practised in a specific inversion
_INVERSION_PHASES = {"Major Triads", "Minor Triads"}
INVERSION_LEVELS: list[int] = [i for i, p in enumerate(LEVEL_PHASES) if p in _INVERSION_PHASES]


def levels_for_inversion(inversion: int) -> list[int]:
    """Level indices playable in the given inversion (all levels in root position)."""
    return list(range(len(LEVELS))) if inversion == 0 else INVERSION_LEVELS


def chord_note_names(chord: Chord) -> list[str]:
    """Chord tones from the root, spelled to match the compact name (C#m → C# E G#, not Db Fb Ab)."""
    name = CHORD_NAMES.get(chord)
    if not name:
        return chord.note_names()
    return chord.note_names(name[:2] if name[1:2] in ('#', 'b') else name[0])


def chord_display_name(chord: Chord) -> str:
    """Compact name (C, Am, G7). Inversions are deliberately not shown as slash
    chords (C/E) so the player has to work out the bass note themselves."""
    return CHORD_NAMES.get(chord, str(chord))


def timeout_for_level(level_idx: int) -> float:
    """15 s at level 0, decreases by 1 s every 3 levels, floor 8 s."""
    return max(8.0, 15.0 - (level_idx // 3))


def _build_required(level_idx: int) -> dict[Chord, int]:
    prev_req = 2 if level_idx < _PREV_REQ_THRESHOLD else 1
    req: dict[Chord, int] = {}
    for lvl in LEVELS[:level_idx]:
        for chord in lvl:
            req[chord] = prev_req
    for chord in LEVELS[level_idx]:
        req[chord] = 3
    return req


_FINISHED = ("level_complete", "game_over")


class ChordLevels(Exercise):
    def __init__(self, level_idx: int = 0, inversion: int = 0, hand: str = "right") -> None:
        if level_idx not in levels_for_inversion(inversion):
            raise ValueError(f"Level {level_idx + 1} does not support {INVERSION_NAMES[inversion]}")
        if hand not in HANDS:
            raise ValueError(f"Unknown hand: {hand!r}")
        self._level_idx  = level_idx
        self._inversion  = inversion
        self._hand       = hand
        self._pool:       list[Chord]      = [c for lvl in LEVELS[:level_idx + 1] for c in lvl]
        self._required:   dict[Chord, int] = _build_required(level_idx)
        self._time_limit: float            = timeout_for_level(level_idx)
        self._counts:     dict[Chord, int] = {}
        self._held:       set[int]         = set()
        self._target:     Chord | None     = None
        self._lives                        = MAX_LIVES
        self._reset_prompt()

    @property
    def level_idx(self) -> int:
        return self._level_idx

    @property
    def inversion(self) -> int:
        return self._inversion

    @property
    def hand(self) -> str:
        return self._hand

    @property
    def is_level_complete(self) -> bool:
        return self._result == "level_complete"

    def start(self) -> None:
        self._counts = {c: 0 for c in self._pool}
        self._lives  = MAX_LIVES
        self._target = None
        self._next_prompt()

    def handle_note_event(self, event: NoteEvent) -> None:
        if self._result in _FINISHED:
            return
        if event.is_on:
            self._held.add(event.pitch)
        else:
            self._held.discard(event.pitch)
        self._evaluate()

    def tick(self) -> None:
        if self._result in _FINISHED:
            return
        now = time.time()
        if self._hold_elapsed(now):
            if not self._held:
                self._next_prompt()
        elif self._result == "waiting" and now - self._prompt_started_at >= self._time_limit:
            self._do_timeout()

    def _hold_elapsed(self, now: float) -> bool:
        """True once the current feedback has been shown for its minimum time."""
        if self._correct_at is not None:
            return now - self._correct_at >= _CORRECT_HOLD
        if self._feedback_at is not None:
            return now - self._feedback_at >= _FEEDBACK_HOLD
        return False

    def _time_remaining(self) -> float:
        """Fraction of the time limit still left on the current prompt (1.0 → 0.0)."""
        return max(0.0, 1.0 - (time.time() - self._prompt_started_at) / self._time_limit)

    def _evaluate(self) -> None:
        if self._result in ("correct", *_FINISHED) or self._wrong_this_chord:
            return
        target_pcs = self._target.pitch_classes()
        played_pcs = frozenset(n % 12 for n in self._held)
        if played_pcs - target_pcs:
            # Wrong note pressed — lose life immediately
            self._lose_life("wrong")
        elif played_pcs != target_pcs:
            return
        elif detect_inversion(self._target, self._held) != self._inversion:
            # Right notes, but the wrong note is in the bass
            self._lose_life("wrong_inversion")
        else:
            self._counts[self._target] += 1
            self._frozen_fraction = self._time_remaining()
            if self._is_complete():
                self._result = "level_complete"
            else:
                self._result     = "correct"
                self._correct_at = time.time()

    def _lose_life(self, result: str) -> None:
        """Charge at most one life per chord; show `result` unless that was the last life."""
        self._frozen_fraction = self._time_remaining()
        if not self._wrong_this_chord:
            self._wrong_this_chord = True
            self._lives = max(0, self._lives - 1)
            if self._lives == 0:
                self._result = "game_over"
                return
        self._result      = result
        self._feedback_at = time.time()

    def _do_timeout(self) -> None:
        self._lose_life("timeout")

    def _reset_prompt(self) -> None:
        self._result            = "waiting"
        self._wrong_this_chord  = False
        self._correct_at:  float | None = None
        self._feedback_at: float | None = None
        self._frozen_fraction   = 1.0
        self._prompt_started_at = time.time()
        self._held.clear()

    def _next_prompt(self) -> None:
        self._reset_prompt()
        self._target = self._pick_chord()

    def _pick_chord(self) -> Chord:
        unmet = [c for c in self._pool if self._counts[c] < self._required[c]]
        pool  = unmet if unmet else self._pool
        # Avoid same chord back-to-back when alternatives exist
        if len(pool) > 1 and self._target in pool:
            pool = [c for c in pool if c != self._target]
        return random.choice(pool)

    def _is_complete(self) -> bool:
        return all(self._counts[c] >= self._required[c] for c in self._pool)

    def get_state(self) -> dict:
        time_frac     = self._time_remaining() if self._result == "waiting" else self._frozen_fraction
        total_correct = sum(min(self._counts.get(c, 0), self._required[c]) for c in self._pool)
        return {
            "type":           "chord_levels",
            "level_idx":      self._level_idx,
            "level_num":      self._level_idx + 1,
            "phase":          LEVEL_PHASES[self._level_idx],
            "inversion":      self._inversion,
            "inversion_name": INVERSION_NAMES[self._inversion],
            "hand":           self._hand,
            "hand_name":      HAND_NAMES[self._hand],
            "target":         self._target,
            "target_name":    chord_display_name(self._target) if self._target else "",
            "target_notes":   chord_note_names(self._target) if self._target else [],
            "held_notes":     set(self._held),
            "awaiting_release": bool(self._held) and self._hold_elapsed(time.time()),
            "result":         self._result,
            "lives":          self._lives,
            "max_lives":      MAX_LIVES,
            "time_fraction":  time_frac,
            "time_limit":     self._time_limit,
            "total_correct":  total_correct,
            "total_required": sum(self._required.values()),
            "level_complete": self._result == "level_complete",
            "game_over":      self._result == "game_over",
        }
