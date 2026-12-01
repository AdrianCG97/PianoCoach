import time
import queue
import rtmidi
from .events import NoteEvent, parse_message


class MidiDevice:
    """Desktop MIDI input via python-rtmidi."""

    def __init__(self) -> None:
        self._midi_in = rtmidi.MidiIn()
        self._queue: queue.Queue[NoteEvent] = queue.Queue()
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    def list_ports(self) -> list[str]:
        return self._midi_in.get_ports()

    def connect(self, port_index: int = 0) -> None:
        ports = self.list_ports()
        if not ports:
            raise RuntimeError("No MIDI input devices found.")
        self._midi_in.open_port(port_index)
        self._midi_in.set_callback(self._on_message)
        self._connected = True

    def _on_message(self, message, _data=None) -> None:
        midi_bytes, _delta = message
        event = parse_message(midi_bytes, time.time())
        if event:
            self._queue.put(event)

    def poll(self) -> list[NoteEvent]:
        """Drain and return all queued events since the last poll."""
        events: list[NoteEvent] = []
        while not self._queue.empty():
            events.append(self._queue.get_nowait())
        return events

    def close(self) -> None:
        self._midi_in.close_port()
        self._connected = False
