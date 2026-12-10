// @filter Truchet 迷宮
// @category 紋理
// @description 節點用：Truchet 拼貼：每格放同一塊圖，隨機轉向，拼起來就是連成一片的曲線或迷宮。樣式：弧線（每格兩段四分之一圓，連成彎彎曲曲的管子）、斜線（每格一條斜線，就是「10 PRINT」迷宮）、三角（每格一半塗滿）。「翻轉機率」是一格轉向的機會（0.5 最亂）。「線寬」以格子大小算。向量沒接線就用影像座標（長邊 -1 到 1，Y 向上）。輸出「係數」（線或塗滿的地方是 1）、「距離」（到線中間的距離，以格子算，做發光、描邊用）和「格子係數」（每格一個隨機值）
// @source "向量"
// @input in_scale "比例" tex_scale
// @output fac "係數"
// @output dist "距離"
// @output cell "格子係數"
// @param style menu 弧線 "弧線|斜線|三角" "樣式"
// @param tex_scale float 8 -1000000 1000000 "比例"
// @param seed int 0 0 1000000 "Seed"
// @param offset vec2 0,0 -1000000 1000000 "偏移"
// @param width float 0.15 0 1 "線寬"
// @param chance float 0.5 0 1 "翻轉機率"
// @param soft float 1 0 1000 "柔邊（像素）"
// @show width style != 三角
// @bake style
// @socket in - vector
// @socket out fac float
// @socket out dist float
// @socket out cell float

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

vec4 effect(vec2 uv) {
    float sc = num(has_input_in_scale(), input_in_scale(uv), tex_scale);
    vec2 p = vector_in(uv).xy * sc + offset;
    ivec2 c = ivec2(floor(p));
    vec2 f = fract(p);
    vec4 h = hash4(ivec4(c, seed, 9));
    if (output_index == 2) return vec4(vec3(h.y), 1.0);
    if (h.x < chance) f.x = 1.0 - f.x;
    float d;                                          // (signed for 三角: inside below 0)
    if (style == 0) d = min(abs(length(f) - 0.5), abs(length(f - 1.0) - 0.5));
    else if (style == 1) d = abs(f.x - f.y) / 1.41421356237;
    else d = (f.y - f.x) / 1.41421356237;
    if (output_index == 1) return vec4(vec3(abs(d)), 1.0);
    float aa = max(soft, 0.0) * 0.5 * max(fwidth(p.x), fwidth(p.y)) + 1e-6;
    float edge = style == 2 ? 0.0 : width * 0.5;
    return vec4(vec3(1.0 - smoothstep(edge - aa, edge + aa, d)), 1.0);
}
