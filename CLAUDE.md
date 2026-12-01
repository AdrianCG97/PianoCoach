# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"          # installs runtime deps + pytest
```

Runtime deps: `python-rtmidi` (MIDI input), `pygame` (UI — not yet built).

## Commands

```bash
pytest                           # run all tests
pytest tests/test_theory.py -v  # run a single test file
pytest -k test_detect_c_major   # run a single test by name
```

## Architecture

The codebase is organized in strict layers — each layer only imports from layers below it.

```
UI (pygame)  →  exercises/  →  theory/  ←  midi/
     ↓
  storage/
```

**`midi/`** — hardware boundary. `MidiDevice` opens a port, fires a background callback that enqueues `NoteEvent` objects. The main loop calls `device.poll()` each frame to drain the queue. Nothing in this layer knows music theory.

**`theory/`** — pure logic, no I/O, no state.
- `notes.py` — MIDI number ↔ note name (`midi_to_note`, `name_to_pitch_class`). Handles both sharp and flat spellings; all functions accept pitch classes (int 0–11).
- `chords.py` — `detect_chords(set[int]) → list[Chord]` tries every possible root against interval-set lookup. Inversion- and octave-agnostic because detection is done on `pitch % 12`. `Chord.pitch_classes()` returns the expected notes for quiz comparison.
- `scales.py` — `Scale.notes_in_range(low, high)` returns ascending MIDI numbers; uses `(octave+1)*12 + root + interval` to correctly span octave boundaries.

**`exercises/`** — one file per exercise type, all subclassing `base.Exercise`.
- `base.py` — abstract interface: `start()`, `handle_note_event(event)`, `tick()` (time-based transitions), `get_state() → dict`.
- `chord_quiz.py` — accumulates held notes; evaluates when `len(played_pitch_classes) >= len(target_pitch_classes)`; auto-advances after 1.5 s on correct via `tick()`.
- `chord_levels.py` — progressive levels defined in `_PHASES` (phase name → levels → `(Chord, compact name)`); `LEVELS`/`LEVEL_PHASES` are derived from it. Triad levels can also be played in 1st/2nd inversion (`levels_for_inversion`). Every level has a right- and left-hand version (`HANDS`); the hand is only shown in the prompt, never checked, since MIDI can't tell hands apart.
- `scale_practice.py` — sequential pitch-class matching; wrong note doesn't advance index.

**`storage/`** — JSON persistence at the project root (`progress.json`, `scores.json`), written atomically via `_json.write_json`.
- `progress.py` — `Progress` tracks completed chord levels per hand and inversion; old hand-less files load as right hand.
- `scores.py` — `load_high_score` / `save_high_score` per chord-quiz difficulty.

**`ui/`** — pygame rendering; no exercise logic lives here.
- `colors.py` — single source for all colour constants.
- `widgets.py` — shared drawing helpers: `blit_centered`, `draw_hearts`, `draw_timer_bar`, `draw_overlay`, `ScreenShake`, `chord_key_colors`.
- `screens/base.py` — `Screen` base class; `handle_event`/`update` return the next screen name, `"quit"`, or `None`.
- `fonts.py` — `load_fonts()` returns a `Fonts` dataclass; call once after `pygame.init()`.
- `piano_view.py` — `PianoView(rect)` pre-computes key rects for MIDI 21–108; `render(surface, key_colors)` accepts a `dict[pitch_class, RGB]` so screens control colouring.
- `screens/menu.py` — keyboard (↑↓ Enter) and mouse navigation between exercises.
- `screens/chord_quiz_screen.py` — renders chord name, note list ordered from root, piano with target/pressed/correct/wrong colouring.
- `screens/scale_screen.py` — renders scale name, note-sequence boxes (done/current/future), piano with progress colouring; Space starts next scale when complete.
- `screens/level_select_screen.py` — grid of chord levels with inversion tabs; has hand + inversion tabs; calls its `on_select(level, inversion, hand)` callback (wired to `ChordLevelsScreen.set_level`) before switching.
- `screens/chord_levels_screen.py` — plays one level; records completion to `Progress` itself.
- `app.py` — `App` owns the pygame window, `MidiDevice`, screen dict, and the 60-fps loop; it only routes screen names and knows nothing screen-specific.

**`tools/`** — standalone scripts, not used by the app.
- `generate_sheet_music.py` — writes sight-reading MIDI files for PianoBooster to `sheet_music/` (`python -m tools.generate_sheet_music [--variant N]`). Levels are defined in `LEVELS`; each lists its files as `(hand, key, beats)`. RH is MIDI channel 4, LH channel 3. Writes raw MIDI bytes (no `mido` dependency).

## Android

The same code runs on Android phones/tablets (piano via USB-OTG), packaged with Buildozer + python-for-android (`buildozer.spec`).

```bash
pip install buildozer            # also needs JDK 17; buildozer downloads the Android SDK/NDK
buildozer android debug          # → bin/pianocoach-*.apk
buildozer android deploy run logcat   # install on a USB-connected device and watch logs
```

- `appenv.is_android()` (checks `ANDROID_ARGUMENT`, set by python-for-android) is the single platform switch.
- `midi.open_device()` picks the backend: `midi/device.py` (rtmidi, desktop) or `midi/android_device.py`, which polls `android/src/org/pianocoach/MidiBridge.java` via pyjnius. The Java helper exists because pyjnius can't subclass the abstract `MidiReceiver`. Never import `midi.device` directly or `rtmidi` gets loaded on Android.
- Both backends expose `connected`, `list_ports()`, `connect(idx)`, `poll()`, `close()`. The app retries the connection every second while disconnected (hot-plug).
- Layouts are designed in 1280×720 pixels. Wrap every length (sizes, gaps, font sizes, border widths) in `ui.scale.px()`. On Android the app draws at the screen's native resolution and `px` multiplies by `SCALE` (screen ÷ 1280×720, computed once at import), which keeps text sharp; on desktop `SCALE` is 1. The Back button arrives as `K_AC_BACK` and the app turns it into `K_ESCAPE`.
- Fonts are bundled in `assets/fonts/` (GNU FreeSans) because Android has no system fonts pygame can find. Its fallback font lacks ✓ ✗ ‹ →.
- Touch arrives as left mouse clicks. Every non-menu screen draws an on-screen Back button (`widgets.draw_back_button`, hit-tested by `Screen.tapped_back`), and any tap dismisses the game-over/complete overlays.
- Save files go to `ANDROID_PRIVATE` on Android (`storage._json.data_dir`).

## Key conventions

- Chord/scale detection is pitch-class-based (mod 12) — inversions and doubled notes are transparent.
- `prefer_flats=True` on any `notes.py` function switches to flat spellings.
- Run tests to validate theory logic before wiring up hardware; the theory layer has no dependencies.
- To launch the app: `python main.py` (MIDI device optional; a status label shows connection state).
