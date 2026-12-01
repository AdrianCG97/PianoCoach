import time
from dataclasses import dataclass
import pygame
from exercises.chord_quiz import ChordQuiz, MAX_LIVES
from storage import load_high_score, save_high_score
from ui import colors as C
from ui.fonts import Fonts
from ui.piano_view import PianoView
from ui.scale import px
from ui.screens.base import Screen
from ui.widgets import (BACK_H, HEART_H, ScreenShake, blit_centered, chord_key_colors,
                        draw_back_button, draw_hearts, draw_overlay, draw_timer_bar, is_tap,
                        lerp_color)

# ── Difficulty config ─────────────────────────────────────────────────────────

@dataclass(frozen=True)
class Difficulty:
    qualities:   list[str] | None   # None = every chord quality
    base_points: int
    time_limit:  float


_DIFFICULTIES: dict[str, Difficulty] = {
    "Beginner":     Difficulty(["maj", "min"], 100, 12.0),
    "Intermediate": Difficulty(["maj", "min", "dim", "aug", "sus2", "sus4", "maj7", "min7"], 150, 9.0),
    "Advanced":     Difficulty(None, 200, 7.0),
}
_DIFF_KEYS = list(_DIFFICULTIES)

# ── Misc constants ────────────────────────────────────────────────────────────

_BTN_W, _BTN_H, _BTN_GAP = px(118), px(30), px(6)
_CB_SIZE    = px(20)
_POPUP_DUR  = 1.4

_FEEDBACK = {
    "correct": ("✓  Correct!",  C.CORRECT),
    "wrong":   ("✗  Try again", C.WRONG),
    "timeout": ("TIME'S UP!",   C.WRONG),
}


def _fmt_score(score: int) -> str:
    s = str(min(score, 999_999)).zfill(6)
    return s[:3] + " " + s[3:]


