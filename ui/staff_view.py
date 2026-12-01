"""Scrolling grand staff for sight reading.

Horizontal positions are laid out once per passage in staff spaces ("sp", the gap
between two staff lines), so the layout survives a resize; render() converts them
to pixels. The clefs, key and time signature stay fixed on the left while the
music scrolls under them toward the play line.
"""
import math
from dataclasses import dataclass
import pygame
from theory.melody import KEYS, TICKS_PER_EIGHTH, Passage
from theory.notation import HAND_CLEF, Rest, note_value, rests, steps
from theory.staff import CLEF_MIDDLE, Spelled, accidentals_to_show, key_signature_steps, spell
from ui import colors as C
from ui.fonts import BOLD, MUSIC
from ui.scale import px

Color = tuple[int, int, int]

# Glyphs in Noto Music (Unicode "Musical Symbols"); one em = 4 staff spaces
_G_CLEF, _F_CLEF, _BRACE = "\U0001D11E", "\U0001D122", "\U0001D114"
_NOTEHEAD = {"whole": "\U0001D15D", "half": "\U0001D157", "quarter": "\U0001D158",
             "eighth": "\U0001D158"}
_REST = {"whole": "\U0001D13B", "half": "\U0001D13C", "quarter": "\U0001D13D",
         "eighth": "\U0001D13E"}
_ACCIDENTAL = {1: "♯", -1: "♭", 0: "♮"}
_FLAG = "\U0001D16E"    # eighth-note flag for an up-stem; flipped for down-stems

# Vertical layout of the grand staff, in staff spaces from the top of the view
_ABOVE_TREBLE = 3.5     # room for ledger lines and stems above the treble staff
_STAVES_GAP   = 6.0     # between the treble's bottom line and the bass's top line
_BELOW_BASS   = 3.0
_SYSTEM_SP    = _ABOVE_TREBLE + 4 + _STAVES_GAP + 4 + _BELOW_BASS

_STEM_LEN = 3.5
_NOTE_W   = 1.25        # notehead width (Noto Music's black notehead)


@dataclass
class _Group:
    """Notes of one hand starting together: share a stem and a written value."""
    step_idx: int
    hand: str
    x: float                                # staff spaces from the first note
    notes: list[tuple[Spelled, int | None]]  # (spelling, accidental to draw)
    value: str
    dotted: bool


@dataclass
class _Layout:
    fifths: int
    beats: int
    groups: list[_Group]
    rests: list[tuple[Rest, float]]
    bar_xs: list[float]
    step_xs: list[float]
    end_x: float


def _spacing(dt: int) -> float:
    """Gap after a note lasting dt ticks — grows with the log of the duration,
    as in engraved music (eighth 2.6 sp, quarter 4, half 5.4, whole 6.8)."""
    return 2.6 + 1.4 * math.log2(max(dt, TICKS_PER_EIGHTH) / TICKS_PER_EIGHTH)


