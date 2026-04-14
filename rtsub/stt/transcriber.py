from __future__ import annotations

import logging
import threading
from dataclasses import dataclass
from queue import Empty, Queue
from typing import Callable

import numpy as np

logger = logging.getLogger("rtsub.transcriber")

from ..audio.base import SAMPLE_RATE, AudioChunk

MAX_SEGMENT_SECONDS = 6.0
SILENCE_TAIL_MS = 500
VAD_FRAME_MS = 32  # silero works with 512-sample frames at 16kHz = 32ms


@dataclass
class Transcript:
    text: str
    speaker: str | None
    final: bool


class Transcriber:
    def __init__(
        self,
        in_queue: "Queue[AudioChunk]",
        on_transcript: Callable[[Transcript], None],
        language: str | None = None,
        model: str = "auto",
        on_error: Callable[[Exception], None] | None = None,
    ) -> None:
        self.in_queue = in_queue
        self.on_transcript = on_transcript
        self.on_error = on_error
        self.language = language
        self._requested_model = model
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="transcriber", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=5)

    def _pick_device_and_model(self) -> tuple[str, str, str]:
        try:
            import torch

            cuda = torch.cuda.is_available()
        except Exception:
            cuda = False
        if self._requested_model == "auto":
            model = "medium" if cuda else "small"
        else:
            model = self._requested_model
        device = "cuda" if cuda else "cpu"
        compute = "float16" if cuda else "int8"
        return device, compute, model

    def _run(self) -> None:
        try:
            self._run_inner()
        except Exception as exc:
            if self.on_error:
                self.on_error(exc)

    def _run_inner(self) -> None:
        import torch
        from faster_whisper import WhisperModel
        from silero_vad import load_silero_vad, VADIterator

        device, compute, model_name = self._pick_device_and_model()
        logger.info("Loading Whisper model '%s' on %s (%s)...", model_name, device, compute)
        model = WhisperModel(model_name, device=device, compute_type=compute)
        logger.info("Whisper model loaded.")
        vad = load_silero_vad()
        logger.info("VAD loaded. Transcriber ready.")

        # Per-speaker rolling state
        buffers: dict[str | None, np.ndarray] = {}
        vad_iters: dict[str | None, VADIterator] = {}
        speech_state: dict[str | None, bool] = {}
        silence_samples: dict[str | None, int] = {}
        tail_needed = int(SAMPLE_RATE * SILENCE_TAIL_MS / 1000)
        max_samples = int(SAMPLE_RATE * MAX_SEGMENT_SECONDS)

        def flush(speaker: str | None) -> None:
            audio = buffers.get(speaker)
            if audio is None or audio.size < SAMPLE_RATE // 2:  # <0.5s: skip
                buffers[speaker] = np.zeros(0, dtype=np.float32)
                speech_state[speaker] = False
                silence_samples[speaker] = 0
                return
            try:
                segments, _ = model.transcribe(
                    audio,
                    language=self.language,
                    beam_size=1,
                    vad_filter=False,
                    condition_on_previous_text=False,
                )
                text = " ".join(s.text.strip() for s in segments).strip()
            except Exception:
                text = ""
            if text:
                logger.debug("Transcript: %s", text)
                self.on_transcript(Transcript(text=text, speaker=speaker, final=True))
            buffers[speaker] = np.zeros(0, dtype=np.float32)
            speech_state[speaker] = False
            silence_samples[speaker] = 0

        while not self._stop.is_set():
            try:
                chunk = self.in_queue.get(timeout=0.2)
            except Empty:
                continue
            sp = chunk.speaker
            buf = buffers.get(sp, np.zeros(0, dtype=np.float32))
            buf = np.concatenate([buf, chunk.pcm])
            buffers[sp] = buf

            # Run VAD on the newly appended audio in 512-sample frames.
            if sp not in vad_iters:
                vad_iters[sp] = VADIterator(vad, sampling_rate=SAMPLE_RATE)
                speech_state[sp] = False
                silence_samples[sp] = 0

            it = vad_iters[sp]
            new_audio = chunk.pcm
            frame = 512
            i = 0
            while i + frame <= new_audio.size:
                f = new_audio[i : i + frame]
                result = it(torch.from_numpy(f), return_seconds=False)
                if result is not None:
                    if "start" in result:
                        speech_state[sp] = True
                        silence_samples[sp] = 0
                    if "end" in result:
                        speech_state[sp] = False
                        silence_samples[sp] = 0
                        flush(sp)
                        buf = buffers[sp]
                        new_audio = new_audio[i + frame :]
                        i = 0
                        continue
                if not speech_state[sp]:
                    silence_samples[sp] = silence_samples.get(sp, 0) + frame
                i += frame

            if buffers[sp].size >= max_samples:
                flush(sp)
            elif not speech_state.get(sp, False) and silence_samples.get(sp, 0) >= tail_needed and buffers[sp].size > 0:
                flush(sp)
