#version 440
layout(location=0) in vec2 qt_TexCoord0;
layout(location=0) out vec4 color;
layout(std140,binding=0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float progress;
    vec2 crop;
};
layout(binding=1) uniform sampler2D first;
layout(binding=2) uniform sampler2D second;
void main() {
    vec2 uv = (qt_TexCoord0 - 0.5) * crop + 0.5;
    vec3 a = texture(first, uv).rgb;
    vec3 b = texture(second, uv).rgb;
    const float floorLight = 18.0 / 255.0;
    vec3 rgb = exp(mix(log(a + floorLight), log(b + floorLight), progress)) - floorLight;
    color = vec4(rgb, 1.0) * qt_Opacity;
}
