# `android/app/src/main/kotlin/dev/spektr/MaelstromGpu.kt`

Maelstrom on the GPU (2026-11-29). The steps of `spektr_audio/modes/maelstrom.py` as passes over
RGBA16F pictures of the sim's own 96 x 54: force, advect, vorticity, diffuse (three sweeps, the
dye two), divergence, pressure (16 sweeps from zero), gradient off and decay, then the dye into
the field texture as palette indexes, bilinear between sim cells, nothing under 0.06. The state is
vy, vx, dye in r, g, b; three state pictures and two for the pressure. Row 0 is the top, as in
Python. `highp` everywhere: this tablet's `mediump` is 16 bits. No float render targets: `ok` is
false and the engine draws the mode in cells. A head slot (7) says start afresh; a new GL surface
clears the fluid.

Measured on the TB132FU: 2 to 3 ms of GPU a frame, 120 fps, Python 0.3 ms (was about 7).
