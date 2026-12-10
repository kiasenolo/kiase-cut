// @filter AE 式分形雜訊
// @category 紋理
// @description 節點用：像 After Effects 的「分形雜訊」：格點放隨機值，一層一層疊起來。雜訊類型是格點之間怎麼接：區塊（不接，方塊）、線性、柔和線性、曲線（最圓滑）。分形類型：基本、湍流平滑、湍流銳利（每層取絕對值，有細細的暗紋）。對比度、亮度照 AE 的百分比；溢出是超出 0～1 的部分怎麼辦：剪裁、柔和夾住、折回、允許 HDR（不管）。子設定是每多一層怎麼變：影響（這層多強）、縮放、旋轉、位移。演化（角度）讓圖慢慢變形，打開「循環演化」，演化轉了「循環」那麼多圈就剛好回到原樣，可以做無縫循環的動畫。向量沒接線就用影像座標（長邊 -1 到 1，Y 向上）
// @source "向量"
// @input in_evolution "演化" evolution
// @input in_contrast "對比度" contrast
// @input in_brightness "亮度" brightness
// @param noise_type menu 柔和線性 "區塊|線性|柔和線性|曲線" "雜訊類型"
// @param fractal_type menu 基本 "基本|湍流平滑|湍流銳利" "分形類型"
// @param invert bool false "反轉"
// @param contrast float 100 -100000 100000 "對比度 %"
// @param brightness float 0 -100000 100000 "亮度 %"
// @param overflow menu 剪裁 "剪裁|柔和夾住|折回|允許 HDR" "溢出"
// @param tex_scale float 3 -1000000 1000000 "比例"
// @param stretch vec2 1,1 -1000 1000 "寬、高"
// @param rotation float 0 -100000 100000 "旋轉 °"
// @param offset vec2 0,0 -1000000 1000000 "偏移"
// @param complexity float 6 1 20 "複雜度"
// @param seed int 0 0 1000000 "Seed"
// @panel 子設定
// @param sub_influence float 70 0 100 "子影響 %"
// @param sub_scale float 56 10 100 "子縮放 %"
// @param sub_rotation float 0 -100000 100000 "子旋轉 °"
// @param sub_offset vec2 0,0 -1000000 1000000 "子位移"
// @panel 演化
// @param evolution float 0 -1000000 1000000 "演化 °"
// @param cycle bool false "循環演化"
// @param cycles int 1 1 1000 "循環（圈）"
// @panel -
// @show cycles cycle
// @bake noise_type fractal_type overflow cycle
// @socket in - vector
// @socket out - float

// SPDX-FileCopyrightText: KiaseCut
// SPDX-License-Identifier: GPL-3.0-or-later

vec3 uniform_coords(vec2 uv) {          // (as the other texture nodes' unlinked Vector)
    vec2 R = resolution, p = vec2(uv.x, 1.0 - uv.y) * R, q = floor(p) + 0.5;
    if (all(lessThan(abs(p - q), vec2(0.002)))) p = q;
    return vec3((p - R / 2.0) / max(R.x, R.y) * 2.0, 0.0);
}
vec3 vector_in(vec2 uv) { return has_src() ? unpremultiply(src(uv)).rgb : uniform_coords(uv); }
float num(bool linked, vec4 c, float field) { return linked ? dot(c.rgb, vec3(0.2126, 0.7152, 0.0722)) * (c.a > 0.0 ? 1.0 : 0.0) : field; }

// four numbers 0 - 1 of a lattice point (pcg4d)
vec4 hash4(ivec4 c) {
    uvec4 v = uvec4(c) * 1664525u + 1013904223u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    v ^= v >> 16u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    return vec4(v >> 8u) / 16777216.0;
}

const float Z_PER_TURN = 3.0;           // lattice steps the evolution goes through in one turn (360°)
int loop_cells() { return cycles * int(Z_PER_TURN); }

// the value of a lattice point, -1 to 1; with 循環演化 the evolution's steps go round (the last one is next to the first)
float lattice(ivec3 c, int s) {
    if (cycle) {
        int n = loop_cells();
        c.z = ((c.z % n) + n) % n;
    }
    return hash4(ivec4(c, s)).x * 2.0 - 1.0;
}

