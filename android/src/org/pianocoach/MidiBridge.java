package org.pianocoach;

import android.content.Context;
import android.media.midi.MidiDevice;
import android.media.midi.MidiDeviceInfo;
import android.media.midi.MidiManager;
import android.media.midi.MidiOutputPort;
import android.media.midi.MidiReceiver;
import android.os.Handler;
import android.os.Looper;
import android.util.Log;

import java.io.IOException;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ConcurrentLinkedQueue;

/**
 * Receives MIDI from an Android MIDI device (e.g. a USB-OTG piano) and queues
 * note on/off messages for Python to poll. Lives in Java because pyjnius can't
 * subclass the abstract MidiReceiver.
 */
public class MidiBridge {
    private static final String TAG = "PianoCoach";

    private final MidiManager manager;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final ConcurrentLinkedQueue<int[]> queue = new ConcurrentLinkedQueue<>();
    private final NoteReceiver receiver = new NoteReceiver();

    private volatile MidiDevice device;
    private volatile MidiOutputPort port;
    private volatile boolean opening;

    public MidiBridge(Context context) {
        manager = (MidiManager) context.getSystemService(Context.MIDI_SERVICE);
        manager.registerDeviceCallback(new MidiManager.DeviceCallback() {
            @Override
            public void onDeviceRemoved(MidiDeviceInfo info) {
                MidiDevice current = device;
                if (current != null && current.getInfo().getId() == info.getId()) {
                    close();
                }
            }
        }, handler);
    }

    /** Devices that send MIDI to us (they have at least one output port). */
    private List<MidiDeviceInfo> inputDevices() {
        List<MidiDeviceInfo> result = new ArrayList<>();
        for (MidiDeviceInfo info : manager.getDevices()) {
            if (info.getOutputPortCount() > 0) {
                result.add(info);
            }
        }
        return result;
    }

    public String[] getPortNames() {
        List<MidiDeviceInfo> infos = inputDevices();
        String[] names = new String[infos.size()];
        for (int i = 0; i < names.length; i++) {
            String name = infos.get(i).getProperties().getString(MidiDeviceInfo.PROPERTY_NAME);
            names[i] = name != null ? name : "MIDI device " + (i + 1);
        }
        return names;
    }

    public boolean isConnected() {
        return port != null;
    }

    /** Opens the device asynchronously; isConnected() turns true once it's ready. */
    public synchronized void open(int index) {
        if (opening || port != null) {
            return;
        }
        List<MidiDeviceInfo> infos = inputDevices();
        if (index < 0 || index >= infos.size()) {
            return;
        }
        opening = true;
        manager.openDevice(infos.get(index), opened -> {
            synchronized (MidiBridge.this) {
                opening = false;
                if (opened == null) {
                    Log.w(TAG, "Could not open MIDI device");
                    return;
                }
                MidiOutputPort out = opened.openOutputPort(0);
                if (out == null) {
                    Log.w(TAG, "Could not open MIDI output port");
                    closeQuietly(opened);
                    return;
                }
                receiver.reset();
                out.connect(receiver);
                device = opened;
                port = out;
            }
        }, handler);
    }

    /** Returns queued note messages flattened as [status, data1, data2, ...]. */
    public int[] poll() {
        List<int[]> drained = new ArrayList<>();
        int[] msg;
        while ((msg = queue.poll()) != null) {
            drained.add(msg);
        }
        int[] flat = new int[drained.size() * 3];
        for (int i = 0; i < drained.size(); i++) {
            System.arraycopy(drained.get(i), 0, flat, i * 3, 3);
        }
        return flat;
    }

    public synchronized void close() {
        MidiOutputPort out = port;
        MidiDevice dev = device;
        port = null;
        device = null;
        if (out != null) {
            out.disconnect(receiver);
            closeQuietly(out);
        }
        if (dev != null) {
            closeQuietly(dev);
        }
        queue.clear();
    }

    private static void closeQuietly(java.io.Closeable c) {
        try {
            c.close();
        } catch (IOException e) {
            Log.w(TAG, "Error closing MIDI resource", e);
        }
    }

    /**
     * Splits the byte stream into messages (handling running status and
     * skipping SysEx/real-time bytes) and queues note on/off messages.
     */
    private class NoteReceiver extends MidiReceiver {
        private int status;
        private final int[] data = new int[2];
        private int count;
        private boolean inSysex;

        void reset() {
            status = 0;
            count = 0;
            inSysex = false;
        }

        @Override
        public void onSend(byte[] msg, int offset, int length, long timestamp) {
            for (int i = offset; i < offset + length; i++) {
                int b = msg[i] & 0xFF;
                if (b >= 0xF8) {            // real-time: may appear anywhere, ignore
                    continue;
                }
                if (b == 0xF0) {            // SysEx start
                    inSysex = true;
                    continue;
                }
                if (b >= 0x80) {            // any other status byte ends SysEx
                    inSysex = false;
                    status = b < 0xF0 ? b : 0;   // system common cancels running status
                    count = 0;
                    continue;
                }
                if (inSysex || status == 0) {
                    continue;
                }
                data[count++] = b;
                if (count == dataLength(status)) {
                    int type = status & 0xF0;
                    if (type == 0x80 || type == 0x90) {
                        queue.add(new int[] {status, data[0], data[1]});
                    }
                    count = 0;              // keep status for running status
                }
            }
        }

        private int dataLength(int st) {
            int type = st & 0xF0;
            return (type == 0xC0 || type == 0xD0) ? 1 : 2;
        }
    }
}
