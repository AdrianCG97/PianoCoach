"""Sight-reading levels and the passages they generate.

Drill levels show random notes from a small set (to build instant recognition),
all quarter notes in 4/4. Melody levels use the musical generator in
theory/melody.py, with real rhythms.
"""
import random
from dataclasses import dataclass

from theory.melody import KEYS, MELODY_LEVELS, TICKS_PER_QUARTER, Note, Passage, generate_passage
from theory.scales import Scale
from theory.staff import spell

DRILL_BARS   = 6     # 24 quarter notes
MELODY_BARS  = 8     # two 4-bar phrases
_INTERVALS   = (2, 3, 4, 5, 7)   # 3rd, 4th, 5th, 6th, octave (in scale steps)


@dataclass(frozen=True)
class SightLevel:
    name: str
    kind: str = "drill"                    # drill | melody
    rh: tuple[int, int] | None = None      # MIDI range for the right hand (treble staff)
    lh: tuple[int, int] | None = None      # … left hand (bass staff); None = hand not used
    letters: str | None = None             # only these note letters (e.g. "FACE")
    keys: tuple[str, ...] = ("C",)         # one is picked per passage
    chord: int = 1                         # notes per step: 1 single, 2 interval, 3 triad
    chromatic: float = 0.0                 # chance a note is a black key outside the key
    melody: int = 0                        # MELODY_LEVELS number, for melody levels

    @property
    def hands(self) -> tuple[str, ...]:
        if self.kind == "melody":
            used = {h for hand, _, _ in MELODY_LEVELS[self.melody].files
                    for h in (("rh", "lh") if hand == "both" else (hand,))}
            return tuple(h for h in ("rh", "lh") if h in used)
        return tuple(h for h, r in (("rh", self.rh), ("lh", self.lh)) if r)


_TREBLE_STAFF, _BASS_STAFF   = (64, 77), (43, 57)   # E4–F5, G2–A3
_TREBLE_LEDGER, _BASS_LEDGER = (57, 84), (36, 64)   # A3–C6, C2–E4
_TREBLE_CHORDS, _BASS_CHORDS = (60, 81), (40, 60)   # C4–A5, E2–C4

_PHASES: list[tuple[str, list[SightLevel]]] = [
    ("Treble Notes", [
        SightLevel("Middle C to G",    rh=(60, 67)),
        SightLevel("Spaces: F A C E",  rh=_TREBLE_STAFF, letters="FACE"),
        SightLevel("Lines: E G B D F", rh=_TREBLE_STAFF, letters="EGBDF"),
        SightLevel("The whole staff",  rh=_TREBLE_STAFF),
        SightLevel("Ledger lines",     rh=_TREBLE_LEDGER),
    ]),
    ("Bass Notes", [
        SightLevel("C to G below middle C", lh=(48, 55)),
        SightLevel("Spaces: A C E G",       lh=_BASS_STAFF, letters="ACEG"),
        SightLevel("Lines: G B D F A",      lh=_BASS_STAFF, letters="GBDFA"),
        SightLevel("The whole staff",       lh=_BASS_STAFF),
        SightLevel("Ledger lines",          lh=_BASS_LEDGER),
    ]),
    ("Both Clefs", [
        SightLevel("Either staff",               rh=_TREBLE_STAFF,  lh=_BASS_STAFF),
        SightLevel("Either staff, ledger lines", rh=_TREBLE_LEDGER, lh=_BASS_LEDGER),
    ]),
    ("Sharps & Flats", [
        SightLevel("Treble sharps and flats", rh=_TREBLE_STAFF, chromatic=0.4),
        SightLevel("Bass sharps and flats",   lh=_BASS_STAFF,   chromatic=0.4),
        SightLevel("Key signatures: G F D Bb", rh=_TREBLE_STAFF, lh=_BASS_STAFF,
                   keys=("G", "F", "D", "Bb")),
    ]),
    ("Intervals & Chords", [
        SightLevel("Two notes at once", rh=_TREBLE_CHORDS, lh=_BASS_CHORDS, chord=2),
        SightLevel("Triads",            rh=_TREBLE_CHORDS, lh=_BASS_CHORDS, chord=3),
    ]),
    ("Melodies", [
        SightLevel("One hand",              kind="melody", melody=1),
        SightLevel("3/4 and ledger lines",  kind="melody", melody=2),
        SightLevel("Hands take turns",      kind="melody", melody=3),
        SightLevel("Rests, G and F major",  kind="melody", melody=4),
        SightLevel("Melody over bass",      kind="melody", melody=5),
        SightLevel("Two notes at once",     kind="melody", melody=6),
        SightLevel("Melody over chords",    kind="melody", melody=7),
        SightLevel("Broken chords, D and Bb", kind="melody", melody=8),
    ]),
]

