from collections.abc import Callable
import pygame
from exercises.chord_levels import (HAND_NAMES, HANDS, LEVEL_PHASES, INVERSION_NAMES,
                                    INVERSION_LEVELS, chord_display_name, levels_for_inversion,
                                    LEVELS)
from storage import Progress
from ui import colors as C
from ui.fonts import Fonts
from ui.screens.base import Screen
from ui.scale import px
from ui.widgets import draw_back_button

_COLS       = 4
_CARD_H     = px(76)
_CARD_GAP   = px(10)
_MARGIN     = px(40)
_HEADER_H   = px(130)
_TAB_W      = px(190)
_TAB_H      = px(34)
_TAB_GAP    = px(10)
_HAND_TAB_W = px(130)
_GROUP_GAP  = px(30)   # between the hand tabs and the inversion tabs
_FOOTER_H   = px(40)

_DOT_R       = px(5)
_DOT_GAP     = px(6)


class LevelSelectScreen(Screen):
    def __init__(self, fonts: Fonts, progress: Progress,
                 on_select: Callable[[int, int, str], None]) -> None:
        """on_select(level_idx, inversion, hand) is called just before switching to chord_levels."""
        self._fonts     = fonts
        self._progress  = progress
        self._on_select = on_select
        self._hand      = HANDS[0]
        self._inversion = 0
        self._cursor    = 0  # index into self._levels
        self._card_rects:     list[pygame.Rect] = []
        self._tab_rects:      list[pygame.Rect] = []
        self._hand_tab_rects: list[pygame.Rect] = []

    @property
    def _levels(self) -> list[int]:
        return levels_for_inversion(self._inversion)

    def _set_inversion(self, inversion: int) -> None:
        self._inversion = inversion % len(INVERSION_NAMES)
        self._cursor = min(self._cursor, len(self._levels) - 1)

    def _toggle_hand(self) -> None:
        self._hand = HANDS[(HANDS.index(self._hand) + 1) % len(HANDS)]

    def _select(self, cursor: int) -> str:
        self._on_select(self._levels[cursor], self._inversion, self._hand)
        return "chord_levels"

    def handle_event(self, event: pygame.event.Event) -> str | None:
        n = len(self._levels)
        if self.tapped_back(event):
            return "menu"
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "menu"
            if event.key == pygame.K_TAB:
                step = -1 if event.mod & pygame.KMOD_SHIFT else 1
                self._set_inversion(self._inversion + step)
            elif event.key == pygame.K_h:
                self._toggle_hand()
            elif pygame.K_1 <= event.key < pygame.K_1 + len(INVERSION_NAMES):
                self._set_inversion(event.key - pygame.K_1)
            elif event.key in (pygame.K_LEFT, pygame.K_a):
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
            for hand, rect in zip(HANDS, self._hand_tab_rects):
                if rect.collidepoint(event.pos):
                    self._hand = hand
                    return None
            for i, rect in enumerate(self._tab_rects):
                if rect.collidepoint(event.pos):
                    self._set_inversion(i)
                    return None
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
        self._tab_rects  = []
        self._hand_tab_rects = []
        levels = self._levels

        # ── Title ─────────────────────────────────────────────────────────────
        title = self._fonts.title.render("Chord Levels", True, C.TEXT)
        surface.blit(title, (W // 2 - title.get_width() // 2, px(20)))

        # ── Hand tabs, then inversion tabs with the selected hand's completion count
        hands_w = len(HANDS) * _HAND_TAB_W + (len(HANDS) - 1) * _TAB_GAP
        invs_w  = len(INVERSION_NAMES) * _TAB_W + (len(INVERSION_NAMES) - 1) * _TAB_GAP
        x       = W // 2 - (hands_w + _GROUP_GAP + invs_w) // 2
        tab_y   = px(20) + title.get_height() + px(16)
        for hand in HANDS:
            rect = pygame.Rect(x, tab_y, _HAND_TAB_W, _TAB_H)
            self._hand_tab_rects.append(rect)
            self._draw_tab(surface, rect, HAND_NAMES[hand], hand == self._hand)
            x += _HAND_TAB_W + _TAB_GAP
        x += _GROUP_GAP - _TAB_GAP
        for inv, name in enumerate(INVERSION_NAMES):
            rect = pygame.Rect(x, tab_y, _TAB_W, _TAB_H)
            self._tab_rects.append(rect)
            done = len(self._progress.completed(inv, self._hand))
            self._draw_tab(surface, rect, f"{name}   {done} / {len(levels_for_inversion(inv))}",
                           inv == self._inversion)
            x += _TAB_W + _TAB_GAP

        # ── Card grid ─────────────────────────────────────────────────────────
        card_w = (W - 2 * _MARGIN - (_COLS - 1) * _CARD_GAP) // _COLS
        rows   = (len(levels) + _COLS - 1) // _COLS
        grid_h = rows * (_CARD_H + _CARD_GAP) - _CARD_GAP
        grid_y = _HEADER_H + max(0, (H - _HEADER_H - _FOOTER_H - grid_h) // 2)

        for i, level_idx in enumerate(levels):
            col = i % _COLS
            row = i // _COLS
            x   = _MARGIN + col * (card_w + _CARD_GAP)
            y   = grid_y  + row * (_CARD_H  + _CARD_GAP)
            rect = pygame.Rect(x, y, card_w, _CARD_H)
            self._card_rects.append(rect)
            self._draw_card(surface, rect, level_idx, hovered=(i == self._cursor))

        # ── Footer hint ───────────────────────────────────────────────────────
        hint = self._fonts.small.render(
            "Arrow keys  Navigate    H  Hand    Tab / 1-3  Inversion    Enter  Select    Esc  Back",
            True, C.TEXT_DIM)
        surface.blit(hint, (W // 2 - hint.get_width() // 2, H - px(28)))
        self._back_rect = draw_back_button(surface, self._fonts.body, px(12), px(12))

    def _draw_tab(self, surface: pygame.Surface, rect: pygame.Rect, name: str, active: bool) -> None:
        pygame.draw.rect(surface, C.ACCENT if active else C.BUTTON, rect, border_radius=_TAB_H // 2)
        txt = self._fonts.small.render(name, True, C.TEXT if active else C.TEXT_DIM)
        surface.blit(txt, txt.get_rect(center=rect.center))

    def _draw_card(self, surface: pygame.Surface, rect: pygame.Rect, idx: int,
                   hovered: bool) -> None:
        # Background, with an accent border on the cursor
        pygame.draw.rect(surface, C.BUTTON_HOVER if hovered else C.BUTTON, rect, border_radius=px(8))
        if hovered:
            pygame.draw.rect(surface, C.ACCENT, rect, px(2), border_radius=px(8))
        else:
            pygame.draw.rect(surface, C.KEY_BORDER, rect, px(1), border_radius=px(8))
        pad = px(10)

        # Level number + phase
        lv_surf = self._fonts.heading.render(f"{idx + 1}", True, C.TEXT)
        ph_surf = self._fonts.small.render(LEVEL_PHASES[idx], True, C.TEXT_DIM)
        surface.blit(lv_surf, (rect.x + pad, rect.y + pad))
        surface.blit(ph_surf, (rect.right - ph_surf.get_width() - pad,
                               rect.y + pad + (lv_surf.get_height() - ph_surf.get_height()) // 2))

        # One dot per inversion (root, 1st, 2nd) — filled when that inversion is complete
        if idx in INVERSION_LEVELS:
            cy = rect.y + pad + lv_surf.get_height() // 2
            x0 = rect.x + pad + lv_surf.get_width() + px(12) + _DOT_R
            for inv in range(len(INVERSION_NAMES)):
                center = (x0 + inv * (2 * _DOT_R + _DOT_GAP), cy)
                if self._progress.is_complete(idx, inv, self._hand):
                    pygame.draw.circle(surface, C.CORRECT, center, _DOT_R)
                else:
                    pygame.draw.circle(surface, C.TEXT_DIM, center, _DOT_R, px(1))

        # New chord names for this level
        names = "  ".join(chord_display_name(c) for c in LEVELS[idx])
        nm_surf = self._fonts.small.render(names, True, C.TEXT_DIM)
        surface.blit(nm_surf, (rect.x + pad,
                               rect.bottom - nm_surf.get_height() - pad))

        # Checkmark for the selected inversion
        if self._progress.is_complete(idx, self._inversion, self._hand):
            ck = self._fonts.body.render("✓", True, C.CORRECT)
            surface.blit(ck, (rect.right - ck.get_width() - pad,
                              rect.bottom - ck.get_height() - pad + px(2)))
