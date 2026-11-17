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

# Roots that conventionally use flat spellings (Db, Eb, Ab, Bb)
_PREFER_FLAT_ROOT: set[int] = {1, 3, 8, 10}

# The 7 natural letters in ascending pitch order from C
_LETTERS   = ['C', 'D', 'E', 'F', 'G', 'A', 'B']
_LETTER_PC = [ 0,   2,   4,   5,   7,   9,  11]   # semitones from C for each letter

# Letter offset from the root for each chord interval, so thirds land on the
# 3rd letter, fifths on the 5th, etc. (6 = b5 and 9 = bb7 in the chords above).
_INTERVAL_STEP: dict[int, int] = {
    0: 0, 2: 1, 3: 2, 4: 2, 5: 3, 6: 4, 7: 4, 8: 4, 9: 6, 10: 6, 11: 6,
}


def _spell_note(letter_idx: int, target_pc: int) -> str:
    """Spell target_pc using the given letter (0=C..6=B), adding accidentals as needed."""
    letter = _LETTERS[letter_idx % 7]
    diff   = (target_pc - _LETTER_PC[letter_idx % 7]) % 12
    if diff > 6:
        diff -= 12
    return letter + ('#' * diff if diff > 0 else 'b' * -diff)


# Reverse lookup: frozenset of intervals → quality
_INTERVAL_TO_QUALITY: dict[frozenset[int], str] = {
    frozenset(intervals): quality
    for quality, intervals in CHORD_PATTERNS.items()
}


@dataclass(frozen=True)
class Chord:
    root: int    # pitch class 0-11
    quality: str # key in CHORD_PATTERNS

    def root_name(self) -> str:
        return pitch_class_to_name(self.root, prefer_flats=(self.root in _PREFER_FLAT_ROOT))

    def __str__(self) -> str:
        return f"{self.root_name()} {CHORD_DISPLAY[self.quality]}"

    def pitch_classes(self) -> frozenset[int]:
        return frozenset((self.root + i) % 12 for i in CHORD_PATTERNS[self.quality])

    def bass_pitch_class(self, inversion: int) -> int:
        """Pitch class that must be lowest for the given inversion (0 = root position)."""
        return (self.root + CHORD_PATTERNS[self.quality][inversion]) % 12

    def note_names(self, root_name: str | None = None) -> list[str]:
        """Return note names in order from root, spelled with correct letter names.
        root_name (e.g. 'C#') overrides the default root spelling (which would give 'Db')."""
        root_letter = _LETTERS.index((root_name or self.root_name())[0])
        return [
            _spell_note(root_letter + _INTERVAL_STEP[interval], (self.root + interval) % 12)
            for interval in CHORD_PATTERNS[self.quality]
        ]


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


def detect_inversion(chord: Chord, midi_notes: set[int]) -> int | None:
    """Return which inversion of chord is played (by lowest note), or None if it's not the chord."""
    if not midi_notes or frozenset(n % 12 for n in midi_notes) != chord.pitch_classes():
        return None
    bass = min(midi_notes) % 12
    return next(i for i in range(len(CHORD_PATTERNS[chord.quality]))
                if chord.bass_pitch_class(i) == bass)


def random_chord(qualities: list[str] | None = None) -> Chord:
    pool = qualities if qualities is not None else list(CHORD_PATTERNS)
    return Chord(root=random.randint(0, 11), quality=random.choice(pool))
