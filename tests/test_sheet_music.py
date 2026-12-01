from itertools import groupby

import pytest

from theory.scales import Scale
from theory.melody import KEYS, MELODY_LEVELS as LEVELS, TICKS_PER_QUARTER, generate_passage
from tools.generate_sheet_music import to_midi_bytes

MAX_SEMITONES = {4: 7, 5: 9, 7: 12}   # max_step (scale steps) → largest leap
CASES = [(lvl, i) for lvl, spec in LEVELS.items() for i in range(len(spec.files))]


def _has_simultaneous(notes) -> bool:
    return any(len(list(g)) > 1 for _, g in groupby(sorted(n.start for n in notes)))


def test_thirty_files_total():
    assert len(CASES) == 30


@pytest.mark.parametrize("level,index", CASES)
def test_exercise_follows_level_rules(level, index):
    spec = LEVELS[level]
    ex = generate_passage(level, index)
    root, _ = KEYS[ex.key]
    scale = Scale(root, 'major')

    assert 60 <= ex.duration_seconds <= 180
    assert {n.hand for n in ex.notes} == set(ex.hands)
    for n in ex.notes:
        low, high = spec.ranges[n.hand]
        assert low <= n.pitch <= high
        assert n.pitch in scale.notes_in_range(low, high)
    ends = [n.start + n.length for n in ex.notes]
    assert max(ends) == ex.total_ticks
    assert any(n.pitch % 12 == root for n in ex.notes if n.start + n.length == ex.total_ticks)


@pytest.mark.parametrize("level,index",
                         [c for c in CASES if LEVELS[c[0]].texture in ('single', 'turns')])
def test_single_note_lines_respect_max_leap(level, index):
    ex = generate_passage(level, index)
    for hand in ex.hands:
        pitches = [n.pitch for n in sorted(ex.notes, key=lambda n: n.start) if n.hand == hand]
        assert not _has_simultaneous([n for n in ex.notes if n.hand == hand])
        leaps = [abs(b - a) for a, b in zip(pitches, pitches[1:])]
        assert max(leaps) <= MAX_SEMITONES[LEVELS[level].max_step]


@pytest.mark.parametrize("level,index", CASES)
def test_texture_matches_level(level, index):
    texture = LEVELS[level].texture
    ex = generate_passage(level, index)
    if texture == 'turns':
        # hands never sound at the same time
        rh = [(n.start, n.start + n.length) for n in ex.notes if n.hand == 'rh']
        lh = [(n.start, n.start + n.length) for n in ex.notes if n.hand == 'lh']
        assert not any(a < d and c < b for a, b in rh for c, d in lh)
    elif texture != 'single':
        assert _has_simultaneous(ex.notes)
    if texture == 'block':
        lh_starts = [n.start for n in ex.notes if n.hand == 'lh']
        assert all(lh_starts.count(s) == 3 for s in lh_starts)
    if texture == 'broken':
        lh = [n for n in ex.notes if n.hand == 'lh' and n.start + n.length < ex.total_ticks]
        assert all(n.length == TICKS_PER_QUARTER for n in lh)


def test_same_seed_is_deterministic():
    assert generate_passage(3, 0).notes == generate_passage(3, 0).notes
    assert generate_passage(3, 0).notes != generate_passage(3, 0, variant=1).notes


@pytest.mark.parametrize("level,index", [(1, 0), (7, 0)])
def test_midi_has_one_track_per_hand_plus_conductor(level, index):
    ex = generate_passage(level, index)
    data = to_midi_bytes(ex)
    assert data.startswith(b'MThd')
    assert data.count(b'MTrk') == 1 + len(ex.hands)
