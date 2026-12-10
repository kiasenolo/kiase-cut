// @filter 整數數學
// @category 轉換器
// @description 節點用：照 Blender 的「整數數學」節點（Integer Math）：A、B、C 都當成整數（圖進來讀明度再四捨五入），做整數的運算：相除有去尾、四捨五入、向下、向上四種，取餘有兩種，還有最大公因數、最小公倍數、階乘和位元運算。除以 0 是 0，階乘只算到 12
// @source "A" value_a
// @input b "B" value
// @input c "C" value3
// @param op menu 相加 "相加|相減|相乘|相除（去尾）|乘加|絕對值|負號|次方|最小|最大|正負號|相除（四捨五入）|相除（向下）|相除（向上）|取餘（向下）|取餘|最大公因數|最小公倍數|階乘|位元且|位元或|位元互斥或|位元非|左移|右移" "運算"
// @param value_a int 0 -1000000 1000000 "A 的數值"
// @param value int 0 -1000000 1000000 "B 的數值"
// @param value3 int 0 -1000000 1000000 "C 的數值"
// @show b op != 絕對值|負號|正負號|階乘|位元非
// @show value op != 絕對值|負號|正負號|階乘|位元非
// @show c op == 乘加
// @show value3 op == 乘加
// @socket in - int
// @socket in b int
// @socket in c int
// @socket out - int

// Blender's Integer Math function node (its operations and what each gives for a zero divisor), written anew for KiaseCut; the
// factorial and the bit operations are KiaseCut's own. values.py has the same on the CPU (integer_math): keep the two alike.
// Blender: https://github.com/blender/blender
// SPDX-FileCopyrightText: Blender Authors (original, GPL-2.0-or-later); KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

float bright(vec4 c) { return dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)); }

int whole(float x) { return int(floor(x + 0.5)); }

// a / b cut towards zero, whatever the signs (the language does not say what its own / does with a negative number)
int cut(int a, int b) {
    if (b == 0) return 0;
    int q = abs(a) / abs(b);
    return ((a < 0) != (b < 0)) ? -q : q;
}

int gcd(int a, int b) {
    a = abs(a);
    b = abs(b);
    for (int i = 0; i < 64 && b != 0; i++) {
        int t = a - (a / b) * b;
        a = b;
        b = t;
    }
    return a;
}

int calc(int a, int b, int c) {
    if (op == 0) return a + b;
    if (op == 1) return a - b;
    if (op == 2) return a * b;
    if (op == 3) return cut(a, b);
    if (op == 4) return a * b + c;
    if (op == 5) return abs(a);
    if (op == 6) return -a;
    if (op == 7) {                                                   // a to the power b (a negative power: 0)
        if (b < 0) return 0;
        int r = 1;
        for (int i = 0; i < 64 && i < b; i++) r *= a;
        return r;
    }
    if (op == 8) return min(a, b);
    if (op == 9) return max(a, b);
    if (op == 10) return a > 0 ? 1 : (a < 0 ? -1 : 0);
    if (op >= 11 && op <= 15) {
        if (b == 0) return 0;
        int q = cut(a, b);
        int r = a - q * b;                                           // (what is left over, with the sign of a)
        bool same = (a < 0) == (b < 0);
        if (op == 11) return (abs(r) * 2 >= abs(b)) ? q + (same ? 1 : -1) : q;      // to the nearest, a half away from zero
        if (op == 12) return (r != 0 && !same) ? q - 1 : q;                          // down
        if (op == 13) return (r != 0 && same) ? q + 1 : q;                           // up
        if (op == 14) return (r != 0 && !same) ? r + b : r;                          // what is left of dividing down: the sign of b
        return r;                                                                    // what is left of cutting: the sign of a
    }
    if (op == 16) return gcd(a, b);
    if (op == 17) {
        int g = gcd(a, b);
        return g == 0 ? 0 : abs(cut(a, g) * b);
    }
    if (op == 18) {                                                  // a! (0 to 12: more does not fit a whole number here)
        int n = clamp(a, 0, 12);
        int r = 1;
        for (int i = 2; i <= 12; i++) if (i <= n) r *= i;
        return r;
    }
    if (op == 19) return a & b;
    if (op == 20) return a | b;
    if (op == 21) return a ^ b;
    if (op == 22) return ~a;
    if (op == 23) return a << clamp(b, 0, 31);
    return a >> clamp(b, 0, 31);
}

vec4 effect(vec2 uv) {
    int a = has_src() ? whole(bright(src(uv))) : value_a;
    int b = has_input_b() ? whole(bright(input_b(uv))) : value;
    int c = has_input_c() ? whole(bright(input_c(uv))) : value3;
    return vec4(vec3(float(calc(a, b, c))), 1.0);
}
