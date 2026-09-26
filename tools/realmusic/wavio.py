"""Float32 stereo WAV through the stdlib, as 16-bit PCM on disk."""
from __future__ import annotations

import wave
from pathlib import Path

import numpy as np


def _stereo(block: np.ndarray) -> np.ndarray:
    block = np.asarray(block, dtype=np.float32)
    if block.ndim == 1:
        block = block[:, None]
    if block.shape[1] == 1:
        block = np.repeat(block, 2, axis=1)
    return block[:, :2]


def _pcm(block: np.ndarray) -> bytes:
    return (np.clip(_stereo(block), -1.0, 1.0) * 32767.0).astype("<i2").tobytes()


class Writer:
    def __init__(self, path: Path, rate: int) -> None:
        self._w = wave.open(str(path), "wb")
        self._w.setnchannels(2)
        self._w.setsampwidth(2)
        self._w.setframerate(int(rate))

    def append(self, block: np.ndarray) -> None:
        self._w.writeframes(_pcm(block))

    def close(self) -> None:
        self._w.close()


def write(path: Path, samples: np.ndarray, rate: int) -> None:
    w = Writer(path, rate)
    w.append(samples)
    w.close()


def read(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path), "rb") as r:
        rate, ch, width, n = r.getframerate(), r.getnchannels(), r.getsampwidth(), r.getnframes()
        raw = r.readframes(n)
    if width == 2:
        x = np.frombuffer(raw, "<i2").astype(np.float32) / 32768.0
    elif width == 3:
        b = np.frombuffer(raw, np.uint8).reshape(-1, 3)
        x = ((b[:, 0].astype(np.int32) | (b[:, 1].astype(np.int32) << 8)
              | (b[:, 2].astype(np.int32) << 16)) << 8 >> 8).astype(np.float32) / 8388608.0
    elif width == 4:
        x = np.frombuffer(raw, "<i4").astype(np.float32) / 2147483648.0
    else:
        raise ValueError(f"unsupported sample width {width} in {path}")
    return _stereo(x.reshape(-1, ch)), rate
