// @filter 點點圖樣
// @category 產生
// @description 自己生出整片排列的點（網點、波卡圓點、蜂巢圈圈、條紋…）：排列、形狀、顏色都可以調，圖樣跟著圖層移動和縮放
// @param range menu 裁在內容裡 "裁在內容裡|疊在內容上|鋪滿" "範圍"
// @panel 排列
// @param arrange menu 45°交錯 "方格|45°交錯|蜂巢|磚塊|隨機" "排列"
// @param spacing vec2 40,40 2 2000 "間距"
// @param brick_shift float 0.5 0 1 "錯開量"
// @enable brick_shift arrange == 磚塊
// @param angle float 0 -360 360 "整片角度"
// @param offset vec2 0,0 -10000 10000 "偏移"
// @panel 點
// @param shape menu 圓 "圓|方|菱形|圓環|十字|線條|多邊形|星形" "形狀"
// @param size float 0.6 0 3 "大小"
// @param roundness float 0 0 1 "圓角"
// @enable roundness shape == 方|菱形|十字|線條
// @param thickness float 0.25 0 1 "線寬"
// @enable thickness shape == 圓環|十字|線條
// @param sides int 6 3 24 "邊數"
// @enable sides shape == 多邊形|星形
// @param inner float 0.45 0.05 1 "星形內徑"
// @enable inner shape == 星形
// @param turn float 0 -360 360 "點的旋轉"
// @param softness float 0 0 1 "邊緣柔和"
// @param hard bool false "像素硬邊"
// @param pixel float 1 1 64 "像素大小"
// @enable pixel hard
// @param seed int 0 0 1000000 "Seed"
// @panel 顏色
// @param dot_color color #000000 "點的顏色"
// @param background color #ffffff "底色"
// @px spacing offset pixel
// @step 1 spacing offset pixel

const float PI = 3.14159265359;

mat2 turn_by(float degrees_) {
    float a = radians(degrees_);
    return mat2(cos(a), sin(a), -sin(a), cos(a));
}

// four numbers 0 - 1 of a dot, from its column and row (pcg4d)
vec4 dot_hash(ivec2 c, int more) {
    uvec4 v = uvec4(ivec4(c, seed, more)) * 1664525u + 1013904223u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    v ^= v >> 16u;
    v.x += v.y * v.w; v.y += v.z * v.x; v.z += v.x * v.y; v.w += v.y * v.z;
    return vec4(v >> 8u) / 16777216.0;
}

// signed distances (< 0 inside) of the shapes, q from the dot's centre, r half its size
float box_sd(vec2 q, vec2 half_, float corner) {
    float c = corner * min(half_.x, half_.y);
    vec2 d = abs(q) - half_ + c;
    return length(max(d, 0.0)) + min(max(d.x, d.y), 0.0) - c;
}
float polygon_sd(vec2 q, float r, int n) {                     // (a corner points up)
    float step_ = 2.0 * PI / float(n);
    float a = mod(atan(q.x, -q.y), step_) - step_ * 0.5;
    return length(q) * cos(a) - r * cos(step_ * 0.5);
}
float star_sd(vec2 q, float r, int n, float ratio) {           // (a point points up)
    float half_ = PI / float(n);
    float a = abs(mod(atan(q.x, -q.y) + half_, 2.0 * half_) - half_);
    vec2 p = length(q) * vec2(cos(a), sin(a));
    vec2 tip = vec2(r, 0.0), dip = r * ratio * vec2(cos(half_), sin(half_));
    vec2 e = dip - tip, w = p - tip;
    float d = length(w - e * clamp(dot(w, e) / dot(e, e), 0.0, 1.0));
    return e.x * w.y - e.y * w.x > 0.0 ? -d : d;
}
float shape_sd(vec2 q, float r) {
    float bar = r * max(thickness, 0.001);
    if (shape == 1) return box_sd(q, vec2(r), roundness);
    if (shape == 2) return box_sd(turn_by(45.0) * q, vec2(r * 0.70710678), roundness);
    if (shape == 3) {
        float w = bar * 0.5;
        return abs(length(q) - (r - w)) - w;
    }
    if (shape == 4) return min(box_sd(q, vec2(r, bar), roundness), box_sd(q, vec2(bar, r), roundness));
    if (shape == 5) return box_sd(q, vec2(bar, r), roundness);
    if (shape == 6) return polygon_sd(q, r, sides);
    if (shape == 7) return star_sd(q, r, sides, inner);
    return length(q) - r;
}

// how much of this pixel (q from the centre, aa wide) the dot of half size r covers
float cover(vec2 q, float r, float aa) {
    if (r <= 0.0) return 0.0;
    float d = shape_sd(turn_by(-turn) * q, r);
    if (hard) return d <= 0.0 ? 1.0 : 0.0;
    float soft = max(softness * r, aa * 0.5);
    return (1.0 - smoothstep(-soft, soft, d)) * min(1.0, 2.0 * r / aa);     // (smaller than a pixel: fainter)
}

vec4 effect(vec2 uv) {
    // this pixel in the clip's own pixels, from its centre (the pattern goes where the clip goes)
    vec2 at = (obj_uv(uv) - 0.5) * obj_px();
    float aa = max(length(fwidth(at)) * 0.70710678, 0.001);
    vec2 p = turn_by(-angle) * at - offset;
    if (hard) p = (floor(p / max(pixel, 1.0)) + 0.5) * max(pixel, 1.0);

    // every layout is rows of dots, each row moved along from the one before
    vec2 cell = max(spacing, vec2(1.0));
    float shift = 0.0;
    if (arrange == 1) { cell.y *= 0.5; shift = 0.5; }
    else if (arrange == 2) { cell.y *= 0.8660254; shift = 0.5; }
    else if (arrange == 3) shift = brick_shift;

    float r = 0.5 * min(spacing.x, spacing.y) * size;
    // how far round to look: a dot may reach past its own cell
    ivec2 reach = ivec2(clamp(ceil((r * 1.4143 + aa) / cell), vec2(1.0), vec2(4.0)));
    int row0 = int(floor(p.y / cell.y));
    float a = 0.0;
    for (int j = -reach.y; j <= reach.y; j++) {
        int row = row0 + j;
        float along = fract(float(row) * shift) * cell.x;
        int col0 = int(floor((p.x - along) / cell.x));
        for (int i = -reach.x; i <= reach.x; i++) {
            vec2 centre = vec2((float(col0 + i) + 0.5) * cell.x + along, (float(row) + 0.5) * cell.y);
            if (arrange == 4) centre += (dot_hash(ivec2(col0 + i, row), 0).xy - 0.5) * cell * 0.8;
            float c = cover(p - centre, r, aa);
            a += c * (1.0 - a);
        }
    }

    vec4 ink = premultiply(vec4(dot_color.rgb, dot_color.a)) * a;
    vec4 drawn = ink + premultiply(background) * (1.0 - ink.a);
    vec4 under = src(uv);
    if (range == 0) return drawn * under.a;
    if (range == 1) return drawn * under.a + under * (1.0 - drawn.a);
    return drawn;
}
