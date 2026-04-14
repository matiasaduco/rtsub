from __future__ import annotations

import asyncio
import threading
from queue import Queue

import numpy as np

from .base import SAMPLE_RATE, AudioChunk, AudioSource


class _PCMStreamSink:
    """py-cord sink that forwards raw 48kHz stereo PCM frames to a callback, per user."""

    def __init__(self, on_frame):
        from discord.sinks import Sink  # lazy import

        self._Sink = Sink
        self.on_frame = on_frame
        # py-cord Sink API: we implement write/cleanup/format duck-typed
        self.encoding = "pcm"
        self.vc = None
        self.audio_data = {}
        self.filters = {}
        self.finished = False

    def init(self, vc):
        self.vc = vc

    def write(self, data: bytes, user: int):
        self.on_frame(user, data)

    def cleanup(self):
        self.finished = True

    def format_audio(self, audio):  # unused
        return audio


def _resample_48k_stereo_to_16k_mono(pcm_bytes: bytes) -> np.ndarray:
    # int16 stereo 48k -> float32 mono 16k via averaging channels and 3:1 decimation.
    samples = np.frombuffer(pcm_bytes, dtype=np.int16).astype(np.float32) / 32768.0
    if samples.size == 0:
        return samples
    samples = samples.reshape(-1, 2).mean(axis=1)
    # Crude decimation by 3 (48000 -> 16000). For better quality, use scipy.signal.resample_poly.
    trim = samples.size - (samples.size % 3)
    samples = samples[:trim].reshape(-1, 3).mean(axis=1)
    return samples.astype(np.float32, copy=False)


class DiscordBotSource(AudioSource):
    """Joins a Discord voice channel as a bot and emits per-user transcribable chunks."""

    def __init__(self, out_queue: "Queue[AudioChunk]", token: str, channel_id: int) -> None:
        super().__init__(out_queue)
        self.token = token
        self.channel_id = channel_id
        self._loop: asyncio.AbstractEventLoop | None = None
        self._thread: threading.Thread | None = None
        self._bot = None
        self._user_names: dict[int, str] = {}
        self._user_buffers: dict[int, list[np.ndarray]] = {}
        self._buffer_samples = SAMPLE_RATE  # flush every ~1s per user

    def start(self) -> None:
        self._thread = threading.Thread(target=self._run, name="discord-bot", daemon=True)
        self._thread.start()

    def stop(self) -> None:
        if self._loop and self._bot:
            asyncio.run_coroutine_threadsafe(self._bot.close(), self._loop)
        if self._thread:
            self._thread.join(timeout=5)

    def _on_frame(self, user_id: int, data: bytes) -> None:
        mono = _resample_48k_stereo_to_16k_mono(data)
        if mono.size == 0:
            return
        buf = self._user_buffers.setdefault(user_id, [])
        buf.append(mono)
        total = sum(a.size for a in buf)
        if total >= self._buffer_samples:
            pcm = np.concatenate(buf)
            buf.clear()
            name = self._user_names.get(user_id, f"user-{user_id}")
            self.out_queue.put(AudioChunk(pcm=pcm, speaker=name))

    def _run(self) -> None:
        import discord

        intents = discord.Intents.default()
        intents.voice_states = True
        intents.members = True
        bot = discord.Bot(intents=intents)
        self._bot = bot

        @bot.event
        async def on_ready():
            channel = bot.get_channel(self.channel_id)
            if channel is None:
                try:
                    channel = await bot.fetch_channel(self.channel_id)
                except Exception:
                    return
            if not isinstance(channel, discord.VoiceChannel):
                return
            for m in channel.members:
                self._user_names[m.id] = m.display_name
            vc = await channel.connect()
            sink = _PCMStreamSink(on_frame=self._on_frame)
            vc.start_recording(sink, lambda *_: None)

        self._loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self._loop)
        try:
            self._loop.run_until_complete(bot.start(self.token))
        except Exception:
            pass
        finally:
            self._loop.close()
