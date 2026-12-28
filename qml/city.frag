#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 color;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float progress;
    vec2 crop;
    vec3 sun;      // x and y in 1920 x 1080 units, then height above the horizon (0-1)
    float low;     // strength of the glow on the horizon
    vec3 glow;     // its colour
    float power;   // strength of the sunlight on the floor
    vec3 beam;     // its colour
    vec3 bank;     // added to clouds that are far from the sun
};
layout(binding=1) uniform sampler2D first;
layout(binding=2) uniform sampler2D second;
layout(binding=3) uniform sampler2D windowMask; // opening | sky light, floor jitter | cloud
layout(binding=4) uniform sampler2D floorMask;  // sky grain, floor tone | spill | catch

float step4(float g) {
    const float e = 0.018;
    return (smoothstep(0.16-e, 0.16+e, g) + smoothstep(0.34-e, 0.34+e, g)
          + smoothstep(0.54-e, 0.54+e, g) + smoothstep(0.75-e, 0.75+e, g)) * 0.25;
}

void main() {
    vec2 uv = (qt_TexCoord0 - 0.5) * crop + 0.5;
    vec2 p = uv * vec2(1920.0, 1080.0);
    vec3 a = texture(first, uv).rgb;
    vec3 b = texture(second, uv).rgb;
    vec3 w = texture(windowMask, uv).rgb;
    vec3 f = texture(floorMask, uv).rgb;
    const float floorLight = 18.0 / 255.0;
    vec3 rgb = exp(mix(log(a + floorLight), log(b + floorLight), progress)) - floorLight;

    if (p.y < 860.0) {
        vec2 far = vec2((p.x - sun.x) / 760.0, (p.y - max(sun.y, 200.0)) / 420.0);
        rgb += bank * w.b * (1.0 - exp(-dot(far, far)));
        // No sun disc: stacked tones hugging the horizon, their edges broken up by dry strokes.
        vec2 q = vec2((p.x - sun.x) / 560.0, (p.y - 588.0) / (p.y < 588.0 ? 150.0 : 60.0));
        float d = dot(q, q);
        float g = exp(-d) + (f.r - 0.5) * 8.0 * 0.055 * exp(-d * 0.5);
        rgb = mix(rgb, glow, clamp(0.72 * step4(g) + 0.28 * g, 0.0, 1.0) * low * w.g * 0.88);
    }
    rgb += beam * f.g * power * 0.20;
    if (p.y >= 860.0 && power > 0.0) {
        // Project the window, with everyone in it, onto the floor.
        float height = 1.1 + 2.3 * sun.z * sun.z;
        float drift = -0.75 * (sun.x - 915.0) / 585.0;
        float depth = p.y - 862.0;
        float blur = mix(0.8, 7.0, smoothstep(870.0, 1050.0, p.y));
        vec2 at = vec2(p.x - depth * drift + (w.g - 0.5) * 32.0, 852.0 - depth * height);
        float light = 0.0;
        float total = 0.0;
        for (int j = -2; j <= 2; ++j) {
            for (int i = -6; i <= 6; ++i) {
                vec2 o = vec2(float(i) * 0.42, float(j));
                float k = exp(-0.5 * dot(o, o));
                vec2 s = at + o * blur * vec2(1.0, height);
                // Below the sill this channel is empty, so stray samples stay dark.
                light += k * texture(windowMask, s / vec2(1920.0, 1080.0)).r;
                total += k;
            }
        }
        light = clamp(light / total * f.b * 1.2 * power, 0.0, 1.0);
        rgb = mix(rgb, beam * (0.80 + 0.20 * f.r), light * 0.88);
    }
    // Break up banding in the soft gradients.
    float noise = fract(52.9829189 * fract(dot(gl_FragCoord.xy, vec2(0.06711056, 0.00583715)))) - 0.5;
    color = vec4(clamp(rgb + noise / 255.0, 0.0, 1.0), 1.0) * qt_Opacity;
}
