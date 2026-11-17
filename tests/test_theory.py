import pytest
from theory.notes import midi_to_note, name_to_pitch_class, pitch_class_to_name
from theory.chords import Chord, detect_chords, detect_inversion
from theory.scales import Scale


class TestNotes:
    def test_middle_c(self):
        assert midi_to_note(60) == 'C4'

    def test_a440(self):
        assert midi_to_note(69) == 'A4'

    def test_prefer_flats(self):
        assert midi_to_note(61, prefer_flats=True) == 'Db4'
        assert midi_to_note(61) == 'C#4'

    def test_name_to_pc_sharp(self):
        assert name_to_pitch_class('C#') == 1

    def test_name_to_pc_flat(self):
        assert name_to_pitch_class('Db') == 1

    def test_name_to_pc_case_insensitive(self):
        assert name_to_pitch_class('c#') == 1
        assert name_to_pitch_class('db') == 1

    def test_enharmonic_equivalence(self):
        assert name_to_pitch_class('C#') == name_to_pitch_class('Db')
        assert name_to_pitch_class('F#') == name_to_pitch_class('Gb')

    def test_invalid_name(self):
        with pytest.raises(ValueError):
            name_to_pitch_class('H')


class TestChords:
    def test_c_major_pitch_classes(self):
        assert Chord(root=0, quality='maj').pitch_classes() == frozenset({0, 4, 7})

    def test_c_major_str(self):
        assert str(Chord(root=0, quality='maj')) == 'C Major'

    def test_detect_c_major(self):
        # C4=60, E4=64, G4=67
        chords = detect_chords({60, 64, 67})
        assert Chord(root=0, quality='maj') in chords

    def test_detect_c_minor(self):
        # C4=60, Eb4=63, G4=67
        chords = detect_chords({60, 63, 67})
        assert Chord(root=0, quality='min') in chords

    def test_detect_inversion(self):
        # G major first inversion: B3=59, D4=62, G4=67
        chords = detect_chords({59, 62, 67})
        assert Chord(root=7, quality='maj') in chords

    def test_detect_with_doubling(self):
        # C major with doubled root
        chords = detect_chords({60, 64, 67, 72})
        assert Chord(root=0, quality='maj') in chords

    def test_detect_empty(self):
        assert detect_chords(set()) == []

    def test_detect_dominant_seventh(self):
        # G7: G=7, B=11, D=2, F=5
        chords = detect_chords({67, 71, 62, 65})
        assert Chord(root=7, quality='dom7') in chords


class TestScales:
    def test_c_major_str(self):
        assert str(Scale(root=0, name='major')) == 'C Major'

    def test_c_major_one_octave(self):
        # C major from C4 (60) to B4 (71)
        notes = Scale(root=0, name='major').notes_in_range(60, 71)
        assert notes == [60, 62, 64, 65, 67, 69, 71]

    def test_a_major_includes_sharps(self):
        # A major from A4 (69) should include G#5 (80)
        notes = Scale(root=9, name='major').notes_in_range(69, 80)
        assert notes == [69, 71, 73, 74, 76, 78, 80]

    def test_pentatonic_has_five_notes_per_octave(self):
        notes = Scale(root=0, name='pentatonic_major').notes_in_range(60, 71)
        assert len(notes) == 5

    def test_range_respected(self):
        notes = Scale(root=0, name='major').notes_in_range(60, 60)
        assert notes == [60]

    def test_full_piano_range(self):
        notes = Scale(root=0, name='major').notes_in_range(21, 108)
        assert min(notes) >= 21
        assert max(notes) <= 108
        assert notes == sorted(notes)


# ── Inversions ─────────────────────────────────────────────────────────────────

def test_bass_pitch_class_c_major():
    c = Chord(0, 'maj')
    assert [c.bass_pitch_class(i) for i in range(3)] == [0, 4, 7]


def test_detect_inversion_by_lowest_note():
    c = Chord(0, 'maj')
    assert detect_inversion(c, {60, 64, 67}) == 0   # C E G
    assert detect_inversion(c, {64, 67, 72}) == 1   # E G C
    assert detect_inversion(c, {55, 60, 64}) == 2   # G C E
    assert detect_inversion(c, {48, 64, 67, 72}) == 0  # low C doubled


def test_detect_inversion_wrong_chord_is_none():
    assert detect_inversion(Chord(0, 'maj'), {60, 63, 67}) is None
    assert detect_inversion(Chord(0, 'maj'), set()) is None
