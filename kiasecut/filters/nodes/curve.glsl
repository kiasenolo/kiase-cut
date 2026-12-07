// @filter 曲線
// @category 輸入
// @description 節點用：一條曲線常數，可以接到任何曲線參數的插槽（像浮點曲線的「曲線」）。曲線在節點上直接編輯；只能接曲線的插槽，一條曲線可以同時給好幾個節點用
// @param curve curve 0,0,1,1 "曲線"
// @socket out - curve

// KiaseCut's own constant (Blender has no Curve socket: the node group interface there gives a curve through a Float Curve node).
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return vec4(vec3(curve_ease(curve, 0.5)), 1.0);
}
