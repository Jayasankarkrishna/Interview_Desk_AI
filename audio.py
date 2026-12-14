"""Windows system-output capture with bounded audio buffering."""
from collections import deque
from math import gcd
import queue
import threading

import numpy as np
from scipy.signal import resample_poly


class SpeechSegmenter:
    def __init__(self, rate, threshold=0.003, pause_seconds=1.1, max_seconds=25):
        self.rate = rate
        self.threshold = threshold
        self.pause_seconds = pause_seconds
        self.max_seconds = max_seconds
        self.prefix = deque(maxlen=5)
        self.frames = []
        self.silence = 0
        self.voiced = 0
        self.total = 0

    def feed(self, samples):
        seconds = len(samples) / self.rate
        voiced = float(np.sqrt(np.mean(samples * samples))) >= self.threshold
        if not self.frames and not voiced:
            self.prefix.append(samples.copy())
            return None
        if not self.frames:
            self.frames.extend(self.prefix)
            self.prefix.clear()
        self.frames.append(samples.copy())
        self.total += seconds
        if voiced:
            self.voiced += seconds
            self.silence = 0
        else:
            self.silence += seconds
        if self.silence < self.pause_seconds and self.total < self.max_seconds:
            return None
        result = np.concatenate(self.frames) if self.voiced >= 0.35 else None
        self.frames = []
        self.silence = self.voiced = self.total = 0
        return result


def to_whisper(samples, source_rate):
    divisor = gcd(int(source_rate), 16000)
    return resample_poly(
        samples, 16000 // divisor, int(source_rate) // divisor
    ).astype(np.float32)


def record_audio(source, threshold, stop, emit, on_segment):
    """Run on a daemon thread. The callback only copies audio into a queue."""
    import pyaudiowpatch as pa

    manager = pa.PyAudio()
    stream = None
    buffers = queue.Queue(maxsize=64)
    overflow = threading.Event()
    try:
        device = (
            manager.get_default_wasapi_loopback()
            if source == "System output"
            else manager.get_default_input_device_info()
        )
        rate = int(device["defaultSampleRate"])
        channels = int(device["maxInputChannels"])
        if channels < 1:
            raise RuntimeError("The selected device has no input channels.")
        frames = max(256, int(rate * 0.05))
        segmenter = SpeechSegmenter(rate, threshold=threshold)

        def callback(data, frame_count, time_info, status_flags):
            if stop.is_set():
                return None, pa.paComplete
            if status_flags:
                overflow.set()
            try:
                buffers.put_nowait(data)
            except queue.Full:
                overflow.set()
            return None, pa.paContinue

        stream = manager.open(
            format=pa.paFloat32,
            channels=channels,
            rate=rate,
            input=True,
            input_device_index=int(device["index"]),
            frames_per_buffer=frames,
            stream_callback=callback,
        )
        emit("status", f"Listening to {device['name']}.")
        while not stop.is_set():
            if overflow.is_set():
                emit("status", "Audio buffer overflowed. A section of speech may be missing.")
                overflow.clear()
            try:
                raw = buffers.get(timeout=0.2)
            except queue.Empty:
                if not stream.is_active():
                    raise RuntimeError("Audio capture stopped. Restart listening.")
                continue
            samples = np.frombuffer(raw, dtype=np.float32).reshape(-1, channels).mean(axis=1)
            level = float(np.sqrt(np.mean(samples * samples)))
            emit("level", min(100, int(level * 1000)))
            segment = segmenter.feed(samples)
            if segment is not None:
                on_segment(to_whisper(segment, rate))
    except Exception as error:
        emit("error", f"Audio capture failed: {error}")
    finally:
        if stream is not None:
            stream.stop_stream()
            stream.close()
        manager.terminate()
        emit("capture_stopped", "")
