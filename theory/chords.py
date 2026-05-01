import random
from dataclasses import dataclass
from .notes import pitch_class_to_name

# Interval sets relative to root (ascending within one octave)
CHORD_PATTERNS: dict[str, list[int]] = {
    'maj':     [0, 4, 7],
    'min':     [0, 3, 7],
    'dim':     [0, 3, 6],
    'aug':     [0, 4, 8],
    'sus2':    [0, 2, 7],
    'sus4':    [0, 5, 7],
    'maj7':    [0, 4, 7, 11],
    'min7':    [0, 3, 7, 10],
    'dom7':    [0, 4, 7, 10],
    'dim7':    [0, 3, 6,  9],
    'hdim7':   [0, 3, 6, 10],   # half-diminished (m7b5)
    'minmaj7': [0, 3, 7, 11],
    'augmaj7': [0, 4, 8, 11],
}

CHORD_DISPLAY: dict[str, str] = {
    'maj':     'Major',
    'min':     'Minor',
    'dim':     'Diminished',
    'aug':     'Augmented',
    'sus2':    'Sus2',
    'sus4':    'Sus4',
    'maj7':    'Major 7th',
    'min7':    'Minor 7th',
    'dom7':    'Dominant 7th',
    'dim7':    'Diminished 7th',
    'hdim7':   'Half-Diminished 7th',
    'minmaj7': 'Minor-Major 7th',
    'augmaj7': 'Augmented Major 7th',
}

# Reverse lookup: frozenset of intervals → quality
_INTERVAL_TO_QUALITY: dict[frozenset[int], str] = {
    frozenset(intervals): quality
    for quality, intervals in CHORD_PATTERNS.items()
}


@dataclass(frozen=True)
class Chord:
    root: int    # pitch class 0-11
    quality: str # key in CHORD_PATTERNS

    def __str__(self) -> str:
        return f"{pitch_class_to_name(self.root)} {CHORD_DISPLAY[self.quality]}"

    def pitch_classes(self) -> frozenset[int]:
        return frozenset((self.root + i) % 12 for i in CHORD_PATTERNS[self.quality])


def detect_chords(midi_notes: set[int]) -> list[Chord]:
    """Return every chord that matches the played notes (ignoring octave/inversion)."""
    if not midi_notes:
        return []
    pcs = frozenset(n % 12 for n in midi_notes)
    results: list[Chord] = []
    for root in range(12):
        normalized = frozenset((pc - root) % 12 for pc in pcs)
        if normalized in _INTERVAL_TO_QUALITY:
            results.append(Chord(root=root, quality=_INTERVAL_TO_QUALITY[normalized]))
    return results


def random_chord(qualities: list[str] | None = None) -> Chord:
    pool = qualities if qualities is not None else list(CHORD_PATTERNS)
    return Chord(root=random.randint(0, 11), quality=random.choice(pool))
