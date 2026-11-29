"""React: every hit the analyser hears, into the picture. Shared by the desktop and Android.

With react "hits" (the default since 2026-11-07):

- The hit detector's light for each of its five bands (``frame.hits.env``: 1 on a hit, dying in
  60-160 ms; see audio/hits.py) lifts the display bands in that range toward the top, and the
  springs take a short attack for ``HIT_PUNCH_S`` after each hit. A spring of 90 ms could not
  finish rising between sixteenths at 160 BPM (94 ms), and the bands come from 85-170 ms windows:
  dense music sat on screen as a still wall.
- A hit in the low band or across three bands, at ``BIG_HIT`` or more, counts as an onset for the
  modes' own effects (``ctx.onset_seq``, ``ctx.onsets``), on top of the accents. The accents alone
  fired 1.3 times a second on a 160 BPM acid track, under half its beats.
- ``ctx.flux`` (``ctx.drive``) takes the loudest band light too.
- The bars are multiplied by ``frame.transient`` first: the last 21 ms against each bar's own
  85-170 ms window (analysis.py ``_fast_shape``), so a kick pops and the bars fall between kicks.
- With a tempo the springs fall in at most ``RELEASE_BEATS`` of a beat (``punch["release"]``);
  glide, which floats, inside 0.9 of one (motion.py).
- A drop (``frame.drop_seq``, audio/sections.py BassReturn) is an onset at full strength for every
  mode, JP too, with the fast attack and a flash that lifts every bar for ``DROP_FLASH_S``.

With "beat" (remade 2026-11-29) the picture reacts once a beat. The first hit of ``BEAT_STRENGTH``
or more landing within ``BEAT_WINDOW`` of the beat clock's beat pops the bars (transient and lift,
dying over ``BEAT_FADE_S``) and is the onset the modes hear; between beats the bars pass as they
came. Without a tempo, the big hits are the onsets. Drops and the release cap as above. The
``BEAT_ONLY`` families, and a frame with no hit reading, keep the accents.
"""
from __future__ import annotations

import numpy as np

HIT_EDGES_HZ = (150.0, 500.0, 2500.0, 7000.0)   # the hit bands' edges, as audio/hits.py GROUPS
HIT_GAIN = (0.25, 0.18, 0.18, 0.15, 0.12)       # how far a hit lifts its bars, low..air
HIT_PUNCH_S = 0.06      # after a hit the springs rise this fast for this long...
HIT_ATTACK_S = 0.03     # ...a third of snappy's 0.09 s
BIG_HIT = 0.65          # a hit this strong, in the low band or across three, fires mode effects
BIG_HIT_GAP_S = 0.12    # but not closer than this
BIG_HIT_WIDE = 3        # bands a hit without the low band needs to count
BIG_HIT_GRID = 0.15     # with a tempo, only this close to a beat (share of a beat; 0.5 = anywhere)
LIFT_AVG_S = 0.5        # a band lifts by how far its light stands over its own last half second
LIFT_KEEP = 0.6         # ...of which this share is taken off: pops stay, a steady floor does not
DROP_LIFT = 0.7         # a drop lifts every bar this far toward the top...
DROP_FLASH_S = 0.22     # ...dying with this time constant
DROP_PUNCH_S = 0.2      # and the springs keep the fast attack this long
RELEASE_BEATS = 0.5     # with a tempo, the springs fall in at most this much of a beat

# react "beat": one reaction a beat, taken from the hit that lands by the beat clock.
BEAT_WINDOW = 0.12      # a hit this close to the clock's beat (share of a beat) can be it...
BEAT_STRENGTH = 0.4     # ...when at least this strong
BEAT_GAP = 0.6          # and this many beats after the last one
BEAT_FADE_S = 0.12      # its pop dies with this time constant
BEAT_LIFT = 1.0         # times HIT_GAIN
#: Modes whose left and right levels "beat" leaves as they came: the lift made Needle's biggest
#: move land 80 ms after the beat.
BEAT_PLAIN_SIDES = frozenset({"Needle"})


