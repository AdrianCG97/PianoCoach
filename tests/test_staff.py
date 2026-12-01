import pytest
from theory.melody import TICKS_PER_QUARTER as Q, Note, Passage
from theory.notation import note_value, rests, steps
from theory.staff import (BASS_MIDDLE, TREBLE_MIDDLE, Spelled, accidentals_to_show, key_alters,
                          key_signature_steps, spell)


# ── Spelling ──────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("midi,fifths,name,octave", [
    (60, 0, "C", 4),     # middle C
    (61, 0, "C#", 4),    # black keys are sharps in C major …
    (61, 0, "Db", 4),    # … unless asked for a flat (checked below with flat=True)
    (66, 1, "F#", 4),    # in the key of G
    (65, 1, "F", 4),     # F natural in G major
    (70, -1, "Bb", 4),   # in the key of F
    (71, -1, "B", 4),    # B natural in F major
    (66, -2, "Gb", 4),   # flat keys spell black keys as flats
    (63, -2, "Eb", 4),
])
def test_spell(midi, fifths, name, octave):
    s = spell(midi, fifths, flat=True if name == "Db" else None)
    assert (s.name, s.octave) == (name, octave)


def test_spelled_octave_follows_the_letter():
    # B#3 sounds as C4 but sits on the B3 line
    assert Spelled("B", 1, 3).step == Spelled("B", 0, 3).step
    assert spell(59, 0).step == spell(60, 0).step - 1


def test_landmark_staff_steps():
    assert spell(71).step == TREBLE_MIDDLE          # B4: treble middle line
    assert spell(50).step == BASS_MIDDLE            # D3: bass middle line
    assert spell(60).step - spell(64).step == -2    # middle C: one ledger line below E4
    assert spell(57).step - BASS_MIDDLE == 4        # A3: bass top line


def test_key_signatures():
    assert [l for l, a in key_alters(2).items() if a] == ["C", "F"]
    assert [l for l, a in key_alters(-2).items() if a] == ["E", "B"]
    assert key_signature_steps(1, "treble") == [38]  # F5, top line
    assert key_signature_steps(-1, "bass") == [20]   # B2, second line
    assert key_signature_steps(0, "treble") == []


def test_accidentals_last_until_the_end_of_the_bar():
    c, c_sharp, d = spell(60), spell(61), spell(62)
    assert accidentals_to_show([c_sharp, c_sharp, c, d], 0) == [1, None, 0, None]


def test_key_signature_notes_need_no_accidental():
    f_sharp, f = spell(66, 1), spell(65, 1)
    assert accidentals_to_show([f_sharp, f, f_sharp], 1) == [None, 0, 1]


def test_accidental_applies_only_to_its_own_octave():
    assert accidentals_to_show([spell(61), spell(73)], 0) == [1, 1]


# ── Steps, values and rests ───────────────────────────────────────────────────

def _passage(notes, beats=4, bars=2, hand="both"):
    p = Passage(0, hand, "C", beats, 60, bars)
    p.notes = [Note(s, l, pitch, h) for s, l, pitch, h in notes]
    return p


def test_steps_group_both_hands_by_start():
    p = _passage([(0, Q, 60, "rh"), (0, 4 * Q, 48, "lh"), (Q, Q, 62, "rh")])
    s = steps(p)
    assert [st.tick for st in s] == [0, Q]
    assert s[0].pitches == {48, 60}


@pytest.mark.parametrize("length,expected", [
    (4 * Q, ("whole", False)), (3 * Q, ("half", True)), (2 * Q, ("half", False)),
    (3 * Q // 2, ("quarter", True)), (Q, ("quarter", False)), (Q // 2, ("eighth", False)),
])
def test_note_value(length, expected):
    assert note_value(length) == expected


def test_rests_fill_silences():
    # RH: quarter, then silence to the end of bar 2
    p = _passage([(0, Q, 60, "rh")], hand="rh")
    got = [(r.tick, r.value) for r in rests(p)]
    assert got == [(Q, "quarter"), (2 * Q, "half"), (4 * Q, "whole")]


def test_silent_bar_in_three_four_gets_a_whole_rest():
    p = _passage([(0, 3 * Q, 60, "rh")], beats=3, hand="rh")
    assert [(r.tick, r.value) for r in rests(p)] == [(3 * Q, "whole")]
