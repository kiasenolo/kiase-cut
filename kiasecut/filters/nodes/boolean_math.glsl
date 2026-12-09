// @filter 布林運算
// @category 轉換器
// @description 節點用：照 Blender 的「布林運算」節點（Boolean Math）：A、B 兩個真假做且、或、非、互斥或…，結果是 1（白）或 0（黑）。A、B 可以接數字（大於 0.5 就是真，像 Blender 的數字轉布林）或布林節點，也可以在效果面板做成參數。「非」只看 A
// @param op menu 且 "且|或|非|不且|不或|互斥或|互斥不或|蘊含|不蘊含" "運算"
// @param a bool false "A"
// @param b bool false "B"
// @show b op != 非
// @socket out - bool

// Reimplementation of Blender's Boolean Math compositor node: its behaviour checked against Blender 5.2 (a comment below says where code was ported from Blender's shaders).
// Blender: https://github.com/blender/blender
// SPDX-FileCopyrightText: Blender Authors (original, GPL-2.0-or-later); KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    bool r;
    if (op == 0) r = a && b;
    else if (op == 1) r = a || b;
    else if (op == 2) r = !a;
    else if (op == 3) r = !(a && b);
    else if (op == 4) r = !(a || b);
    else if (op == 5) r = a != b;
    else if (op == 6) r = a == b;
    else if (op == 7) r = !a || b;
    else r = a && !b;
    return vec4(vec3(r ? 1.0 : 0.0), 1.0);
}
