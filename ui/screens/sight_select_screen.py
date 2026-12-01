from collections.abc import Callable
import pygame
from exercises.sight_reading_levels import LEVEL_PHASES, LEVELS
from storage import SightReadingProgress
from ui import colors as C
from ui.fonts import Fonts
from ui.scale import px
from ui.screens.base import Screen
from ui.widgets import draw_back_button

_COLS     = 5
_CARD_H   = px(86)
_CARD_GAP = px(10)
_MARGIN   = px(40)
_HEADER_H = px(100)
_FOOTER_H = px(40)


class SightSelectScreen(Screen):
    def __init__(self, fonts: Fonts, progress: SightReadingProgress,
                 on_select: Callable[[int], None]) -> None:
        """on_select(level_idx) is called just before switching to sight_reading."""
        self._fonts     = fonts
        self._progress  = progress
        self._on_select = on_select
        self._cursor    = 0
        self._card_rects: list[pygame.Rect] = []

    def _select(self, idx: int) -> str:
        self._cursor = idx
        self._on_select(idx)
        return "sight_reading"

    def handle_event(self, event: pygame.event.Event) -> str | None:
        n = len(LEVELS)
        if self.tapped_back(event):
            return "menu"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "menu"
            if event.key in (pygame.K_LEFT, pygame.K_a):
                self._cursor = max(0, self._cursor - 1)
            elif event.key in (pygame.K_RIGHT, pygame.K_d):
                self._cursor = min(n - 1, self._cursor + 1)
            elif event.key in (pygame.K_UP, pygame.K_w):
                self._cursor = max(0, self._cursor - _COLS)
            elif event.key in (pygame.K_DOWN, pygame.K_s):
                self._cursor = min(n - 1, self._cursor + _COLS)
            elif event.key in (pygame.K_RETURN, pygame.K_SPACE):
                return self._select(self._cursor)
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self._card_rects):
                if rect.collidepoint(event.pos):
                    return self._select(i)
        if event.type == pygame.MOUSEMOTION:
            for i, rect in enumerate(self._card_rects):
                if rect.collidepoint(event.pos):
                    self._cursor = i
        return None

    def render(self, surface: pygame.Surface) -> None:
        W, H = surface.get_size()
        self._card_rects = []

        title = self._fonts.title.render("Sight Reading", True, C.TEXT)
        surface.blit(title, (W // 2 - title.get_width() // 2, px(20)))
        passed = sum(self._progress.stars(i) > 0 for i in range(len(LEVELS)))
        count = self._fonts.small.render(f"{passed} / {len(LEVELS)} passed", True, C.TEXT_DIM)
        surface.blit(count, (W - count.get_width() - _MARGIN, px(20) + title.get_height() // 2))

        card_w = (W - 2 * _MARGIN - (_COLS - 1) * _CARD_GAP) // _COLS
        rows   = (len(LEVELS) + _COLS - 1) // _COLS
        grid_h = rows * (_CARD_H + _CARD_GAP) - _CARD_GAP
        grid_y = _HEADER_H + max(0, (H - _HEADER_H - _FOOTER_H - grid_h) // 2)
        for i in range(len(LEVELS)):
            rect = pygame.Rect(_MARGIN + (i % _COLS) * (card_w + _CARD_GAP),
                               grid_y + (i // _COLS) * (_CARD_H + _CARD_GAP), card_w, _CARD_H)
            self._card_rects.append(rect)
            self._draw_card(surface, rect, i, hovered=i == self._cursor)

        hint = self._fonts.small.render("Arrow keys  Navigate    Enter  Select    Esc  Back",
                                        True, C.TEXT_DIM)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H - px(28)))
        self._back_rect = draw_back_button(surface, self._fonts.body, px(12), px(12))

    def _draw_card(self, surface: pygame.Surface, rect: pygame.Rect, idx: int,
                   hovered: bool) -> None:
        pygame.draw.rect(surface, C.BUTTON_HOVER if hovered else C.BUTTON, rect, border_radius=px(8))
        pygame.draw.rect(surface, C.ACCENT if hovered else C.KEY_BORDER, rect,
                         px(2) if hovered else px(1), border_radius=px(8))
        pad = px(10)

        num   = self._fonts.heading.render(f"{idx + 1}", True, C.TEXT)
        phase = self._fonts.small.render(LEVEL_PHASES[idx], True, C.TEXT_DIM)
        surface.blit(num, (rect.x + pad, rect.y + pad - px(2)))
        surface.blit(phase, (rect.right - phase.get_width() - pad,
                             rect.y + pad + (num.get_height() - phase.get_height()) // 2))

        name = self._fonts.small.render(LEVELS[idx].name, True, C.TEXT)
        surface.blit(name, (rect.x + pad, rect.bottom - name.get_height() - pad - px(20)))

        best  = self._progress.best(idx)
        stars = best["stars"] if best else 0
        star_surf = self._fonts.body.render("★" * stars + "☆" * (3 - stars), True,
                                            C.GOLD if stars else C.TEXT_DIM)
        surface.blit(star_surf, (rect.x + pad, rect.bottom - star_surf.get_height() - pad + px(4)))
        if best:
            acc = self._fonts.small.render(f"{best['accuracy']:.0%}", True, C.TEXT_DIM)
            surface.blit(acc, (rect.right - acc.get_width() - pad,
                               rect.bottom - acc.get_height() - pad))
