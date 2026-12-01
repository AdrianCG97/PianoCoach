import pygame
from ui import colors as C
from ui.scale import px

_WHITE_PCS = frozenset([0, 2, 4, 5, 7, 9, 11])
_MIDI_LOW  = 21   # A0
_MIDI_HIGH = 108  # C8


class PianoView:
    def __init__(self, rect: pygame.Rect) -> None:
        self.rect = rect
        self._white_keys: list[tuple[int, pygame.Rect]] = []
        self._black_keys: list[tuple[int, pygame.Rect]] = []
        self._build_layout()

    def resize(self, rect: pygame.Rect) -> None:
        self.rect = rect
        self._white_keys.clear()
        self._black_keys.clear()
        self._build_layout()

    def _build_layout(self) -> None:
        white_count = sum(
            1 for m in range(_MIDI_LOW, _MIDI_HIGH + 1) if m % 12 in _WHITE_PCS
        )
        ww = self.rect.width / white_count   # white key width (float for accuracy)
        wh = self.rect.height
        bw = ww * 0.58
        bh = wh * 0.62

        white_x: dict[int, float] = {}
        wi = 0
        for midi in range(_MIDI_LOW, _MIDI_HIGH + 1):
            if midi % 12 in _WHITE_PCS:
                x = self.rect.x + wi * ww
                white_x[midi] = x
                self._white_keys.append((
                    midi,
                    pygame.Rect(int(x), self.rect.y, max(1, int(ww) - 1), int(wh)),
                ))
                wi += 1

        for midi in range(_MIDI_LOW, _MIDI_HIGH + 1):
            if midi % 12 not in _WHITE_PCS:
                # Black key is centered on the border between its two flanking white keys.
                # midi-1 is always the white key immediately to its left.
                x = white_x[midi - 1] + ww - bw / 2
                self._black_keys.append((
                    midi,
                    pygame.Rect(int(x), self.rect.y, int(bw), int(bh)),
                ))

    def render(
        self,
        surface: pygame.Surface,
        key_colors: dict[int, tuple] | None = None,
        midi_colors: dict[int, tuple] | None = None,
    ) -> None:
        """key_colors colours every octave of a pitch class; midi_colors colours
        single keys (by MIDI number) and takes priority."""
        kc = key_colors or {}
        mc = midi_colors or {}
        for midi, rect in self._white_keys:
            pygame.draw.rect(surface, mc.get(midi, kc.get(midi % 12, C.WHITE_KEY)), rect)
            pygame.draw.rect(surface, C.KEY_BORDER, rect, px(1))
        for midi, rect in self._black_keys:
            pygame.draw.rect(surface, mc.get(midi, kc.get(midi % 12, C.BLACK_KEY)), rect)
            pygame.draw.rect(surface, C.KEY_BORDER, rect, px(1))

    def key_at(self, pos: tuple[int, int]) -> int | None:
        """Return MIDI number of key at pixel position (black keys take priority)."""
        for midi, rect in self._black_keys:
            if rect.collidepoint(pos):
                return midi
        for midi, rect in self._white_keys:
            if rect.collidepoint(pos):
                return midi
        return None
