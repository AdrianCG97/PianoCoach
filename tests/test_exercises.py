import time
from unittest.mock import patch
from midi.events import NoteEvent
from theory.chords import Chord
from theory.scales import Scale
from exercises.chord_quiz import ChordQuiz
from exercises.scale_practice import ScalePractice


def on(pitch: int) -> NoteEvent:
    return NoteEvent(pitch=pitch, velocity=64, timestamp=0.0)


def off(pitch: int) -> NoteEvent:
    return NoteEvent(pitch=pitch, velocity=0, timestamp=0.0)


# ── ChordQuiz ──────────────────────────────────────────────────────────────────

class TestChordQuiz:
    def _quiz_with(self, chord: Chord) -> ChordQuiz:
        quiz = ChordQuiz()
        quiz.start()
        quiz._target = chord
        quiz._total = 1
        return quiz

    def test_start_sets_waiting(self):
        quiz = ChordQuiz()
        quiz.start()
        assert quiz.get_state()["result"] == "waiting"
        assert quiz.get_state()["total"] == 1

    def test_correct_chord_scores(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        # C4=60, E4=64, G4=67
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        state = quiz.get_state()
        assert state["result"] == "correct"
        assert state["score"] == 1

    def test_correct_chord_with_doubled_root(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67, 72]:   # C5 doubles root
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "correct"

    def test_wrong_chord_triggers_wrong_state(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 63, 67]:   # C minor instead of major
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "wrong"

    def test_wrong_then_release_resets_to_waiting(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "wrong"
        quiz.handle_note_event(off(63))   # release one note — back below threshold
        assert quiz.get_state()["result"] == "waiting"

    def test_partial_notes_stay_waiting(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        quiz.handle_note_event(on(60))   # only root so far
        assert quiz.get_state()["result"] == "waiting"

    def test_held_notes_tracked(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        quiz.handle_note_event(on(60))
        quiz.handle_note_event(on(64))
        assert 60 in quiz.get_state()["held_notes"]
        assert 64 in quiz.get_state()["held_notes"]
        quiz.handle_note_event(off(60))
        assert 60 not in quiz.get_state()["held_notes"]

    def test_no_reevaluation_after_correct(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        quiz.handle_note_event(on(69))   # extra note after correct
        assert quiz.get_state()["result"] == "correct"
        assert quiz.get_state()["score"] == 1

    def test_tick_advances_after_delay(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "correct"
        first_total = quiz.get_state()["total"]
        with patch("exercises.chord_quiz.time") as mock_time:
            mock_time.time.return_value = quiz._correct_at + 2.0
            quiz.tick()
        assert quiz.get_state()["total"] == first_total + 1
        assert quiz.get_state()["result"] == "waiting"

    def test_quality_filter(self):
        quiz = ChordQuiz(qualities=["maj", "min"])
        for _ in range(20):
            quiz.start()
            assert quiz.get_state()["target"].quality in ("maj", "min")


# ── ScalePractice ──────────────────────────────────────────────────────────────

class TestScalePractice:
    def _practice_with(self, scale: Scale) -> ScalePractice:
        sp = ScalePractice()
        sp.start()
        sp._scale = scale
        sp._expected_pcs = sp._build_sequence()
        sp._index = 0
        sp._result = "waiting"
        sp._correct = 0
        sp._errors = 0
        return sp

    def test_start_sets_waiting(self):
        sp = ScalePractice()
        sp.start()
        assert sp.get_state()["result"] == "waiting"
        assert sp.get_state()["current_index"] == 0

    def test_c_major_sequence_length(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        # 7 scale tones + octave = 8
        assert len(sp.get_state()["expected_note_names"]) == 8

    def test_correct_note_advances_index(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        # First note of C major is C (pitch class 0); play C4=60
        sp.handle_note_event(on(60))
        state = sp.get_state()
        assert state["result"] == "correct_note"
        assert state["current_index"] == 1

    def test_wrong_note_does_not_advance(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        sp.handle_note_event(on(61))   # C# is not in C major at position 0
        state = sp.get_state()
        assert state["result"] == "wrong_note"
        assert state["current_index"] == 0
        assert state["errors"] == 1

    def test_note_off_ignored(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        sp.handle_note_event(off(60))
        assert sp.get_state()["current_index"] == 0

    def test_complete_full_scale(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        # C major pitch classes: [0, 2, 4, 5, 7, 9, 11, 0]
        midi_notes = [60, 62, 64, 65, 67, 69, 71, 72]
        for midi in midi_notes:
            sp.handle_note_event(on(midi))
        state = sp.get_state()
        assert state["result"] == "complete"
        assert state["correct"] == 8
        assert state["errors"] == 0

    def test_complete_accepts_any_octave(self):
        # Pitch class matching means octave doesn't matter
        sp = self._practice_with(Scale(root=0, name='major'))
        # Play correct pitch classes but in a different octave
        midi_notes = [48, 50, 52, 53, 55, 57, 59, 60]   # C3 octave
        for midi in midi_notes:
            sp.handle_note_event(on(midi))
        assert sp.get_state()["result"] == "complete"

    def test_no_events_processed_when_complete(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        midi_notes = [60, 62, 64, 65, 67, 69, 71, 72]
        for midi in midi_notes:
            sp.handle_note_event(on(midi))
        sp.handle_note_event(on(60))   # extra note after complete
        assert sp.get_state()["correct"] == 8   # no extra credit

    def test_pentatonic_sequence_length(self):
        sp = self._practice_with(Scale(root=0, name='pentatonic_major'))
        # 5 tones + octave = 6
        assert len(sp.get_state()["expected_note_names"]) == 6

    def test_scale_type_filter(self):
        sp = ScalePractice(scale_types=["major", "natural_minor"])
        for _ in range(10):
            sp.start()
            assert sp.get_state()["scale"].name in ("major", "natural_minor")
