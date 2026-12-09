// @filter 逐項輸入
// @category 迴圈
// @description 節點用：照 Blender 的「逐項區域」（For Each Element Zone）的輸入：和「逐項輸出」成對，中間的節點做好幾份，每一份拿到自己的「第幾份」（從 0 開始）；區域裡的隨機值每一份都不同。最後在逐項輸出疊成一張
// @source 圖像
// @output image "圖像"
// @output index "第幾份"
// @output total "總份數"
// @param count int 10 0 200 "份數"
// @socket out index int
// @socket out total int

// KiaseCut: Blender's For Each Element Zone input for pictures: every copy of the zone gets the same picture and its own index
// (nodegraph/zones.py unrolls the zone). On its own the node hands its picture on and says copy 0.
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return output_index == 0 ? src(uv) : vec4(vec3(output_index == 1 ? 0.0 : float(count)), 1.0);
}
