import pygame
from ui import colors as C
from ui.fonts import Fonts
from ui.screens.base import Screen
from ui.scale import px
from ui.widgets import blit_centered

_ITEMS = [
    ("chord_quiz",   "Chord Quiz"),
    ("scale",        "Scale Practice"),
    ("level_select", "Chord Levels"),
    ("sight_select", "Sight Reading"),
]


class MenuScreen(Screen):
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

    def render(self, surface: pygame.Surface) -> None:
        W, H = surface.get_size()
        self._button_rects = []

        bottom = blit_centered(surface, self._fonts.title.render("Piano Coach", True, C.TEXT),
                               W // 2, H // 5)
        blit_centered(surface, self._fonts.body.render("Choose an exercise", True, C.TEXT_DIM),
                      W // 2, bottom + px(12))

        bw, bh, gap = px(320), px(60), px(16)
        start_y = H // 2 - (len(_ITEMS) * (bh + gap)) // 2
        for i, (_key, label) in enumerate(_ITEMS):
            rect = pygame.Rect(W // 2 - bw // 2, start_y + i * (bh + gap), bw, bh)
            self._button_rects.append(rect)
            bg = C.BUTTON_HOVER if i == self._selected else C.BUTTON
            pygame.draw.rect(surface, bg, rect, border_radius=px(10))
            if i == self._selected:
                pygame.draw.rect(surface, C.ACCENT, rect, px(2), border_radius=px(10))
            text = self._fonts.heading.render(label, True, C.BUTTON_TEXT)
            surface.blit(text, text.get_rect(center=rect.center))

        # Quit button — smaller, sits below the exercise buttons
        qw, qh = px(140), px(44)
        self._quit_rect = pygame.Rect(W // 2 - qw // 2,
                                      start_y + len(_ITEMS) * (bh + gap) + px(20),
                                      qw, qh)
        pygame.draw.rect(surface, C.BUTTON, self._quit_rect, border_radius=px(10))
        pygame.draw.rect(surface, C.KEY_BORDER, self._quit_rect, px(1), border_radius=px(10))
        quit_text = self._fonts.body.render("Quit", True, C.TEXT_DIM)
        surface.blit(quit_text, quit_text.get_rect(center=self._quit_rect.center))

        blit_centered(surface, self._fonts.small.render(
            "↑↓  Navigate    Enter  Select    Esc  Quit", True, C.TEXT_DIM), W // 2, H - px(36))
