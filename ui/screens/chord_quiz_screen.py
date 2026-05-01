import time
import random
import pygame
from exercises.chord_quiz import ChordQuiz, MAX_LIVES
from theory.notes import pitch_class_to_name
from scores import load_high_score, save_high_score
from ui import colors as C
from ui.fonts import Fonts
from ui.piano_view import PianoView

# ── Difficulty config ─────────────────────────────────────────────────────────

_DIFFICULTIES: dict[str, list[str] | None] = {
    "Beginner":     ["maj", "min"],
    "Intermediate": ["maj", "min", "dim", "aug", "sus2", "sus4", "maj7", "min7"],
    "Advanced":     None,
}
_BASE_POINTS  = {"Beginner": 100, "Intermediate": 150, "Advanced": 200}
_TIME_LIMITS  = {"Beginner": 12.0, "Intermediate": 9.0, "Advanced": 7.0}
_DIFF_KEYS    = list(_DIFFICULTIES.keys())

# ── Pixel-art heart ───────────────────────────────────────────────────────────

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
_PX          = 5          # pixels per heart "pixel"
_HEART_W     = len(_HEART_GRID[0]) * _PX
_HEART_H     = len(_HEART_GRID)    * _PX
_HEART_GAP   = 12
_HEART_FULL  = (220,  50,  60)
_HEART_EMPTY = ( 70,  28,  35)

# ── Misc constants ────────────────────────────────────────────────────────────

_SCORE_COLOR     = (255, 220,  60)   # arcade gold
_BTN_W, _BTN_H, _BTN_GAP = 118, 30, 6
_CB_SIZE         = 20
_SHAKE_DUR       = 0.35
_SHAKE_MAG       = 8
_POPUP_DUR       = 1.4


def _draw_heart(surface: pygame.Surface, x: int, y: int, full: bool) -> None:
    color = _HEART_FULL if full else _HEART_EMPTY
    for ri, row in enumerate(_HEART_GRID):
        for ci, cell in enumerate(row):
            if cell:
                pygame.draw.rect(surface, color,
                                 (x + ci * _PX, y + ri * _PX, _PX, _PX))


_TIMER_GREEN  = ( 50, 200,  80)
_TIMER_YELLOW = (220, 200,  50)
_TIMER_RED    = (220,  50,  60)


def _timer_color(frac: float) -> tuple[int, int, int]:
    if frac >= 0.5:
        t = (frac - 0.5) * 2
        return tuple(int(a + (b - a) * t) for a, b in zip(_TIMER_YELLOW, _TIMER_GREEN))
    else:
        t = frac * 2
        return tuple(int(a + (b - a) * t) for a, b in zip(_TIMER_RED, _TIMER_YELLOW))


def _fmt_score(score: int) -> str:
    s = str(min(score, 999_999)).zfill(6)
    return s[:3] + " " + s[3:]


