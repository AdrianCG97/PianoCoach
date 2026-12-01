import os
import time
import pygame
from pathlib import Path
from appenv import is_android
from midi import open_device
from storage import Progress, SightReadingProgress
from ui import colors as C
from ui.fonts import load_fonts
from ui.piano_view import PianoView
from ui.scale import px
from ui.screens.base import Screen
from ui.screens.menu import MenuScreen
from ui.screens.chord_quiz_screen import ChordQuizScreen
from ui.screens.scale_screen import ScaleScreen
from ui.screens.level_select_screen import LevelSelectScreen
from ui.screens.chord_levels_screen import ChordLevelsScreen
from ui.screens.sight_select_screen import SightSelectScreen
from ui.screens.sight_reading_screen import SightReadingScreen

PIANO_HEIGHT = 200
FPS          = 60
DEFAULT_SIZE = (1280, 720)
_ICON        = Path(__file__).parent.parent / "assets" / "piano_icon.png"
MIDI_RETRY_S = 1.0   # how often to look for a piano while none is connected


class App:
    def __init__(self) -> None:
        if is_android():
            # Without this SDL lets Android's Back close the app instead of sending
            # it to us as K_AC_BACK (read as an env var, so set it before init)
            os.environ["SDL_ANDROID_TRAP_BACK_BUTTON"] = "1"
        pygame.init()
        if is_android():
            # Draw at the screen's native resolution (sizes scale with ui.scale.px),
            # so text and edges stay sharp
            self._surface = pygame.display.set_mode((0, 0), pygame.FULLSCREEN)
        else:
            if _ICON.exists():
                pygame.display.set_icon(pygame.image.load(str(_ICON)))
            pygame.display.set_caption("Piano Coach")
            self._surface = pygame.display.set_mode(DEFAULT_SIZE, pygame.RESIZABLE)
        self._clock   = pygame.time.Clock()
        self._fonts   = load_fonts()
        self._piano   = PianoView(self._piano_rect())

        progress     = Progress()
        chord_levels = ChordLevelsScreen(self._fonts, self._piano, progress)
        sight_progress = SightReadingProgress()
        sight_reading  = SightReadingScreen(self._fonts, self._piano, sight_progress)
        self._screens: dict[str, Screen] = {
            "menu":         MenuScreen(self._fonts),
            "chord_quiz":   ChordQuizScreen(self._fonts, self._piano),
            "scale":        ScaleScreen(self._fonts, self._piano),
            "level_select": LevelSelectScreen(self._fonts, progress, chord_levels.set_level),
            "chord_levels": chord_levels,
            "sight_select": SightSelectScreen(self._fonts, sight_progress, sight_reading.set_level),
            "sight_reading": sight_reading,
        }
        self._current = "menu"

        self._midi       = open_device()
        self._midi_label = ""
        self._next_retry = 0.0
        self._check_midi()

    def _piano_rect(self) -> pygame.Rect:
        W, H = self._surface.get_size()
        piano_h = px(PIANO_HEIGHT)
        return pygame.Rect(0, H - piano_h, W, piano_h)

    def _check_midi(self) -> None:
        """While no piano is connected, look for one every MIDI_RETRY_S seconds,
        so it can be plugged in (or re-plugged) after launch."""
        if self._midi.connected or time.monotonic() < self._next_retry:
            return
        self._next_retry = time.monotonic() + MIDI_RETRY_S
        # Software "Midi Through" ports never carry a piano, so don't settle for one
        ports = [(i, p) for i, p in enumerate(self._midi.list_ports())
                 if "through" not in p.lower()]
        if not ports:
            self._midi_label = "No MIDI device found"
            return
        idx, name = ports[0]
        try:
            self._midi.connect(idx)
            self._midi_label = f"MIDI  {name}"
        except Exception as exc:
            self._midi_label = f"MIDI error: {exc}"

    @property
    def _screen(self) -> Screen:
        return self._screens[self._current]

    def _navigate(self, dest: str | None) -> bool:
        """Switch to dest if one was given. Returns False when the app should quit."""
        if dest == "quit":
            return False
        if dest:
            self._current = dest
            self._screen.on_enter()
        return True

    def run(self) -> None:
        self._screen.on_enter()
        try:
            while self._frame():
                self._clock.tick(FPS)
        finally:
            self._cleanup()

    def _frame(self) -> bool:
        """Process one frame. Returns False when the app should quit."""
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                return False
            if event.type == pygame.WINDOWRESIZED:
                self._piano.resize(self._piano_rect())
            if event.type == pygame.KEYDOWN and event.key == pygame.K_AC_BACK:
                # Android's Back button/gesture: every screen already treats Esc as "back"
                event = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_ESCAPE,
                                           mod=0, unicode="\x1b", scancode=0)
            if not self._navigate(self._screen.handle_event(event)):
                return False

        self._check_midi()
        note_events = self._midi.poll() if self._midi.connected else []
        if not self._navigate(self._screen.update(note_events)):
            return False

        self._surface.fill(C.BG)
        self._screen.render(self._surface)
        self._render_status_bar()
        pygame.display.flip()
        return True

    def _render_status_bar(self) -> None:
        color = C.TEXT_DIM if self._midi.connected else C.WRONG
        label = self._fonts.small.render(self._midi_label, True, color)
        W, _H = self._surface.get_size()
        self._surface.blit(label, (W - label.get_width() - px(10),
                                   self._piano.rect.top - label.get_height() - px(4)))

    def _cleanup(self) -> None:
        if self._midi.connected:
            self._midi.close()
        pygame.quit()
