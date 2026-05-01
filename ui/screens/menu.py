import pygame
from ui import colors as C
from ui.fonts import Fonts

_ITEMS = [
    ("chord_quiz", "Chord Quiz"),
    ("scale",      "Scale Practice"),
]


class MenuScreen:
    def __init__(self, fonts: Fonts) -> None:
        self._fonts = fonts
        self._selected = 0
        self._button_rects: list[pygame.Rect] = []
        self._quit_rect = pygame.Rect(0, 0, 0, 0)

    def on_enter(self) -> None:
        self._selected = 0

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "quit"
            if event.key in (pygame.K_UP, pygame.K_w):
                self._selected = (self._selected - 1) % len(_ITEMS)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._selected = (self._selected + 1) % len(_ITEMS)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return _ITEMS[self._selected][0]
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self._button_rects):
                if rect.collidepoint(event.pos):
                    return _ITEMS[i][0]
            if self._quit_rect.collidepoint(event.pos):
                return "quit"
        if event.type == pygame.MOUSEMOTION:
            for i, rect in enumerate(self._button_rects):
                if rect.collidepoint(event.pos):
                    self._selected = i
        return None

    def update(self, _note_events) -> str | None:
        return None

    def render(self, surface: pygame.Surface) -> None:
        W, H = surface.get_size()
        self._button_rects = []

        title = self._fonts.title.render("Piano Coach", True, C.TEXT)
        surface.blit(title, (W // 2 - title.get_width() // 2, H // 5))

        sub = self._fonts.body.render("Choose an exercise", True, C.TEXT_DIM)
        surface.blit(sub, (W // 2 - sub.get_width() // 2, H // 5 + title.get_height() + 12))

        bw, bh, gap = 320, 60, 16
        start_y = H // 2 - (len(_ITEMS) * (bh + gap)) // 2
        for i, (_key, label) in enumerate(_ITEMS):
            rect = pygame.Rect(W // 2 - bw // 2, start_y + i * (bh + gap), bw, bh)
            self._button_rects.append(rect)
            bg = C.BUTTON_HOVER if i == self._selected else C.BUTTON
            pygame.draw.rect(surface, bg, rect, border_radius=10)
            if i == self._selected:
                pygame.draw.rect(surface, C.ACCENT, rect, 2, border_radius=10)
            text = self._fonts.heading.render(label, True, C.BUTTON_TEXT)
            surface.blit(text, (rect.centerx - text.get_width() // 2,
                                rect.centery - text.get_height() // 2))

        # Quit button — smaller, sits below the exercise buttons
        qw, qh = 140, 44
        self._quit_rect = pygame.Rect(W // 2 - qw // 2,
                                      start_y + len(_ITEMS) * (bh + gap) + 20,
                                      qw, qh)
        pygame.draw.rect(surface, C.BUTTON, self._quit_rect, border_radius=10)
        pygame.draw.rect(surface, C.KEY_BORDER, self._quit_rect, 1, border_radius=10)
        quit_text = self._fonts.body.render("Quit", True, C.TEXT_DIM)
        surface.blit(quit_text, (self._quit_rect.centerx - quit_text.get_width() // 2,
                                 self._quit_rect.centery - quit_text.get_height() // 2))

        hint = self._fonts.small.render("↑↓  Navigate    Enter  Select    Esc  Quit",
                                        True, C.TEXT_DIM)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H - 36))
