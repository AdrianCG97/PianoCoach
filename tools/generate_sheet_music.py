"""Generate sight-reading exercises as MIDI files for PianoBooster.

Usage (from the project root):
    python -m tools.generate_sheet_music                 # all levels, variant 0
    python -m tools.generate_sheet_music --variant 1     # a fresh set of melodies
    python -m tools.generate_sheet_music --levels 1 2

Melodies are random but musical: mostly steps, fewer skips, rare leaps
(followed by a step back), 4-bar phrases ending on long notes, and a final
tonic. In both-hands levels the melody lands on chord tones on strong beats so
it fits the left-hand harmony. The same (variant, level, file) always produces
the same file.

Right hand is written on MIDI channel 4 and left hand on channel 3, the
convention PianoBooster uses to recognise piano hands.
"""
import argparse
import random
import struct
from dataclasses import dataclass, field
from pathlib import Path

from theory.scales import SCALE_PATTERNS, Scale

TICKS_PER_QUARTER = 480
TICKS_PER_EIGHTH = TICKS_PER_QUARTER // 2
TARGET_SECONDS = 120
VELOCITY = 80

HAND_CHANNEL = {'rh': 3, 'lh': 2}           # 0-based → MIDI channels 4 and 3
HAND_TRACK_NAME = {'rh': 'Right Hand', 'lh': 'Left Hand'}

# name → (root pitch class, key-signature sharps(+)/flats(-))
KEYS = {'C': (0, 0), 'G': (7, 1), 'F': (5, -1), 'D': (2, 2), 'Bb': (10, -2)}
_MAJOR = SCALE_PATTERNS['major']

# Interval sizes in scale steps (0 = repeat … 7 = octave) and their weights.
_STEP_WEIGHTS = [1, 10, 5, 2, 1.5, 1, 0.5, 0.8]

# Rhythm patterns are bars in eighth-note units; negative values are rests.
# Each tier adds patterns to the previous one.
_RHYTHMS = {
    4: {
        1: [[8], [4, 4], [4, 2, 2], [2, 2, 4], [2, 2, 2, 2], [2, 4, 2]],
        2: [[6, 2], [2, 6]],
        3: [[2, -2, 4], [2, 2, -2, 2], [4, -2, 2], [-2, 2, 2, 2]],
        4: [[1, 1, 2, 4], [2, 1, 1, 2, 2], [1, 1, 1, 1, 4], [2, 2, 1, 1, 2]],
        5: [[3, 1, 4], [3, 1, 2, 2], [2, 3, 1, 2], [3, 1, 3, 1]],
    },
    3: {
        2: [[6], [4, 2], [2, 4], [2, 2, 2]],
        3: [[4, -2], [2, -2, 2], [-2, 2, 2]],
        4: [[1, 1, 2, 2], [2, 1, 1, 2], [1, 1, 4]],
        5: [[3, 1, 2], [2, 3, 1], [3, 1, 1, 1]],
    },
}
_CADENCES = {4: [[8], [4, 4], [2, 2, 4]], 3: [[6], [2, 4]]}

# Four-bar chord progressions as scale degrees (0 = I, 1 = ii, 3 = IV, 4 = V, 5 = vi).
_PROGRESSIONS = [[0, 3, 4, 0], [0, 5, 3, 4], [0, 1, 4, 0], [5, 3, 4, 0], [0, 3, 1, 4]]
_FINAL_PROGRESSIONS = [p for p in _PROGRESSIONS if p[-2:] == [4, 0]]

_STAFF_ONLY = {'rh': (64, 77), 'lh': (43, 57)}      # E4–F5 / G2–A3
_ONE_LEDGER = {'rh': (60, 81), 'lh': (40, 60)}      # C4–A5 / E2–C4
_WIDE = {'rh': (57, 84), 'lh': (36, 64)}            # A3–C6 / C2–E4
_MELODY_BASS = {'rh': (60, 81), 'lh': (43, 57)}     # C4–A5 over G2–A3
_MELODY_CHORDS = {'rh': (60, 84), 'lh': (45, 59)}   # C4–C6 over A2–B3


