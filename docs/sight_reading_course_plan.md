# Sight-Reading Course: Implementation Plan

## Goal

Replace the current 25 sight-reading levels with a 14-unit course. Finishing the course should
mean reading at about the level of the ABRSM Grade 8 sight-reading test. Each unit trains:

- reading notes
- reading in time
- playing at a set tempo with the right note lengths
- later, articulation, dynamics and pedalling

## Decisions already made

| Topic | Decision |
|---|---|
| Unlocking | In order: a level opens when the previous one is passed, and a unit opens when the previous unit's checkpoint is passed. Passing a unit's checkpoint also skips everything before it ("test out"). |
| Real pieces | Public-domain pieces are used as unit checkpoints, alongside generated music. |
| Timing | A press within ±75 ms of the beat is *perfect*, within ±150 ms is *good*, within ±250 ms is *early/late*, and further away it counts as a miss. |
| Note length | Held for at least 75% of the written length. Releasing in time for the next note is fine. |
| Strictness | Every threshold lives in one module (`exercises/scoring.py`) so it can be changed later. |
| Unit order | Follows the ABRSM sight-reading table, cross-checked with RCM and the Faber adult books. See the research summary in the conversation that led to this plan. |

## How a unit works

Each unit is a short run of levels, and each level is a **set of several short pieces**, not
one long passage. Sight-reading improves with the amount of *different* music read, so a level
means about 6 new pieces, which comes to roughly 150–300 notes.

| Level type | Mode | Content | Set | To pass |
|---|---|---|---|---|
| **Learn** | wait | Single-note drills on the new notes, mixed with earlier ones | 4 rounds × 16 notes | Accuracy and speed, see *Wait-mode scoring* |
| **Rhythm** | tempo | The written rhythm, played on any key (from unit 3) | 6 × 2–4 bars | Timing and note length |
| **Read** | wait | Generated melodies using the unit's material | 6 pieces | Accuracy and speed |
| **Play** | tempo | The same kind of music, played at the target tempo | 6 pieces | Pitch, timing, note length (plus articulation and dynamics once introduced) |
| **Checkpoint** | tempo | 3 longer generated pieces and 1 real piece. Each starts with a preview countdown and the music never stops. | 4 pieces | Every piece passed. Opens the next unit. |

Units 1–2 have no tempo levels; their checkpoint is in wait mode with a speed target.

In a set, the player must pass at least 5 of 6 pieces (3 of 4 for a checkpoint). Failing a piece
doesn't end the set; the next piece starts.

A **Review** level at the end of every finished unit makes a fresh set. Its material comes from
all finished units, weighted toward the player's most-missed notes, rhythms and keys.

## The 14 units

The main levels are Learn (L), Rhythm (R), Read (Rd), Play (P) and Checkpoint (C). The tempo is
the target in quarter notes per minute; in 6/8 and 9/8 it counts dotted quarters.

| # | Unit | New material | Level run | Bars per piece (checkpoint) | Target tempo | Wait-mode speed target |
|---|---|---|---|---|---|---|
| 1 | Treble landmarks | RH: middle C, treble G, high C; C position; steps and skips | L L L Rd Rd C | 4 (8) | — | 2.5 s per note |
| 2 | Bass landmarks | LH: low C, bass F, middle C; C position | L L L Rd Rd C | 4 (8) | — | 2.2 s |
| 3 | Grand staff | Melody passed between the hands; quarter, half and whole notes and their rests; 4/4 and 2/4; **legato and staccato** | L R Rd P P C | 4 (8) | 60 | 2.0 s |
| 4 | Five-finger positions | C, G, F, **D minor and A minor** positions; 3/4; dotted half note; **f and p**; intervals up to a 5th | L R Rd P P C | 4 (8) | 66 | 1.8 s |
| 5 | Eighth notes | Eighth notes (beamed), ties; **slurs, accents**, mf and mp | R Rd P P C | 4 (8) | 72 | 1.6 s |
| 6 | Hands together 1 | Hands playing at the same time; dotted quarter + eighth; D major, E and G minor; crescendo and diminuendo | L Rd P P C | 4–8 (8) | 72 | 1.4 s |
| 7 | Whole staff | Ledger lines (2), leaving five-finger positions, intervals up to an octave | L L Rd P P C | 8 (8–12) | 80 | 1.2 s |
| 8 | Chords and patterns | 2-note chords in either hand; LH broken chords and waltz bass; I–IV–V; **pickup bars** | Rd P P C | 8 (12) | 80 | 1.1 s |
| 9 | Keys and compound time | Keys up to 3 sharps or flats (major and minor); 3/8, 6/8; simple sixteenth notes | L R Rd P P C | 8 (12) | 84 (6/8: 56) | 1.0 s |
| 10 | Chromatic and syncopation | Chromatic notes, syncopation, 4-note chords (2 per hand), pp/ff, slowing down at the end | L R Rd P P C | 8–12 (12) | 88 | 0.9 s |
| 11 | More keys, triplets, pedal | Keys up to 4 sharps or flats; triplets; **clef changes**; **sustain pedal** | L R Rd P P C | 12 (16) | 92 | 0.9 s |
| 12 | Irregular time | 9/8, 5/4, 5/8; two voices on one staff; wide leaps; 3 ledger lines | R Rd P P C | 12 (16) | 96 | 0.8 s |
| 13 | Tempo changes and range | 7/8, 7/4; **tempo changes** (rit., accel., pause); 8va; 3-note chords in one hand | R Rd P P C | 16 (20) | 100 | 0.8 s |
| 14 | All keys | Up to 5 sharps or flats; 12/8; spread chords; page-long pieces | L Rd P P C | 16–20 (24–32) | 108 | 0.8 s |

