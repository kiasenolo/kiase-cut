// @filter Bayer 有序抖動
// @category 紋理
// @description 節點用：Bayer 矩陣的門檻圖（有序抖動）：2×2 到 16×16 一塊重複，每個像素一個 0～1 的值，排得很規則。顏色加上它再分階，就是老電腦、Game Boy、報紙那種網格狀的抖動；當門檻用就是規則的網點。「像素大小」是一格佔幾個像素（放大做像素風）。向量沒接線就用畫面的像素；接了線，向量的 1 是畫面長邊的一半。輸出「係數」（灰階）
// @source "向量"
// @param size menu 8×8 "2×2|4×4|8×8|16×16" "大小"
// @param pixel float 1 0.01 100000 "像素大小"
// @socket in - vector
// @socket out - float

// SPDX-FileCopyrightText: KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    float half_px = max(resolution.x, resolution.y) / 2.0;
    vec2 at = has_src() ? unpremultiply(src(uv)).xy * half_px : vec2(uv.x, uv.y) * resolution;
    ivec2 c = ivec2(floor(at / max(pixel, 0.01) + 1e-4));
    int bits = size + 1, n = 1 << bits;
    uvec2 q = uvec2((c % n + n) % n);
    // the Bayer index: the bits of x xor y and of y interleaved, the lowest ones first (most significant)
    uint x = q.x ^ q.y, y = q.y, v = 0u;
    for (int b = 0; b < bits; b++) {
        v = (v << 2u) | (((x >> uint(b)) & 1u) << 1u) | ((y >> uint(b)) & 1u);
    }
    return vec4(vec3((float(v) + 0.5) / float(n * n)), 1.0);
}