float ease(float t) {
    return noise_type == 0 ? 0.0 : noise_type == 1 ? t : t * t * (3.0 - 2.0 * t);
}
vec4 catmull_rom(float t) {
    float t2 = t * t, t3 = t2 * t;
    return 0.5 * vec4(-t3 + 2.0 * t2 - t, 3.0 * t3 - 5.0 * t2 + 2.0, -3.0 * t3 + 4.0 * t2 + t, t3 - t2);
}

// value noise in (x, y, evolution), -1 to 1
float value3(vec3 p, int s) {
    ivec3 i = ivec3(floor(p));
    vec3 f = fract(p);
    if (noise_type == 3) {              // 曲線: Catmull-Rom through 4 x 4 x 4 points
        vec4 wx = catmull_rom(f.x), wy = catmull_rom(f.y), wz = catmull_rom(f.z);
        float sum = 0.0;
        for (int z = 0; z < 4; z++) {
            float plane = 0.0;
            for (int y = 0; y < 4; y++) {
                float row = 0.0;
                for (int x = 0; x < 4; x++) row += wx[x] * lattice(i + ivec3(x - 1, y - 1, z - 1), s);
                plane += wy[y] * row;
            }
            sum += wz[z] * plane;
        }
        return sum;
    }
    // the evolution always eases smoothly (a block in it would jump from one picture to the next)
    vec3 u = vec3(ease(f.x), ease(f.y), f.z * f.z * (3.0 - 2.0 * f.z));
    float a = mix(mix(lattice(i, s), lattice(i + ivec3(1, 0, 0), s), u.x), mix(lattice(i + ivec3(0, 1, 0), s), lattice(i + ivec3(1, 1, 0), s), u.x), u.y);
    float b = mix(mix(lattice(i + ivec3(0, 0, 1), s), lattice(i + ivec3(1, 0, 1), s), u.x), mix(lattice(i + ivec3(0, 1, 1), s), lattice(i + ivec3(1, 1, 1), s), u.x), u.y);
    return mix(a, b, u.z);
}

mat2 turn(float deg) {
    float a = radians(deg);
    return mat2(cos(a), sin(a), -sin(a), cos(a));
}

float layer(float n) {
    return fractal_type == 0 ? n : fractal_type == 1 ? n * n * 2.5 : abs(n) * 1.3;
}

vec4 effect(vec2 uv) {
    float evo = num(has_input_in_evolution(), input_in_evolution(uv), evolution);
    float con = num(has_input_in_contrast(), input_in_contrast(uv), contrast);
    float bri = num(has_input_in_brightness(), input_in_brightness(uv), brightness);
    vec2 st = vec2(stretch.x == 0.0 ? 1e-6 : stretch.x, stretch.y == 0.0 ? 1e-6 : stretch.y);
    vec2 p = turn(-rotation) * vector_in(uv).xy / st * tex_scale + offset;
    float z = evo / 360.0 * Z_PER_TURN;
    float sum = 0.0, total = 0.0, amp = 1.0, freq = 1.0;
    float keep = sub_influence / 100.0, grow = 100.0 / max(sub_scale, 1.0);
    int last = int(ceil(clamp(complexity, 1.0, 20.0))) - 1;
    for (int o = 0; o <= last; o++) {
        float w = amp * (o < last ? 1.0 : clamp(complexity - float(last), 0.0, 1.0));
        vec2 q = turn(-sub_rotation * float(o)) * (p * freq) + sub_offset * float(o);
        sum += w * layer(value3(vec3(q, z), seed * 32 + o));
        total += w;
        amp *= keep;
        freq *= grow;
    }
    float v = sum / max(total, 1e-6);
    v = fractal_type == 0 ? 0.5 + 0.75 * v : v;
    v = (v - 0.5) * con / 100.0 + 0.5 + bri / 100.0;
    if (invert) v = 1.0 - v;
    if (overflow == 0) v = clamp(v, 0.0, 1.0);
    else if (overflow == 1) {                     // 柔和夾住: as it is in the middle, bending to 0 and 1 at the ends
        float x = v * 2.0 - 1.0, a = abs(x);
        v = 0.5 + 0.5 * sign(x) * (a < 0.6 ? a : 0.6 + 0.4 * tanh((a - 0.6) / 0.4));
    } else if (overflow == 2) v = 1.0 - abs(1.0 - mod(v, 2.0));     // 折回: past 1 it comes back down, below 0 back up
    return vec4(vec3(v), 1.0);
}
