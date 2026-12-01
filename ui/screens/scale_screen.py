import pygame
from exercises.scale_practice import ScalePractice
from ui import colors as C
from ui.fonts import Fonts
from ui.piano_view import PianoView
from ui.scale import px
from ui.screens.base import Screen
from ui.widgets import BACK_H, blit_centered, draw_back_button, is_tap

_BOX_W, _BOX_H, _BOX_GAP = px(50), px(44), px(6)


class ScaleScreen(Screen):
    def __init__(self, fonts: Fonts, piano: PianoView) -> None:
        self._fonts = fonts
        self._piano = piano
        self._exercise = ScalePractice()

    def on_enter(self) -> None:
        self._exercise = ScalePractice()
        self._exercise.start()

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if self.tapped_back(event):
            return "menu"
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "menu"
        next_pressed = event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE
        if (next_pressed or is_tap(event)) and self._exercise.get_state()["result"] == "complete":
            self._exercise.start()
        return None

    def update(self, note_events) -> str | None:
        for ev in note_events:
            self._exercise.handle_note_event(ev)
        return None

    def render(self, surface: pygame.Surface) -> None:
        state = self._exercise.get_state()
        W, _H = surface.get_size()
        piano_top = self._piano.rect.top

        # ── Header ────────────────────────────────────────────────────────────
        header = self._fonts.body.render("Scale Practice", True, C.TEXT_DIM)
        surface.blit(header, (px(20), px(16)))

        self._back_rect = draw_back_button(surface, self._fonts.body, px(12),
                                           piano_top - BACK_H - px(8))

        if not state["scale"]:
            self._piano.render(surface)
            return

        # ── Scale name ────────────────────────────────────────────────────────
        blit_centered(surface, self._fonts.heading.render(state["scale_name"], True, C.TEXT),
                      W // 2, piano_top // 6)

        # ── Note sequence boxes ───────────────────────────────────────────────
        _render_sequence(surface, self._fonts, state, W, piano_top)

        # ── Feedback ──────────────────────────────────────────────────────────
        result = state["result"]
        fb_y = piano_top * 3 // 4
        if result == "complete":
            bottom = blit_centered(surface, self._fonts.heading.render(
                "✓  Complete!   Tap or Space → next scale", True, C.CORRECT), W // 2, fb_y)
            blit_centered(surface, self._fonts.body.render(
                f"{state['correct']} correct   ·   {state['errors']} errors", True, C.TEXT_DIM),
                W // 2, bottom + px(8))
        elif result == "wrong_note":
            blit_centered(surface, self._fonts.body.render(
                "✗  Wrong note — try again", True, C.WRONG), W // 2, fb_y)

        # ── Piano ─────────────────────────────────────────────────────────────
        self._piano.render(surface, _key_colors(state))


def _render_sequence(
    surface: pygame.Surface,
    fonts: Fonts,
    state: dict,
    W: int,
    piano_top: int,
) -> None:
    names = state["expected_note_names"]
    index = state["current_index"]
    n = len(names)
    total_w = n * _BOX_W + (n - 1) * _BOX_GAP
    sx = W // 2 - total_w // 2
    sy = piano_top // 2 - _BOX_H // 2

    for i, name in enumerate(names):
        x = sx + i * (_BOX_W + _BOX_GAP)
        rect = pygame.Rect(x, sy, _BOX_W, _BOX_H)
        if i < index:
            bg, tc = C.KEY_DONE, C.TEXT
        elif i == index:
            bg, tc = C.KEY_TARGET, (255, 255, 255)
        else:
            bg, tc = C.PANEL, C.TEXT_DIM
        pygame.draw.rect(surface, bg, rect, border_radius=px(6))
        pygame.draw.rect(surface, C.KEY_BORDER, rect, px(1), border_radius=px(6))
        txt = fonts.body.render(name, True, tc)
        surface.blit(txt, txt.get_rect(center=rect.center))

        if i < n - 1:
            arrow = fonts.small.render("›", True, C.TEXT_DIM)
            ax = x + _BOX_W + (_BOX_GAP - arrow.get_width()) // 2
            surface.blit(arrow, (ax, sy + _BOX_H // 2 - arrow.get_height() // 2))


def _key_colors(state: dict) -> dict[int, tuple]:
    if not state["scale"] or state["result"] == "complete":
        return {}
    pcs   = state["expected_pcs"]
    index = state["current_index"]
    kc: dict[int, tuple] = {}
    for pc in pcs[:index]:
        kc[pc] = C.KEY_DONE
    if index < len(pcs):
        kc[pcs[index]] = (
            C.KEY_WRONG if state["result"] == "wrong_note" else C.KEY_TARGET
        )
    return kc
