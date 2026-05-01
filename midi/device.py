import time
import queue
import rtmidi
from .events import NoteEvent


class MidiDevice:
    def __init__(self) -> None:
        self._midi_in = rtmidi.MidiIn()
        self._queue: queue.Queue[NoteEvent] = queue.Queue()

    def list_ports(self) -> list[str]:
        return self._midi_in.get_ports()

    def connect(self, port_index: int = 0) -> None:
        ports = self.list_ports()
        if not ports:
            raise RuntimeError("No MIDI input devices found.")
        self._midi_in.open_port(port_index)
        self._midi_in.set_callback(self._on_message)

    def _on_message(self, message, _data=None) -> None:
        midi_bytes, _delta = message
        status = midi_bytes[0] & 0xF0
        if status not in (0x80, 0x90):
            return
        pitch = midi_bytes[1]
        # Normalize note-off messages (status 0x80) to velocity 0
        velocity = midi_bytes[2] if status == 0x90 else 0
        self._queue.put(NoteEvent(pitch=pitch, velocity=velocity, timestamp=time.time()))

    def poll(self) -> list[NoteEvent]:
        """Drain and return all queued events since the last poll."""
        events: list[NoteEvent] = []
        while not self._queue.empty():
            events.append(self._queue.get_nowait())
        return events

    def close(self) -> None:
        self._midi_in.close_port()
