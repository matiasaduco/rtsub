from __future__ import annotations

import logging
import sys
import threading
from queue import Queue

import numpy as np

logger = logging.getLogger("rtsub.loopback")

from .base import SAMPLE_RATE, AudioChunk, AudioSource

CHUNK_SAMPLES = SAMPLE_RATE // 10  # 100 ms


def _pick_loopback_mic():
    """Return a `soundcard` microphone that captures system output.

    Windows: uses WASAPI loopback on the default speaker.
    Linux (PulseAudio/PipeWire): uses the ``Monitor of <default sink>`` source.
    macOS: no native loopback — requires a virtual device (BlackHole, Loopback).
    """
    import soundcard as sc

    if sys.platform.startswith("win"):
        speaker = sc.default_speaker()
        mics = sc.all_microphones(include_loopback=True)
        for m in mics:
            if m.isloopback and m.id == speaker.id:
                return m
        # Fallback: any loopback device
        for m in mics:
            if m.isloopback:
                return m
        raise RuntimeError(
            "No se encontró un dispositivo de loopback WASAPI para el speaker por defecto."
        )

    # Linux / PulseAudio: the monitor of the default sink appears as a regular mic.
    speaker = sc.default_speaker()
    mics = sc.all_microphones(include_loopback=True)
    # Prefer a monitor whose name references the default speaker.
    speaker_name = speaker.name.lower() if speaker else ""
    for m in mics:
        name = m.name.lower()
        if "monitor" in name and (not speaker_name or speaker_name in name):
            return m
    for m in mics:
        if "monitor" in m.name.lower():
            return m
    raise RuntimeError(
        "No se encontró un dispositivo de loopback. En Linux, asegúrate de que "
        "PulseAudio/PipeWire expone un 'Monitor of ...' source. En macOS necesitas "
        "un dispositivo virtual como BlackHole."
    )


class LoopbackSource(AudioSource):
    """Captures whatever is playing on the system's default output (cross-platform)."""

    def __init__(self, out_queue: "Queue[AudioChunk]") -> None:
        super().__init__(out_queue)
        self._thread: threading.Thread | None = None
        self._stop = threading.Event()

    def start(self) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._run, name="loopback", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=2)

    def _run(self) -> None:
        try:
            self._run_inner()
        except Exception as exc:
            if self.on_error:
                self.on_error(exc)

    def _run_inner(self) -> None:
        mic = _pick_loopback_mic()
        logger.info("Loopback recording from: %s", getattr(mic, 'name', mic))
        with mic.recorder(samplerate=SAMPLE_RATE, channels=1, blocksize=CHUNK_SAMPLES) as rec:
            while not self._stop.is_set():
                data = rec.record(numframes=CHUNK_SAMPLES)
                if data.ndim > 1:
                    data = data.mean(axis=1)
                pcm = data.astype(np.float32, copy=False)
                self.out_queue.put(AudioChunk(pcm=pcm, speaker=None))
