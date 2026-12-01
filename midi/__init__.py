from .events import NoteEvent, parse_message

__all__ = ['NoteEvent', 'parse_message', 'open_device']


def open_device():
    """Return the MIDI backend for this platform.

    Imports are deferred so rtmidi is never loaded on Android, and jnius never on desktop.
    """
    from appenv import is_android
    if is_android():
        from .android_device import AndroidMidiDevice
        return AndroidMidiDevice()
    from .device import MidiDevice
    return MidiDevice()
