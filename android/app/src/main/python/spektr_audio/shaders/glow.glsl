// spektr glow for Ghostty. A custom shader: the terminal hands it the finished screen, it hands
// back the screen with a glow laid over it.
//
//   custom-shader = /path/to/glow.glsl
//
// Put that line in Ghostty's config. `spektr --glow` prints the full path. Animation is off
// for a still screen, and spektr never stands still, so nothing else to set.
//
// The same glow as the Android app and as glow.hlsl beside it: take the bright colours, blur
// them, lay the blur over the picture with a screen blend (a + b - ab), so it lights and never
// clips to white. One pass: TAPS samples on a spiral, each weighted by a Gaussian of its distance,
// turned a little per pixel so the gaps do not line up.
//
// What glows is set by KNEE, on a colour's brightest channel, so a saturated purple glows as well
// as a white. spektr paints its theme's background, and every dark theme sits under KNEE. On a
// light theme, turn the shader off: everything is bright and everything would glow.
//
// A colour spills onto a pixel only by how much brighter it is than that pixel, so a mode that
// fills the screen with colour does not glow into itself (glow.hlsl says more).

#define RADIUS     16.0              // reach of the glow, in pixels
#define STRENGTH   0.9               // 0 is off, 1.5 is a lot
#define TAPS       32
#define KNEE       0.15              // a colour dimmer than this does not glow: the background stays dark
#define FLOOR      0.02              // glow fainter than this is dropped: the fog of fine dots (glow.hlsl)

const float GOLDEN = 2.39996323;     // the golden angle: a spiral that fills a disc evenly

float hash(vec2 p) {
    return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
}

void mainImage(out vec4 fragColor, in vec2 fragCoord) {
    vec2 uv = fragCoord / iResolution.xy;
    vec4 base = texture(iChannel0, uv);
    vec2 px = 1.0 / iResolution.xy;
    float spin = hash(fragCoord) * 6.2831853;
    vec3 sum = vec3(0.0);
    float weight = 0.0;
    for (int i = 0; i < TAPS; i++) {
        float r = sqrt((float(i) + 0.5) / float(TAPS));   // 0..1, even over the disc's area
        float a = float(i) * GOLDEN + spin;
        vec2 at = uv + vec2(cos(a), sin(a)) * r * RADIUS * px;
        vec3 c = texture(iChannel0, at).rgb;
        float w = exp(-r * r * 4.0);
        float k = smoothstep(KNEE, KNEE + 0.25, max(c.r, max(c.g, c.b)));
        sum += max(c - base.rgb, vec3(0.0)) * k * w;   // only what is brighter than here spills
        weight += w;
    }
    vec3 glow = clamp(max(sum / weight * STRENGTH - FLOOR, 0.0) / (1.0 - FLOOR), 0.0, 1.0);
    vec3 lit = 1.0 - (1.0 - base.rgb) * (1.0 - glow);
    fragColor = vec4(lit, base.a);
}
