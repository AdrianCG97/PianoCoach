import pygame
from dataclasses import dataclass
from pathlib import Path
from ui.scale import px

_FONT_DIR = Path(__file__).resolve().parent.parent / "assets" / "fonts"
_REGULAR  = str(_FONT_DIR / "FreeSans.ttf")
_BOLD     = str(_FONT_DIR / "FreeSansBold.ttf")
MUSIC     = str(_FONT_DIR / "NotoMusic-Regular.ttf")   # clefs, noteheads, accidentals, rests
BOLD      = _BOLD


@dataclass
class Fonts:
    title:   pygame.font.Font
    heading: pygame.font.Font
    body:    pygame.font.Font
    small:   pygame.font.Font


def load_fonts() -> Fonts:
    # Bundled fonts, so every platform has the same look and glyphs (✓ ✗ ‹ →)
    return Fonts(
        title=pygame.font.Font(_BOLD, px(54)),
        heading=pygame.font.Font(_BOLD, px(32)),
        body=pygame.font.Font(_REGULAR, px(22)),
        small=pygame.font.Font(_REGULAR, px(16)),
    )
