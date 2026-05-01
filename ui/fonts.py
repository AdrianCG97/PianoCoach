import pygame
from dataclasses import dataclass


@dataclass
class Fonts:
    title:   pygame.font.Font
    heading: pygame.font.Font
    body:    pygame.font.Font
    small:   pygame.font.Font


def load_fonts() -> Fonts:
    # SysFont falls back to the default font gracefully if the name isn't found
    name = 'segoeui'
    return Fonts(
        title=pygame.font.SysFont(name, 54, bold=True),
        heading=pygame.font.SysFont(name, 32, bold=True),
        body=pygame.font.SysFont(name, 22),
        small=pygame.font.SysFont(name, 16),
    )
