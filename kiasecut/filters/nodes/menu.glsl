// @filter 選單
// @category 輸入
// @description 節點用：照 Blender 的「選單」節點（Menu）：選一個選項，輸出它的編號（從 0 開始，整張圖都是這個數字）。接到選單切換的選單（或任何數字輸入）就能用一個選單控制它。選項不用自己打：它是被接到的第一個選單的選項（像 Blender 的選單插槽），還沒接線時是空白的 8 個（選項 1 到 選項 8）；一個選單只能接選項一模一樣的選單
// @param choice menu "選項 1" "選項 1|選項 2|選項 3|選項 4|選項 5|選項 6|選項 7|選項 8" "選單"
// @socket out - menu

// Reimplementation of Blender's Menu compositor node: its behaviour checked against Blender 5.2 (a comment below says where code was ported from Blender's shaders).
// Blender: https://github.com/blender/blender
// SPDX-FileCopyrightText: Blender Authors (original, GPL-2.0-or-later); KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return vec4(vec3(float(choice)), 1.0);
}
