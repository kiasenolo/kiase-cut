// @filter 設定透明度
// @category 色彩
// @description 節點用：照 Blender 的「設定透明度」：透明度是數值（圖進來就是黑白的明度，沒接線就用欄位裡的數字）。套用遮罩：乘上圖像原本的透明度；取代透明度：直接換成這個數值
// @source 圖像
// @input alpha_img "透明度" alpha
// @param type menu 套用遮罩 "套用遮罩|取代透明度" "類型"
// @param alpha float 1 0 1 "透明度"

// Reimplementation of Blender's Set Alpha compositor node: its behaviour checked against Blender 5.2 (a comment below says where code was ported from Blender's shaders).
// Blender: https://github.com/blender/blender
// SPDX-FileCopyrightText: Blender Authors (original, GPL-2.0-or-later); KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    vec4 m = input_alpha_img(uv);
    float k = has_input_alpha_img() ? dot(m.rgb, vec3(0.2126, 0.7152, 0.0722)) : alpha;       // (not held to 0 - 1: Blender's is not)
    if (type == 0) return src(uv) * k;                        // 套用遮罩, as Blender's: all four (premultiplied) times it
    return premultiply(vec4(unpremultiply(src(uv)).rgb, k));
}