That's about 80 main levels plus 14 review levels. Ornaments, which ABRSM introduces at Grade 8,
are left out because they're hard to score fairly.

Each unit's levels also mix in earlier material, with about 30% of notes and patterns coming
from previous units.

### Every feature has a first unit, and it's checked automatically

Each notation feature, such as `eighth`, `tie`, `staccato`, `pickup`, `6/8`, `minor_keys`,
`pedal` or `clef_change`, is listed with the unit that introduces it, in one table
(`exercises/course/features.py`). A test checks that no level, and no real piece, uses a
feature before its unit. This keeps the course order honest as content is added.

## Scoring

All thresholds live in `exercises/scoring.py`.

### Wait-mode scoring
- **Accuracy:** share of steps played without a mistake (as now).
- **Speed:** the median time per step, from when the step becomes current to when it's played,
  compared with the unit's target. The median is used so one pause doesn't ruin a run.
- **Passing a piece:** accuracy ≥ 90% *and* median speed ≤ target.
- **Stars:**
  - ★: a pass
  - ★★: accuracy ≥ 95% and speed ≤ 0.8 × target
  - ★★★: 100% and speed ≤ 0.6 × target

### Tempo-mode scoring
The music moves at the set tempo and never waits for the player.

1. **Matching.** Each key press is matched to the closest unmatched written note of the same
   pitch within ±250 ms. Times are adjusted by the player's measured audio delay (see
   *Calibration*).
   - A written note never matched is **missed**.
   - A press that matches nothing is **extra**. This includes presses during rests. MIDI can't
     tell which hand pressed a key, so extras are counted across both hands.
2. **Timing.** perfect = 1.0, good = 0.75, early/late = 0.3, missed = 0.
3. **Note length.** Measured from press to release, against the written length:
   - **Plain notes** are correct when held ≥ 75%, or until the same hand's next note starts.
   - **Staccato notes** are correct when held ≤ 50%.
   - **Slurred or legato notes** are correct when held until the next note starts, overlap allowed.
   - **Notes still sounding** (a tie or the sustain pedal) are judged from the key release,
     not from the sound.
4. **Dynamics** (from unit 4). Loudness is compared within the piece, not against fixed
   numbers, because keyboards respond differently to the same force. A passage marked *f* must
   average louder than one marked *p* by a set margin. Crescendo and diminuendo check the trend.
5. **Pedal** (from unit 11). Pedal down and up must happen within ±250 ms of where they're
   marked.
6. **Passing a piece:**
   - pitch ≥ 90%
   - timing ≥ 85%
   - note length ≥ 85%
   - extras ≤ 5% of written notes
   - articulation, dynamics and pedal ≥ 75%, when the piece has them
7. **Stars** come from a weighted total, with at least one star needed to pass.
8. **The results screen** shows each score and up to two tips, drawn from the pattern of
   mistakes. Examples: *"You rush eighth notes"* (eighth notes are mostly early), *"Half notes
   too short"*, *"Left hand late"* (the bass staff's notes are mostly late).

**Practice tempo.** A piece can be played at 50% or 75% of the target to practise, but only 100%
counts as a pass.

## Architecture

The existing layering stays the same: `theory/` is pure logic, `exercises/` holds state and
rules with no I/O, `ui/` draws, and `storage/` saves.

### Notation model (`theory/`)
- **`Passage`** gets:
  - `meter: (num, den)`, replacing `beats_per_bar`
  - `pickup` (ticks)
  - `key` (major or minor, e.g. `"Am"`)
  - a `marks` list for everything that isn't a note: dynamics, crescendo and diminuendo,
    tempo changes and pauses, pedal, clef changes, 8va spans, slurs
