import time
from unittest.mock import patch
import pytest
from midi.events import NoteEvent
from theory.chords import Chord
from theory.scales import Scale
from exercises.chord_quiz import ChordQuiz, MAX_LIVES, _multiplier
from exercises.chord_levels import (ChordLevels, INVERSION_LEVELS, chord_display_name,
                                    chord_note_names)
from exercises.scale_practice import ScalePractice


def on(pitch: int) -> NoteEvent:
    return NoteEvent(pitch=pitch, velocity=64, timestamp=0.0)


def off(pitch: int) -> NoteEvent:
    return NoteEvent(pitch=pitch, velocity=0, timestamp=0.0)


# ── ChordQuiz ──────────────────────────────────────────────────────────────────

class TestChordQuiz:
    def _quiz_with(self, chord: Chord, hints: bool = False) -> ChordQuiz:
        """Return a started quiz locked to a specific target chord.
        Hints off by default so score values are predictable (no 0.5× penalty).
        _prompt_started_at is zeroed so elapsed >> time_limit → speed_bonus = 0."""
        quiz = ChordQuiz(base_points=100)
        quiz.hints_enabled = hints
        quiz.start()
        quiz._target = chord
        quiz._prompt_started_at = 0.0   # ensures speed_frac = 0 in all score tests
        return quiz

    # ── Basic state ───────────────────────────────────────────────────────────

    def test_start_sets_waiting(self):
        quiz = ChordQuiz()
        quiz.start()
        s = quiz.get_state()
        assert s["result"]    == "waiting"
        assert s["total"]     == 1
        assert s["lives"]     == MAX_LIVES
        assert s["score"]     == 0
        assert s["game_over"] == False

    def test_correct_chord_scores(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        s = quiz.get_state()
        assert s["result"] == "correct"
        assert s["score"]  == 100       # base 100, streak=0 → ×1, hints off

    def test_correct_chord_with_doubled_root(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67, 72]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "correct"

    def test_wrong_chord_triggers_wrong_state(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "wrong"

    def test_wrong_then_release_resets_to_waiting(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        quiz.handle_note_event(off(63))
        assert quiz.get_state()["result"] == "waiting"

    def test_partial_notes_stay_waiting(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        quiz.handle_note_event(on(60))
        assert quiz.get_state()["result"] == "waiting"

    def test_held_notes_tracked(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        quiz.handle_note_event(on(60))
        quiz.handle_note_event(on(64))
        assert {60, 64} <= quiz.get_state()["held_notes"]
        quiz.handle_note_event(off(60))
        assert 60 not in quiz.get_state()["held_notes"]

    def test_no_reevaluation_after_correct(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        quiz.handle_note_event(on(69))
        assert quiz.get_state()["result"] == "correct"
        assert quiz.get_state()["score"]  == 100

    def test_tick_advances_after_delay(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        first_total = quiz.get_state()["total"]
        for p in [60, 64, 67]:
            quiz.handle_note_event(off(p))
        with patch("exercises.chord_quiz.time") as mock_time:
            mock_time.time.return_value = quiz._correct_at + 2.0
            quiz.tick()
        assert quiz.get_state()["total"]  == first_total + 1
        assert quiz.get_state()["result"] == "waiting"

    def test_waits_for_all_keys_released_before_next_chord(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        first_total = quiz.get_state()["total"]
        with patch("exercises.chord_quiz.time") as mock_time:
            mock_time.time.return_value = quiz._correct_at + 30.0   # long after the hold
            quiz.tick()
            s = quiz.get_state()
            assert s["result"] == "correct" and s["total"] == first_total
            assert s["awaiting_release"]
            quiz.handle_note_event(off(60))
            quiz.handle_note_event(off(64))
            quiz.tick()
            assert quiz.get_state()["result"] == "correct"   # G still held
            quiz.handle_note_event(off(67))
            quiz.tick()
        assert quiz.get_state()["total"] == first_total + 1

    def test_quick_release_still_shows_feedback_for_minimum_time(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        for p in [60, 64, 67]:
            quiz.handle_note_event(off(p))
        with patch("exercises.chord_quiz.time") as mock_time:
            mock_time.time.return_value = quiz._correct_at + 0.5
            quiz.tick()
            assert quiz.get_state()["result"] == "correct"
            assert not quiz.get_state()["awaiting_release"]

    def test_quality_filter(self):
        quiz = ChordQuiz(qualities=["maj", "min"])
        for _ in range(20):
            quiz.start()
            assert quiz.get_state()["target"].quality in ("maj", "min")

    # ── Lives ─────────────────────────────────────────────────────────────────

    def test_life_lost_on_wrong(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["lives"] == MAX_LIVES - 1

    def test_only_one_life_lost_per_chord(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        # First wrong submission
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        # Release and play wrong again
        for p in [60, 63, 67]:
            quiz.handle_note_event(off(p))
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["lives"] == MAX_LIVES - 1   # still only lost one

    def test_game_over_at_zero_lives(self):
        quiz = ChordQuiz(base_points=100)
        quiz.hints_enabled = False
        quiz.start()
        for _ in range(MAX_LIVES):
            # Each iteration: use a fresh chord target so _wrong_this_chord resets
            quiz._wrong_this_chord = False
            quiz._target = Chord(root=0, quality='maj')
            quiz._result = "waiting"
            quiz._held.clear()
            for p in [60, 63, 67]:
                quiz.handle_note_event(on(p))
            for p in [60, 63, 67]:
                quiz.handle_note_event(off(p))
        assert quiz.get_state()["lives"]     == 0
        assert quiz.get_state()["game_over"] == True

    def test_events_ignored_when_game_over(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        quiz._game_over = True
        quiz._lives     = 0
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "waiting"
        assert quiz.get_state()["score"]  == 0

    # ── Streak & multiplier ────────────────────────────────────────────────────

    def test_streak_increments_on_correct(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["streak"] == 1

    def test_streak_resets_on_wrong(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        quiz._streak = 5
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["streak"] == 0

    def test_multiplier_thresholds(self):
        assert _multiplier(0)  == 1
        assert _multiplier(2)  == 1
        assert _multiplier(3)  == 2
        assert _multiplier(5)  == 3
        assert _multiplier(8)  == 5
        assert _multiplier(12) == 10

    def test_streak_multiplier_applied_to_score(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'))
        quiz._streak = 3   # next correct will use ×2
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["score"]           == 200   # 100 × 2
        assert quiz.get_state()["last_multiplier"] == 2

    # ── Hints penalty ─────────────────────────────────────────────────────────

    def test_hints_on_halves_points(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'), hints=True)
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["score"] == 50    # 100 × 0.5

    def test_hints_off_full_points(self):
        quiz = self._quiz_with(Chord(root=0, quality='maj'), hints=False)
        for p in [60, 64, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["score"] == 100

    # ── Timer ─────────────────────────────────────────────────────────────────

    def test_get_state_includes_timer_fields(self):
        quiz = ChordQuiz(base_points=100, time_limit=8.0)
        quiz.hints_enabled = False
        quiz.start()
        s = quiz.get_state()
        assert "time_fraction" in s
        assert "time_limit"    in s
        assert s["time_limit"] == 8.0
        assert 0.0 <= s["time_fraction"] <= 1.0

    def test_speed_bonus_for_fast_answer(self):
        quiz = ChordQuiz(base_points=100, time_limit=10.0)
        quiz.hints_enabled = False
        quiz.start()
        quiz._target = Chord(root=0, quality='maj')
        with patch("exercises.chord_quiz.time") as mock_time:
            quiz._prompt_started_at = 1000.0
            mock_time.time.return_value = 1000.0  # elapsed=0 → speed_frac=1.0
            for p in [60, 64, 67]:
                quiz.handle_note_event(on(p))
        assert quiz.get_state()["result"] == "correct"
        assert quiz.get_state()["score"]  == 150   # 100 base + 50 speed bonus

    def test_timeout_loses_life_and_resets_streak(self):
        quiz = ChordQuiz(base_points=100, time_limit=5.0)
        quiz.hints_enabled = False
        quiz.start()
        quiz._target = Chord(root=0, quality='maj')
        quiz._streak = 4
        with patch("exercises.chord_quiz.time") as mock_time:
            quiz._prompt_started_at = 1000.0
            mock_time.time.return_value = 1006.0   # elapsed=6 > 5 → timeout
            quiz.tick()
        s = quiz.get_state()
        assert s["result"] == "timeout"
        assert s["lives"]  == MAX_LIVES - 1
        assert s["streak"] == 0

    def test_timeout_freezes_fraction_at_zero(self):
        quiz = ChordQuiz(base_points=100, time_limit=5.0)
        quiz.hints_enabled = False
        quiz.start()
        quiz._target = Chord(root=0, quality='maj')
        with patch("exercises.chord_quiz.time") as mock_time:
            quiz._prompt_started_at = 1000.0
            mock_time.time.return_value = 1006.0
            quiz.tick()
        assert quiz.get_state()["time_fraction"] == 0.0

    def test_timeout_auto_advances(self):
        quiz = ChordQuiz(base_points=100, time_limit=5.0)
        quiz.hints_enabled = False
        quiz.start()
        quiz._target = Chord(root=0, quality='maj')
        first_total = quiz.get_state()["total"]
        with patch("exercises.chord_quiz.time") as mock_time:
            quiz._prompt_started_at = 1000.0
            mock_time.time.return_value = 1006.0
            quiz.tick()
            assert quiz.get_state()["result"] == "timeout"
            mock_time.time.return_value = 1007.5   # 1.5s after timeout > _TIMEOUT_HOLD_SECS
            quiz.tick()
        assert quiz.get_state()["total"]  == first_total + 1
        assert quiz.get_state()["result"] == "waiting"

    def test_only_one_life_lost_on_wrong_then_timeout(self):
        quiz = ChordQuiz(base_points=100, time_limit=5.0)
        quiz.hints_enabled = False
        quiz.start()
        quiz._target = Chord(root=0, quality='maj')
        # Wrong answer first (costs one life)
        for p in [60, 63, 67]:
            quiz.handle_note_event(on(p))
        assert quiz.get_state()["lives"] == MAX_LIVES - 1
        # Then timeout — should NOT cost another life
        with patch("exercises.chord_quiz.time") as mock_time:
            quiz._prompt_started_at = 1000.0
            mock_time.time.return_value = 1006.0
            quiz.tick()
        assert quiz.get_state()["lives"] == MAX_LIVES - 1


# ── ScalePractice ──────────────────────────────────────────────────────────────

class TestScalePractice:
    def _practice_with(self, scale: Scale) -> ScalePractice:
        sp = ScalePractice()
        sp.start()
        sp._scale       = scale
        sp._expected_pcs = sp._build_sequence()
        sp._index  = 0
        sp._result = "waiting"
        sp._correct = 0
        sp._errors  = 0
        return sp

    def test_start_sets_waiting(self):
        sp = ScalePractice()
        sp.start()
        assert sp.get_state()["result"]        == "waiting"
        assert sp.get_state()["current_index"] == 0

    def test_c_major_sequence_length(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        assert len(sp.get_state()["expected_note_names"]) == 8

    def test_correct_note_advances_index(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        sp.handle_note_event(on(60))
        assert sp.get_state()["result"]        == "correct_note"
        assert sp.get_state()["current_index"] == 1

    def test_wrong_note_does_not_advance(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        sp.handle_note_event(on(61))
        assert sp.get_state()["result"]        == "wrong_note"
        assert sp.get_state()["current_index"] == 0
        assert sp.get_state()["errors"]        == 1

    def test_note_off_ignored(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        sp.handle_note_event(off(60))
        assert sp.get_state()["current_index"] == 0

    def test_complete_full_scale(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        for midi in [60, 62, 64, 65, 67, 69, 71, 72]:
            sp.handle_note_event(on(midi))
        s = sp.get_state()
        assert s["result"]  == "complete"
        assert s["correct"] == 8
        assert s["errors"]  == 0

    def test_complete_accepts_any_octave(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        for midi in [48, 50, 52, 53, 55, 57, 59, 60]:
            sp.handle_note_event(on(midi))
        assert sp.get_state()["result"] == "complete"

    def test_no_events_processed_when_complete(self):
        sp = self._practice_with(Scale(root=0, name='major'))
        for midi in [60, 62, 64, 65, 67, 69, 71, 72]:
            sp.handle_note_event(on(midi))
        sp.handle_note_event(on(60))
        assert sp.get_state()["correct"] == 8

    def test_pentatonic_sequence_length(self):
        sp = self._practice_with(Scale(root=0, name='pentatonic_major'))
        assert len(sp.get_state()["expected_note_names"]) == 6

    def test_scale_type_filter(self):
        sp = ScalePractice(scale_types=["major", "natural_minor"])
        for _ in range(10):
            sp.start()
            assert sp.get_state()["scale"].name in ("major", "natural_minor")


# ── ChordLevels inversions ─────────────────────────────────────────────────────

class TestChordLevelsInversions:
    def _levels_with(self, chord: Chord, inversion: int, level_idx: int = 0) -> ChordLevels:
        ex = ChordLevels(level_idx, inversion)
        ex.start()
        ex._target = chord
        return ex

    def test_correct_inversion_passes(self):
        ex = self._levels_with(Chord(0, 'maj'), 1)
        for p in (64, 67, 72):   # E G C
            ex.handle_note_event(on(p))
        assert ex.get_state()["result"] == "correct"

    def test_root_position_fails_in_inversion_mode(self):
        ex = self._levels_with(Chord(0, 'maj'), 1)
        for p in (60, 64, 67):   # C E G
            ex.handle_note_event(on(p))
        s = ex.get_state()
        assert s["result"] == "wrong_inversion"
        assert s["lives"] == 2

    def test_root_position_is_default(self):
        assert ChordLevels(0).inversion == 0

    def test_seventh_chords_require_root_position(self):
        ex = self._levels_with(Chord(7, 'dom7'), 0, level_idx=8)
        for p in (59, 62, 65, 67):   # B D F G — G7 1st inversion
            ex.handle_note_event(on(p))
        assert ex.get_state()["result"] == "wrong_inversion"
        ex = self._levels_with(Chord(7, 'dom7'), 0, level_idx=8)
        for p in (55, 59, 62, 65):   # G B D F
            ex.handle_note_event(on(p))
        assert ex.get_state()["result"] == "correct"

    def test_root_mode_requires_root_in_bass(self):
        ex = self._levels_with(Chord(9, 'min'), 0)
        for p in (60, 64, 69):   # C E A — Am 1st inversion
            ex.handle_note_event(on(p))
        assert ex.get_state()["result"] == "wrong_inversion"

    def test_only_triad_levels_allow_inversions(self):
        assert INVERSION_LEVELS == list(range(8))
        ChordLevels(7, 2)
        ChordLevels(22, 0)
        for inv in (1, 2):
            with pytest.raises(ValueError):
                ChordLevels(8, inv)

    def test_hand_defaults_to_right_and_is_reported(self):
        assert ChordLevels(0).hand == "right"
        s = ChordLevels(0, 1, "left").get_state()
        assert (s["hand"], s["hand_name"]) == ("left", "Left Hand")
        with pytest.raises(ValueError):
            ChordLevels(0, 0, "both")

    def test_hand_does_not_change_note_checking(self):
        # Honor system: any octave is accepted for either hand
        ex = ChordLevels(0, 1, "left")
        ex.start()
        ex._target = Chord(0, 'maj')
        for p in (76, 79, 84):   # E5 G5 C6 — high up, still fine for "left"
            ex.handle_note_event(on(p))
        assert ex.get_state()["result"] == "correct"

    def test_levels_wait_for_release_after_correct_and_wrong(self):
        ex = self._levels_with(Chord(0, 'maj'), 0)
        for p in (60, 64, 67):
            ex.handle_note_event(on(p))
        assert ex.get_state()["result"] == "correct"
        with patch("exercises.chord_levels.time") as mock_time:
            mock_time.time.return_value = ex._correct_at + 30.0
            ex.tick()
            assert ex.get_state()["result"] == "correct"
            assert ex.get_state()["awaiting_release"]
            for p in (60, 64, 67):
                ex.handle_note_event(off(p))
            ex.tick()
            assert ex.get_state()["result"] == "waiting"

        ex = self._levels_with(Chord(0, 'maj'), 0)
        ex.handle_note_event(on(61))   # wrong note
        assert ex.get_state()["result"] == "wrong"
        with patch("exercises.chord_levels.time") as mock_time:
            mock_time.time.return_value = ex._feedback_at + 30.0
            ex.tick()
            assert ex.get_state()["result"] == "wrong"
            ex.handle_note_event(off(61))
            ex.tick()
            assert ex.get_state()["result"] == "waiting"

    def test_prompt_does_not_reveal_bass_note(self):
        ex = self._levels_with(Chord(0, 'maj'), 1)
        assert ex.get_state()["target_name"] == "C"
        ex = self._levels_with(Chord(9, 'min'), 2)
        assert ex.get_state()["target_name"] == "Am"

    def test_note_names_match_compact_spelling(self):
        # Used for the "Put X in the bass" hint and the post-answer note list
        assert chord_display_name(Chord(3, 'min')) == "Ebm"
        assert chord_note_names(Chord(3, 'min')) == ["Eb", "Gb", "Bb"]
        assert chord_note_names(Chord(1, 'min')) == ["C#", "E", "G#"]
        assert chord_note_names(Chord(8, 'min')) == ["G#", "B", "D#"]
        assert chord_note_names(Chord(6, 'maj')) == ["F#", "A#", "C#"]
