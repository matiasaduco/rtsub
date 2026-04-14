from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from queue import Queue
from typing import Callable

import numpy as np

SAMPLE_RATE = 16000


@dataclass
class AudioChunk:
    pcm: np.ndarray  # float32 mono, shape (N,)
    speaker: str | None = None  # None => unknown/system


class AudioSource(ABC):
    """Produces AudioChunks into `out_queue` until stop() is called."""

    def __init__(self, out_queue: "Queue[AudioChunk]") -> None:
        self.out_queue = out_queue
        self.on_error: Callable[[Exception], None] | None = None

    @abstractmethod
    def start(self) -> None: ...

    @abstractmethod
    def stop(self) -> None: ...
