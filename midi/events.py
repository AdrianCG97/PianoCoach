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
