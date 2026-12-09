// @filter 比較
// @category 轉換器
// @description 節點用：照 Blender 的「比較」節點（浮點）：A 和 B 比一比，成立輸出 1（整張圖白），不成立輸出 0（黑）。輸入是數值（圖進來就是黑白的明度，透明處是 0），沒接線就用欄位裡的數字。「等於」「不等於」看兩邊差多少，差在「容許值」以內就算相等。結果可以接「切換」的開關、「布林」運算，或任何布林參數
// @source "A" value_a
// @input b "B" value
// @param op menu 等於 "等於|不等於|小於|小於等於|大於|大於等於" "運算"
// @param value_a float 0.5 -1000 1000 "A 的數值"
// @param value float 0.5 -1000 1000 "B 的數值"
// @param epsilon float 0.001 0 1000 "容許值"
// @show epsilon op == 等於|不等於
// @socket in - float
// @socket in b float
// @socket out - bool

// Reimplementation of Blender's Compare compositor node (float): its behaviour checked against Blender 5.2 (a comment below says where code was ported from Blender's shaders).
// Blender: https://github.com/blender/blender
// SPDX-FileCopyrightText: Blender Authors (original, GPL-2.0-or-later); KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

float bright(vec4 c) { return dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)); }

vec4 effect(vec2 uv) {
    float a = has_src() ? bright(src(uv)) : value_a;
    float b = has_input_b() ? bright(input_b(uv)) : value;
    bool r;
    if (op == 0) r = abs(a - b) <= epsilon;
    else if (op == 1) r = abs(a - b) > epsilon;
    else if (op == 2) r = a < b;
    else if (op == 3) r = a <= b;
    else if (op == 4) r = a > b;
    else r = a >= b;
    return vec4(vec3(r ? 1.0 : 0.0), 1.0);
}