#: Families whose effects fire on the accents only, with react "hits" too: the JP modes are built to
#: play the beat (a pad show on every beat), and big hits between the beats blurred it (their
#: "the beat shows" tests fell under their floor).
BEAT_ONLY = frozenset({"jp"})


def beat_only(m) -> bool:
    return getattr(m, "group", None) in BEAT_ONLY


class Reaction:
    """One per picture. ``step`` once a tick, before the springs; the Ctx reads ``onset_seq``,
    ``onset_strength`` and ``flux`` of the frame it draws.

    With react "hits" those three start from the frame (its accents and flux) and add only what
    the hits brought, so a frame drawn without a tick in between still reads true. With "beat" the
    onsets are the beats this took (and the drops).
    """

    def __init__(self) -> None:
        self.extra = 0          # big hits counted as onsets, on top of the accents
        self._hit_strength = 0.0
        self._hit_newer = False  # the last onset was a big hit, not an accent
        self._hit_flux = 0.0
        self._t = -1.0
        self._seen_accent = 0
        self._seen_hit = 0
        self._seen_strength = 0.0
        self._big_seq = -1          # the hit last counted as big: looked at no more
        self._punch_until = -1.0
        self._key: tuple | None = None
        self._env_avg = np.zeros(5)
        self._t_last = None
        self._map: tuple = (np.zeros(0, dtype=np.int64), np.zeros(0))
        self.drops = 0           # drops heard since this picture started, counted as onsets
        self._seen_drop: int | None = None
        self._drop_t = -1e9
        self._drop_newer = False
        self.beats = 0           # beats taken with react "beat", counted as onsets
        self._beat_t = -1e9
        self._gated = False      # onsets come from ``beats``, not from the accents

    def onset_seq(self, frame, m=None) -> int:
        if self._gated and not beat_only(m):
            return self.beats + self.drops
        base = frame.accent_seq + self.drops
        return base if beat_only(m) else base + self.extra

    def onset_strength(self, frame, m=None) -> float:
        if self._drop_newer:
            return 1.0
        if beat_only(m):
            return frame.accent_strength
        if self._gated:
            return self._hit_strength
        return self._hit_strength if self._hit_newer else frame.accent_strength

    def flux(self, frame) -> float:
        return max(frame.flux, self._hit_flux) if self._hit_flux else frame.flux

    def step(self, frame, now: float, bands, left, right, punch: dict, hits_on: bool,
             band_hz=None, mode: str = ""):
        """The springs' targets and attack for this tick, with the hits in. ``mode`` is the one
        on screen (``BEAT_PLAIN_SIDES``)."""
        accent = frame.accent_seq
        if accent != self._seen_accent:
            if accent > self._seen_accent:
                self._hit_newer = False
                self._drop_newer = False
                self._t = now
            self._seen_accent = accent
        self._hit_flux = 0.0
        hits = getattr(frame, "hits", None)
        self._gated = not hits_on and hits is not None
        if hits is None:
            return bands, left, right, punch
        drop = getattr(frame, "drop_seq", 0)
        if self._seen_drop is None:
            self._seen_drop = drop
        if frame.silent:
            self._seen_hit = hits.seq
            self._seen_strength = hits.strength
            self._seen_drop = drop
            return bands, left, right, punch
        if not hits_on:
            out = self._beat_step(frame, hits, drop, now, bands, left, right, punch, band_hz)
            if mode in BEAT_PLAIN_SIDES:
                return out[0], left, right, out[3]
            return out
        if drop != self._seen_drop:
            if drop > self._seen_drop:
                self.drops += 1
                self._drop_t = now
                self._drop_newer = True
                self._hit_newer = False
                self._t = now
            self._seen_drop = drop
        tr = getattr(frame, "transient", None)
        if tr is not None and len(tr) == len(bands):
            bands = np.minimum(bands * tr, 1.0)
            if len(tr) == len(left):
                left = np.minimum(left * tr, 1.0)
                right = np.minimum(right * tr, 1.0)
        # A hit fires on its way up and its strength grows for a hop or two (audio/hits.py), so a
        # hit is looked at again while it climbs, until it counts.
        fresh = hits.seq != self._seen_hit
        if fresh or (hits.seq != self._big_seq and hits.strength > self._seen_strength):
            self._seen_hit = hits.seq
            self._seen_strength = hits.strength
            groups = hits.last_groups
            bpm_now = float(getattr(frame, "tempo_bpm", 0.0) or 0.0)
            ph = float(getattr(frame, "beat_phase", 0.0) or 0.0) % 1.0
            on_grid = bpm_now <= 40.0 or min(ph, 1.0 - ph) <= BIG_HIT_GRID
            if (hits.strength >= BIG_HIT and ("low" in groups or len(groups) >= BIG_HIT_WIDE)
                    and on_grid and now - self._t >= BIG_HIT_GAP_S):
                # The fast attack on the big hits only: on every hit (14 a second on dense acid)
                # it was on most of the time, the springs rode the peaks, and every mode tuned on
                # the old levels read hotter (Plasma lost its theme, the meters sat in the red).
                self._punch_until = now + HIT_PUNCH_S
                self.extra += 1
                self._big_seq = hits.seq
                self._hit_strength = hits.strength
                self._hit_newer = True
                self._drop_newer = False
                self._t = now
        env = np.asarray(hits.env, dtype=np.float64)
        self._hit_flux = 0.8 * float(env.max())
        # Lift by the pop, not the level: at 14 hits a second the lights barely go dark, and a lift
        # by the light itself became a steady extra loudness (meters pinned near full, every
        # mode's floor raised). Taken over the band's own recent average, each hit still pops.
        dt = 0.0 if self._t_last is None else min(0.25, max(0.0, now - self._t_last))
        self._t_last = now
        self._env_avg += (env - self._env_avg) * (1.0 - np.exp(-dt / LIFT_AVG_S))
        pop = np.clip(env - LIFT_KEEP * self._env_avg, 0.0, 1.0)
        which, gain = self._band_map(len(bands), band_hz)
        lift = gain * pop[which]
        since = now - self._drop_t
        if 0.0 <= since < 5.0 * DROP_FLASH_S:
            lift = np.maximum(lift, DROP_LIFT * float(np.exp(-since / DROP_FLASH_S)))
            if since < DROP_PUNCH_S:
                self._punch_until = max(self._punch_until, self._drop_t + DROP_PUNCH_S)
        if float(lift.max()) > 1e-3:
            bands = bands + lift * (1.0 - np.clip(bands, 0.0, 1.0))
            left = left + lift * (1.0 - np.clip(left, 0.0, 1.0))
            right = right + lift * (1.0 - np.clip(right, 0.0, 1.0))
        if now < self._punch_until:
            punch = {"attack": HIT_ATTACK_S, "attack_zeta": 0.85}
        bpm = float(getattr(frame, "tempo_bpm", 0.0) or 0.0)
        if bpm > 40.0:
            # A bar that cannot fall between two kicks shows no kick: the old glide's 0.75 s
            # release held the bars up through a 385 ms beat at 156 BPM.
            punch = dict(punch, release=RELEASE_BEATS * 60.0 / bpm)
        return bands, left, right, punch

    def _beat_step(self, frame, hits, drop, now, bands, left, right, punch, band_hz):
        """React "beat": as it came between beats, popped on the hit that is the beat."""
        if drop != self._seen_drop:
            if drop > self._seen_drop:
                self.drops += 1
                self._drop_t = self._beat_t = now
                self._drop_newer = True
            self._seen_drop = drop
        bpm = float(getattr(frame, "tempo_bpm", 0.0) or 0.0)
        period = 60.0 / bpm if bpm > 40.0 else 0.0
        if hits.seq != self._big_seq and (hits.seq != self._seen_hit
                                          or hits.strength > self._seen_strength):
            self._seen_hit = hits.seq
            self._seen_strength = hits.strength
            if period:
                ph = float(getattr(frame, "beat_phase", 0.0) or 0.0) % 1.0
                take = (min(ph, 1.0 - ph) <= BEAT_WINDOW and hits.strength >= BEAT_STRENGTH
                        and now - self._beat_t >= BEAT_GAP * period)
            else:       # no tempo yet: the big hits
                take = hits.strength >= BIG_HIT and now - self._beat_t >= BIG_HIT_GAP_S
            if take:
                self.beats += 1
                self._beat_t = now
                self._big_seq = hits.seq
                self._hit_strength = max(hits.strength, 0.6)
                self._drop_newer = False
        env = np.asarray(hits.env, dtype=np.float64)
        dt = 0.0 if self._t_last is None else min(0.25, max(0.0, now - self._t_last))
        self._t_last = now
        self._env_avg += (env - self._env_avg) * (1.0 - np.exp(-dt / LIFT_AVG_S))
        since = now - self._beat_t
        w = float(np.exp(-since / BEAT_FADE_S)) if 0.0 <= since < 5.0 * BEAT_FADE_S else 0.0
        self._hit_flux = 0.8 * float(env.max()) * w
        which, gain = self._band_map(len(bands), band_hz)
        lift = BEAT_LIFT * w * gain * np.clip(env - LIFT_KEEP * self._env_avg, 0.0, 1.0)[which]
        tr = getattr(frame, "transient", None)
        if w > 0.0 and tr is not None and len(tr) == len(bands):
            sharp = 1.0 + w * (tr - 1.0)
            bands = np.minimum(bands * sharp, 1.0)
            if len(tr) == len(left):
                left = np.minimum(left * sharp, 1.0)
                right = np.minimum(right * sharp, 1.0)
        dropped = now - self._drop_t
        if 0.0 <= dropped < 5.0 * DROP_FLASH_S:
            lift = np.maximum(lift, DROP_LIFT * float(np.exp(-dropped / DROP_FLASH_S)))
        if float(lift.max()) > 1e-3:
            bands = bands + lift * (1.0 - np.clip(bands, 0.0, 1.0))
            left = left + lift * (1.0 - np.clip(left, 0.0, 1.0))
            right = right + lift * (1.0 - np.clip(right, 0.0, 1.0))
        if 0.0 <= since < HIT_PUNCH_S:
            punch = dict(punch, attack=HIT_ATTACK_S, attack_zeta=0.85)
        if period:
            punch = dict(punch, release=RELEASE_BEATS * period)
        return bands, left, right, punch

    def _band_map(self, n: int, band_hz):
        """Which hit band each display band is in, and how far a hit there lifts it."""
        hz = band_hz if band_hz is not None and len(band_hz) == n else np.geomspace(40.0, 14000.0, n)
        key = (n, float(hz[0]), float(hz[-1]))
        if key != self._key:
            which = np.searchsorted(HIT_EDGES_HZ, hz).astype(np.int64)
            self._map = (which, np.asarray(HIT_GAIN)[which])
            self._key = key
        return self._map


