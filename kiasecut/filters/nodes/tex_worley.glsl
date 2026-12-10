// @filter Worley 組合
// @category 紋理
// @description 節點用：Worley 細胞雜訊的各種組合。F1、F2、F3 是到最近、第二近、第三近的隨機點的距離；組合：F1（圓點）、F2、F3、F2−F1（細胞壁，邊上暗）、F1×F2、F1+F2、碎裂（F2−F1 只留很窄的縫：龜裂、乾泥、碎玻璃）。距離算法：歐幾里得、曼哈頓、切比雪夫。「隨機度」0 是排整齊的格子點。「層數」大於 0 就把好幾層越來越細的疊在一起（每層細兩倍，「增益」是下一層多強）。向量沒接線就用影像座標（長邊 -1 到 1，Y 向上）。輸出「係數」（灰階）和「顏色」（最近的那個細胞的隨機顏色）
// @source "向量"
// @input in_scale "比例" tex_scale
// @input in_randomness "隨機度" randomness
// @output fac "係數"
// @output color "顏色"
// @param combine menu F2−F1 "F1|F2|F3|F2−F1|F1×F2|F1+F2|碎裂" "組合"
// @param metric menu 歐幾里得 "歐幾里得|曼哈頓|切比雪夫" "距離"
// @param tex_scale float 5 -1000000 1000000 "比例"
// @param seed int 0 0 1000000 "Seed"
// @param offset vec2 0,0 -1000000 1000000 "偏移"
// @param randomness float 1 0 1 "隨機度"
// @param crack float 0.05 0 1 "縫寬"
// @param detail float 0 0 8 "層數"
// @param gain float 0.5 0 1 "增益"
// @param invert bool false "反轉"
// @show crack combine == 碎裂
// @show gain detail != 0
// @bake combine metric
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

float dist(vec2 d) {
    d = abs(d);
    return metric == 0 ? length(d) : metric == 1 ? d.x + d.y : max(d.x, d.y);
}

// F1, F2, F3 at p, and the nearest point's cell
vec3 worley(vec2 p, float rnd, int s, out ivec2 nearest) {
    ivec2 i = ivec2(floor(p));
    vec3 f = vec3(1e9);
    nearest = i;
    int r = combine == 2 ? 2 : 1;                     // (the third nearest point can be two cells away)
    for (int y = -r; y <= r; y++)
        for (int x = -r; x <= r; x++) {
            ivec2 c = i + ivec2(x, y);
            vec2 at = vec2(c) + 0.5 + (hash4(ivec4(c, s, 5)).xy - 0.5) * rnd;
            float d = dist(p - at);
            if (d < f.x) { f = vec3(d, f.xy); nearest = c; }
            else if (d < f.y) f = vec3(f.x, d, f.y);
            else if (d < f.z) f.z = d;
        }
    return f;
}

float combined(vec3 f) {
    if (combine == 0) return f.x;
    if (combine == 1) return f.y;
    if (combine == 2) return f.z * 0.8;
    if (combine == 3) return (f.y - f.x) * 1.6;
    if (combine == 4) return f.x * f.y * 1.2;
    if (combine == 5) return (f.x + f.y) * 0.6;
    float px = max(fwidth(f.y - f.x), 1e-5);          // 碎裂: white cells, cracks 縫寬 wide, soft over about a pixel
    return smoothstep(crack * 0.5 - px * 0.5, crack * 0.5 + px * 0.5, f.y - f.x);
}

vec4 effect(vec2 uv) {
    float sc = num(has_input_in_scale(), input_in_scale(uv), tex_scale);
    float rnd = clamp(num(has_input_in_randomness(), input_in_randomness(uv), randomness), 0.0, 1.0);
    vec2 p = vector_in(uv).xy * sc + offset;
    ivec2 cell;
    vec3 f = worley(p, rnd, seed, cell);
    if (output_index == 1) return vec4(hash4(ivec4(cell, seed, 6)).xyz, 1.0);
    float sum = combined(f), total = 1.0, amp = 1.0, freq = 1.0;
    int last = int(ceil(clamp(detail, 0.0, 8.0)));
    for (int o = 1; o <= last; o++) {
        amp *= gain;
        freq *= 2.0;
        float w = amp * clamp(detail - float(o - 1), 0.0, 1.0);
        ivec2 unused;
        sum += w * combined(worley(p * freq, rnd, seed * 16 + o, unused));
        total += w;
    }
    float v = sum / total;
    return vec4(vec3(invert ? 1.0 - v : v), 1.0);
}