@dataclass(frozen=True)
class LevelSpec:
    description: str
    texture: str                # single | turns | intervals | bass | block | broken
    ranges: dict[str, tuple[int, int]]
    max_step: int               # largest melodic interval in scale steps
    bpm: int
    rhythm_tier: int            # which _RHYTHMS tiers are available
    files: list[tuple[str, str, int]]   # (hand: rh/lh/both, key, beats per bar)
    interval_prob: float = 0.0  # chance a long melody note becomes a two-note interval


LEVELS = {
    1: LevelSpec('One hand, single notes on the staff, steps and skips up to a 5th',
                 'single', _STAFF_ONLY, 4, 60, 1,
                 [('rh', 'C', 4), ('lh', 'C', 4), ('rh', 'C', 4), ('lh', 'C', 4)]),
    2: LevelSpec('One hand, one ledger line, leaps up to a 6th, dotted halves, 3/4',
                 'single', _ONE_LEDGER, 5, 66, 2,
                 [('rh', 'C', 4), ('lh', 'C', 3), ('rh', 'C', 3), ('lh', 'C', 4)]),
    3: LevelSpec('Both hands taking turns every 2 bars, single notes',
                 'turns', _ONE_LEDGER, 5, 66, 2,
                 [('both', 'C', 4), ('both', 'C', 3), ('both', 'C', 4)]),
    4: LevelSpec('One hand, wide range with ledger lines, octave leaps, rests, G and F major',
                 'single', _WIDE, 7, 72, 3,
                 [('rh', 'G', 4), ('lh', 'F', 3), ('rh', 'F', 3), ('lh', 'G', 4)]),
    5: LevelSpec('Hands together: right-hand melody over long left-hand bass notes',
                 'bass', _MELODY_BASS, 5, 60, 2,
                 [('both', 'C', 4), ('both', 'G', 3), ('both', 'F', 4)]),
    6: LevelSpec('One hand, two notes at once (3rds, 5ths, 6ths, octaves)',
                 'intervals', _ONE_LEDGER, 5, 66, 3,
                 [('rh', 'C', 4), ('lh', 'C', 4), ('rh', 'G', 3), ('lh', 'F', 3)], 0.4),
    7: LevelSpec('Hands together: melody with eighth notes over left-hand block chords',
                 'block', _MELODY_CHORDS, 7, 60, 4,
                 [('both', 'C', 4), ('both', 'G', 3), ('both', 'F', 4), ('both', 'G', 4)]),
    8: LevelSpec('Hands together: melody with intervals and dotted rhythms over broken '
                 'chords, D and Bb major',
                 'broken', _MELODY_CHORDS, 7, 66, 5,
                 [('both', 'D', 4), ('both', 'Bb', 3), ('both', 'D', 3), ('both', 'Bb', 4)], 0.2),
}


@dataclass(frozen=True)
class Note:
    start: int      # ticks
    length: int     # ticks
    pitch: int
    hand: str


@dataclass
class Exercise:
    level: int
    hand: str       # rh, lh or both
    key: str
    beats_per_bar: int
    bpm: int
    bars: int
    notes: list[Note] = field(default_factory=list)

    @property
    def hands(self) -> tuple[str, ...]:
        return ('rh', 'lh') if self.hand == 'both' else (self.hand,)

    @property
    def total_ticks(self) -> int:
        return self.bars * self.beats_per_bar * TICKS_PER_QUARTER

    @property
    def duration_seconds(self) -> float:
        return self.total_ticks / TICKS_PER_QUARTER * 60 / self.bpm

    def add(self, hand: str, notes: list[tuple[int, int, int]]) -> None:
        self.notes += [Note(start, length, pitch, hand) for start, length, pitch in notes]


