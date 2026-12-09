// @filter 疊圖
// @description 內部用：逐項區域／重複區域把每一份的結果疊起來（B 疊在圖像上面）
// @source 圖像
// @input b "B"
// @param blend int 0 0 5 "疊圖方式"

// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    vec4 a = src(uv), b = input_b(uv);
    if (blend == 1) return a + b;                                           // 相加
    if (blend == 2) return a + b - a * b;                                   // 濾色
    if (blend == 3) return vec4(max(a.rgb + b.rgb * (1.0 - a.a), b.rgb + a.rgb * (1.0 - b.a)), a.a + b.a - a.a * b.a);   // 變亮
    if (blend == 4) return vec4(min(a.rgb + b.rgb * (1.0 - a.a), b.rgb + a.rgb * (1.0 - b.a)), a.a + b.a - a.a * b.a);   // 變暗
    if (blend == 5) return vec4(a.rgb * b.rgb + a.rgb * (1.0 - b.a) + b.rgb * (1.0 - a.a), a.a + b.a - a.a * b.a);       // 相乘
    return b + a * (1.0 - b.a);                                             // 一般
}
