// @filter 粉紅／布朗雜訊
// @category 紋理
// @description 節點用：照頻譜分的「有顏色的雜訊」。白（每個頻率一樣強：完全隨機的顆粒）、粉紅（1/f：粗細都有，像自然界的起伏）、布朗（1/f²：大塊、慢慢飄，像隨機漫步）、藍（越細越強）、紫（1/f² 反過來，只剩最細的）；「自訂」用「頻譜指數」β（功率 ∝ 1/f^β）。維度 2D 是一張圖（從「比例」那麼大一直到一個像素那麼細；平面上細的部分多，2D 的粉紅看起來還是很像白雜訊，要雲狀選布朗或更大的 β）；1D 只看 W，整張圖是同一個值：接時間就是一個隨機晃動的數字（粉紅、布朗晃得自然，白很抖）。向量沒接線就用影像座標（長邊 -1 到 1，Y 向上）。輸出「係數」（灰階）和「顏色」（三個各自獨立的）
// @source "向量"
// @input in_w "W" w
// @output fac "係數"
// @output color "顏色"
// @param dims menu 2D "1D|2D" "維度"
// @param kind menu 粉紅 "白|粉紅|布朗|藍|紫|自訂" "顏色"
// @param beta float 1 -4 4 "頻譜指數"
// @param tex_scale float 2 0.001 1000000 "比例"
// @param seed int 0 0 1000000 "Seed"
// @param offset vec2 0,0 -1000000 1000000 "偏移"
// @param w float 0 -1000000 1000000 "W"
// @show beta kind == 自訂
// @show src dims == 2D
// @show offset dims == 2D
// @show w dims == 1D
// @show in_w dims == 1D
// @bake dims
// @socket in - vector
// @socket out fac float
// @socket out color color

// SPDX-FileCopyrightText: KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

vec3 uniform_coords(vec2 uv) {          // (as the other texture nodes' unlinked Vector)
    vec2 R = resolution, p = vec2(uv.x, 1.0 - uv.y) * R, q = floor(p) + 0.5;
    if (all(lessThan(abs(p - q), vec2(0.002)))) p = q;
    return vec3((p - R / 2.0) / max(R.x, R.y) * 2.0, 0.0);
}
vec3 vector_in(vec2 uv) { return has_src() ? unpremultiply(src(uv)).rgb : uniform_coords(uv); }
float num(bool linked, vec4 c, float field) { return linked ? dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)) * (c.a > 0.0 ? 1.0 : 0.0) : field; }

// four numbers 0 - 1 of a lattice point (pcg4d)
vec4 hash4(ivec4 c) {
    uvec4 v = uvec4(c) * 1664525u + 1013904223u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    v ^= v >> 16u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    return vec4(v >> 8u) / 16777216.0;
}

const int OCTAVES = 14;

float spectrum() {
    return kind == 0 ? 0.0 : kind == 1 ? 1.0 : kind == 2 ? 2.0 : kind == 3 ? -1.0 : kind == 4 ? -2.0 : beta;
}

// an octave: random numbers (mean 0, spread 1) on a lattice, smoothly joined
float octave1(float x, int s) {
    float i = floor(x), f = x - i, u = f * f * (3.0 - 2.0 * f);
    int k = int(i);
    float a = hash4(ivec4(k, s, 0, 1)).x, b = hash4(ivec4(k + 1, s, 0, 1)).x;
    return (mix(a, b, u) - 0.5) * 3.4641016;
}
float octave2(vec2 p, int s) {
    ivec2 i = ivec2(floor(p));
    vec2 f = fract(p), u = f * f * (3.0 - 2.0 * f);
    float a = hash4(ivec4(i, s, 2)).x, b = hash4(ivec4(i + ivec2(1, 0), s, 2)).x;
    float c = hash4(ivec4(i + ivec2(0, 1), s, 2)).x, d = hash4(ivec4(i + ivec2(1, 1), s, 2)).x;
    return (mix(mix(a, b, u.x), mix(c, d, u.x), u.y) - 0.5) * 3.4641016;
}

// octaves from 比例 down to about a pixel (2D) or 14 of them (1D), each as strong as the spectrum gives that band of frequencies:
// an octave holds frequencies f to 2f, so its power is ∝ f^(dimensions - β)
float colored(vec2 p, float x, float finest, int s) {
    float b = spectrum(), dimensions = dims == 0 ? 1.0 : 2.0;
    float step_amp = pow(2.0, (dimensions - b) / 2.0);
    float sum = 0.0, total = 0.0, amp = 1.0, freq = 1.0;
    for (int o = 0; o < OCTAVES; o++) {
        if (dims == 1 && freq > finest * 2.0) break;
        float fade = dims == 1 ? clamp(finest * 2.0 / freq - 1.0, 0.0, 1.0) : 1.0;      // (the finest octave fades in: no pop when zooming)
        float a = amp * fade;
        sum += a * (dims == 0 ? octave1(x * freq, s * 32 + o) : octave2(p * freq + float(o) * 17.3, s * 32 + o));
        total += a * a;
        amp *= step_amp;
        freq *= 2.0;
    }
    return 0.5 + 0.2 * sum / sqrt(max(total, 1e-6));
}

vec4 effect(vec2 uv) {
    vec2 p = vector_in(uv).xy * tex_scale + offset;
    float x = num(has_input_in_w(), input_in_w(uv), w);
    float finest = max(resolution.x, resolution.y) / 2.0 / max(tex_scale, 1e-3);       // (cells to a pixel's frequency)
    if (output_index == 0) return vec4(vec3(colored(p, x, finest, seed)), 1.0);
    return vec4(colored(p, x, finest, seed * 3 + 1), colored(p, x, finest, seed * 3 + 2), colored(p, x, finest, seed * 3 + 3), 1.0);
}