def _bar_count(bpm: int, beats_per_bar: int) -> int:
    """Bars for roughly TARGET_SECONDS, rounded to whole 4-bar phrases."""
    bars = TARGET_SECONDS * bpm / 60 / beats_per_bar
    return max(4, round(bars / 4) * 4)


def _chord_pcs(root: int, degree: int) -> list[int]:
    """Pitch classes of the diatonic triad on `degree`, ordered root, 3rd, 5th."""
    return [(root + _MAJOR[(degree + k) % 7]) % 12 for k in (0, 2, 4)]


def _progression(rng: random.Random, bars: int) -> list[int]:
    chords: list[int] = []
    for phrase in range(bars // 4):
        last = phrase == bars // 4 - 1
        chords += rng.choice(_FINAL_PROGRESSIONS if last else _PROGRESSIONS)
    return chords


def _pick_rhythm(rng: random.Random, tier: int, beats: int) -> list[int]:
    # Patterns from the newest tier get double weight so they actually get practised.
    patterns, weights = [], []
    for t, pats in _RHYTHMS[beats].items():
        if t <= tier:
            patterns += pats
            weights += [2 if t == tier and tier > 1 else 1] * len(pats)
    return rng.choices(patterns, weights)[0]


def _next_index(rng: random.Random, notes: list[int], idx: int, last_step: int,
                target: int, max_step: int, allowed: list[int] | None) -> int:
    for _ in range(30):
        if abs(last_step) >= 3 and rng.random() < 0.75:
            step = -1 if last_step > 0 else 1           # recover from a leap
        else:
            size = rng.choices(range(max_step + 1), _STEP_WEIGHTS[:max_step + 1])[0]
            p_up = 0.7 if idx < target else 0.3 if idx > target else 0.5
            step = size if rng.random() < p_up else -size
        new = idx + step
        if not 0 <= new < len(notes):
            new = idx - step
        if not 0 <= new < len(notes):
            continue
        if abs(notes[new] - notes[idx]) == 6:            # avoid tritone leaps
            continue
        if allowed is not None and notes[new] % 12 not in allowed:
            continue
        return new
    if allowed is None:
        return idx
    return min((i for i, n in enumerate(notes) if n % 12 in allowed), key=lambda i: abs(i - idx))


def _melody(rng: random.Random, spec: LevelSpec, scale_notes: list[int], root: int,
            beats: int, bars: int, chords: list[int] | None = None,
            plays=lambda bar: True, phrase_len: int = 4) -> list[tuple[int, int, int]]:
    """Single-note line; `plays(bar)` False leaves the bar silent (for turn-taking)."""
    bar_ticks = beats * TICKS_PER_QUARTER
    tonic_idxs = [i for i, n in enumerate(scale_notes) if n % 12 == root]
    middle = (scale_notes[0] + scale_notes[-1]) / 2
    starts = [i for i, n in enumerate(scale_notes) if n % 12 in _chord_pcs(root, 0)]
    idx = min(starts, key=lambda i: abs(scale_notes[i] - middle))
    last_bar = max(b for b in range(bars) if plays(b))
    last_step, target, first = 0, idx, True
    out = []

    for bar in range(bars):
        if bar % 4 == 0:
            target = rng.randrange(len(scale_notes))     # wander across the range
        if not plays(bar):
            continue
        if bar == last_bar:
            rhythm = [beats * 2]
        elif bar % phrase_len == phrase_len - 1:
            rhythm = rng.choice(_CADENCES[beats])
        else:
            rhythm = _pick_rhythm(rng, spec.rhythm_tier, beats)

        pos = 0                                           # eighths into the bar
        for i, units in enumerate(rhythm):
            if units > 0:
                if bar == last_bar and i == len(rhythm) - 1:
                    new = min(tonic_idxs, key=lambda t: abs(t - idx))
                elif first:
                    new = idx
                else:
                    strong = pos == 0 or (beats == 4 and pos == 4)
                    allowed = _chord_pcs(root, chords[bar]) if chords and strong else None
                    new = _next_index(rng, scale_notes, idx, last_step, target,
                                      spec.max_step, allowed)
                last_step, idx, first = new - idx, new, False
                out.append((bar * bar_ticks + pos * TICKS_PER_EIGHTH,
                            units * TICKS_PER_EIGHTH, scale_notes[idx]))
            pos += abs(units)
    return out


def _add_intervals(rng: random.Random, notes: list[tuple[int, int, int]],
                   scale_notes: list[int], hand: str, prob: float) -> list[tuple[int, int, int]]:
    """Turn some quarter-or-longer notes into two-note intervals.

    Right hand adds a 3rd, 6th or octave below the melody; left hand adds a 3rd,
    5th or octave above, so the melody stays the outer voice.
    """
    steps = (-2, -2, -5, -7) if hand == 'rh' else (2, 4, 4, 7)
    extra = []
    for start, length, pitch in notes:
        if length < TICKS_PER_QUARTER or rng.random() >= prob:
            continue
        j = scale_notes.index(pitch) + rng.choice(steps)
        if 0 <= j < len(scale_notes) and abs(scale_notes[j] - pitch) != 6:
            extra.append((start, length, scale_notes[j]))
    return notes + extra


def _voicings(pcs: list[int], low: int, high: int) -> list[list[int]]:
    """All close-position triads (any inversion) of `pcs` within [low, high]."""
    out = []
    for bass in range(low, high + 1):
        if bass % 12 not in pcs:
            continue
        i = pcs.index(bass % 12)
        chord = [bass]
        for k in (1, 2):
            n = chord[-1] + 1
            while n % 12 != pcs[(i + k) % 3]:
                n += 1
            chord.append(n)
        if chord[-1] <= high:
            out.append(chord)
    return out


def _accompaniment(rng: random.Random, texture: str, root: int, chords: list[int],
                   beats: int, low: int, high: int) -> list[tuple[int, int, int]]:
    """Left-hand part: bass notes, block chords or broken chords, one chord per bar."""
    q = TICKS_PER_QUARTER
    bar_ticks = beats * q
    prev = [(low + high) // 2] * 3
    out = []

    for bar, degree in enumerate(chords):
        tick = bar * bar_ticks
        last = bar == len(chords) - 1
        pcs = _chord_pcs(root, degree)
        split = beats == 4 and not last and rng.random() < 0.4   # two half notes

        if texture == 'bass':
            r = min((n for n in range(low, high + 1) if n % 12 == pcs[0]),
                    key=lambda n: abs(n - prev[0]))
            prev = [r] * 3
            if split:
                fifth = min((n for n in range(low, high + 1) if n % 12 == pcs[2]),
                            key=lambda n: abs(n - r))
                out += [(tick, 2 * q, r), (tick + 2 * q, 2 * q, fifth)]
            else:
                out.append((tick, bar_ticks, r))
            continue

        voicing = min(_voicings(pcs, low, high),
                      key=lambda v: sum(abs(a - b) for a, b in zip(v, prev)))
        prev = voicing
        if texture == 'broken' and not last:
            order = [0, 1, 2, 1] if beats == 4 else [0, 1, 2]
            out += [(tick + i * q, q, voicing[v]) for i, v in enumerate(order)]
        elif split:
            out += [(tick + t, 2 * q, n) for t in (0, 2 * q) for n in voicing]
        else:
            out += [(tick, bar_ticks, n) for n in voicing]
    return out


def generate_exercise(level: int, index: int, variant: int = 0) -> Exercise:
    spec = LEVELS[level]
    hand, key, beats = spec.files[index]
    rng = random.Random(f"{variant}-{level}-{index}")
    root, _ = KEYS[key]
    bars = _bar_count(spec.bpm, beats)
    ex = Exercise(level, hand, key, beats, spec.bpm, bars)
    scale = Scale(root, 'major')

    def scale_notes(h: str) -> list[int]:
        return scale.notes_in_range(*spec.ranges[h])

    if spec.texture in ('single', 'intervals'):
        melody = _melody(rng, spec, scale_notes(hand), root, beats, bars)
        if spec.interval_prob:
            melody = _add_intervals(rng, melody, scale_notes(hand), hand, spec.interval_prob)
        ex.add(hand, melody)
    elif spec.texture == 'turns':
        for h, turn in (('rh', 0), ('lh', 1)):
            ex.add(h, _melody(rng, spec, scale_notes(h), root, beats, bars,
                              plays=lambda bar, turn=turn: (bar // 2) % 2 == turn,
                              phrase_len=2))
    else:
        chords = _progression(rng, bars)
        melody = _melody(rng, spec, scale_notes('rh'), root, beats, bars, chords=chords)
        if spec.interval_prob:
            melody = _add_intervals(rng, melody, scale_notes('rh'), 'rh', spec.interval_prob)
        ex.add('rh', melody)
        ex.add('lh', _accompaniment(rng, spec.texture, root, chords, beats, *spec.ranges['lh']))
    return ex


# ── MIDI writing ─────────────────────────────────────────────────────────────

def _vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def _meta(kind: int, data: bytes) -> bytes:
    return bytes([0xFF, kind]) + _vlq(len(data)) + data


def _track(events: list[tuple[int, int, bytes]], end_tick: int) -> bytes:
    """events: (tick, sort_order, raw_bytes); note-offs sort before note-ons."""
    body, now = b'', 0
    for tick, _, raw in sorted(events, key=lambda e: (e[0], e[1])):
        body += _vlq(tick - now) + raw
        now = tick
    body += _vlq(max(0, end_tick - now)) + _meta(0x2F, b'')
    return b'MTrk' + struct.pack('>I', len(body)) + body


def to_midi_bytes(ex: Exercise) -> bytes:
    _, sharps = KEYS[ex.key]
    tempo = round(60_000_000 / ex.bpm)
    tracks = [_track([
        (0, 0, _meta(0x03, f"Level {ex.level}".encode())),
        (0, 0, _meta(0x51, tempo.to_bytes(3, 'big'))),
        (0, 0, _meta(0x58, bytes([ex.beats_per_bar, 2, 24, 8]))),
        (0, 0, _meta(0x59, struct.pack('>bB', sharps, 0))),
    ], ex.total_ticks)]

    for hand in ex.hands:
        ch = HAND_CHANNEL[hand]
        events = [
            (0, 0, _meta(0x03, HAND_TRACK_NAME[hand].encode())),
            (0, 0, bytes([0xC0 | ch, 0])),                # Acoustic Grand Piano
        ]
        for n in ex.notes:
            if n.hand == hand:
                events.append((n.start, 2, bytes([0x90 | ch, n.pitch, VELOCITY])))
                events.append((n.start + n.length, 1, bytes([0x80 | ch, n.pitch, 0])))
        tracks.append(_track(events, ex.total_ticks))

    header = b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks), TICKS_PER_QUARTER)
    return header + b''.join(tracks)


def exercise_filename(ex: Exercise, index: int) -> str:
    return f"L{ex.level}_{index + 1:02d}_{ex.hand}_{ex.key}_major_{ex.beats_per_bar}-4.mid"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--out', type=Path, default=Path('sheet_music'))
    parser.add_argument('--levels', type=int, nargs='+', default=list(LEVELS))
    parser.add_argument('--variant', type=int, default=0, help='change for new melodies')
    args = parser.parse_args()

    for level in args.levels:
        spec = LEVELS[level]
        folder = args.out / f"level{level}"
        folder.mkdir(parents=True, exist_ok=True)
        print(f"Level {level}: {spec.description}")
        for i in range(len(spec.files)):
            ex = generate_exercise(level, i, args.variant)
            path = folder / exercise_filename(ex, i)
            path.write_bytes(to_midi_bytes(ex))
            print(f"  {path}  ({ex.bars} bars, {ex.duration_seconds:.0f}s, {ex.bpm} BPM)")


if __name__ == '__main__':
    main()
