from abc import ABC, abstractmethod
from midi.events import NoteEvent


class Exercise(ABC):
    @abstractmethod
    def start(self) -> None:
        """Pick a new prompt and reset transient state. Does NOT reset score."""
        ...

    @abstractmethod
    def handle_note_event(self, event: NoteEvent) -> None:
        ...

    def tick(self) -> None:
        """Called each frame; override for time-based transitions."""
        pass

    @abstractmethod
    def get_state(self) -> dict:
        """Return current state dict for the UI to render."""
        ...
