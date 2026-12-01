"""Drawing helpers shared by several screens."""
import random
import time
from collections.abc import Callable
import pygame
from theory.chords import Chord
from ui import colors as C
from ui.scale import px

Color = tuple[int, int, int]

# ── Text ──────────────────────────────────────────────────────────────────────

def blit_centered(surface: pygame.Surface, surf: pygame.Surface, cx: int, y: int) -> int:
    """Blit surf horizontally centred on cx with its top at y. Returns its bottom y."""
    surface.blit(surf, (cx - surf.get_width() // 2, y))
    return y + surf.get_height()


def lerp_color(a: Color, b: Color, t: float) -> Color:
    return tuple(int(x + (y - x) * t) for x, y in zip(a, b))

# ── Touch / mouse ─────────────────────────────────────────────────────────────

BACK_W, BACK_H = px(130), px(56)   # big enough to hit with a finger on a phone


def is_tap(event: pygame.event.Event) -> bool:
    """A left click, or a touch (SDL turns touches into left clicks)."""
    return event.type == pygame.MOUSEBUTTONDOWN and event.button == 1


def draw_back_button(surface: pygame.Surface, font: pygame.font.Font,
                     x: int, y: int) -> pygame.Rect:
    """On-screen Back button for touch devices. Returns its rect for hit-testing."""
    rect = pygame.Rect(x, y, BACK_W, BACK_H)
    pygame.draw.rect(surface, C.BUTTON, rect, border_radius=px(8))
    pygame.draw.rect(surface, C.KEY_BORDER, rect, px(1), border_radius=px(8))
    text = font.render("‹  Back", True, C.TEXT_DIM)
    surface.blit(text, text.get_rect(center=rect.center))
    return rect

# ── Pixel-art hearts ──────────────────────────────────────────────────────────

_HEART_GRID = [
    [0, 0, 1, 1, 0, 1, 1, 0, 0],
    [0, 1, 1, 1, 1, 1, 1, 1, 0],
    [1, 1, 1, 1, 1, 1, 1, 1, 1],
    [1, 1, 1, 1, 1, 1, 1, 1, 1],
    [0, 1, 1, 1, 1, 1, 1, 1, 0],
    [0, 0, 1, 1, 1, 1, 1, 0, 0],
    [0, 0, 0, 1, 1, 1, 0, 0, 0],
    [0, 0, 0, 0, 1, 0, 0, 0, 0],
]
_PX        = px(5)   # screen pixels per heart "pixel"
_HEART_GAP = px(12)
HEART_W    = len(_HEART_GRID[0]) * _PX
HEART_H    = len(_HEART_GRID)    * _PX


def _draw_heart(surface: pygame.Surface, x: int, y: int, full: bool) -> None:
    color = C.HEART_FULL if full else C.HEART_EMPTY
    for ri, row in enumerate(_HEART_GRID):
        for ci, cell in enumerate(row):
            if cell:
                pygame.draw.rect(surface, color, (x + ci * _PX, y + ri * _PX, _PX, _PX))


def draw_hearts(surface: pygame.Surface, x: int, y: int, lives: int, max_lives: int) -> None:
    for i in range(max_lives):
        _draw_heart(surface, x + i * (HEART_W + _HEART_GAP), y, full=i < lives)

# ── Timer bar ─────────────────────────────────────────────────────────────────

def _timer_color(frac: float) -> Color:
    if frac >= 0.5:
        return lerp_color(C.TIMER_YELLOW, C.TIMER_GREEN, (frac - 0.5) * 2)
    return lerp_color(C.TIMER_RED, C.TIMER_YELLOW, frac * 2)


def draw_timer_bar(surface: pygame.Surface, cx: int, y: int, frac: float) -> None:
    """Rounded bar centred on cx that shrinks and shifts green → red as frac → 0."""
    bar_w = min(surface.get_width() - px(80), px(500))
    bar_h = px(12)
    bar_x = cx - bar_w // 2
    pygame.draw.rect(surface, C.BUTTON, (bar_x, y, bar_w, bar_h), border_radius=px(6))
    if frac > 0:
        fill_w = max(bar_h, int(bar_w * frac))
        pygame.draw.rect(surface, _timer_color(frac), (bar_x, y, fill_w, bar_h), border_radius=px(6))

# ── Overlays & effects ────────────────────────────────────────────────────────

def draw_overlay(surface: pygame.Surface) -> None:
    """Darken everything drawn so far, for end-of-game panels."""
    overlay = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
    overlay.fill(C.OVERLAY)
    surface.blit(overlay, (0, 0))


class ScreenShake:
    """Jitters a frame for a short time after trigger() — used when a life is lost."""

    def __init__(self, duration: float = 0.35, magnitude: int = 8) -> None:
        self._duration  = duration
        self._magnitude = px(magnitude)
        self._end       = 0.0

    def trigger(self) -> None:
        self._end = time.time() + self._duration

    def reset(self) -> None:
        self._end = 0.0

    def render(self, surface: pygame.Surface, draw: Callable[[pygame.Surface], None]) -> None:
        if time.time() >= self._end:
            draw(surface)
            return
        canvas = pygame.Surface(surface.get_size())
        canvas.fill(C.BG)
        draw(canvas)
        ox = random.randint(-self._magnitude, self._magnitude)
        oy = random.randint(-self._magnitude // 2, self._magnitude // 2)
        surface.blit(canvas, (ox, oy))

# ── Piano colouring ───────────────────────────────────────────────────────────

def chord_key_colors(
    target: Chord | None,
    held_notes: set[int],
    correct: bool,
    show_target: bool = False,
) -> dict[int, Color]:
    """Piano colours for a chord prompt: held target notes gold (green once correct),
    stray notes red, and — if show_target — unplayed target notes blue."""
    if not target:
        return {}
    target_pcs = target.pitch_classes()
    played_pcs = frozenset(n % 12 for n in held_notes)
    kc: dict[int, Color] = {}
    for pc in target_pcs:
        if pc in played_pcs:
            kc[pc] = C.KEY_CORRECT if correct else C.KEY_PRESSED
        elif show_target:
            kc[pc] = C.KEY_TARGET
    for pc in played_pcs - target_pcs:
        kc[pc] = C.KEY_WRONG
    return kc
