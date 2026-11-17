import pygame
from midi.events import NoteEvent


class Screen:
    """Interface the App drives each frame.

    handle_event/update return the name of the screen to switch to, "quit",
    or None to stay put.
    """

    def on_enter(self) -> None:
        pass

    def handle_event(self, event: pygame.event.Event) -> str | None:
        return None

    def update(self, note_events: list[NoteEvent]) -> str | None:
        return None

    def render(self, surface: pygame.Surface) -> None:
        raise NotImplementedError
