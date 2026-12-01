import time
import pygame
from exercises.sight_reading import SightReading
from exercises.sight_reading_levels import LEVEL_PHASES, LEVELS, build_passage
from storage import SightReadingProgress
from theory.melody import KEYS
from theory.staff import spell
from ui import colors as C
from ui.fonts import Fonts
from ui.piano_view import PianoView
from ui.scale import px
from ui.screens.base import Screen
from ui.staff_view import StaffView
from ui.widgets import BACK_H, ScreenShake, blit_centered, draw_back_button, draw_overlay, is_tap

_HEADER_H   = px(84)    # level title + feedback line above the staff
_SCROLL_SPEED = 12.0    # how fast the music eases to its new position (per second)

_MISTAKES = {
    "wrong":        "Wrong note",
    "wrong_octave": "Right note, wrong octave",
}


def stars_text(stars: int) -> str:
    return "★" * stars + "☆" * (3 - stars)


class SightReadingScreen(Screen):
    def __init__(self, fonts: Fonts, piano: PianoView, progress: SightReadingProgress) -> None:
        self._fonts     = fonts
        self._piano     = piano
        self._progress  = progress
        self._level_idx = 0
        self._staff     = StaffView(pygame.Rect(0, 0, 1, 1))
        self._shake     = ScreenShake(duration=0.2, magnitude=4)
        self._new_game(self._level_idx)

    def set_level(self, level_idx: int) -> None:
        """Choose the level played on the next on_enter()."""
        self._level_idx = level_idx

    def on_enter(self) -> None:
        self._new_game(self._level_idx)

    def _new_game(self, level_idx: int) -> None:
        self._level_idx = level_idx
        passage = build_passage(level_idx, weights=self._progress.miss_weights())
        self._exercise = SightReading(passage)
        self._staff.set_passage(passage, show_rests=LEVELS[level_idx].kind == "melody")
        self._scroll     = self._staff.step_x(0)
        self._last_frame = time.monotonic()
        self._saved      = False
        self._new_best   = False
        self._shake.reset()

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if self.tapped_back(event):
            return "sight_select"
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "sight_select"
        if not self._exercise.complete:
            return None
        if is_tap(event) or (event.type == pygame.KEYDOWN
                             and event.key in (pygame.K_SPACE, pygame.K_RETURN)):
            self._new_game(self._level_idx)
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_n:
            self._new_game(min(self._level_idx + 1, len(LEVELS) - 1))
        return None

    def update(self, note_events) -> str | None:
        wrong_before = self._exercise.wrong_presses
        for ev in note_events:
            self._exercise.handle_note_event(ev)
        if self._exercise.wrong_presses > wrong_before:
            self._shake.trigger()

        state = self._exercise.get_state()
        if state["complete"] and not self._saved:
            # Save as soon as it's finished, so closing the app can't lose it
            self._saved = True
            self._new_best = self._progress.record(
                self._level_idx, state["accuracy"], state["stars"], state["per_minute"],
                self._exercise.pitch_results())

        # Ease the music toward the current step
        now = time.monotonic()
        dt, self._last_frame = now - self._last_frame, now
        target = self._staff.end_x if state["complete"] else self._staff.step_x(state["index"])
        self._scroll += (target - self._scroll) * min(1.0, dt * _SCROLL_SPEED)
        return None

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _staff_rect(self, surface: pygame.Surface) -> pygame.Rect:
        W, _H = surface.get_size()
        bottom = self._piano.rect.top - BACK_H - px(14)
        return pygame.Rect(0, _HEADER_H, W, bottom - _HEADER_H)

    def render(self, surface: pygame.Surface) -> None:
        rect = self._staff_rect(surface)
        if rect != self._staff.rect:
            self._staff.resize(rect)
        state = self._exercise.get_state()
        self._shake.render(surface, lambda s: self._draw_frame(s, state))
        if state["complete"]:
            self._draw_results(surface, state)
        self._back_rect = draw_back_button(surface, self._fonts.body,
                                           px(12), self._piano.rect.top - BACK_H - px(8))

    def _level_label(self) -> str:
        level = LEVELS[self._level_idx]
        return f"Level {self._level_idx + 1}  —  {LEVEL_PHASES[self._level_idx]}  ·  {level.name}"

    def _draw_frame(self, surface: pygame.Surface, state: dict) -> None:
        W, _H = surface.get_size()
        cx    = W // 2
        top_y = px(14)

        # ── Header: key · level title · progress and accuracy ─────────────────
        surface.blit(self._fonts.body.render(f"{state['passage'].key} major", True, C.TEXT_DIM),
                     (px(20), top_y))
        blit_centered(surface, self._fonts.body.render(self._level_label(), True, C.TEXT_DIM),
                      cx, top_y)
        done = state["index"]
        acc  = f"{state['accuracy']:.0%}" if done else "—"
        prog = self._fonts.body.render(f"{done} / {state['total']}    {acc}", True, C.GOLD)
        surface.blit(prog, (W - prog.get_width() - px(20), top_y))

        # ── Mistake feedback ──────────────────────────────────────────────────
        if state["mistake"]:
            text = _MISTAKES[state["mistake"]]
            fifths = KEYS[state["passage"].key][1]
            names = "  ".join(f"{s.name}{s.octave}" for s in
                              sorted((spell(n.pitch, fifths, n.flat)
                                      for n in state["steps"][state["index"]].notes),
                                     key=lambda s: s.step))
            blit_centered(surface, self._fonts.heading.render(
                f"{text}  —  play {names}", True, C.WRONG), cx, top_y + px(30))

        # ── Staff ─────────────────────────────────────────────────────────────
        self._staff.render(surface, self._scroll, self._step_colors(state))

        # ── Piano: held keys, plus the answer after a mistake ─────────────────
        colors: dict[int, tuple] = {}
        if state["mistake"]:
            for p in state["target"]:
                colors[p] = C.KEY_TARGET
        for p in state["held_notes"]:
            colors[p] = C.KEY_PRESSED if p in state["target"] else C.KEY_WRONG
        self._piano.render(surface, midi_colors=colors)

    @staticmethod
    def _step_colors(state: dict) -> list[tuple]:
        out = []
        for i, result in enumerate(state["results"]):
            if result is True:
                out.append(C.CORRECT)
            elif result is False:
                out.append(C.WRONG)
            elif i == state["index"]:
                out.append(C.GOLD)
            else:
                out.append(C.TEXT)
        return out

    def _draw_results(self, surface: pygame.Surface, state: dict) -> None:
        W, H = surface.get_size()
        cx   = W // 2
        draw_overlay(surface)
        passed = state["stars"] > 0
        title  = "Level Passed!" if passed else "Keep Practising"
        y = blit_centered(surface, self._fonts.title.render(title, True, C.CORRECT if passed else C.WRONG),
                          cx, H // 6)
        y = blit_centered(surface, self._fonts.body.render(self._level_label(), True, C.TEXT_DIM),
                          cx, y + px(16))
        y = blit_centered(surface, self._fonts.title.render(stars_text(state["stars"]), True, C.GOLD),
                          cx, y + px(20))
        y = blit_centered(surface, self._fonts.heading.render(
            f"{state['accuracy']:.0%} accuracy    {state['per_minute']:.0f} notes / min",
            True, C.TEXT), cx, y + px(16))
        if not passed:
            y = blit_centered(surface, self._fonts.body.render(
                "90% accuracy passes the level", True, C.TEXT_DIM), cx, y + px(12))
        elif self._new_best:
            y = blit_centered(surface, self._fonts.body.render("New best!", True, C.GOLD),
                              cx, y + px(12))
        hint = "Tap or Space  →  Play again        N  →  Next level        Back  →  Levels"
        blit_centered(surface, self._fonts.body.render(hint, True, C.TEXT_DIM), cx, H * 2 // 3)
