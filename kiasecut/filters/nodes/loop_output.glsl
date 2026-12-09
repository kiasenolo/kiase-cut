// @filter 迴圈輸出
// @category 迴圈
// @description 節點用：迴圈區域的輸出，和「迴圈輸入」成對：最後一輪接到這裡的結果（次數 0 時是空的）。這一輪接到這裡的東西，下一輪就是迴圈輸入的「上一次的輸出」
// @source 結果

// KiaseCut: the output of a loop zone for pictures (nodegraph/zones.py unrolls the zone).
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return src(uv);
}