- **`Note`** gets:
  - `tie_next: bool`
  - `tuplet: (3, 2) | None`
  - `articulation` (`staccato`, `accent`, `tenuto`)
  - `voice` (two voices on one staff)
  - the existing `flat` spelling hint

  Ticks stay at 480 per quarter note, which divides cleanly for triplets (160) and sixteenths
  (120).
- **`theory/staff.py`**:
  - minor keys; harmonic-minor leading notes are spelled as accidentals
  - staff positions follow clef changes along the staff
- **`theory/notation.py`**:
  - beam groups, from the meter and its beat grouping (2/4, 3/4, 4/4, 3/8, 6/8, 5/8, 7/8, 9/8,
    12/8)
  - rests in compound time, and partial bars at pickups
  - ties across bar lines
  - tuplet brackets
- **`theory/tempo_map.py`** (new): converts tick ↔ seconds, including slowing down, speeding up
  and pauses.
- **`theory/score_text.py`** (new): reads a compact text notation used to type in real pieces.
  Example: `RH: | C4q D4q E4h | ...`, with marks inline. The format is documented in the module.

### Generator (`theory/generator.py`, new)
- **`MusicSpec`** describes the music to generate:
  - keys, meters, bar count
  - hand mode: right, left, passed between the hands, or together
  - ranges and hand positions for each hand
  - largest interval
  - allowed features: the rhythm and notation features from the feature table
  - texture: single line, held bass notes, block or broken chords, waltz bass, two voices
  - chord sizes
  - chance of chromatic notes
  - which marks may be added: articulation, dynamics, pedal, tempo changes
- **Rhythms come from a library of one-bar patterns** for each meter. Each pattern lists the
  features it uses (`eighth`, `dotted_quarter`, `tie`, `sixteenth`, `triplet`, `syncopation`…).
  The generator only uses patterns whose features the spec allows, and favours the newest ones
  so they get practised.
- The existing melody logic (steps, leaps, phrases, cadences, chord tones on strong beats) is
  reused and extended.
- **Marks are added per phrase,** for example:
  - one dynamic per phrase, with crescendo toward the phrase peak
  - slurs over stepwise groups and staccato on repeated notes
  - pedal changes with each chord
  - slowing down in the last bar
- **Generation is seeded**, so a failed piece can be retried exactly.
- `theory/melody.py` and `MELODY_LEVELS` stay **unchanged**, because the PianoBooster MIDI tool
  depends on them and its output must stay byte-identical.

### Course and exercises (`exercises/`)
- **`exercises/course/`**:
  - `features.py`: each feature and the unit that introduces it
  - `units.py`: unit and level definitions with **stable string ids** such as `"u05-play-2"`,
    so saved progress survives reordering
  - `pieces.py`: the real pieces, as `score_text` plus their source and unit
  - `review.py`: builds review sets
- **`exercises/sight_reading.py`**: the wait-mode exercise (already exists), extended with
  timing each step for the speed score.
- **`exercises/tempo_reading.py`** (new): the tempo-mode exercise.
  - It runs from a clock: count-in, then the music.
  - It receives timestamped note on/off and pedal events, matches them as described in
    *Scoring*, and reports a live verdict for each note.
  - It has no I/O. The screen supplies the clock and the audio delay.
- **`exercises/scoring.py`**: thresholds, piece scoring, stars and tips. Pure functions.
- **`exercises/level_set.py`**: runs a set of pieces (6 pieces, pass 5) for either mode and
  collects the results.

### MIDI (`midi/`)
- **Accurate key-press times:**
  - Desktop: record the time with `time.monotonic()` in the MIDI callback.
  - Android: `MidiBridge.java` records a monotonic time (`System.nanoTime()`) for each message
    and returns 4 values per message. On Android, Python's `time.monotonic()` and
    `System.nanoTime()` should both count from the same clock; this needs to be confirmed on a
    device.
- **Pedal:** `parse_message` also turns control change 64 (the sustain pedal) into a
  `PedalEvent(down, timestamp)`. `MidiBridge.java` stops dropping control-change messages.
- Both backends' `poll()` return a mix of note and pedal events, and screens ignore the kind
  they don't need.

### Audio (`ui/audio.py`, new)
- `pygame.mixer` with a small buffer (512 samples) to keep sound delay low.
- Click sounds are generated in code (a short decaying sine, with a higher pitch on the first
  beat) using the `array` module, so there are no sound files and no numpy.
- The metronome is scheduled from the same clock as the exercise. Volume, and turning it off,
  are settings.

