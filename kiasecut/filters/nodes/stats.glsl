// @filter 多輸入統計
// @category 轉換器
// @description 節點用：把接進來的幾個數值算出總和、平均、最大、最小或中位數；沒接線的輸入不算。接圖的話每個像素各算各的（讀明度）。輸入自己加（把線拉到最下面的空插槽）、刪除（在輸入上按右鍵）
// @dynamic stats
// @source "數值 1"
// @input i2 "數值 2"
// @param how menu 總和 "總和|平均|最大|最小|中位數" "方式"
// @socket in - float
// @socket in i2 float
// @socket out - float

// KiaseCut's own. values.py has the same on the CPU (stats): keep the two alike.
// SPDX-License-Identifier: GPL-3.0-or-later

float bright(vec4 c) { return dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)); }

vec4 effect(vec2 uv) {
    float v[2];
    int n = 0;
    if (has_src()) { v[n] = bright(src(uv)); n++; }
    if (has_input_i2()) { v[n] = bright(input_i2(uv)); n++; }
    if (n == 0) return vec4(0.0, 0.0, 0.0, 1.0);
    float r = v[0];
    if (how == 0 || how == 1) { for (int i = 1; i < n; i++) r += v[i]; if (how == 1) r /= float(n); }
    else if (how == 2) { for (int i = 1; i < n; i++) r = max(r, v[i]); }
    else if (how == 3) { for (int i = 1; i < n; i++) r = min(r, v[i]); }
    else {                                                           // the median: sorted, the middle one (of two: between them)
        for (int i = 1; i < n; i++) {
            float x = v[i];
            int j = i - 1;
            for (int k = 0; k < 2 && j >= 0 && v[j] > x; k++) { v[j + 1] = v[j]; j--; }
            v[j + 1] = x;
        }
        int m = n / 2;
        r = (n - m * 2 == 1) ? v[m] : (v[m - 1] + v[m]) * 0.5;
    }
    return vec4(vec3(r), 1.0);
}
