import pygame
from midi.events import NoteEvent
from ui.widgets import is_tap


class Screen:
    """Interface the App drives each frame.

    handle_event/update return the name of the screen to switch to, "quit",
    or None to stay put.
    """

    # Screens that draw a Back button (ui.widgets.draw_back_button) store its rect here
    _back_rect = pygame.Rect(0, 0, 0, 0)

    def tapped_back(self, event: pygame.event.Event) -> bool:
        return is_tap(event) and self._back_rect.collidepoint(event.pos)

    def on_enter(self) -> None:
        pass

    def handle_event(self, event: pygame.event.Event) -> str | None:
        return None

    def update(self, note_events: list[NoteEvent]) -> str | None:
        return None

    def render(self, surface: pygame.Surface) -> None:
        raise NotImplementedError
