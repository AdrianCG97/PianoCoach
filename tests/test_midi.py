import sys
import types
import pytest
from midi import open_device, parse_message


# ── parse_message ─────────────────────────────────────────────────────────────

def test_note_on():
    ev = parse_message([0x90, 60, 100], 1.0)
    assert (ev.pitch, ev.velocity, ev.timestamp) == (60, 100, 1.0)
    assert ev.is_on


def test_note_on_other_channel():
    assert parse_message([0x93, 64, 80], 0.0).pitch == 64


def test_note_off_normalized_to_velocity_zero():
    ev = parse_message([0x80, 60, 64], 0.0)
    assert ev.velocity == 0 and ev.is_off


def test_note_on_velocity_zero_is_off():
    assert parse_message([0x90, 60, 0], 0.0).is_off


@pytest.mark.parametrize("msg", [[0xB0, 64, 127], [0xC0, 5], [0xF8], [], [0x90, 60]])
def test_non_note_messages_ignored(msg):
    assert parse_message(msg, 0.0) is None


# ── Backend selection ─────────────────────────────────────────────────────────

class _FakeBridge:
    def __init__(self, _activity):
        self.opened = None
        self.queued = []

    def getPortNames(self):
        return ["Digital Piano"]

    def isConnected(self):
        return self.opened is not None

    def open(self, idx):
        self.opened = idx

    def poll(self):
        flat, self.queued = self.queued, []
        return flat

    def close(self):
        self.opened = None


@pytest.fixture
def fake_android(monkeypatch):
    """Pretend to run under python-for-android, with a stub pyjnius."""
    monkeypatch.setenv("ANDROID_ARGUMENT", "/data/app")
    jnius = types.ModuleType("jnius")
    activity = types.SimpleNamespace(mActivity=object())
    jnius.autoclass = lambda name: _FakeBridge if name.endswith("MidiBridge") else activity
    monkeypatch.setitem(sys.modules, "jnius", jnius)
    monkeypatch.delitem(sys.modules, "midi.android_device", raising=False)


def test_desktop_uses_rtmidi(monkeypatch):
    monkeypatch.delenv("ANDROID_ARGUMENT", raising=False)
    from midi.device import MidiDevice
    assert isinstance(open_device(), MidiDevice)


def test_android_uses_bridge(fake_android):
    from midi.android_device import AndroidMidiDevice
    device = open_device()
    assert isinstance(device, AndroidMidiDevice)
    assert device.list_ports() == ["Digital Piano"]
    assert not device.connected
    device.connect(0)
    assert device.connected


def test_android_poll_parses_flat_messages(fake_android):
    device = open_device()
    device._bridge.queued = [0x90, 60, 90, 0x80, 60, 0, 0x90, 64, 0]
    events = device.poll()
    assert [(e.pitch, e.velocity) for e in events] == [(60, 90), (60, 0), (64, 0)]
    assert device.poll() == []
