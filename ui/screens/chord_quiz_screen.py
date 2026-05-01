import pygame
from exercises.chord_quiz import ChordQuiz
from theory.notes import pitch_class_to_name
from ui import colors as C
from ui.fonts import Fonts
from ui.piano_view import PianoView

# Cumulative pools: each level includes everything from the level(s) below it
_DIFFICULTIES: dict[str, list[str] | None] = {
    "Beginner":     ["maj", "min"],
    "Intermediate": ["maj", "min", "dim", "aug", "sus2", "sus4", "maj7", "min7"],
    "Advanced":     None,   # None → all chord types
}
_DIFF_KEYS = list(_DIFFICULTIES.keys())

_BTN_W, _BTN_H, _BTN_GAP = 118, 30, 6
_CB_SIZE = 20


class ChordQuizScreen:
    def __init__(self, fonts: Fonts, piano: PianoView) -> None:
        self._fonts      = fonts
        self._piano      = piano
        self._difficulty = "Beginner"
        self._show_hints = True
        self._exercise   = ChordQuiz()
        # Rects are computed during render; stored so handle_event can hit-test them
        self._diff_rects: list[pygame.Rect] = []
        self._hint_rect  = pygame.Rect(0, 0, 0, 0)

    def on_enter(self) -> None:
        self._exercise = ChordQuiz(_DIFFICULTIES[self._difficulty])
        self._exercise.start()

    def handle_event(self, event: pygame.event.Event) -> str | None:
        if event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            return "menu"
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
        return None

    def update(self, note_events) -> str | None:
        for ev in note_events:
            self._exercise.handle_note_event(ev)
        self._exercise.tick()
        return None

    def render(self, surface: pygame.Surface) -> None:
        state     = self._exercise.get_state()
        W, _H     = surface.get_size()
        piano_top = self._piano.rect.top

        # ── Header ────────────────────────────────────────────────────────────
        header = self._fonts.body.render("Chord Quiz", True, C.TEXT_DIM)
        surface.blit(header, (20, 16))
        score = self._fonts.body.render(
            f"Score:  {state['score']} / {state['total']}", True, C.TEXT_DIM)
        surface.blit(score, (W - score.get_width() - 20, 16))

        # ── Controls row ──────────────────────────────────────────────────────
        ctrl_y = 52
        self._render_difficulty(surface, W, ctrl_y)
        self._render_hints_toggle(surface, W, ctrl_y)

        # ── Chord prompt ──────────────────────────────────────────────────────
        if state["target"]:
            prompt_y = piano_top // 3
            label = self._fonts.body.render("Play:", True, C.TEXT_DIM)
            chord = self._fonts.title.render(state["target_name"], True, C.TEXT)
            surface.blit(label, (W // 2 - label.get_width() // 2,
                                 prompt_y - label.get_height() - 6))
            surface.blit(chord, (W // 2 - chord.get_width() // 2, prompt_y))

            if self._show_hints:
                root    = state["target"].root
                ordered = sorted(state["target"].pitch_classes(),
                                 key=lambda pc: (pc - root) % 12)
                notes_str  = "  –  ".join(pitch_class_to_name(pc) for pc in ordered)
                notes_surf = self._fonts.body.render(notes_str, True, C.TEXT_DIM)
                surface.blit(notes_surf, (W // 2 - notes_surf.get_width() // 2,
                                          prompt_y + chord.get_height() + 8))

        # ── Feedback ──────────────────────────────────────────────────────────
        result = state["result"]
        if result == "correct":
            fb = self._fonts.heading.render("✓  Correct!", True, C.CORRECT)
            surface.blit(fb, (W // 2 - fb.get_width() // 2, piano_top * 2 // 3))
        elif result == "wrong":
            fb = self._fonts.heading.render("✗  Try again", True, C.WRONG)
            surface.blit(fb, (W // 2 - fb.get_width() // 2, piano_top * 2 // 3))

        # ── Piano ─────────────────────────────────────────────────────────────
        self._piano.render(surface, self._key_colors(state))

    # ── Private helpers ───────────────────────────────────────────────────────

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
        label     = self._fonts.small.render("Show hints", True, C.TEXT_DIM)
        total_w   = _CB_SIZE + 6 + label.get_width()
        sx        = W - total_w - 20
        cb_y      = y + (_BTN_H - _CB_SIZE) // 2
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
        if not state["target"]:
            return {}
        target_pcs = state["target"].pitch_classes()
        played_pcs = frozenset(n % 12 for n in state["held_notes"])
        result     = state["result"]
        kc: dict[int, tuple] = {}
        for pc in target_pcs:
            if pc in played_pcs:
                kc[pc] = C.KEY_CORRECT if result == "correct" else C.KEY_PRESSED
            elif self._show_hints:
                kc[pc] = C.KEY_TARGET          # blue highlight only when hints on
        for pc in played_pcs - target_pcs:
            kc[pc] = C.KEY_WRONG               # always show red for wrong notes
        return kc
