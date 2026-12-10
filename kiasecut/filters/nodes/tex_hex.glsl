// @filter 六角／三角格雜訊
// @category 紋理
// @description 節點用：畫面切成六角形或三角形的格子，每格一個隨機的值和顏色（蜂巢、六角磚、低多邊形）。「比例」是格子的密度（一格寬 1 ÷ 比例）。向量沒接線就用影像座標（長邊 -1 到 1，Y 向上）。輸出「係數」（每格的值，灰階）、「顏色」、「邊緣距離」（格子中心 1、邊上 0，接「映射範圍」或「顏色漸層」就能做縫和斜面）和「格內座標」（向量，從格子中心算起，到邊大約 1）
// @source "向量"
// @input in_scale "比例" tex_scale
// @output fac "係數"
// @output color "顏色"
// @output edge "邊緣距離"
// @output cell_uv "格內座標"
// @param shape menu 六角形 "六角形|三角形" "形狀"
// @param tex_scale float 5 -1000000 1000000 "比例"
// @param seed int 0 0 1000000 "Seed"
// @param offset vec2 0,0 -1000000 1000000 "偏移"
// @bake shape
// @socket in - vector
// @socket out fac float
// @socket out color color
// @socket out edge float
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

const float SQRT3 = 1.73205080757;

// the cell of p: (its id, which half for a triangle), from the centre to p, and 1 at the centre to 0 at the edge
void hexagon(vec2 p, out ivec3 id, out vec2 local, out float edge) {
    // pointy-top hexagons one unit wide (flat sides left and right): the nearer centre of two offset grids
    const vec2 s = vec2(1.0, SQRT3);
    vec4 hc = floor(vec4(p, p - vec2(0.5, 1.0)) / s.xyxy) + 0.5;
    vec4 h = vec4(p - hc.xy * s, p - (hc.zw + 0.5) * s);
    bool first = dot(h.xy, h.xy) < dot(h.zw, h.zw);
    local = first ? h.xy : h.zw;
    vec2 c = first ? hc.xy : hc.zw + 0.5;
    id = ivec3(ivec2(floor(c * 2.0)), 0);
    vec2 a = abs(local);
    edge = clamp(1.0 - max(a.x, dot(a, vec2(0.5, SQRT3 / 2.0))) / 0.5, 0.0, 1.0);
    local /= 0.5;
}
void triangle(vec2 p, out ivec3 id, out vec2 local, out float edge) {
    // triangles with sides one unit long: the grid skewed to squares, each square two triangles
    vec2 q = vec2(p.x - p.y / SQRT3, p.y * 2.0 / SQRT3);
    vec2 i = floor(q), f = q - i;
    bool upper = f.x + f.y > 1.0;
    vec3 bary = upper ? vec3(1.0 - f.x, 1.0 - f.y, f.x + f.y - 1.0) : vec3(f, 1.0 - f.x - f.y);
    id = ivec3(ivec2(i), upper ? 1 : 0);
    edge = clamp(min(bary.x, min(bary.y, bary.z)) * 3.0, 0.0, 1.0);
    vec2 cq = i + (upper ? vec2(2.0 / 3.0) : vec2(1.0 / 3.0));
    vec2 centre = vec2(cq.x + cq.y / 2.0, cq.y * SQRT3 / 2.0);
    local = (p - centre) / (SQRT3 / 6.0);              // (the distance to a side is 1)
}

vec4 effect(vec2 uv) {
    float sc = num(has_input_in_scale(), input_in_scale(uv), tex_scale);
    vec2 p = vector_in(uv).xy * sc + offset;
    ivec3 id;
    vec2 local;
    float edge;
    if (shape == 0) hexagon(p, id, local, edge);
    else triangle(p * 1.5, id, local, edge);           // (triangles about as big as the hexagons)
    if (output_index == 3) return vec4(local, 0.0, 1.0);
    if (output_index == 2) return vec4(vec3(edge), 1.0);
    vec4 h = hash4(ivec4(id.xy, id.z * 7 + seed * 16, 3));
    return output_index == 1 ? vec4(h.yzw, 1.0) : vec4(vec3(h.x), 1.0);
}