class Plain:
    """The loudness without the hits: a spring on the bands as they came, for ``ctx.energy``.

    The hits lift the bands toward the top, and modes tuned on ``ctx.energy`` (Plasma's
    brightness, a launch rate) read that lift as extra loudness: on a dense acid track Plasma lost
    its theme to orange. With react "hits" the energy comes from this spring instead; with "beat",
    one lift a beat, the caller keeps using its own."""

    def __init__(self) -> None:
        self.spring = None

    def step(self, targets, dt: float, punch: dict, profile: dict) -> None:
        from .motion import Spring

        n = len(targets)
        if self.spring is None or self.spring.x.shape[0] != n:
            self.spring = Spring(n, **profile)
        self.spring.step(targets, dt, **punch)

    def retune(self, profile: dict) -> None:
        if self.spring is not None:
            self.spring.retune(**profile)

    def energy(self, fallback: float) -> float:
        return fallback if self.spring is None else float(self.spring.x.mean())

    def bands_for(self, m, lifted, hits_on: bool):
        """The bands a mode is handed: the plain ones for the families that react through
        ``hit_post`` (their own code reads the bands as loudness, and the lift turned Plasma one
        colour), the lifted ones for the rest."""
        from .modes._shared import POST_GROUPS

        if hits_on and self.spring is not None and getattr(m, "group", None) in POST_GROUPS                 and self.spring.x.shape == lifted.shape:
            return self.spring.x
        return lifted