class ChordQuizScreen(Screen):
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
        self._shake       = ScreenShake()
        self._popup_text  = ""
        self._popup_at    = 0.0

    def on_enter(self) -> None:
        diff = _DIFFICULTIES[self._difficulty]
        self._high_score  = load_high_score(self._difficulty)
        self._score_saved = False
        self._exercise    = ChordQuiz(diff.qualities, diff.base_points, diff.time_limit)
        self._exercise.hints_enabled = self._show_hints
        self._exercise.start()
        self._shake.reset()
        self._popup_text  = ""

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if self.tapped_back(event):
            return "menu"
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "menu"
        if self._exercise.get_state()["game_over"]:
            if is_tap(event) or (event.type == pygame.KEYDOWN and event.key == pygame.K_SPACE):
                self.on_enter()
            return None
        if is_tap(event):
            for name, rect in zip(_DIFF_KEYS, self._diff_rects):
                if rect.collidepoint(event.pos):
                    if name != self._difficulty:
                        self._difficulty = name
                        self.on_enter()
                    return None
            if self._hint_rect.collidepoint(event.pos):
                self._show_hints = not self._show_hints
                self._exercise.hints_enabled = self._show_hints
        return None

    def update(self, note_events) -> str | None:
        before = self._exercise.get_state()
        for ev in note_events:
            self._exercise.handle_note_event(ev)
        self._exercise.tick()
        state = self._exercise.get_state()

        # Life lost → screen shake
        if state["lives"] < before["lives"]:
            self._shake.trigger()

        # Just turned correct → floating points popup
        if state["result"] == "correct" and before["result"] != "correct":
            mult = state["last_multiplier"]
            self._popup_text = f"+{state['last_points']}" + (f"   ×{mult}!" if mult > 1 else "")
            self._popup_at   = time.time()

        # Game over → persist high score once
        if state["game_over"] and not self._score_saved:
            self._high_score  = save_high_score(self._difficulty, state["score"])
            self._score_saved = True

        return None

    # ── Rendering ─────────────────────────────────────────────────────────────

    def render(self, surface: pygame.Surface) -> None:
        state = self._exercise.get_state()
        self._shake.render(surface, lambda s: self._draw_frame(s, state))
        if state["game_over"]:
            self._draw_game_over(surface, state)
        self._back_rect = draw_back_button(surface, self._fonts.body,
                                           px(12), self._piano.rect.top - BACK_H - px(8))

    def _draw_frame(self, surface: pygame.Surface, state: dict) -> None:
        W, _H     = surface.get_size()
        cx        = W // 2
        piano_top = self._piano.rect.top
        top_y     = px(14)

        # ── Hearts ────────────────────────────────────────────────────────────
        draw_hearts(surface, px(20), top_y, state["lives"], MAX_LIVES)

        # ── Arcade score ──────────────────────────────────────────────────────
        score_surf = self._fonts.heading.render(_fmt_score(state["score"]), True, C.GOLD)
        surface.blit(score_surf, (W - score_surf.get_width() - px(20), top_y))
        if self._high_score > 0:
            hi_surf = self._fonts.small.render(
                f"BEST  {_fmt_score(self._high_score)}", True, C.TEXT_DIM)
            surface.blit(hi_surf, (W - hi_surf.get_width() - px(20),
                                   top_y + score_surf.get_height() + px(2)))

        # ── Streak badge ──────────────────────────────────────────────────────
        if state["streak"] >= 3:
            badge = self._fonts.body.render(f"STREAK  ×{state['multiplier']}!", True, C.GOLD)
            blit_centered(surface, badge, cx, top_y + px(4))

        # ── Controls row ──────────────────────────────────────────────────────
        ctrl_y = HEART_H + px(24)
        self._render_difficulty(surface, W, ctrl_y)
        self._render_hints_toggle(surface, W, ctrl_y)

        # ── Chord prompt + timer ──────────────────────────────────────────────
        if state["target"] and not state["game_over"]:
            prompt_y = piano_top // 3
            label = self._fonts.body.render("Play:", True, C.TEXT_DIM)
            blit_centered(surface, label, cx, prompt_y - label.get_height() - px(6))
            bottom = blit_centered(surface, self._fonts.title.render(state["target_name"], True, C.TEXT),
                                   cx, prompt_y)
            if self._show_hints:
                notes = self._fonts.body.render(
                    "  –  ".join(state["target"].note_names()), True, C.TEXT_DIM)
                bottom = blit_centered(surface, notes, cx, bottom + px(8))
            draw_timer_bar(surface, cx, bottom + px(18), state["time_fraction"])

        # ── Result feedback ───────────────────────────────────────────────────
        fb_y = piano_top * 2 // 3
        if state["result"] in _FEEDBACK:
            text, color = _FEEDBACK[state["result"]]
            blit_centered(surface, self._fonts.heading.render(text, True, color), cx, fb_y)

        # ── Floating points popup ─────────────────────────────────────────────
        elapsed = time.time() - self._popup_at
        if self._popup_text and elapsed < _POPUP_DUR:
            t   = elapsed / _POPUP_DUR
            pop = self._fonts.heading.render(self._popup_text, True,
                                             lerp_color(C.GOLD, C.TEXT_DIM, t))
            blit_centered(surface, pop, cx, fb_y - px(50) - px(t * 55))

        # ── Waiting for keys to be released ───────────────────────────────────
        if state["awaiting_release"] and not state["game_over"]:
            blit_centered(surface, self._fonts.small.render(
                "Release all keys for the next chord", True, C.TEXT_DIM), cx, piano_top - px(50))

        # ── Piano ─────────────────────────────────────────────────────────────
        if state["game_over"]:
            self._piano.render(surface)
        else:
            self._piano.render(surface, chord_key_colors(
                state["target"], state["held_notes"],
                correct=state["result"] == "correct", show_target=self._show_hints))

    def _draw_game_over(self, surface: pygame.Surface, state: dict) -> None:
        W, H = surface.get_size()
        cx   = W // 2
        draw_overlay(surface)
        y = blit_centered(surface, self._fonts.title.render("GAME  OVER", True, C.WRONG), cx, H // 5)
        y = blit_centered(surface, self._fonts.heading.render(
            f"Score      {_fmt_score(state['score'])}", True, C.GOLD), cx, y + px(30))
        blit_centered(surface, self._fonts.body.render(
            f"Best       {_fmt_score(self._high_score)}", True, C.TEXT_DIM), cx, y + px(12))
        blit_centered(surface, self._fonts.body.render(
            "Tap or Space  →  Play Again        Back  →  Menu", True, C.TEXT_DIM), cx, H * 2 // 3)

    # ── Controls ──────────────────────────────────────────────────────────────

    def _render_difficulty(self, surface: pygame.Surface, W: int, y: int) -> None:
        total_w = len(_DIFF_KEYS) * _BTN_W + (len(_DIFF_KEYS) - 1) * _BTN_GAP
        sx = W // 2 - total_w // 2
        self._diff_rects = []
        for i, name in enumerate(_DIFF_KEYS):
            rect = pygame.Rect(sx + i * (_BTN_W + _BTN_GAP), y, _BTN_W, _BTN_H)
            self._diff_rects.append(rect)
            active = name == self._difficulty
            pygame.draw.rect(surface, C.ACCENT if active else C.BUTTON, rect, border_radius=px(6))
            if not active:
                pygame.draw.rect(surface, C.KEY_BORDER, rect, px(1), border_radius=px(6))
            txt = self._fonts.small.render(name, True, C.TEXT if active else C.TEXT_DIM)
            surface.blit(txt, txt.get_rect(center=rect.center))

    def _render_hints_toggle(self, surface: pygame.Surface, W: int, y: int) -> None:
        label   = self._fonts.small.render("Show hints", True, C.TEXT_DIM)
        total_w = _CB_SIZE + px(6) + label.get_width()
        sx      = W - total_w - px(20)
        cb_y    = y + (_BTN_H - _CB_SIZE) // 2
        self._hint_rect = pygame.Rect(sx, cb_y, _CB_SIZE, _CB_SIZE)
        if self._show_hints:
            pygame.draw.rect(surface, C.ACCENT, self._hint_rect, border_radius=px(4))
            tick = self._fonts.small.render("✓", True, (255, 255, 255))
            surface.blit(tick, tick.get_rect(center=self._hint_rect.center))
        else:
            pygame.draw.rect(surface, C.BUTTON, self._hint_rect, border_radius=px(4))
            pygame.draw.rect(surface, C.KEY_BORDER, self._hint_rect, px(1), border_radius=px(4))
        surface.blit(label, (sx + _CB_SIZE + px(6),
                             cb_y + _CB_SIZE // 2 - label.get_height() // 2))
