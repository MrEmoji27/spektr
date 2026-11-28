"""Train the learned beat detector (personal build) and export it for spektr_audio/audio/learned.py.

usage (venv with torch): python tools/learnbeat/train.py OUT.npz [--epochs N] [--width C]
Trains on every song not held out (songs.is_holdout), on $SPEKTR_LEARN/feat and labels.
The features come from learned.features, the same code the app runs hop by hop.
"""
import importlib.util
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
from songs import LEARN, is_holdout, songs  # noqa: E402

spec = importlib.util.spec_from_file_location("learned", os.path.join(REPO, "spektr_audio", "audio", "learned.py"))
L = importlib.util.module_from_spec(spec)
spec.loader.exec_module(L)

DILATIONS = (1, 2, 4, 8, 16, 32, 64)
CHUNK = 1536          # hops a training example (8.2 s)
WARM = 256            # hops at the start of a chunk not scored (the network's memory filling)


class TCN(nn.Module):
    def __init__(self, width, drop=0.0):
        super().__init__()
        self.drop = nn.Dropout(drop)
        self.inp = nn.Conv1d(L.FEATURES, width, 1)
        self.convs = nn.ModuleList(nn.Conv1d(width, width, 3, dilation=d) for d in DILATIONS)
        self.pws = nn.ModuleList(nn.Conv1d(width, width, 1) for _ in DILATIONS)
        self.out = nn.Conv1d(width, 2, 1)

    def forward(self, x):
        h = self.inp(x)
        for d, c, p in zip(DILATIONS, self.convs, self.pws):
            h = h + p(self.drop(F.elu(c(F.pad(h, (2 * d, 0))))))
        return self.out(h)

    def export(self, path):
        g = lambda t: t.detach().cpu().numpy().astype(np.float32)
        arrays = {"dilations": np.array(DILATIONS), "w_in": g(self.inp.weight)[:, :, 0], "b_in": g(self.inp.bias),
                  "w_out": g(self.out.weight)[:, :, 0], "b_out": g(self.out.bias)}
        for k, (c, p) in enumerate(zip(self.convs, self.pws)):
            arrays[f"w{k}"], arrays[f"b{k}"] = g(c.weight), g(c.bias)
            arrays[f"p{k}"], arrays[f"q{k}"] = g(p.weight)[:, :, 0], g(p.bias)
        np.savez(path, **arrays)


def targets(t, times):
    """1 at the hop nearest each time, 0.5 a hop either side."""
    y = np.zeros(len(t), np.float32)
    if not len(times):
        return y
    i = np.clip(np.searchsorted(t, times), 1, len(t) - 1)
    i = np.where(np.abs(t[i - 1] - times) < np.abs(t[i] - times), i - 1, i)
    i = i[np.abs(t[i] - times) < 0.02]
    for o, v in ((-1, 0.5), (1, 0.5), (0, 1.0)):
        j = np.clip(i + o, 0, len(t) - 1)
        y[j] = np.maximum(y[j], v)
    return y


def load_song(sid):
    f = np.load(os.path.join(LEARN, "feat", sid + ".npz"))
    lab = json.load(open(os.path.join(LEARN, "labels", sid + ".json")))
    t = f["t"]
    x = L.features(f["logmel"].astype(np.float32)).astype(np.float16)
    y = np.stack([targets(t, np.array(lab["beats"])), targets(t, np.array(lab["downbeats"]))], axis=1)
    return x, y