LEVELS:       list[SightLevel] = [lvl for _, lvls in _PHASES for lvl in lvls]
LEVEL_PHASES: list[str]        = [phase for phase, lvls in _PHASES for _ in lvls]


def level_hands_label(level: SightLevel) -> str:
    hands = level.hands
    if len(hands) == 2:
        return "Both hands"
    return "Right hand" if hands == ("rh",) else "Left hand"


def build_passage(level_idx: int, rng: random.Random | None = None,
                  weights: dict[int, float] | None = None) -> Passage:
    """A fresh passage for a level. `weights` (MIDI pitch → weight, default 1)
    makes drills show notes the player tends to miss more often."""
    rng = rng or random.Random()
    level = LEVELS[level_idx]
    if level.kind == "melody":
        spec = MELODY_LEVELS[level.melody]
        index = rng.randrange(len(spec.files))
        return generate_passage(level.melody, index, variant=rng.randrange(1_000_000),
                                bars=MELODY_BARS)
    return _drill(level_idx, level, rng, weights or {})


def _pool(level: SightLevel, key: str, hand: str) -> list[int]:
    low, high = level.rh if hand == "rh" else level.lh
    root, fifths = KEYS[key]
    notes = Scale(root, "major").notes_in_range(low, high)
    if level.letters:
        notes = [n for n in notes if spell(n, fifths).letter in level.letters]
    return notes


def _drill(level_idx: int, level: SightLevel, rng: random.Random,
           weights: dict[int, float]) -> Passage:
    key   = rng.choice(level.keys)
    hands = level.hands
    passage = Passage(level_idx, hands[0] if len(hands) == 1 else "both",
                      key, 4, 60, DRILL_BARS)
    pools = {h: _pool(level, key, h) for h in hands}
    last: tuple[int, ...] = ()
    for i in range(DRILL_BARS * 4):
        hand = rng.choice(hands)
        for _ in range(20):          # avoid playing the same thing twice in a row
            notes = _pick(level, pools[hand], hand, rng, weights)
            if tuple(p for p, _ in notes) != last:
                break
        last = tuple(p for p, _ in notes)
        passage.notes += [Note(i * TICKS_PER_QUARTER, TICKS_PER_QUARTER, p, hand, flat)
                          for p, flat in notes]
    return passage


def _pick(level: SightLevel, pool: list[int], hand: str, rng: random.Random,
          weights: dict[int, float]) -> list[tuple[int, bool | None]]:
    """One step's notes as (pitch, spell-as-flat)."""
    if level.chord > 1:
        spans = [k for k in _INTERVALS if k < len(pool)] if level.chord == 2 else [4]
        span = rng.choice(spans)
        low = rng.randrange(len(pool) - span)
        offsets = (0, span) if level.chord == 2 else (0, 2, 4)
        return [(pool[low + k], None) for k in offsets]
    pitch = rng.choices(pool, [weights.get(p, 1.0) for p in pool])[0]
    if level.chromatic and rng.random() < level.chromatic:
        # Raise or lower to a neighbouring black key, spelled as a sharp or flat to match
        up = rng.random() < 0.5
        black = pitch + (1 if up else -1)
        if black % 12 in (1, 3, 6, 8, 10):
            return [(black, not up)]
    return [(pitch, None)]


def level_range_label(level: SightLevel) -> str:
    """What a level covers, e.g. "Treble E4–F5" (for the level-select cards)."""
    if level.kind == "melody":
        return MELODY_LEVELS[level.melody].description
    parts = []
    for hand, rng_ in (("rh", level.rh), ("lh", level.lh)):
        if rng_:
            low, high = (f"{spell(n).name}{spell(n).octave}" for n in rng_)
            parts.append(f"{'Treble' if hand == 'rh' else 'Bass'} {low}–{high}")
    return "  ·  ".join(parts)
