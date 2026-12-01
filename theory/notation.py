"""Rhythm and timing for reading a Passage: steps to play, note values and rests."""
from dataclasses import dataclass

from .melody import TICKS_PER_EIGHTH, Note, Passage

HAND_CLEF = {"rh": "treble", "lh": "bass"}


@dataclass(frozen=True)
class Step:
    """Everything that starts at one moment (both hands) — what the player must
    press together before the music moves on."""
    tick: int
    notes: tuple[Note, ...]

    @property
    def pitches(self) -> frozenset[int]:
        return frozenset(n.pitch for n in self.notes)


def steps(passage: Passage) -> list[Step]:
    by_tick: dict[int, list[Note]] = {}
    for n in passage.notes:
        by_tick.setdefault(n.start, []).append(n)
    return [Step(t, tuple(sorted(by_tick[t], key=lambda n: (n.hand, n.pitch))))
            for t in sorted(by_tick)]


# Length in eighths → (value, dotted). Values: whole, half, quarter, eighth.
_VALUES = {8: ("whole", False), 6: ("half", True), 4: ("half", False),
           3: ("quarter", True), 2: ("quarter", False), 1: ("eighth", False)}


def note_value(length: int) -> tuple[str, bool]:
    """Written value of a note `length` ticks long, as (value, dotted)."""
    return _VALUES.get(length // TICKS_PER_EIGHTH, ("quarter", False))


@dataclass(frozen=True)
class Rest:
    tick: int
    hand: str
    value: str      # whole (also used for any whole-bar rest), half, quarter, eighth


def rests(passage: Passage) -> list[Rest]:
    """Rests filling the silences in each hand that has notes. A silent whole bar
    gets a whole rest (in any time signature); other gaps are split on the beat."""
    bar = passage.beats_per_bar * 2 * TICKS_PER_EIGHTH
    out: list[Rest] = []
    for hand in passage.hands:
        sounding = sorted((n.start, n.start + n.length) for n in passage.notes if n.hand == hand)
        if not sounding:
            continue
        gaps, pos = [], 0
        for start, end in sounding:
            if start > pos:
                gaps.append((pos, start))
            pos = max(pos, end)
        if pos < passage.total_ticks:
            gaps.append((pos, passage.total_ticks))
        for start, end in gaps:
            out += _fill_gap(start, end, bar, hand)
    return sorted(out, key=lambda r: (r.tick, r.hand))


def _fill_gap(start: int, end: int, bar: int, hand: str) -> list[Rest]:
    e = TICKS_PER_EIGHTH
    sizes = [("half", 4 * e), ("quarter", 2 * e), ("eighth", e)]
    out, t = [], start
    while t < end:
        bar_end = (t // bar + 1) * bar
        if t % bar == 0 and end >= bar_end:
            out.append(Rest(t, hand, "whole"))
            t = bar_end
            continue
        for value, size in sizes:
            # A rest must fit before the gap and the bar end, and start on its own beat
            if t + size <= min(end, bar_end) and (t % bar) % size == 0:
                out.append(Rest(t, hand, value))
                t += size
                break
        else:
            t += e   # shorter than an eighth — can't happen with generated rhythms
    return out
