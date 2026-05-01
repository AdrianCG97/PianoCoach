_SHARP_NAMES = ('C', 'C#', 'D', 'D#', 'E', 'F', 'F#', 'G', 'G#', 'A', 'A#', 'B')
_FLAT_NAMES  = ('C', 'Db', 'D', 'Eb', 'E', 'F', 'Gb', 'G', 'Ab', 'A', 'Bb', 'B')

# Accepts both sharp and flat spellings (e.g. 'C#' and 'Db' both map to 1)
_NAME_TO_PC: dict[str, int] = {}
for _pc, (_sharp, _flat) in enumerate(zip(_SHARP_NAMES, _FLAT_NAMES)):
    _NAME_TO_PC[_sharp] = _pc
    _NAME_TO_PC[_flat] = _pc


def midi_to_pitch_class(midi: int) -> int:
    return midi % 12


def midi_to_note(midi: int, prefer_flats: bool = False) -> str:
    """Return note name with octave, e.g. midi 60 → 'C4'."""
    names = _FLAT_NAMES if prefer_flats else _SHARP_NAMES
    octave = (midi // 12) - 1
    return f"{names[midi % 12]}{octave}"


def pitch_class_to_name(pc: int, prefer_flats: bool = False) -> str:
    return (_FLAT_NAMES if prefer_flats else _SHARP_NAMES)[pc]


def name_to_pitch_class(name: str) -> int:
    """Accept names like 'C', 'C#', 'Db' (case-insensitive)."""
    normalized = name.strip().capitalize()
    if normalized not in _NAME_TO_PC:
        raise ValueError(f"Unknown note name: {name!r}")
    return _NAME_TO_PC[normalized]
