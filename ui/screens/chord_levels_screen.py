import pygame
from exercises.chord_levels import ChordLevels, MAX_LIVES
from storage import Progress
from ui import colors as C
from ui.fonts import Fonts
from ui.piano_view import PianoView
from ui.screens.base import Screen
from ui.widgets import (ScreenShake, blit_centered, chord_key_colors, draw_hearts,
                        draw_overlay, draw_timer_bar)

_FEEDBACK = {
    "correct":         ("Correct!",         C.CORRECT),
    "wrong":           ("Wrong note!",      C.WRONG),
    "wrong_inversion": ("Wrong inversion!", C.WRONG),
    "timeout":         ("Time's up!",       C.WRONG),
}


def _level_label(state: dict) -> str:
    return (f"Level {state['level_num']}  —  {state['phase']}  ·  "
            f"{state['inversion_name']}  ·  {state['hand_name']}")


def _notes_from_bass(state: dict) -> str:
    """The target chord's notes in the required inversion, lowest first (e.g. E — G — C)."""
    names, inv = state["target_notes"], state["inversion"]
    return "  —  ".join(names[inv:] + names[:inv])


def _prompt_label(state: dict) -> str:
    if state["inversion"] == 0:
        return f"{state['hand_name']}  ·  Play (Root Position):"
    return f"{state['hand_name']}  ·  Play the {state['inversion_name']} of:"


class ChordLevelsScreen(Screen):
    def __init__(self, fonts: Fonts, piano: PianoView, progress: Progress) -> None:
        self._fonts     = fonts
        self._piano     = piano
        self._progress  = progress
        self._exercise  = ChordLevels(0)
        self._level_idx = 0
        self._inversion = 0
        self._hand      = "right"
        self._shake     = ScreenShake()

    def set_level(self, level_idx: int, inversion: int = 0, hand: str = "right") -> None:
        """Choose the level played on the next on_enter()."""
        self._level_idx = level_idx
        self._inversion = inversion
        self._hand      = hand

    def on_enter(self) -> None:
        self._exercise = ChordLevels(self._level_idx, self._inversion, self._hand)
        self._exercise.start()
        self._shake.reset()

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type != pygame.KEYDOWN:
            return None
        if event.key == pygame.K_ESCAPE:
            return "level_select"
        if event.key in (pygame.K_SPACE, pygame.K_RETURN):
            state = self._exercise.get_state()
            if state["level_complete"]:
                return "level_select"
            if state["game_over"]:
                self.on_enter()
        return None

    def update(self, note_events) -> str | None:
        lives_before = self._exercise.get_state()["lives"]
        for ev in note_events:
            self._exercise.handle_note_event(ev)
        self._exercise.tick()
        if self._exercise.get_state()["lives"] < lives_before:
            self._shake.trigger()
        if self._exercise.is_level_complete:
            # Save as soon as it's won, so closing the app can't lose it (no-op if already saved)
            self._progress.mark_complete(self._exercise.level_idx, self._exercise.inversion,
                                         self._exercise.hand)
        return None

    # ── Rendering ─────────────────────────────────────────────────────────────

    def render(self, surface: pygame.Surface) -> None:
        state = self._exercise.get_state()
        self._shake.render(surface, lambda s: self._draw_frame(s, state))
        if state["level_complete"]:
            self._draw_end_overlay(surface, state, "Level Complete!", C.CORRECT,
                                   self._fonts.heading.render(
                                       f"{state['total_correct']} / {state['total_required']} correct",
                                       True, C.GOLD),
                                   "Space  →  Next Level        Esc  →  Level Select")
        elif state["game_over"]:
            stats = self._draw_end_overlay(surface, state, "Level Failed", C.WRONG,
                                           self._fonts.body.render(
                                               f"Progress: {state['total_correct']} / {state['total_required']} correct",
                                               True, C.TEXT_DIM),
                                           "Space  →  Try Again        Esc  →  Level Select")
            # The mistake that ended the level — show what should have been played
            answer = self._fonts.body.render(
                f"{state['target_name']} ({state['inversion_name']}):  {_notes_from_bass(state)}",
                True, C.TEXT)
            blit_centered(surface, answer, surface.get_width() // 2, stats + 16)

    def _draw_frame(self, surface: pygame.Surface, state: dict) -> None:
        W, _H     = surface.get_size()
        cx        = W // 2
        piano_top = self._piano.rect.top
        top_y     = 14

        # ── Header: lives · level title · progress ────────────────────────────
        draw_hearts(surface, 20, top_y, state["lives"], MAX_LIVES)
        blit_centered(surface, self._fonts.body.render(_level_label(state), True, C.TEXT_DIM),
                      cx, top_y + 4)
        prog = self._fonts.body.render(
            f"{state['total_correct']} / {state['total_required']}", True, C.GOLD)
        surface.blit(prog, (W - prog.get_width() - 20, top_y + 4))

        if state["game_over"] or state["level_complete"]:
            self._piano.render(surface)
            return

        # ── Chord prompt + timer ──────────────────────────────────────────────
        prompt_y = piano_top // 3
        label = self._fonts.body.render(_prompt_label(state), True, C.TEXT_DIM)
        blit_centered(surface, label, cx, prompt_y - label.get_height() - 6)
        bottom = blit_centered(surface, self._fonts.title.render(state["target_name"], True, C.TEXT),
                               cx, prompt_y)
        draw_timer_bar(surface, cx, bottom + 18, state["time_fraction"])

        # ── Result feedback ───────────────────────────────────────────────────
        result = state["result"]
        if result in _FEEDBACK:
            text, color = _FEEDBACK[result]
            bottom = blit_centered(surface, self._fonts.heading.render(text, True, color),
                                   cx, piano_top * 2 // 3)
            # Always show the right notes — as confirmation, or as the answer after a mistake
            bottom = blit_centered(surface, self._fonts.heading.render(
                _notes_from_bass(state), True, C.TEXT), cx, bottom + 10)
            if result == "wrong_inversion":
                bass = state["target_notes"][state["inversion"]]
                blit_centered(surface, self._fonts.body.render(
                    f"Put {bass} in the bass", True, C.TEXT_DIM), cx, bottom + 8)

        # ── Waiting for keys to be released ───────────────────────────────────
        if state["awaiting_release"]:
            blit_centered(surface, self._fonts.small.render(
                "Release all keys for the next chord", True, C.TEXT_DIM), cx, piano_top - 28)

        # ── Piano ─────────────────────────────────────────────────────────────
        # After a mistake, unplayed chord tones light up blue to show the answer
        self._piano.render(surface, chord_key_colors(
            state["target"], state["held_notes"], correct=result == "correct",
            show_target=result in ("wrong", "wrong_inversion", "timeout")))

    def _draw_end_overlay(self, surface: pygame.Surface, state: dict, title: str,
                          title_color: tuple, stats: pygame.Surface, hint: str) -> int:
        """Draw the end-of-level panel. Returns the bottom y of the stats line."""
        W, H = surface.get_size()
        cx   = W // 2
        draw_overlay(surface)
        y = blit_centered(surface, self._fonts.title.render(title, True, title_color), cx, H // 5)
        y = blit_centered(surface, self._fonts.body.render(_level_label(state), True, C.TEXT_DIM),
                          cx, y + 24)
        stats_bottom = blit_centered(surface, stats, cx, y + 40)
        blit_centered(surface, self._fonts.body.render(hint, True, C.TEXT_DIM), cx, H * 2 // 3)
        return stats_bottom
