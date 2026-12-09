// @filter 重複輸出
// @category 迴圈
// @description 節點用：照 Blender 的「重複區域」的輸出：最後一輪做完的圖像。「每一輪都疊起來」：每一輪的結果用選的方式疊成一張（拖影、殘影）
// @source 圖像
// @param keep bool false "每一輪都疊起來"
// @param blend menu 一般 "一般|相加|濾色|變亮|變暗|相乘" "疊圖方式"
// @show blend keep

// KiaseCut: Blender's Repeat Zone output for pictures (nodegraph/zones.py unrolls the zone).
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return src(uv);
}
