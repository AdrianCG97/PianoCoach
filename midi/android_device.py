import time
from jnius import autoclass
from .events import NoteEvent, parse_message


class AndroidMidiDevice:
    """Android MIDI input via android.media.midi, through the MidiBridge Java helper.

    pyjnius can't subclass the abstract MidiReceiver, so MidiBridge.java does the
    receiving and queues note messages; this class polls that queue each frame.
    """

    def __init__(self) -> None:
        activity = autoclass("org.kivy.android.PythonActivity").mActivity
        self._bridge = autoclass("org.pianocoach.MidiBridge")(activity)

    @property
    def connected(self) -> bool:
        # Opening is asynchronous, and becomes False again when the device is unplugged
        return bool(self._bridge.isConnected())

    def list_ports(self) -> list[str]:
        return list(self._bridge.getPortNames())

    def connect(self, port_index: int = 0) -> None:
        if not self.list_ports():
            raise RuntimeError("No MIDI input devices found.")
        self._bridge.open(port_index)

    def poll(self) -> list[NoteEvent]:
        """Drain and return all queued events since the last poll."""
        flat = self._bridge.poll()   # [status, data1, data2, status, data1, data2, ...]
        now = time.time()
        events = []
        for i in range(0, len(flat) - 2, 3):
            event = parse_message(flat[i:i + 3], now)
            if event:
                events.append(event)
        return events

    def close(self) -> None:
        self._bridge.close()
