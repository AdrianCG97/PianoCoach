import pygame
from pathlib import Path
from midi.device import MidiDevice
from ui.fonts import load_fonts
from ui.piano_view import PianoView
from ui.screens.menu import MenuScreen
from ui.screens.chord_quiz_screen import ChordQuizScreen
from ui.screens.scale_screen import ScaleScreen
from ui import colors as C

PIANO_HEIGHT   = 200
FPS            = 60
DEFAULT_SIZE   = (1280, 720)
_ICON          = Path(__file__).parent.parent / "assets" / "piano_icon.png"


class App:
    def __init__(self) -> None:
        pygame.init()
        # set_icon must come before set_mode to appear in the taskbar / titlebar
        if _ICON.exists():
            pygame.display.set_icon(pygame.image.load(str(_ICON)))
        pygame.display.set_caption("Piano Coach")
        self._surface = pygame.display.set_mode(DEFAULT_SIZE, pygame.RESIZABLE)
        self._clock   = pygame.time.Clock()

        fonts    = load_fonts()
        W, H     = self._surface.get_size()
        self._piano = PianoView(pygame.Rect(0, H - PIANO_HEIGHT, W, PIANO_HEIGHT))
        piano       = self._piano

        self._screens = {
            "menu":       MenuScreen(fonts),
            "chord_quiz": ChordQuizScreen(fonts, piano),
            "scale":      ScaleScreen(fonts, piano),
        }
        self._current = "menu"

        self._midi           = MidiDevice()
        self._midi_connected = False
        self._midi_label     = ""
        self._font_small     = fonts.small
        self._connect_midi()

    def _connect_midi(self) -> None:
        ports = self._midi.list_ports()
        # Prefer a real hardware device over the MIDI Through loopback
        idx = next(
            (i for i, p in enumerate(ports) if "through" not in p.lower()),
            0 if ports else None,
        )
        if idx is not None:
            try:
                self._midi.connect(idx)
                self._midi_connected = True
                self._midi_label = f"MIDI  {ports[idx]}"
            except Exception as exc:
                self._midi_label = f"MIDI error: {exc}"
        else:
            self._midi_label = "No MIDI device found"

    def _switch_to(self, name: str) -> None:
        self._current = name
        self._screens[name].on_enter()

    def run(self) -> None:
        self._screens[self._current].on_enter()
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT:
                    self._cleanup()
                    return
                if event.type == pygame.WINDOWRESIZED:
                    W, H = self._surface.get_size()
                    self._piano.resize(pygame.Rect(0, H - PIANO_HEIGHT, W, PIANO_HEIGHT))
                dest = self._screens[self._current].handle_event(event)
                if dest == "quit":
                    self._cleanup()
                    return
                if dest:
                    self._switch_to(dest)

            note_events = self._midi.poll() if self._midi_connected else []
            dest = self._screens[self._current].update(note_events)
            if dest:
                self._switch_to(dest)

            self._surface.fill(C.BG)
            self._screens[self._current].render(self._surface)
            self._render_status_bar()
            pygame.display.flip()
            self._clock.tick(FPS)

    def _render_status_bar(self) -> None:
        color = C.TEXT_DIM if self._midi_connected else C.WRONG
        label = self._font_small.render(self._midi_label, True, color)
        W, H  = self._surface.get_size()
        piano_top = H - PIANO_HEIGHT
        self._surface.blit(label, (W - label.get_width() - 10, piano_top - label.get_height() - 4))

    def _cleanup(self) -> None:
        if self._midi_connected:
            self._midi.close()
        pygame.quit()