def layout(passage: Passage, show_rests: bool = True) -> _Layout:
    _, fifths = KEYS[passage.key]
    bar_ticks = passage.beats_per_bar * 2 * TICKS_PER_EIGHTH
    the_steps = steps(passage)
    rest_list = rests(passage) if show_rests else []

    # Accidentals: per staff and bar, in time order
    shown: dict[tuple[int, int, str], int | None] = {}   # (tick, pitch, hand) → accidental
    for hand in passage.hands:
        notes = sorted((n for n in passage.notes if n.hand == hand), key=lambda n: (n.start, -n.pitch))
        for bar in range(passage.bars):
            in_bar = [n for n in notes if n.start // bar_ticks == bar]
            spelled = [spell(n.pitch, fifths, n.flat) for n in in_bar]
            for n, acc in zip(in_bar, accidentals_to_show(spelled, fifths)):
                shown[(n.start, n.pitch, hand)] = acc

    # Horizontal positions of every tick something happens at, plus bar lines
    events = sorted({s.tick for s in the_steps} | {r.tick for r in rest_list})
    bars = [b * bar_ticks for b in range(1, passage.bars + 1)]
    has_acc = {t for (t, _, _), acc in shown.items() if acc is not None}
    xs: dict[int, float] = {}
    bar_xs: list[float] = []
    x, prev = 0.0, None
    for t in sorted(set(events) | set(bars)):
        if prev is not None:
            x += _spacing(t - prev)
        if t in bars:
            bar_xs.append(x - (1.4 if t in has_acc else 1.0))
            x += 0.6
        if t in has_acc:
            x += 1.2
        xs[t] = x
        prev = t

    groups = []
    for i, step in enumerate(the_steps):
        for hand in passage.hands:
            notes = [n for n in step.notes if n.hand == hand]
            if notes:
                value, dotted = note_value(max(n.length for n in notes))
                groups.append(_Group(i, hand, xs[step.tick],
                                     [(spell(n.pitch, fifths, n.flat), shown[(n.start, n.pitch, hand)])
                                      for n in notes], value, dotted))
    return _Layout(fifths, passage.beats_per_bar, groups,
                   [(r, xs[r.tick]) for r in rest_list], bar_xs,
                   [xs[s.tick] for s in the_steps], bar_xs[-1] if bar_xs else x)


class _Glyphs:
    """Renders and caches music-font glyphs, placed by their inked bounding box."""

    def __init__(self, path: str, size: int) -> None:
        self._font  = pygame.font.Font(path, size)
        self._cache: dict[tuple[str, Color], tuple[pygame.Surface, pygame.Rect]] = {}

    def get(self, ch: str, color: Color) -> tuple[pygame.Surface, pygame.Rect]:
        key = (ch, color)
        if key not in self._cache:
            surf = self._font.render(ch, True, color)
            self._cache[key] = (surf, surf.get_bounding_rect())
        return self._cache[key]

    def draw(self, surface: pygame.Surface, ch: str, color: Color, *, cx: float | None = None,
             left: float | None = None, right: float | None = None, cy: float | None = None,
             top: float | None = None, bottom: float | None = None) -> pygame.Rect:
        """Blit a glyph so its ink lines up with the given edges/centre."""
        surf, box = self.get(ch, color)
        ink = box.copy()
        if cx is not None:
            ink.centerx = round(cx)
        elif left is not None:
            ink.left = round(left)
        elif right is not None:
            ink.right = round(right)
        if cy is not None:
            ink.centery = round(cy)
        elif top is not None:
            ink.top = round(top)
        elif bottom is not None:
            ink.bottom = round(bottom)
        surface.blit(surf, ink.topleft, box)
        return ink


class StaffView:
    def __init__(self, rect: pygame.Rect) -> None:
        self._layout: _Layout | None = None
        self.resize(rect)

    def resize(self, rect: pygame.Rect) -> None:
        self.rect = rect
        self.sp = max(6, min(px(18), int(rect.height / _SYSTEM_SP)))
        top = rect.y + (rect.height - _SYSTEM_SP * self.sp) / 2
        self._treble_top = top + _ABOVE_TREBLE * self.sp
        self._bass_top   = self._treble_top + (4 + _STAVES_GAP) * self.sp
        self._glyphs     = _Glyphs(MUSIC, 4 * self.sp)
        self._small      = _Glyphs(MUSIC, round(3.2 * self.sp))   # Noto's ♯ and ♮ run large
        self._digits     = pygame.font.Font(BOLD, round(2.9 * self.sp))
        self._brace: pygame.Surface | None = None
        self._x0         = rect.x + 2.2 * self.sp   # left edge of the system (brace to its left)

    def set_passage(self, passage: Passage, show_rests: bool = True) -> None:
        self._layout = layout(passage, show_rests)

    # Scroll positions (in staff spaces) that put a step, or the end, at the play line
    def step_x(self, i: int) -> float:
        return self._layout.step_xs[i]

    @property
    def end_x(self) -> float:
        return self._layout.end_x

    # ── Geometry ──────────────────────────────────────────────────────────────

    def _top(self, clef: str) -> float:
        return self._treble_top if clef == "treble" else self._bass_top

    def y_of(self, step: int, clef: str) -> float:
        """Screen y of a staff position (line or space) on the given staff."""
        middle_y = self._top(clef) + 2 * self.sp
        return middle_y - (step - CLEF_MIDDLE[clef]) * self.sp / 2

    def _header_width(self) -> float:
        sig = abs(self._layout.fifths) if self._layout else 0
        return (1.0 + 3.0 + sig * 1.0 + 0.8 + 2.2) * self.sp

    @property
    def play_x(self) -> float:
        """Where the current step is drawn."""
        return max(self._x0 + self._header_width() + 3.5 * self.sp,
                   self.rect.x + self.rect.width * 0.24)

    # ── Rendering ─────────────────────────────────────────────────────────────

    def render(self, surface: pygame.Surface, scroll_x: float,
               step_colors: list[Color]) -> None:
        """Draw the staff with the music scrolled so `scroll_x` (staff spaces into
        the layout) sits at the play line. step_colors gives each step's colour."""
        lay = self._layout
        sp = self.sp
        right = self.rect.right - sp
        line_w = max(1, round(sp / 12))

        # Play-line band behind the music
        band = pygame.Surface((round(2.6 * sp), round(self._bass_top + 4 * sp - self._treble_top + 4 * sp)),
                              pygame.SRCALPHA)
        band.fill(C.PLAY_LINE)
        surface.blit(band, (self.play_x - 1.3 * sp, self._treble_top - 2 * sp))

        for clef in ("treble", "bass"):
            for i in range(5):
                y = round(self._top(clef) + i * sp)
                pygame.draw.line(surface, C.STAFF_LINE, (self._x0, y), (right, y), line_w)
        self._draw_header(surface, line_w)
        if lay is None:
            return

        clip_left = round(self._x0 + self._header_width())
        clip = surface.get_clip()
        surface.set_clip(pygame.Rect(clip_left, self.rect.y, round(right - clip_left), self.rect.height))
        offset = self.play_x - scroll_x * sp

        def visible(x: float) -> bool:
            # Whole notes only — one half-hidden under the clefs is hard to read
            return clip_left + 2 * sp < x < self.rect.right + 4 * sp

        for i, bx in enumerate(lay.bar_xs):
            x = offset + bx * sp
            if visible(x):
                final = i == len(lay.bar_xs) - 1
                self._bar_line(surface, x, line_w, final)
        for rest, rx in lay.rests:
            x = offset + rx * sp
            if visible(x):
                self._rest(surface, rest, x)
        for g in lay.groups:
            x = offset + g.x * sp
            if visible(x):
                self._group(surface, g, x, step_colors[g.step_idx], line_w)
        surface.set_clip(clip)

    def _draw_header(self, surface: pygame.Surface, line_w: int) -> None:
        sp = self.sp
        top, bottom = self._treble_top, self._bass_top + 4 * sp
        # System line and brace joining the two staves
        pygame.draw.line(surface, C.STAFF_LINE, (self._x0, top), (self._x0, bottom), max(1, line_w * 2))
        brace = self._brace_surface(round(bottom - top))
        surface.blit(brace, (self._x0 - brace.get_width() - 0.2 * sp, top))

        x = self._x0 + 0.6 * sp
        # Treble clef curls around the G line; bass clef sits from the top line down
        self._glyphs.draw(surface, _G_CLEF, C.STAFF_LINE, left=x,
                          cy=self.y_of(32, "treble") - 1.85 * sp)
        self._glyphs.draw(surface, _F_CLEF, C.STAFF_LINE, left=x, top=self._bass_top - 0.05 * sp)
        x += 3.4 * sp
        if self._layout is None:
            return
        fifths = self._layout.fifths
        for clef in ("treble", "bass"):
            for i, step in enumerate(key_signature_steps(fifths, clef)):
                self._accidental(surface, 1 if fifths > 0 else -1, x + i * sp + 0.5 * sp,
                                 self.y_of(step, clef), C.STAFF_LINE, centered=True)
        x += abs(fifths) * sp + 0.8 * sp
        for clef in ("treble", "bass"):
            for digit, y0 in ((self._layout.beats, self._top(clef)), (4, self._top(clef) + 2 * sp)):
                d = self._digits.render(str(digit), True, C.STAFF_LINE)
                box = d.get_bounding_rect()
                surface.blit(d, (x + 1.0 * sp - box.centerx, y0 + sp - box.centery))

    def _brace_surface(self, height: int) -> pygame.Surface:
        if self._brace is None or self._brace.get_height() != height:
            surf, box = _Glyphs(MUSIC, height).get(_BRACE, C.STAFF_LINE)
            ink = surf.subsurface(box)
            self._brace = pygame.transform.smoothscale(
                ink, (max(2, round(height * box.width / box.height)), height))
        return self._brace

    def _bar_line(self, surface: pygame.Surface, x: float, line_w: int, final: bool) -> None:
        top, bottom = self._treble_top, self._bass_top + 4 * self.sp
        pygame.draw.line(surface, C.STAFF_LINE, (x, top), (x, bottom), line_w)
        if final:
            thick = max(2, round(self.sp / 2.5))
            pygame.draw.rect(surface, C.STAFF_LINE,
                             (round(x + 0.5 * self.sp), round(top), thick, round(bottom - top)))

    def _rest(self, surface: pygame.Surface, rest: Rest, x: float) -> None:
        clef  = HAND_CLEF[rest.hand]
        mid   = self.y_of(CLEF_MIDDLE[clef], clef)
        ch    = _REST[rest.value]
        color = C.STAFF_LINE
        if rest.value == "whole":     # hangs from the 4th line
            self._glyphs.draw(surface, ch, color, cx=x, top=mid - self.sp)
        elif rest.value == "half":    # sits on the middle line
            self._glyphs.draw(surface, ch, color, cx=x, bottom=mid)
        else:
            self._glyphs.draw(surface, ch, color, cx=x, cy=mid)

    def _accidental(self, surface: pygame.Surface, alter: int, x: float, y: float,
                    color: Color, centered: bool = False) -> None:
        """Draw ♯/♭/♮ for a note at height y — ending at x, or centred on it."""
        pos = {"cx": x} if centered else {"right": x}
        if alter == -1:   # a flat's bowl is at the bottom of the glyph
            self._glyphs.draw(surface, _ACCIDENTAL[alter], color, bottom=y + 0.5 * self.sp, **pos)
        else:
            self._small.draw(surface, _ACCIDENTAL[alter], color, cy=y, **pos)

    def _group(self, surface: pygame.Surface, g: _Group, x: float, color: Color,
               line_w: int) -> None:
        sp     = self.sp
        clef   = HAND_CLEF[g.hand]
        middle = CLEF_MIDDLE[clef]
        half_w = _NOTE_W * sp / 2
        stems_up = sum(s.step for s, _ in g.notes) / len(g.notes) < middle

        for spelled, _ in g.notes:
            # Ledger lines through or under/over notes outside the staff
            step = spelled.step
            ledgers = (range(middle + 6, step + 1, 2) if step > middle + 4 else
                       range(middle - 6, step - 1, -2) if step < middle - 4 else ())
            for ls in ledgers:
                y = round(self.y_of(ls, clef))
                pygame.draw.line(surface, color, (x - half_w - 0.4 * sp, y),
                                 (x + half_w + 0.4 * sp, y), line_w + 1)

        for spelled, _ in g.notes:
            y = self.y_of(spelled.step, clef)
            self._glyphs.draw(surface, _NOTEHEAD[g.value], color, cx=x, cy=y)
            if g.dotted:
                on_line = (spelled.step - middle) % 2 == 0
                dot_y = y - sp / 2 if on_line else y
                pygame.draw.circle(surface, color, (round(x + half_w + 0.5 * sp), round(dot_y)),
                                   max(1, round(sp * 0.18)))

        # Accidentals, top to bottom, alternating columns so a chord's don't collide
        accs = sorted(((s, a) for s, a in g.notes if a is not None), key=lambda n: -n[0].step)
        for i, (spelled, acc) in enumerate(accs):
            ax = x - half_w - 0.3 * sp - (i % 2) * 1.1 * sp
            self._accidental(surface, acc, ax, self.y_of(spelled.step, clef), color)

        if g.value == "whole":
            return
        ys = [self.y_of(s.step, clef) for s, _ in g.notes]
        stem_w = max(1, round(sp / 9))
        if stems_up:
            sx = x + half_w - stem_w / 2
            y_end = min(ys) - _STEM_LEN * sp
            pygame.draw.line(surface, color, (sx, max(ys)), (sx, y_end), stem_w)
        else:
            sx = x - half_w + stem_w / 2
            y_end = max(ys) + _STEM_LEN * sp
            pygame.draw.line(surface, color, (sx, min(ys)), (sx, y_end), stem_w)
        if g.value == "eighth":
            surf, box = self._glyphs.get(_FLAG, color)
            flag = surf.subsurface(box)
            left = round(sx - stem_w / 2)
            if stems_up:
                surface.blit(flag, (left, round(y_end)))
            else:
                flag = pygame.transform.flip(flag, False, True)
                surface.blit(flag, (left, round(y_end) - flag.get_height()))
