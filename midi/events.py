from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True)
class NoteEvent:
    pitch: int      # MIDI note number 0-127
    velocity: int   # 0-127; velocity 0 is equivalent to note off
    timestamp: float

    @property
    def is_on(self) -> bool:
        return self.velocity > 0

    @property
    def is_off(self) -> bool:
        return self.velocity == 0


def parse_message(data: Sequence[int], timestamp: float) -> NoteEvent | None:
    """Turn one raw MIDI message into a NoteEvent, or None if it isn't a note on/off."""
    if len(data) < 3:
        return None
    status = data[0] & 0xF0
    if status not in (0x80, 0x90):
        return None
    # Normalize note-off messages (status 0x80) to velocity 0
    velocity = data[2] if status == 0x90 else 0
    return NoteEvent(pitch=data[1], velocity=velocity, timestamp=timestamp)
