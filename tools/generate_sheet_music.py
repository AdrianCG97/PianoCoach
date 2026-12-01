"""Generate sight-reading exercises as MIDI files for PianoBooster.

Usage (from the project root):
    python -m tools.generate_sheet_music                 # all levels, variant 0
    python -m tools.generate_sheet_music --variant 1     # a fresh set of melodies
    python -m tools.generate_sheet_music --levels 1 2

The melodies come from theory/melody.py (the same generator the app's
sight-reading levels use); this script only writes them out as MIDI.

Right hand is written on MIDI channel 4 and left hand on channel 3, the
convention PianoBooster uses to recognise piano hands.
"""
import argparse
import struct
from pathlib import Path

from theory.melody import KEYS, MELODY_LEVELS, TICKS_PER_QUARTER, Passage, generate_passage

VELOCITY = 80

HAND_CHANNEL = {'rh': 3, 'lh': 2}           # 0-based → MIDI channels 4 and 3
HAND_TRACK_NAME = {'rh': 'Right Hand', 'lh': 'Left Hand'}


# ── MIDI writing ─────────────────────────────────────────────────────────────

def _vlq(n: int) -> bytes:
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def _meta(kind: int, data: bytes) -> bytes:
    return bytes([0xFF, kind]) + _vlq(len(data)) + data


def _track(events: list[tuple[int, int, bytes]], end_tick: int) -> bytes:
    """events: (tick, sort_order, raw_bytes); note-offs sort before note-ons."""
    body, now = b'', 0
    for tick, _, raw in sorted(events, key=lambda e: (e[0], e[1])):
        body += _vlq(tick - now) + raw
        now = tick
    body += _vlq(max(0, end_tick - now)) + _meta(0x2F, b'')
    return b'MTrk' + struct.pack('>I', len(body)) + body


def to_midi_bytes(ex: Passage) -> bytes:
    _, sharps = KEYS[ex.key]
    tempo = round(60_000_000 / ex.bpm)
    tracks = [_track([
        (0, 0, _meta(0x03, f"Level {ex.level}".encode())),
        (0, 0, _meta(0x51, tempo.to_bytes(3, 'big'))),
        (0, 0, _meta(0x58, bytes([ex.beats_per_bar, 2, 24, 8]))),
        (0, 0, _meta(0x59, struct.pack('>bB', sharps, 0))),
    ], ex.total_ticks)]

    for hand in ex.hands:
        ch = HAND_CHANNEL[hand]
        events = [
            (0, 0, _meta(0x03, HAND_TRACK_NAME[hand].encode())),
            (0, 0, bytes([0xC0 | ch, 0])),                # Acoustic Grand Piano
        ]
        for n in ex.notes:
            if n.hand == hand:
                events.append((n.start, 2, bytes([0x90 | ch, n.pitch, VELOCITY])))
                events.append((n.start + n.length, 1, bytes([0x80 | ch, n.pitch, 0])))
        tracks.append(_track(events, ex.total_ticks))

    header = b'MThd' + struct.pack('>IHHH', 6, 1, len(tracks), TICKS_PER_QUARTER)
    return header + b''.join(tracks)


def exercise_filename(ex: Passage, index: int) -> str:
    return f"L{ex.level}_{index + 1:02d}_{ex.hand}_{ex.key}_major_{ex.beats_per_bar}-4.mid"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    parser.add_argument('--out', type=Path, default=Path('sheet_music'))
    parser.add_argument('--levels', type=int, nargs='+', default=list(MELODY_LEVELS))
    parser.add_argument('--variant', type=int, default=0, help='change for new melodies')
    args = parser.parse_args()

    for level in args.levels:
        spec = MELODY_LEVELS[level]
        folder = args.out / f"level{level}"
        folder.mkdir(parents=True, exist_ok=True)
        print(f"Level {level}: {spec.description}")
        for i in range(len(spec.files)):
            ex = generate_passage(level, i, args.variant)
            path = folder / exercise_filename(ex, i)
            path.write_bytes(to_midi_bytes(ex))
            print(f"  {path}  ({ex.bars} bars, {ex.duration_seconds:.0f}s, {ex.bpm} BPM)")


if __name__ == '__main__':
    main()
