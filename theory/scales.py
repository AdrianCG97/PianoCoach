import random
from dataclasses import dataclass
from .notes import pitch_class_to_name

SCALE_PATTERNS: dict[str, list[int]] = {
    'major':            [0, 2, 4,  5, 7, 9, 11],
    'natural_minor':    [0, 2, 3,  5, 7, 8, 10],
    'harmonic_minor':   [0, 2, 3,  5, 7, 8, 11],
    'melodic_minor':    [0, 2, 3,  5, 7, 9, 11],
    'pentatonic_major': [0, 2, 4,  7, 9],
    'pentatonic_minor': [0, 3, 5,  7, 10],
    'blues':            [0, 3, 5,  6, 7, 10],
    'dorian':           [0, 2, 3,  5, 7, 9, 10],
    'phrygian':         [0, 1, 3,  5, 7, 8, 10],
    'lydian':           [0, 2, 4,  6, 7, 9, 11],
    'mixolydian':       [0, 2, 4,  5, 7, 9, 10],
    'locrian':          [0, 1, 3,  5, 6, 8, 10],
}

SCALE_DISPLAY: dict[str, str] = {
    'major':            'Major',
    'natural_minor':    'Natural Minor',
    'harmonic_minor':   'Harmonic Minor',
    'melodic_minor':    'Melodic Minor',
    'pentatonic_major': 'Major Pentatonic',
    'pentatonic_minor': 'Minor Pentatonic',
    'blues':            'Blues',
    'dorian':           'Dorian',
    'phrygian':         'Phrygian',
    'lydian':           'Lydian',
    'mixolydian':       'Mixolydian',
    'locrian':          'Locrian',
}


@dataclass(frozen=True)
class Scale:
    root: int   # pitch class 0-11
    name: str   # key in SCALE_PATTERNS

    def __str__(self) -> str:
        return f"{pitch_class_to_name(self.root)} {SCALE_DISPLAY[self.name]}"

    def notes_in_range(self, low_midi: int = 21, high_midi: int = 108) -> list[int]:
        """Return ascending MIDI numbers for this scale within [low_midi, high_midi]."""
        intervals = SCALE_PATTERNS[self.name]
        notes: list[int] = []
        for octave in range(-1, 10):
            root_midi = (octave + 1) * 12 + self.root
            for interval in intervals:
                midi = root_midi + interval
                if low_midi <= midi <= high_midi:
                    notes.append(midi)
        return sorted(set(notes))


def random_scale(scale_types: list[str] | None = None) -> Scale:
    pool = scale_types if scale_types is not None else list(SCALE_PATTERNS)
    return Scale(root=random.randint(0, 11), name=random.choice(pool))
