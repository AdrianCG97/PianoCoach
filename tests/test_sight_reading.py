import random
import pytest
from midi.events import NoteEvent
from exercises.sight_reading import SightReading, stars_for
from exercises.sight_reading_levels import LEVELS, build_passage
from storage.sight_reading import SightReadingProgress
from theory.melody import KEYS, MELODY_LEVELS, TICKS_PER_QUARTER as Q, Note, Passage
from theory.notation import steps
from theory.scales import Scale
from theory.staff import spell


def on(p: int) -> NoteEvent:
    return NoteEvent(p, 64, 0.0)


def off(p: int) -> NoteEvent:
    return NoteEvent(p, 0, 0.0)


def _exercise(*step_pitches: tuple[int, ...]) -> SightReading:
    p = Passage(0, "both", "C", 4, 60, 2)
    p.notes = [Note(i * Q, Q, pitch, "rh" if pitch >= 60 else "lh")
               for i, pitches in enumerate(step_pitches) for pitch in pitches]
    return SightReading(p)


def _play(ex: SightReading, *pitches: int) -> None:
    for p in pitches:
        ex.handle_note_event(on(p))
    for p in pitches:
        ex.handle_note_event(off(p))


# ── Exercise rules ────────────────────────────────────────────────────────────

def test_single_notes_advance_and_finish_clean():
    ex = _exercise((60,), (62,), (64,))
    for p in (60, 62, 64):
        _play(ex, p)
    s = ex.get_state()
    assert s["complete"] and s["accuracy"] == 1.0 and s["stars"] == 3


def test_wrong_note_is_counted_once_and_step_must_still_be_played():
    ex = _exercise((60,), (62,))
    _play(ex, 65)
    _play(ex, 67)
    s = ex.get_state()
    assert s["mistake"] == "wrong" and s["index"] == 0 and ex.wrong_presses == 2
    _play(ex, 60)
    _play(ex, 62)
    assert ex.get_state()["results"] == [False, True]
    assert ex.get_state()["accuracy"] == 0.5


def test_wrong_octave_is_a_mistake_with_its_own_message():
    ex = _exercise((60,))
    _play(ex, 72)
    assert ex.get_state()["mistake"] == "wrong_octave"
    assert not ex.complete


def test_chord_needs_every_note_held_together():
    ex = _exercise((60, 64, 67), (62,))
    _play(ex, 60)               # pressed and released: doesn't count any more
    ex.handle_note_event(on(64))
    ex.handle_note_event(on(67))
    assert ex.get_state()["index"] == 0
    ex.handle_note_event(on(60))
    assert ex.get_state()["index"] == 1
    assert ex.get_state()["results"][0] is True


def test_both_hands_step():
    ex = _exercise((48, 72))
    ex.handle_note_event(on(48))
    assert not ex.complete
    ex.handle_note_event(on(72))
    assert ex.complete


def test_repeated_note_needs_a_fresh_press():
    ex = _exercise((60,), (60,))
    ex.handle_note_event(on(60))
    assert ex.get_state()["index"] == 1     # still held — the second C needs a new press
    ex.handle_note_event(off(60))
    ex.handle_note_event(on(60))
    assert ex.complete


def test_note_held_over_from_previous_step_is_not_a_mistake():
    ex = _exercise((48, 64), (65,))         # bass note held while the melody moves on
    ex.handle_note_event(on(48))
    ex.handle_note_event(on(64))
    ex.handle_note_event(off(64))
    ex.handle_note_event(on(65))
    assert ex.complete and ex.get_state()["accuracy"] == 1.0


def test_pitch_results_cover_finished_steps():
    ex = _exercise((60,), (62,))
    _play(ex, 61)
    _play(ex, 60)
    assert ex.pitch_results() == [(60, False)]


@pytest.mark.parametrize("accuracy,stars", [(0.89, 0), (0.9, 1), (0.95, 2), (0.99, 2), (1.0, 3)])
def test_stars(accuracy, stars):
    assert stars_for(accuracy) == stars


# ── Levels ────────────────────────────────────────────────────────────────────

DRILLS = [i for i, lvl in enumerate(LEVELS) if lvl.kind == "drill"]


@pytest.mark.parametrize("idx", DRILLS)
def test_drills_stay_in_their_pool(idx):
    level = LEVELS[idx]
    for seed in range(5):
        p = build_passage(idx, random.Random(seed))
        root, fifths = KEYS[p.key]
        assert p.key in level.keys
        assert {n.hand for n in p.notes} <= set(level.hands)
        assert len(steps(p)) == 24
        for n in p.notes:
            low, high = level.rh if n.hand == "rh" else level.lh
            if level.chromatic:
                assert low - 1 <= n.pitch <= high + 1
            else:
                assert low <= n.pitch <= high
                assert n.pitch in Scale(root, "major").notes_in_range(low, high)
            if level.letters:
                assert spell(n.pitch, fifths).letter in level.letters
        for st in steps(p):
            assert len(st.notes) == level.chord


def test_drills_never_repeat_back_to_back():
    p = build_passage(0, random.Random(1))
    pitches = [st.pitches for st in steps(p)]
    assert all(a != b for a, b in zip(pitches, pitches[1:]))


def test_chromatic_drill_shows_sharps_and_flats():
    p = build_passage(12, random.Random(0))
    names = {spell(n.pitch, 0, n.flat).name for n in p.notes}
    assert any(n.endswith("#") for n in names) and any(n.endswith("b") for n in names)


def test_weights_favour_missed_notes():
    counts = {60: 0, 67: 0}
    for seed in range(30):
        for n in build_passage(0, random.Random(seed), weights={67: 5.0}).notes:
            if n.pitch in counts:
                counts[n.pitch] += 1
    assert counts[67] > 2 * counts[60]


@pytest.mark.parametrize("idx", [i for i, lvl in enumerate(LEVELS) if lvl.kind == "melody"])
def test_melody_levels_use_the_generator(idx):
    p = build_passage(idx, random.Random(0))
    spec = MELODY_LEVELS[LEVELS[idx].melody]
    assert (p.hand, p.key, p.beats_per_bar) in spec.files
    assert p.bars == 8 and steps(p)


# ── Storage ───────────────────────────────────────────────────────────────────

def test_progress_keeps_best_and_note_stats(tmp_path):
    path = tmp_path / "sr.json"
    prog = SightReadingProgress(path)
    assert prog.best(0) is None
    assert prog.record(0, 0.92, 1, 30.0, [(60, True), (62, False)])
    assert not prog.record(0, 0.90, 1, 50.0, [(62, False)])
    assert prog.record(0, 0.92, 1, 40.0, [])            # same accuracy, faster
    again = SightReadingProgress(path)
    assert again.best(0) == {"accuracy": 0.92, "stars": 1, "per_minute": 40.0}
    weights = again.miss_weights()
    assert weights[62] > weights[60] >= 1.0


def test_progress_survives_a_malformed_file(tmp_path):
    path = tmp_path / "sr.json"
    path.write_text('{"levels": [1, 2], "notes": "x"}')
    assert SightReadingProgress(path).best(0) is None
