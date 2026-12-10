// @filter 方塊雜訊
// @category 紋理
// @description 節點用：畫面切成一格一格，每格一個隨機的值和顏色（馬賽克、像素故障、磁磚）。「寬、高」是格子的形狀，「錯位」讓每一列往旁邊推（像砌磚），「隨機錯位」讓每一列推的量都不同；「間隙」是格子之間的縫（以格子大小算，0 到 0.5）；「階數」把值分成幾階（0 是不分）。向量沒接線就用影像座標（長邊 -1 到 1，Y 向上）。輸出「係數」（每格的值，灰階）、「顏色」、「遮罩」（格子是 1、縫是 0）和「格內座標」（向量，格子裡從 0 到 1）
// @source "向量"
// @input in_scale "比例" tex_scale
// @output fac "係數"
// @output color "顏色"
// @output mask "遮罩"
// @output cell_uv "格內座標"
// @param tex_scale float 5 -1000000 1000000 "比例"
// @param size vec2 1,1 0.001 1000 "寬、高"
// @param seed int 0 0 1000000 "Seed"
// @param offset vec2 0,0 -1000000 1000000 "偏移"
// @param stagger float 0 -1000 1000 "錯位"
// @param random_stagger float 0 0 1 "隨機錯位"
// @param gap float 0 0 0.5 "間隙"
// @param levels int 0 0 256 "階數"
// @socket in - vector
// @socket out fac float
// @socket out color color
// @socket out mask float
// @socket out cell_uv vector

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

float stepped(float v) {
    return levels > 1 ? min(floor(v * float(levels)), float(levels - 1)) / float(levels - 1) : v;
}

vec4 effect(vec2 uv) {
    float sc = num(has_input_in_scale(), input_in_scale(uv), tex_scale);
    vec2 p = (vector_in(uv).xy * sc + offset) / max(size, vec2(1e-6));
    float row = floor(p.y);
    p.x += row * stagger + (hash4(ivec4(0, int(row), seed, 911)).x - 0.5) * 2.0 * random_stagger;
    ivec2 c = ivec2(floor(p));
    vec2 f = fract(p);
    vec4 h = hash4(ivec4(c, seed, 0));
    if (output_index == 3) return vec4(f, 0.0, 1.0);
    if (output_index == 2) {
        // how far inside the cell, in cells; soft over about a pixel
        vec2 edge = min(f, 1.0 - f);
        vec2 px = max(fwidth(p), vec2(1e-6));
        vec2 m = smoothstep(vec2(gap * 0.5) - px * 0.5, vec2(gap * 0.5) + px * 0.5, edge);
        return vec4(vec3(gap <= 0.0 ? 1.0 : m.x * m.y), 1.0);
    }
    if (output_index == 1) return vec4(stepped(h.y), stepped(h.z), stepped(h.w), 1.0);
    return vec4(vec3(stepped(h.x)), 1.0);
}