def main():
    out = sys.argv[1]
    epochs = int(sys.argv[sys.argv.index("--epochs") + 1]) if "--epochs" in sys.argv else 40
    width = int(sys.argv[sys.argv.index("--width") + 1]) if "--width" in sys.argv else 32
    torch.manual_seed(0)
    rng = np.random.default_rng(0)
    have = lambda sid: os.path.exists(os.path.join(LEARN, "feat", sid + ".npz")) and \
        os.path.exists(os.path.join(LEARN, "labels", sid + ".json"))
    import zlib
    pool = [sid for sid, _, _ in songs() if not is_holdout(sid) and have(sid)]
    # The best epoch is picked on a tenth of the training songs, never on the held-out ones: those
    # are scored once, at the end, by eval.py.
    pick = [s for s in pool if zlib.crc32(("val" + s).encode()) % 10 == 0]
    train = [s for s in pool if s not in pick]
    print(f"train {len(train)} songs, pick on {len(pick)}, held out (untouched) "
          f"{sum(is_holdout(s) for s, _, _ in songs())}", flush=True)
    data = [load_song(s) for s in train]
    val = [load_song(s) for s in pick]
    lens = np.array([len(x) for x, _ in data], float)
    drop = float(sys.argv[sys.argv.index("--drop") + 1]) if "--drop" in sys.argv else 0.15
    aug = "--no-aug" not in sys.argv
    model = TCN(width, drop)
    print("weights", sum(p.numel() for p in model.parameters()), flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=2e-3, weight_decay=1e-3)
    steps, batch = 300, 32
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=3e-3, total_steps=epochs * steps)
    pos = torch.tensor([6.0, 20.0]).view(1, 2, 1)

    def batch_of(sets, n, gen, augment=False):
        xs, ys = [], []
        for _ in range(n):
            k = gen.choice(len(sets), p=lens / lens.sum()) if sets is data else gen.integers(len(sets))
            x, y = sets[k]
            # Tempo: read the chunk 0.85 to 1.18 times as fast (a song a sixth slower or faster),
            # features blended between hops, labels kept at full height (max of the two hops).
            rate = float(np.exp(gen.uniform(np.log(0.85), np.log(1.18)))) if augment else 1.0
            span = int(CHUNK * rate) + 2
            if len(x) <= span:
                continue
            s = gen.integers(0, len(x) - span)
            if rate == 1.0:
                xc, yc = x[s:s + CHUNK].astype(np.float32), y[s:s + CHUNK]
            else:
                pos = s + np.arange(CHUNK) * rate
                i0 = pos.astype(int); fr = (pos - i0)[:, None].astype(np.float32)
                xc = x[i0].astype(np.float32) * (1 - fr) + x[i0 + 1].astype(np.float32) * fr
                yc = np.maximum(y[i0], y[i0 + 1])
            if augment:
                # Level: a random tilt and wobble across the bands (another mix, another room);
                # rise: louder or softer attacks.
                half = L.N_MEL
                xc = xc.copy()
                xc[:, :half] += (gen.normal(0, 0.08, half) + np.linspace(-1, 1, half) * gen.normal(0, 0.1)).astype(np.float32)
                xc[:, half:] *= np.float32(gen.uniform(0.8, 1.25))
            xs.append(xc); ys.append(yc)
        return torch.from_numpy(np.stack(xs)).transpose(1, 2), torch.from_numpy(np.stack(ys)).transpose(1, 2)

    vgen = np.random.default_rng(1)
    vx, vy = batch_of(val, 64, vgen)
    best = 1e9
    for ep in range(epochs):
        model.train(); t0 = time.time(); tot = 0.0
        for _ in range(steps):
            x, y = batch_of(data, batch, rng, aug)
            z = model(x)[:, :, WARM:]
            loss = F.binary_cross_entropy_with_logits(z, y[:, :, WARM:], pos_weight=pos)
            opt.zero_grad(); loss.backward(); opt.step(); sched.step()
            tot += loss.item()
        model.eval()
        with torch.no_grad():
            vl = float(F.binary_cross_entropy_with_logits(model(vx)[:, :, WARM:], vy[:, :, WARM:], pos_weight=pos))
        print(f"epoch {ep + 1:2d} train {tot / steps:.4f} pick {vl:.4f} ({time.time() - t0:.0f} s)", flush=True)
        if vl < best:
            best = vl
            model.export(out)
    print("best pick", round(best, 4), "->", out)


if __name__ == "__main__":
    main()
