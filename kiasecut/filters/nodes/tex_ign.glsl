// @filter 交錯梯度噪聲
// @category 紋理
// @description 節點用：交錯梯度噪聲（IGN，Jorge Jimenez 2014）：一行公式算出來的門檻圖，每個像素一個 0～1 的值，相鄰 3×3 的像素幾乎都不一樣，算得非常快。遊戲常用它做抖動和柔化前的取樣。「動畫」每加 1 換一張（接場景的「幀」）。「像素大小」是一格佔幾個像素。向量沒接線就用畫面的像素；接了線，向量的 1 是畫面長邊的一半。輸出「係數」（灰階）
// @source "向量"
// @input in_frame "動畫" frame_no
// @param pixel float 1 0.01 100000 "像素大小"
// @param frame_no float 0 -1000000 1000000 "動畫"
// @socket in - vector
// @socket out - float

// SPDX-FileCopyrightText: KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

float num(bool linked, vec4 c, float field) { return linked ? dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)) * (c.a > 0.0 ? 1.0 : 0.0) : field; }

vec4 effect(vec2 uv) {
    float half_px = max(resolution.x, resolution.y) / 2.0;
    vec2 at = has_src() ? unpremultiply(src(uv)).xy * half_px : vec2(uv.x, 1.0 - uv.y) * resolution;
    vec2 c = floor(at / max(pixel, 0.01) + 1e-4);
    float f = mod(floor(num(has_input_in_frame(), input_in_frame(uv), frame_no)), 64.0);
    c += 5.588238 * f;                                // (the frames move along a line that keeps them apart)
    c = mod(c, 4096.0);                               // (the formula is for numbers a screen big: past that it loses precision)
    return vec4(vec3(fract(52.9829189 * fract(dot(c, vec2(0.06711056, 0.00583715))))), 1.0);
}
