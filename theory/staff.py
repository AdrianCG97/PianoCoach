"""Where notes go on the staff: spelling, staff positions and accidentals.

Key signatures are given as `fifths`: sharps (+) or flats (-), e.g. G major = 1,
F major = -1. A staff position ("step") counts diatonic letters: octave * 7 +
letter index, so C4 (middle C) = 28 and each line or space is one step.
"""
from collections.abc import Sequence
from dataclasses import dataclass

LETTERS     = "CDEFGAB"
_LETTER_PCS = (0, 2, 4, 5, 7, 9, 11)
SHARP_ORDER = "FCGDAEB"   # order sharps are added to key signatures
FLAT_ORDER  = "BEADGCF"

# Middle line of each staff: B4 on treble, D3 on bass
TREBLE_MIDDLE = 4 * 7 + LETTERS.index("B")   # 34
BASS_MIDDLE   = 3 * 7 + LETTERS.index("D")   # 22
CLEF_MIDDLE   = {"treble": TREBLE_MIDDLE, "bass": BASS_MIDDLE}

# Key-signature symbol positions (staff steps), in drawing order — the usual
# zig-zag that keeps every sharp/flat on the staff
_SIG_STEPS = {
    ("treble", 1):  [38, 35, 39, 36, 33, 37, 34],   # F5 C5 G5 D5 A4 E5 B4
    ("treble", -1): [34, 37, 33, 36, 32, 35, 31],   # B4 E5 A4 D5 G4 C5 F4
    ("bass", 1):    [24, 21, 25, 22, 19, 23, 20],   # F3 C3 G3 D3 A2 E3 B2
    ("bass", -1):   [20, 23, 19, 22, 18, 21, 17],   # B2 E3 A2 D3 G2 C3 F2
}


def key_alters(fifths: int) -> dict[str, int]:
    """Letter → alteration the key signature applies (+1 sharp, -1 flat, 0 natural)."""
    alters = dict.fromkeys(LETTERS, 0)
    if fifths > 0:
        for letter in SHARP_ORDER[:fifths]:
            alters[letter] = 1
    else:
        for letter in FLAT_ORDER[:-fifths]:
            alters[letter] = -1
    return alters


def key_signature_steps(fifths: int, clef: str) -> list[int]:
    """Staff steps of the key signature's sharps or flats, in drawing order."""
    if fifths == 0:
        return []
    return _SIG_STEPS[(clef, 1 if fifths > 0 else -1)][:abs(fifths)]


@dataclass(frozen=True)
class Spelled:
    letter: str     # C … B
    alter: int      # -1 flat, 0 natural, +1 sharp
    octave: int     # scientific octave of the letter (B#3 is C4's pitch but octave 3)

    @property
    def step(self) -> int:
        return self.octave * 7 + LETTERS.index(self.letter)

    @property
    def name(self) -> str:
        return self.letter + {-1: "b", 0: "", 1: "#"}[self.alter]


def spell(midi: int, fifths: int = 0, flat: bool | None = None) -> Spelled:
    """Spell a MIDI note in a key.

    Notes in the key use the key's spelling (F# in G major). Other notes prefer
    a natural (F in G major); black keys outside the key are sharps in sharp keys
    and C major, flats in flat keys — unless `flat` says otherwise.
    """
    pc     = midi % 12
    alters = key_alters(fifths)
    options = [(letter, alter) for letter, base in zip(LETTERS, _LETTER_PCS)
               for alter in (-1, 0, 1) if (base + alter) % 12 == pc]
    diatonic = [o for o in options if alters[o[0]] == o[1]]
    if diatonic:
        letter, alter = diatonic[0]
    elif any(a == 0 for _, a in options):
        letter, alter = next(o for o in options if o[1] == 0)
    else:
        use_flat = fifths < 0 if flat is None else flat
        letter, alter = next(o for o in options if o[1] == (-1 if use_flat else 1))
    # The letter's own octave: B#3 sounds as C4, Cb4 sounds as B3
    octave = (midi - alter) // 12 - 1
    return Spelled(letter, alter, octave)


def accidentals_to_show(notes: Sequence[Spelled], fifths: int) -> list[int | None]:
    """For notes in one bar on one staff (in time order), the accidental each one
    must show (-1 ♭, 0 ♮, +1 ♯) or None. An accidental lasts until the end of the
    bar for that staff position, as in printed music."""
    sig = key_alters(fifths)
    current: dict[int, int] = {}
    out: list[int | None] = []
    for n in notes:
        expected = current.get(n.step, sig[n.letter])
        out.append(None if n.alter == expected else n.alter)
        current[n.step] = n.alter
    return out
