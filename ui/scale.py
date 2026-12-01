"""UI scale factor.

Layouts are designed in 1280×720 pixels. On Android the app draws at the screen's
native resolution, so text and edges stay sharp, and every length is multiplied by
SCALE. On desktop SCALE is 1.
"""
import pygame
from appenv import is_android

DESIGN_SIZE = (1280, 720)


def _screen_scale() -> float:
    if not is_android():
        return 1.0
    pygame.display.init()
    w, h = pygame.display.get_desktop_sizes()[0]
    w, h = max(w, h), min(w, h)   # the app is landscape-only
    return min(w / DESIGN_SIZE[0], h / DESIGN_SIZE[1])


# Computed once at import, before any module builds its layout constants from it
SCALE = _screen_scale()


def px(value: float) -> int:
    """A length in design pixels (1280×720 layout), converted to screen pixels."""
    return max(1, round(value * SCALE)) if value > 0 else round(value * SCALE)