### Storage (`storage/`)
- **`course.py`**: `CourseProgress` saves to `course_progress.json`.
  - For each level id: best score, stars, number of passes, and whether it's unlocked.
  - Per-note, per-rhythm-pattern and per-key miss counts, used by Review.
  - The per-note counts in `sight_reading.json` are carried over. The old level results aren't,
    because the content has changed; the player can test out of units instead.
- **`settings.py`**: `settings.json` with `latency_ms`, `metronome_volume`, `metronome_on` and
  `show_note_names`.

### UI (`ui/`)
- **`screens/course_map_screen.py`**, replacing `sight_select`:
  - units listed on the left, and the selected unit's levels as cards on the right
  - lock icons, stars and a highlighted "next" level
  - the Review level and the "Test out" checkpoint
- **`screens/level_intro_screen.py`**: a short card before the first level that brings in new
  material, explaining it with a one-bar staff example. For example, *"New: eighth notes. Two
  eighths take one beat."*
- **Wait-mode screen** (existing): adds "Piece 3 of 6" and a speed meter.
- **`screens/tempo_screen.py`** (new):
  1. A preview countdown, starting at 30 s and getting shorter in later units, during which the
     player can look at the music.
  2. A one-bar count-in.
  3. The staff then scrolls continuously at the tempo, with the play line fixed.
  4. A beat light flashes on each beat.
  5. Each note gets a small verdict mark as it passes the line: on time, early or late, short,
     missed.
  6. A practice-tempo choice (50%, 75% or 100%).
- **`screens/results_screen.py`**: for a piece and for a whole set. Shows the score for each part
  and the tips.
- **`screens/calibration_screen.py`**: plays 16 clicks while the player taps any key along with
  them. Ignores the first 4 taps and stores the median delay. The app asks for this the first
  time tempo mode is used, and it can be redone from Settings.
- **`staff_view.py`** draws:
  - meters with 8 at the bottom, partial first bars, beams (instead of flags), ties, triplet
    brackets
  - sixteenth notes and rests
  - articulation marks, slurs, dynamics, crescendo/diminuendo, pedal marks
  - clef changes in the middle of a staff, 8va lines, pauses and tempo words
  - two voices (stems forced up and down)
  - seconds within a chord (noteheads offset)

  For tempo mode, `layout()` also provides a tick → x function, so the staff can scroll smoothly
  between notes.
- **Glyphs:** Noto Music should have the needed signs (p U+1D18F, mezzo U+1D190, f U+1D191,
  accent U+1D17B, fermata U+1D110, Ped. U+1D1AE, pedal-up mark U+1D1AF). Check each one renders
  before relying on it, and draw by hand any that don't.

## Phases

Each phase leaves the app working and shippable.

### Phase 1: Course structure (wait mode)
- **Course model:** the feature table, units with stable level ids, the in-order unlocking
  rules and test-out.
- **Sets of pieces:** `exercises/level_set.py`.
- **Wait mode:** step timing and speed scoring.
- **Storage and UI:** `CourseProgress` (carrying over the old note stats), the course map, level
  intro cards, and "Piece 3 of 6" on the wait-mode screen.
- **Content:** units 1–2, plus the wait-mode levels of units 3–4, using the existing generator
  features.
- **Removed:** the old 25-level list (`exercises/sight_reading_levels.py`) and
  `sight_select_screen.py`.
- **Done when:** units 1–2 can be played start to finish, levels open in order, progress
  survives a restart, and the feature check passes.

### Phase 2: Tempo engine
- **MIDI timing:** `time.monotonic()` key-press times on both platforms (`MidiBridge.java`
  change).
- **Exercise:** `theory/tempo_map.py`, `exercises/tempo_reading.py`, `exercises/scoring.py`.
- **Audio:** the metronome and count-in (`ui/audio.py`), calibration screen and settings.
- **Screens:** the tempo screen (preview, count-in, continuous scrolling, verdict marks,
  practice tempo), the results screen with tips, and Rhythm levels (any key).
- **Real pieces:** `theory/score_text.py`, plus the first real pieces for the unit 1–4
  checkpoints (simple folk melodies).
- **Content:** all of units 3–4, including staccato/legato length checks and f/p loudness checks.
- **Done when:**
  - scoring tests with made-up timed events pass
  - the timing judgements feel right on the desktop with a real keyboard
  - calibration gives a steady delay on the tablet, and key-press times there agree with the
    desktop to within ~5 ms

### Phase 3: Notation and generator I (units 5–8)
- **Notation:** beams, ties, dotted quarter + eighth, slurs, accents, mf/mp, crescendo and
  diminuendo; minor keys; pickup bars.
