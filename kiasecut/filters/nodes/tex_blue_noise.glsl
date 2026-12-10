// @filter 藍噪聲紋理
// @category 紋理
// @description 節點用：藍噪聲門檻圖：每個像素一個 0～1 的值，任取一個門檻（例如「比較」節點 > 0.3），亮起來的像素都會平均散開、不會擠成一團，也看不出格子。拿來做抖動（顏色加上它再分階，色階斷層就不見）、半透明的顆粒、隨機溶解轉場，比白雜訊乾淨很多。圖是 64×64 一塊、無縫重複。「像素大小」是一格佔幾個像素。「動畫」每加 1 換一張（接場景的「幀」，每一格都不同，時間上也是均勻的）。向量沒接線就用畫面的像素；接了線，向量的 1 是畫面長邊的一半。輸出「係數」（灰階）和「顏色」（三個各自獨立的）
// @source "向量"
// @input in_frame "動畫" frame_no
// @output fac "係數"
// @output color "顏色"
// @param pixel float 1 0.01 100000 "像素大小"
// @param seed int 0 0 1000000 "Seed"
// @param frame_no float 0 -1000000 1000000 "動畫"
// @data blue_threshold
// @socket in - vector
// @socket out fac float
// @socket out color color

// SPDX-FileCopyrightText: KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

float num(bool linked, vec4 c, float field) { return linked ? dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)) * (c.a > 0.0 ? 1.0 : 0.0) : field; }

// four numbers 0 - 1 of a lattice point (pcg4d)
vec4 hash4(ivec4 c) {
    uvec4 v = uvec4(c) * 1664525u + 1013904223u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    v ^= v >> 16u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    return vec4(v >> 8u) / 16777216.0;
}

const int TILE = 64;                    // noisedata.BLUE_SIZE

// the canvas pixel (or the linked vector's place in canvas pixels), in cells of 像素大小
vec2 cell_of(vec2 uv) {
    float half_px = max(resolution.x, resolution.y) / 2.0;
    vec2 at = has_src() ? unpremultiply(src(uv)).xy * half_px : vec2(uv.x, 1.0 - uv.y) * resolution;
    return floor(at / max(pixel, 0.01) + 1e-4);
}

// the threshold of a cell: the tile moved and turned by the seed and the channel; each frame adds the golden ratio (another value at
// every pixel, still spread out over the frames)
float threshold(ivec2 c, int ch, float f) {
    vec4 h = hash4(ivec4(seed, ch, 31, 0));
    ivec2 shift = ivec2(h.xy * float(TILE));
    int turn = int(h.z * 4.0);
    ivec2 q = turn == 1 ? ivec2(-c.y, c.x) : turn == 2 ? -c : turn == 3 ? ivec2(c.y, -c.x) : c;
    q = ((q + shift) % TILE + TILE) % TILE;
    return fract(texelFetch(data_blue_threshold_, q, 0).r + floor(f) * 0.61803398875);
}

vec4 effect(vec2 uv) {
    float f = num(has_input_in_frame(), input_in_frame(uv), frame_no);
    ivec2 c = ivec2(cell_of(uv));
    if (output_index == 0) return vec4(vec3(threshold(c, 0, f)), 1.0);
    return vec4(threshold(c, 1, f), threshold(c, 2, f), threshold(c, 3, f), 1.0);
}
