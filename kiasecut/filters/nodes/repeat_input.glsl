// @filter 重複輸入
// @category 迴圈
// @description 節點用：照 Blender 的「重複區域」（Repeat Zone）的輸入：和「重複輸出」成對，中間的節點每一輪做一次，這一輪的結果接回這裡當下一輪的圖像。「第幾次」從 0 開始
// @source 圖像
// @output image "圖像"
// @output index "第幾次"
// @param count int 5 0 100 "次數"
// @socket out index int

// KiaseCut: Blender's Repeat Zone input (geometry nodes) for pictures. The zone is unrolled before the graph runs
// (nodegraph/zones.py); on its own the node hands its picture on and says round 0.
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return output_index == 0 ? src(uv) : vec4(vec3(0.0), 1.0);
}
