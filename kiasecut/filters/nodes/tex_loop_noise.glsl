// @filter 循環 Simplex 雜訊
// @category 紋理
// @description 節點用：會動、可以無縫循環的 Simplex 雜訊。模式「時間循環」：用 4D 雜訊，時間在第三、四維繞一個圓，時間每過一個「週期」就剛好回到原樣，接場景時間就是可以一直重播的動畫。「畫面無縫」：畫面左右、上下接得起來（可以拼貼），圖不會動。「3D」：時間是第三維，一直變、不循環。「變化量」是一個週期裡圖變多少。向量沒接線就用影像座標（長邊 -1 到 1，Y 向上）；畫面無縫時沒接線用的是整個畫面（接了線就每 2 重複一次）。輸出「係數」（灰階）和「顏色」（三個各自獨立的雜訊）
// @source "向量"
// @input in_scale "比例" tex_scale
// @input in_time "時間" t
// @output fac "係數"
// @output color "顏色"
// @param mode menu 時間循環 "時間循環|畫面無縫|3D" "模式"
// @param tex_scale float 3 -1000000 1000000 "比例"
// @param seed int 0 0 1000000 "Seed"
// @param offset vec2 0,0 -1000000 1000000 "偏移"
// @param detail float 3 0 11 "層數"
// @param lacunarity float 2 -1000 1000 "間隙度"
// @param gain float 0.5 0 1 "增益"
// @param t float 0 -1000000 1000000 "時間"
// @param period float 2 0.001 1000000 "週期（秒）"
// @param speed float 1 0 1000 "變化量"
// @show t mode != 畫面無縫
// @show in_time mode != 畫面無縫
// @show period mode == 時間循環
// @show offset mode != 畫面無縫
// @bake mode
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
float corner3(vec3 d, ivec3 c, int s) {
    float t = max(0.6 - dot(d, d), 0.0);
    vec3 g = normalize(hash4(ivec4(c, s)).xyz * 2.0 - 1.0 + 1e-4);
    t *= t;
    return t * t * dot(g, d);
}
// 3D simplex noise, about -1 to 1
float simplex3(vec3 p, int s) {
    vec3 i = floor(p + dot(p, vec3(1.0 / 3.0)));
    vec3 x0 = p - i + dot(i, vec3(1.0 / 6.0));
    vec3 g = step(x0.yzx, x0.xyz), l = 1.0 - g;
    vec3 i1 = min(g, l.zxy), i2 = max(g, l.zxy);
    ivec3 c = ivec3(i);
    return 32.0 * (corner3(x0, c, s) + corner3(x0 - i1 + 1.0 / 6.0, c + ivec3(i1), s)
                 + corner3(x0 - i2 + 1.0 / 3.0, c + ivec3(i2), s) + corner3(x0 - 0.5, c + ivec3(1), s));
}
float corner4(vec4 d, ivec4 c, int s) {
    float t = max(0.6 - dot(d, d), 0.0);
    vec4 g = normalize(hash4(c + ivec4(0, 0, 0, s * 4099)) * 2.0 - 1.0 + 1e-4);
    t *= t;
    return t * t * dot(g, d);
}
// 4D simplex noise, about -1 to 1 (which corners: ranked as in Stefan Gustavson's simplex noise)
float simplex4(vec4 p, int s) {
    const float F4 = 0.309016994374947451, G4 = 0.138196601125011;
    vec4 i = floor(p + dot(p, vec4(F4)));
    vec4 x0 = p - i + dot(i, vec4(G4));
    vec4 rank;
    vec3 isX = step(x0.yzw, x0.xxx), isYZ = step(x0.zww, x0.yyz);
    rank.x = isX.x + isX.y + isX.z;
    rank.yzw = 1.0 - isX;
    rank.y += isYZ.x + isYZ.y;
    rank.zw += 1.0 - isYZ.xy;
    rank.z += isYZ.z;
    rank.w += 1.0 - isYZ.z;
    vec4 i3 = clamp(rank, 0.0, 1.0), i2 = clamp(rank - 1.0, 0.0, 1.0), i1 = clamp(rank - 2.0, 0.0, 1.0);
    ivec4 c = ivec4(i);
    return 50.0 * (corner4(x0, c, s) + corner4(x0 - i1 + G4, c + ivec4(i1), s) + corner4(x0 - i2 + 2.0 * G4, c + ivec4(i2), s)
                 + corner4(x0 - i3 + 3.0 * G4, c + ivec4(i3), s) + corner4(x0 - 1.0 + 4.0 * G4, c + ivec4(1), s));
}

// one layer of the noise at a point of the picture (x, y in cells) and a time (as an angle for 時間循環, a z for 3D)
float one(vec2 p, float a, float freq, int s, vec2 cells) {
    if (mode == 0) {
        float r = speed / 6.28318530718 * 3.0;      // (a circle 3 x 變化量 cells round)
        return simplex4(vec4(p * freq, r * cos(a), r * sin(a)), s);
    }
    if (mode == 1) {                                  // x and y each go round a circle: the noise of a torus
        vec2 n = max(floor(cells * freq + 0.5), 1.0), r = n / 6.28318530718, b = p * 6.28318530718;
        return simplex4(vec4(r.x * cos(b.x), r.x * sin(b.x), r.y * cos(b.y), r.y * sin(b.y)), s);
    }
    return simplex3(vec3(p * freq, a), s);
}

float fbm(vec2 p, float a, int s, vec2 cells) {
    float sum = 0.0, total = 0.0, amp = 1.0, freq = 1.0;
    float lac = mode == 1 ? max(floor(lacunarity + 0.5), 1.0) : lacunarity;   // (whole: every layer still goes round a whole number of times)
    int last = int(ceil(clamp(detail, 0.0, 11.0)));
    for (int o = 0; o <= last; o++) {
        float w = amp * (o == 0 ? 1.0 : clamp(detail - float(o - 1), 0.0, 1.0));
        sum += w * one(p, a, freq, s * 64 + o, cells);
        total += w;
        amp *= gain;
        freq *= lac;
    }
    return sum / max(total, 1e-6);
}

vec4 effect(vec2 uv) {
    float sc = num(has_input_in_scale(), input_in_scale(uv), tex_scale);
    float time_now = num(has_input_in_time(), input_in_time(uv), t);
    vec2 p, cells = vec2(1.0);
    float a = 0.0;
    if (mode == 1) {
        // a turn of x is the whole picture (or 2 of a linked vector); the cells across it rounded to whole ones
        vec2 R = resolution;
        if (has_src()) {
            p = vector_in(uv).xy / 2.0;
            cells = vec2(abs(sc) * 2.0);
        } else {
            p = vec2(uv.x, 1.0 - uv.y);
            cells = abs(sc) * 2.0 * R / max(R.x, R.y);
        }
    } else {
        p = vector_in(uv).xy * sc + offset;
        a = mode == 0 ? time_now / max(period, 1e-6) * 6.28318530718 : time_now * speed;
    }
    if (output_index == 0) return vec4(vec3(0.5 + 0.75 * fbm(p, a, seed, cells)), 1.0);
    return vec4(0.5 + 0.75 * vec3(fbm(p, a, seed, cells), fbm(p, a, seed + 7919, cells), fbm(p, a, seed + 15887, cells)), 1.0);
}
