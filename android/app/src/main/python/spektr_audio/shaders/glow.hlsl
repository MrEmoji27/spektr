// spektr glow for Windows Terminal. A pixel shader: the terminal hands it the finished screen,
// it hands back the screen with a glow laid over it.
//
//   "experimental.pixelShaderPath": "C:\\path\\to\\glow.hlsl"
//
// Put that line in a profile (or in profiles.defaults) in settings.json. `spektr --glow` prints
// the full path. The terminal reloads the shader when the file changes, so edit and watch.
//
// The same glow as the Android app: take the bright colours, blur them, lay the blur over the
// picture with a screen blend (a + b - ab), so it lights and never clips to white. The terminal
// gives one pass, so the blur is one pass too: TAPS samples on a spiral, each weighted by a
// Gaussian of its distance, turned a little per pixel so the gaps do not line up.
//
// What glows is set by KNEE, on a colour's brightest channel, so a saturated purple glows as well
// as a white. The terminal's Background is not used: spektr paints its theme's own background,
// and every dark theme sits under KNEE. On a light theme, turn the shader off.
//
// A colour spills onto a pixel only by how much brighter it is than that pixel. Before 2026-11-07
// it spilled whole: a mode that fills the screen with colour (Chladni) glowed into itself, the field
// lifted and shifted colour, and the sparse taps dragged faint copies of every line beside it.
// Dots on a dark background glow the same either way.
//
// FLOOR (2026-12-03): the scenes at fine detail lay thousands of one-pixel dots, each spilling
// a little. Summed, the spill lifted the dark between them into an even, grainy fog and the
// picture read mushy. Glow under FLOOR goes, the rest is stretched back to full: the halo of a
// line, a moon or a bar stays, the fog between fine dots does not.
//
// Cost is TAPS texture reads a pixel, every frame. 32 at 1440p is nothing for a real GPU. On a
// weak laptop GPU, drop TAPS to 12 and RADIUS to 10.

#define RADIUS   16.0   // reach of the glow, in pixels at 100% scale
#define STRENGTH 0.9    // 0 is off, 1.5 is a lot
#define TAPS     32
#define KNEE     0.15   // a colour dimmer than this does not glow: the theme's background stays dark
#define FLOOR    0.02   // glow fainter than this is dropped: the fog a field of fine dots sums to

Texture2D shaderTexture;
SamplerState samplerState;

cbuffer PixelShaderSettings {
    float  Time;
    float  Scale;
    float2 Resolution;
    float4 Background;
};

static const float GOLDEN = 2.39996323;   // the golden angle: a spiral that fills a disc evenly

float hash(float2 p) {
    return frac(sin(dot(p, float2(12.9898, 78.233))) * 43758.5453);
}

float4 main(float4 pos : SV_POSITION, float2 tex : TEXCOORD) : SV_TARGET {
    float4 base = shaderTexture.Sample(samplerState, tex);
    float2 px = 1.0 / Resolution;
    float reach = RADIUS * max(Scale, 1.0);
    float spin = hash(pos.xy) * 6.2831853;
    float3 sum = float3(0.0, 0.0, 0.0);
    float weight = 0.0;
    for (int i = 0; i < TAPS; i++) {
        float r = sqrt((i + 0.5) / TAPS);           // 0..1, even over the disc's area
        float a = i * GOLDEN + spin;
        float2 at = tex + float2(cos(a), sin(a)) * r * reach * px;
        float3 c = shaderTexture.Sample(samplerState, at).rgb;
        float w = exp(-r * r * 4.0);
        float k = smoothstep(KNEE, KNEE + 0.25, max(c.r, max(c.g, c.b)));
        sum += max(c - base.rgb, 0.0) * k * w;   // only what is brighter than here spills
        weight += w;
    }
    float3 glow = saturate(max(sum / weight * STRENGTH - FLOOR, 0.0) / (1.0 - FLOOR));
    float3 lit = 1.0 - (1.0 - base.rgb) * (1.0 - glow);
    return float4(lit, base.a);
}
