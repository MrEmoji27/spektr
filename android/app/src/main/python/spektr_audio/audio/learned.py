"""The learned beat detector (personal build): a small causal network that says, each hop, how
likely a beat and a bar's first beat are right now. The beat tracker keeps time on it in place
of the hand-made onset signal. No weights file, a bad file, or a slow hop: today's detector, and
nothing is said.

Input: the hit detector's 40 mel bands each hop (audio/hits.py ``Hits.power``, 21 ms window),
as ``features``: log power less its own slow average (loudness does not matter), and its rise
over two hops ago. Model: a temporal convolution network that only looks back (dilations 1 to 64,
kernel 3, about 1.4 s at 187.5 hops a second), then two outputs through a sigmoid. Trained by
tools/learnbeat/train.py against Beat This! labels; weights live in the config folder, never in
the repo.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

N_MEL = 40
#: The slow average each band's log power is measured against, in seconds.
MEAN_S = 3.0
#: The rise is taken against this many hops ago (the hit detector's lag).
RISE_LAG = 2
FEATURES = 2 * N_MEL
#: Hops a second the model was trained at (48 kHz, hop 256).
TRAIN_RATE = 187.5
WEIGHTS_NAME = "learned_beats.npz"


def _alpha(rate: float) -> float:
    return 1.0 - math.exp(-1.0 / (MEAN_S * rate))


def features(logmel: np.ndarray, rate: float = TRAIN_RATE) -> np.ndarray:
    """Every hop's features at once (training); the same numbers ``Stream`` makes hop by hop.
    ``logmel``: hops x 40, natural log of the band power plus 1e-10."""
    from scipy.signal import lfilter

    lm = np.asarray(logmel, dtype=np.float64)
    a = _alpha(rate)
    mean, _ = lfilter([a], [1.0, -(1.0 - a)], lm, axis=0, zi=((1.0 - a) * lm[:1]))
    level = np.clip((lm - mean) / 4.0, -3.0, 3.0)
    past = np.concatenate([np.repeat(lm[:1], RISE_LAG, axis=0), lm[:-RISE_LAG]], axis=0)
    rise = np.clip((lm - past) / 2.0, 0.0, 3.0)
    return np.concatenate([level, rise], axis=1).astype(np.float32)


class Model:
    """The weights, as numpy arrays, read from a ``.npz`` the trainer wrote."""

    def __init__(self, path: str | Path):
        d = np.load(path)
        self.dilations = [int(v) for v in d["dilations"]]
        self.w_in, self.b_in = d["w_in"].astype(np.float32), d["b_in"].astype(np.float32)
        self.blocks = [(d[f"w{k}"].astype(np.float32), d[f"b{k}"].astype(np.float32),
                        d[f"p{k}"].astype(np.float32), d[f"q{k}"].astype(np.float32))
                       for k in range(len(self.dilations))]
        self.w_out, self.b_out = d["w_out"].astype(np.float32), d["b_out"].astype(np.float32)
        if self.w_in.shape[1] != FEATURES:
            raise ValueError(f"model wants {self.w_in.shape[1]} features, this build makes {FEATURES}")

    def run(self, feats: np.ndarray) -> np.ndarray:
        """Whole sequence at once (tests, offline): hops x 2 activations, the same as ``Stream``."""
        h = feats @ self.w_in.T + self.b_in
        for d, (w, b, p, q) in zip(self.dilations, self.blocks):
            pad = np.concatenate([np.zeros((2 * d, h.shape[1]), np.float32), h], axis=0)
            n = h.shape[0]
            y = pad[0:n] @ w[:, :, 0].T + pad[d:d + n] @ w[:, :, 1].T + pad[2 * d:2 * d + n] @ w[:, :, 2].T + b
            y = np.where(y > 0, y, np.expm1(np.minimum(y, 0.0)))     # elu
            h = h + y @ p.T + q
        z = h @ self.w_out.T + self.b_out
        return 1.0 / (1.0 + np.exp(-z))


class Stream:
    """The model one hop at a time: ring buffers of each block's past inputs, a few small matrix
    products a hop."""

    def __init__(self, model: Model, rate: float = TRAIN_RATE):
        self.m = model
        self.alpha = _alpha(rate)
        self.reset()

    def reset(self) -> None:
        width = self.m.w_in.shape[0]
        self._mean = None
        self._past: list[np.ndarray] = []
        self._rings = [np.zeros((2 * d + 1, width), np.float32) for d in self.m.dilations]
        self._at = [0] * len(self.m.dilations)

    def step(self, power: np.ndarray) -> tuple[float, float]:
        """One hop's mel band power in, (beat, downbeat) activations out."""
        lm = np.log(np.asarray(power, dtype=np.float64) + 1e-10)
        if self._mean is None:
            self._mean = lm.copy()
            self._past = [lm.copy() for _ in range(RISE_LAG)]
        else:
            self._mean += self.alpha * (lm - self._mean)
        level = np.clip((lm - self._mean) / 4.0, -3.0, 3.0)
        rise = np.clip((lm - self._past[0]) / 2.0, 0.0, 3.0)
        self._past.append(lm)
        self._past.pop(0)
        x = np.concatenate([level, rise]).astype(np.float32)
        h = self.m.w_in @ x + self.m.b_in
        for k, (d, (w, b, p, q)) in enumerate(zip(self.m.dilations, self.m.blocks)):
            ring, n = self._rings[k], 2 * d + 1
            i = self._at[k]
            ring[i] = h
            self._at[k] = (i + 1) % n
            y = w[:, :, 0] @ ring[(i - 2 * d) % n] + w[:, :, 1] @ ring[(i - d) % n] + w[:, :, 2] @ h + b
            y = np.where(y > 0, y, np.expm1(np.minimum(y, 0.0)))
            h = h + p @ y + q
        z = self.m.w_out @ h + self.m.b_out
        a = 1.0 / (1.0 + np.exp(-z))
        return float(a[0]), float(a[1])


def load(folder: str | Path | None = None) -> Model | None:
    """The model in the config folder, or None (no file, or a file this build cannot use)."""
    if folder is None:
        try:
            from ..config import config_dir
            folder = config_dir()
        except Exception:  # noqa: BLE001
            return None
    path = Path(folder) / WEIGHTS_NAME
    if not path.is_file():
        return None
    try:
        return Model(path)
    except Exception:  # noqa: BLE001
        return None
