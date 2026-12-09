// @filter 逐項輸出
// @category 迴圈
// @description 節點用：照 Blender 的「逐項區域」的輸出：每一份的結果用選的方式疊成一張（第 0 份在最下面）
// @source 圖像
// @param blend menu 一般 "一般|相加|濾色|變亮|變暗|相乘" "疊圖方式"

// KiaseCut: Blender's For Each Element Zone output for pictures (nodegraph/zones.py unrolls the zone and stacks the copies).
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return src(uv);
}
