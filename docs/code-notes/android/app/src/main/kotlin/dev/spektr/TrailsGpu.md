# TrailsGpu.kt

Star Trails on the GPU: a real long exposure at the screen's own detail. Owned by GridRenderer,
run from `runGpuField` for id 10 (`TRAILS_ID`), timed and steered like any GPU scene.

The exposure is two R16F pictures, read one, write the other. A frame:

1. `FADE_FS`: blur toward the four neighbours (a missing one adds nothing, as `_blur_merge`) and
   fade by `exp(-dt / tau)`.
2. `STAR_VS` / `STAR_FS`: every star as a line from where it was a frame ago to where it is, and
   both ends as points (a line shorter than a pixel may draw nothing), blended with `GL_MAX` (the
   brighter value stays, as `np.maximum.at`).
3. `OUT_FS`: the exposure into palette indices in the field texture, lit over 0.07, the pole a
   round dot of fixed light.

Stars come once as bytes and go into a vertex buffer, two vertices each; their arrival clears the
exposure. A new size clears it too. Float pictures need ES 3.2 or EXT_color_buffer_(half_)float;
without them `ok` stays false, EngineManager keeps the mode off the GPU path and tells the engine
(`set_gpu_off`), which draws it itself.

Python's exposure is in design dots; this one is in field dots (finer). Trails are thinner and the
blur reaches less far for the same amount. That is the point: the screen's detail.
