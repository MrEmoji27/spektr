# `android/app/src/main/kotlin/dev/spektr/SceneRenderer.kt`

## SceneRenderer

The scene view: four raymarched worlds, drawn entirely in a fragment shader.

This replaces a height-mapped terrain renderer, and the replacement is a
change of kind rather than of degree. That one asked Python for a picture —
a float per pixel, every frame, 33 ms of numpy on the tablet — and then
displaced a grid mesh by it. What it could ever be was therefore one thing:
a lit sheet. Seen on a device it read as a strip of landscape floating in a
black frame, which is exactly what it was.

Here Python ships no picture at all. A scene frame is forty floats — energy,
bass, mid, treble, an onset envelope, the beat phase, twenty-four bands —
and the shader builds the world from them. Three things follow:

* **it fills the screen by construction.** There is no mesh to frame and no
  camera distance to solve: every pixel is in the scene, and the ray through
  it hits something or hits the sky, which is itself drawn in the theme's
  colours. The old renderer's entire framing problem is gone rather than
  fixed;
* **it costs almost nothing on the Python side.** 172 bytes and no arrays,
  against a mode's worth of numpy per frame;
* **shape is now free.** Fusing metaballs, an infinite tunnel, a fractured
  solid and a lattice running to the horizon are four `map` functions, not
  four geometry pipelines.

Colour still comes from spektr's 64-entry ramp, uploaded as a texture, so
all fifty-odd themes work here unchanged and untested-per-theme.

The surface is rendered at reduced resolution and scaled up by the display
hardware ([FIXED_LONG_SIDE]). A raymarcher is fill-bound and this panel is
1536x2560; at native resolution the cost is four megapixels of sphere
tracing, which no phone GPU does at thirty frames. Half is invisible on an
organic scene and four times cheaper.

## onSurfaceCreated

The context does not survive leaving the scene view and coming back,
so everything named here is re-made and the ramp is re-uploaded.
Holding the colours rather than consuming them is what makes that
possible; a drained queue handed the rebuilt context a black ramp.

## onDrawFrame

The clock is the GL thread's, not Python's. Audio arrives at thirty
frames a second and the surface draws at sixty; taking time from the
frame would quantise every rotation and orbit to the slower of the
two and show as judder on motion that has nothing to do with sound.

The same start and stop fades the grid gets; scenes used to ignore them and cut.

No vertex buffer and no attributes: three vertices synthesised from
gl_VertexID cover the screen with one triangle. A quad would need
two, and the diagonal seam between them costs a second shading pass
on every fragment the two triangles share.

## FIXED_LONG_SIDE

Rays per pixel are the whole cost, so the surface is rendered at
this long side and the display scales it up. On a 1536x2560 panel
that is four megapixels of sphere tracing against one.

## SCENE_SHADER

The whole scene family, as one fragment shader.

One program rather than four, switched on a uniform. The branch is
uniform-coherent — every fragment in the frame takes the same arm —
so a tiled GPU costs nothing for it, and against four programs it
saves three compiles at surface creation and all the state changes.

Screen coordinates are normalised by the **short** side. That single
choice is what makes every scene fit every device: the subject is
sized against the dimension that is scarce, so rotating the tablet
or running on a phone shows more of the world rather than cropping
into it.