class ChordQuizScreen:
    def __init__(self, fonts: Fonts, piano: PianoView) -> None:
        self._fonts      = fonts
        self._piano      = piano
        self._difficulty = "Beginner"
        self._show_hints = True
        self._exercise   = ChordQuiz()
        self._diff_rects: list[pygame.Rect] = []
        self._hint_rect  = pygame.Rect(0, 0, 0, 0)
        # Gamification UI state
        self._high_score  = 0
        self._score_saved = False
        self._prev_lives  = MAX_LIVES
        self._prev_result = "waiting"
        self._shake_end   = 0.0
        self._popup_text  = ""
        self._popup_at    = 0.0

    def on_enter(self) -> None:
        self._high_score  = load_high_score(self._difficulty)
        self._score_saved = False
        self._exercise    = ChordQuiz(
            qualities   = _DIFFICULTIES[self._difficulty],
            base_points = _BASE_POINTS[self._difficulty],
            time_limit  = _TIME_LIMITS[self._difficulty],
        )
        self._exercise.hints_enabled = self._show_hints
        self._exercise.start()
        self._prev_lives  = MAX_LIVES
        self._prev_result = "waiting"
        self._shake_end   = 0.0
        self._popup_text  = ""

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.KEYDOWN:
            if event.key == pygame.K_ESCAPE:
                return "menu"
            if event.key == pygame.K_SPACE:
                if self._exercise.get_state()["game_over"]:
                    self.on_enter()
        if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
            for i, rect in enumerate(self._diff_rects):
                if rect.collidepoint(event.pos):
                    new = _DIFF_KEYS[i]
                    if new != self._difficulty:
                        self._difficulty = new
                        self.on_enter()
                    return None
            if self._hint_rect.collidepoint(event.pos):
                self._show_hints = not self._show_hints
                self._exercise.hints_enabled = self._show_hints
        return None

    def update(self, note_events) -> str | None:
        state = self._exercise.get_state()
        prev_lives  = state["lives"]
        prev_result = state["result"]

        for ev in note_events:
            self._exercise.handle_note_event(ev)
        self._exercise.tick()

        state = self._exercise.get_state()

        # Life lost → screen shake
        if state["lives"] < prev_lives:
            self._shake_end = time.time() + _SHAKE_DUR

        # Just turned correct → floating points popup
        if state["result"] == "correct" and prev_result != "correct":
            pts  = state["last_points"]
            mult = state["last_multiplier"]
            self._popup_text = f"+{pts}" + (f"   ×{mult}!" if mult > 1 else "")
            self._popup_at   = time.time()

        # Game over → persist high score once
        if state["game_over"] and not self._score_saved:
            self._high_score  = save_high_score(self._difficulty, state["score"])
            self._score_saved = True

        return None

    # ── Rendering ─────────────────────────────────────────────────────────────

    def render(self, surface: pygame.Surface) -> None:
        state = self._exercise.get_state()
        if time.time() < self._shake_end:
            canvas = pygame.Surface(surface.get_size())
            canvas.fill(C.BG)
            self._draw_frame(canvas, state)
            ox = random.randint(-_SHAKE_MAG, _SHAKE_MAG)
            oy = random.randint(-_SHAKE_MAG // 2, _SHAKE_MAG // 2)
            surface.blit(canvas, (ox, oy))
        else:
            self._draw_frame(surface, state)

        if state["game_over"]:
            self._draw_game_over(surface, state)

    def _draw_frame(self, surface: pygame.Surface, state: dict) -> None:
        W, _H     = surface.get_size()
        piano_top = self._piano.rect.top
        top_y     = 14

        # ── Hearts ────────────────────────────────────────────────────────────
        for i in range(MAX_LIVES):
            _draw_heart(surface, 20 + i * (_HEART_W + _HEART_GAP), top_y,
                        full=(i < state["lives"]))

        # ── Arcade score ──────────────────────────────────────────────────────
        score_surf = self._fonts.heading.render(_fmt_score(state["score"]),
                                                True, _SCORE_COLOR)
        surface.blit(score_surf, (W - score_surf.get_width() - 20, top_y))
        if self._high_score > 0:
            hi_surf = self._fonts.small.render(
                f"BEST  {_fmt_score(self._high_score)}", True, C.TEXT_DIM)
            surface.blit(hi_surf, (W - hi_surf.get_width() - 20,
                                   top_y + score_surf.get_height() + 2))

        # ── Streak badge ──────────────────────────────────────────────────────
        if state["streak"] >= 3:
            mult  = state["multiplier"]
            badge = self._fonts.body.render(f"STREAK  ×{mult}!", True, _SCORE_COLOR)
            surface.blit(badge, (W // 2 - badge.get_width() // 2, top_y + 4))

        # ── Controls row ──────────────────────────────────────────────────────
        ctrl_y = _HEART_H + 24
        self._render_difficulty(surface, W, ctrl_y)
        self._render_hints_toggle(surface, W, ctrl_y)

        # ── Chord prompt ──────────────────────────────────────────────────────
        if state["target"] and not state["game_over"]:
            prompt_y = piano_top // 3
            label = self._fonts.body.render("Play:", True, C.TEXT_DIM)
            chord = self._fonts.title.render(state["target_name"], True, C.TEXT)
            surface.blit(label, (W // 2 - label.get_width() // 2,
                                 prompt_y - label.get_height() - 6))
            surface.blit(chord, (W // 2 - chord.get_width() // 2, prompt_y))

            content_bottom = prompt_y + chord.get_height()
            if self._show_hints:
                root    = state["target"].root
                ordered = sorted(state["target"].pitch_classes(),
                                 key=lambda pc: (pc - root) % 12)
                notes_surf = self._fonts.body.render(
                    "  –  ".join(pitch_class_to_name(pc) for pc in ordered),
                    True, C.TEXT_DIM)
                surface.blit(notes_surf, (W // 2 - notes_surf.get_width() // 2,
                                          content_bottom + 8))
                content_bottom += 8 + notes_surf.get_height()

            # ── Timer bar ─────────────────────────────────────────────────────
            frac  = state["time_fraction"]
            bar_w = min(W - 80, 500)
            bar_h = 12
            bar_x = W // 2 - bar_w // 2
            bar_y = content_bottom + 18
            pygame.draw.rect(surface, C.BUTTON,
                             (bar_x, bar_y, bar_w, bar_h), border_radius=6)
            if frac > 0:
                fill_w = max(bar_h, int(bar_w * frac))
                pygame.draw.rect(surface, _timer_color(frac),
                                 (bar_x, bar_y, fill_w, bar_h), border_radius=6)

        # ── Result feedback ───────────────────────────────────────────────────
        result = state["result"]
        fb_y   = piano_top * 2 // 3
        if result == "correct":
            fb = self._fonts.heading.render("✓  Correct!", True, C.CORRECT)
            surface.blit(fb, (W // 2 - fb.get_width() // 2, fb_y))
        elif result == "wrong":
            fb = self._fonts.heading.render("✗  Try again", True, C.WRONG)
            surface.blit(fb, (W // 2 - fb.get_width() // 2, fb_y))
        elif result == "timeout":
            fb = self._fonts.heading.render("TIME'S UP!", True, C.WRONG)
            surface.blit(fb, (W // 2 - fb.get_width() // 2, fb_y))

        # ── Floating points popup ─────────────────────────────────────────────
        elapsed = time.time() - self._popup_at
        if self._popup_text and elapsed < _POPUP_DUR:
            t   = elapsed / _POPUP_DUR
            r   = int(_SCORE_COLOR[0] + (C.TEXT_DIM[0] - _SCORE_COLOR[0]) * t)
            g   = int(_SCORE_COLOR[1] + (C.TEXT_DIM[1] - _SCORE_COLOR[1]) * t)
            b   = int(_SCORE_COLOR[2] + (C.TEXT_DIM[2] - _SCORE_COLOR[2]) * t)
            pop = self._fonts.heading.render(self._popup_text, True, (r, g, b))
            py  = fb_y - 50 - int(t * 55)
            surface.blit(pop, (W // 2 - pop.get_width() // 2, py))

        # ── Piano ─────────────────────────────────────────────────────────────
        self._piano.render(surface, self._key_colors(state))

    def _draw_game_over(self, surface: pygame.Surface, state: dict) -> None:
        W, H = surface.get_size()
        overlay = pygame.Surface((W, H), pygame.SRCALPHA)
        overlay.fill((0, 0, 0, 200))
        surface.blit(overlay, (0, 0))
        cx = W // 2
        y  = H // 5

        go   = self._fonts.title.render("GAME  OVER", True, C.WRONG)
        surface.blit(go, (cx - go.get_width() // 2, y))
        y   += go.get_height() + 30

        sc   = self._fonts.heading.render(
            f"Score      {_fmt_score(state['score'])}", True, _SCORE_COLOR)
        surface.blit(sc, (cx - sc.get_width() // 2, y))
        y   += sc.get_height() + 12

        hi   = self._fonts.body.render(
            f"Best       {_fmt_score(self._high_score)}", True, C.TEXT_DIM)
        surface.blit(hi, (cx - hi.get_width() // 2, y))

        hint = self._fonts.body.render(
            "Space  →  Play Again        Esc  →  Menu", True, C.TEXT_DIM)
        surface.blit(hint, (cx - hint.get_width() // 2, H * 2 // 3))

    # ── Controls ──────────────────────────────────────────────────────────────

    def _render_difficulty(self, surface: pygame.Surface, W: int, y: int) -> None:
        total_w = len(_DIFF_KEYS) * _BTN_W + (len(_DIFF_KEYS) - 1) * _BTN_GAP
        sx = W // 2 - total_w // 2
        self._diff_rects = []
        for i, name in enumerate(_DIFF_KEYS):
            rect = pygame.Rect(sx + i * (_BTN_W + _BTN_GAP), y, _BTN_W, _BTN_H)
            self._diff_rects.append(rect)
            active = name == self._difficulty
            pygame.draw.rect(surface, C.ACCENT if active else C.BUTTON, rect, border_radius=6)
            if not active:
                pygame.draw.rect(surface, C.KEY_BORDER, rect, 1, border_radius=6)
            txt = self._fonts.small.render(name, True, C.TEXT if active else C.TEXT_DIM)
            surface.blit(txt, (rect.centerx - txt.get_width() // 2,
                               rect.centery - txt.get_height() // 2))

    def _render_hints_toggle(self, surface: pygame.Surface, W: int, y: int) -> None:
        label   = self._fonts.small.render("Show hints", True, C.TEXT_DIM)
        total_w = _CB_SIZE + 6 + label.get_width()
        sx      = W - total_w - 20
        cb_y    = y + (_BTN_H - _CB_SIZE) // 2
        self._hint_rect = pygame.Rect(sx, cb_y, _CB_SIZE, _CB_SIZE)
        if self._show_hints:
            pygame.draw.rect(surface, C.ACCENT, self._hint_rect, border_radius=4)
            tick = self._fonts.small.render("✓", True, (255, 255, 255))
            surface.blit(tick, (self._hint_rect.centerx - tick.get_width() // 2,
                                self._hint_rect.centery - tick.get_height() // 2))
        else:
            pygame.draw.rect(surface, C.BUTTON, self._hint_rect, border_radius=4)
            pygame.draw.rect(surface, C.KEY_BORDER, self._hint_rect, 1, border_radius=4)
        surface.blit(label, (sx + _CB_SIZE + 6,
                             cb_y + _CB_SIZE // 2 - label.get_height() // 2))

    def _key_colors(self, state: dict) -> dict[int, tuple]:
        if not state["target"] or state["game_over"]:
            return {}
        target_pcs = state["target"].pitch_classes()
        played_pcs = frozenset(n % 12 for n in state["held_notes"])
        result     = state["result"]
        kc: dict[int, tuple] = {}
        for pc in target_pcs:
            if pc in played_pcs:
                kc[pc] = C.KEY_CORRECT if result == "correct" else C.KEY_PRESSED
            elif self._show_hints:
                kc[pc] = C.KEY_TARGET
        for pc in played_pcs - target_pcs:
            kc[pc] = C.KEY_WRONG
        return kc