- **Textures:** 2-note chords, held bass, broken-chord and waltz-bass left hands, hands together.
- **Generator:** `theory/generator.py` with the rhythm pattern library and the marks added per
  phrase.
- **Review mode.**
- **Content:** units 5–8, each with its real piece.

### Phase 4: Notation and generator II (units 9–11)
- **Rhythm and time:** 3/8 and 6/8 (compound beaming and rests), sixteenth notes, syncopation,
  triplets.
- **Notes and keys:** chromatic notes, 4-note chords, keys up to 4 sharps or flats.
- **Tempo and pedal:** slowing down at the end (tempo map), clef changes, the sustain pedal
  (pedal events in both MIDI backends, Ped. marks, pedal scoring).
- **Content:** units 9–11 with their real pieces.

### Phase 5: Advanced (units 12–14)
- **Time:** 5/4, 5/8, 7/8, 7/4, 9/8, 12/8 with beat grouping.
- **Notation:** two voices, 8va, 3 ledger lines, 3-note chords in one hand, spread chords.
- **Tempo:** tempo changes and pauses.
- **Keys:** keys with 5 sharps or flats.
- **Pieces:** page-long checkpoint pieces.
- **Content:** units 12–14.

### Possible later additions
- Playing a passage through the piano's own speakers (MIDI out) to hear it first.
- Looping a hard bar.
- A "practise my weak spots" screen built on the Review statistics.

## Real pieces

Real pieces are typed in by hand from the original public-domain scores, in the
`score_text` format. Modern editions are never copied.

| Units | Candidates |
|---|---|
| 1–4 | Folk melodies (Ode to Joy theme, Twinkle Twinkle, Lightly Row, Au clair de la lune, Hot Cross Buns), split between the hands, then simple hands-together versions |
| 5–8 | Türk *Handstücke*; Czerny Op. 599 (early numbers); Gurlitt Op. 117; Minuet in G (Petzold, BWV Anh. 114) |
| 9–11 | Musette in D (BWV Anh. 126); Minuet in D minor (BWV Anh. 132); Mozart Minuet in F (K. 2); Burgmüller Op. 100 (Arabesque, Candeur); Schumann *Album for the Young* ("Melody", "Soldier's March") |
| 12–14 | Clementi Sonatina Op. 36 No. 1 (I); Bach Prelude in C (BWV 846); Chopin Prelude in E minor (Op. 28 No. 4); Satie Gymnopédie No. 1; Bartók *Mikrokosmos* is **not** usable (still under copyright in some countries) |

**Arrangements and the feature check:**
- Where a piece uses something introduced in a later unit, it either moves to that later unit
  or is simplified, and the simplification is noted.
- The feature check applies to real pieces too.

**Checking each piece:**
- a test that bar lengths add up to the meter
- playing it through the app's MIDI-out or tool export to listen for mistakes
- a look at the rendered staff

## Testing

- **Theory:** spelling in minor keys, beam groups for every meter, ties across bar lines,
  tick ↔ seconds with tempo changes, and a `score_text` round trip (text → notes → layout
  doesn't fail).
- **Generator:** for every level, many seeds stay within the level's spec (range, keys,
  features, largest interval, texture), and the bar lengths add up.
- **Curriculum check:** no level or piece uses a feature before its unit, and every unit has a
  checkpoint and a real piece.
- **Scoring:** made-up timed event streams covering:
  - exact, early, late and missed notes
  - extra notes, including during rests
  - short notes, staccato, legato overlap
  - the audio-delay offset
  - f/p and crescendo using relative loudness
  - pedal timing
  - practice tempos never counting as a pass
- **Storage:** carrying over old note stats; the unlock and test-out rules; ids staying stable.
- **Visual:** a `tools/render_levels.py` script draws one sample of every level to PNG, to
  check the engraving by eye after changes to the staff drawing.
- **On hardware:**
  - each phase's "done when" list, tried on the desktop with the keyboard and on the tablet
  - for tempo mode: calibration, how the scoring feels at each tempo, and whether the metronome
    delay is acceptable

## Risks

- **Audio delay on Android.** Delays of 100–200 ms are common. Calibration corrects them, but if
  the delay varies too much, tempo mode can fall back to following the visual beat light only.
- **Engraving.** Beams, slurs and ties take the most work in the staff drawing, and they're
  phased in gradually. The visual check script catches regressions.
- **Typing in real pieces.** These take time and are easy to get wrong. Each is checked as
  described under *Real pieces*.
- **Scope.** This is a large project. Each phase works on its own, and units 1–9 (roughly
  Grade 4) are a good first target.
