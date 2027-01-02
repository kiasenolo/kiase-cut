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
// @param shape menu 圓 "圓|方|菱形|圓環|十字|線條|多邊形|星形|圖片" "形狀"
// @param dot_picture color #00000000 "點的圖片"
// @enable dot_picture shape == 圖片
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
// @panel 大小漸變
// @param grad menu 無 "無|線性|放射" "方向漸變"
// @param grad_angle float 0 -360 360 "漸變角度"
// @param grad_center vec2 0.5,0.5 -2 3 "漸變中心"
// @param grad_length float 1 0.01 4 "漸變範圍"
// @param size_from float 0 0 3 "起點大小"
// @param size_to float 1 0 3 "終點大小"
// @param size_curve curve 0,0,1,1 "變化曲線"
// @enable grad_angle grad == 線性
// @enable grad_length grad != 無
// @enable size_from grad != 無
// @enable size_to grad != 無
// @enable size_curve grad != 無
// @param by_light menu 無 "無|圖層內容|圖片" "照亮度"
// @param light_picture color #808080 "亮度圖片"
// @enable light_picture by_light == 圖片
// @param light_amount float 1 0 1 "亮度影響"
// @param light_invert bool false "暗的地方大"
// @enable light_amount by_light != 無
// @enable light_invert by_light != 無
// @param noise_amount float 0 0 1 "雜訊起伏"
// @param noise_size float 200 2 4000 "雜訊大小"
// @param noise_speed float 0 -10 10 "雜訊流動"
// @enable noise_size noise_amount != 0
// @enable noise_speed noise_amount != 0
// @param random_size float 0 0 1 "每顆隨機"
// @param wave_amount float 0 0 1 "波紋"
// @param wave_length float 200 2 4000 "波長"
// @param wave_speed float 1 -10 10 "波速"
// @enable wave_length wave_amount != 0
// @enable wave_speed wave_amount != 0
// @time wave_amount != 0
// @time noise_amount != 0
// @panel 顏色
// @param dot_color color #000000 "點的顏色"
// @param background color #ffffff "底色"
// @param color_grad menu 無 "無|點|底色" "顏色漸變"
// @param color_ramp gradient 0:#ff5f6d,1:#2193b0 "漸變色"
// @param color_kind menu 線性 "線性|放射" "漸變類型"
// @param color_angle float 0 -360 360 "顏色漸變角度"
// @enable color_ramp color_grad != 無
// @enable color_kind color_grad != 無
// @enable color_angle color_kind == 線性
// @enable color_angle color_grad != 無
// @panel 抖動
// @param jitter_pos float 0 0 1 "位置抖動"
// @param jitter_turn float 0 0 1 "角度抖動"
// @param jitter_alpha float 0 0 1 "透明度抖動"
// @panel 動畫
// @param speed_x float 0 -2000 2000 "向右捲動（每秒）"
// @param speed_y float 0 -2000 2000 "向下捲動（每秒）"
// @param spin float 0 -360 360 "每秒旋轉（度）"
// @time speed_x != 0
// @time speed_y != 0
// @time spin != 0
// @px spacing offset pixel noise_size wave_length speed_x speed_y
// @step 1 spacing offset pixel noise_size wave_length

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
float cover(vec2 q, float r, float aa, float turned) {
    if (r <= 0.0) return 0.0;
    float d = shape_sd(turn_by(-turned) * q, r);
    if (hard) return d <= 0.0 ? 1.0 : 0.0;
    float soft = max(softness * r, aa * 0.5);
    return (1.0 - smoothstep(-soft, soft, d)) * min(1.0, 2.0 * r / aa);     // (smaller than a pixel: fainter)
}

// smooth noise 0 - 1
float value_noise(vec3 q) {
    ivec3 i = ivec3(floor(q));
    vec3 f = fract(q);
    f = f * f * (3.0 - 2.0 * f);
    float n[8];
    for (int k = 0; k < 8; k++) {
        ivec3 c = i + ivec3(k & 1, (k >> 1) & 1, k >> 2);
        n[k] = dot_hash(c.xy, c.z * 7 + 11).x;
    }
    return mix(mix(mix(n[0], n[1], f.x), mix(n[2], n[3], f.x), f.y),
               mix(mix(n[4], n[5], f.x), mix(n[6], n[7], f.x), f.y), f.z);
}

// how far along the direction gradient the clip's own pixel `at` is (0 - 1)
float along_gradient(vec2 at, int kind, float degrees_) {
    vec2 from_ = at - (grad_center - 0.5) * obj_px();
    float long_ = max(obj_px().x, obj_px().y) * max(grad_length, 0.001);
    if (kind == 2) return clamp(length(from_) / (long_ * 0.5), 0.0, 1.0);
    return clamp((turn_by(-degrees_) * from_).x / long_ + 0.5, 0.0, 1.0);
}

// how much the picture at the dot's centre (the clip's own pixel `at`) sizes it: 1 when no picture is read
float light_at(vec2 at) {
    if (by_light == 0) return 1.0;
    vec2 there = frame_uv(at / obj_px() + 0.5);
    vec4 c = vec4(0.0);
    if (by_light == 1) c = src(there);
    else {
#ifdef light_picture_PICTURE_
        c = light_picture_pick_(light_picture_where_(there), 0.0);
#else
        return 1.0;                                            // (no picture chosen yet: every dot as set)
#endif
    }
    float light = dot(unpremultiply(c).rgb, vec3(0.2126, 0.7152, 0.0722));
    if (light_invert) light = 1.0 - light;
    return mix(1.0, clamp(light, 0.0, 1.0) * step(0.001, c.a), light_amount);
}

// the size of the dot whose centre is at the clip's own pixel `at`, as a part of the set size
float size_at(vec2 at, ivec2 id) {
    float m = light_at(at);
    if (grad != 0) m *= mix(size_from, size_to, curve_ease(size_curve, along_gradient(at, grad, grad_angle)));
    if (noise_amount != 0.0)
        m *= 1.0 - noise_amount * (1.0 - value_noise(vec3(at / max(noise_size, 1.0), time * noise_speed)));
    if (random_size != 0.0) m *= 1.0 - random_size * dot_hash(id, 1).x;
    if (wave_amount != 0.0) {
        float d = length(at - (grad_center - 0.5) * obj_px()) / max(wave_length, 1.0);
        m *= 1.0 - wave_amount * (0.5 - 0.5 * cos(2.0 * PI * (d - time * wave_speed)));
    }
    return m;
}

// the dot of half size r at q from its centre, as this pixel has it (premultiplied)
vec4 dot_ink(vec2 q, float r, float aa, float turned, vec4 fore) {
#ifdef dot_picture_PICTURE_
    if (shape == 8) {
        if (r <= 0.0) return vec4(0.0);
        vec2 size_ = dot_picture_size_();                       // (the whole picture, its own colours, inside the dot's square)
        vec2 half_ = r * size_ / max(size_.x, size_.y);
        vec2 p = turn_by(-turned) * q / (2.0 * half_) + 0.5;
        float level = log2(max(max(size_.x, size_.y) * aa / (2.0 * r), 1.0));
        return dot_picture_pick_(p, level) * fore.a;
    }
#endif
    return premultiply(fore) * cover(q, r, aa, turned);
}

vec4 effect(vec2 uv) {
    // this pixel in the clip's own pixels, from its centre (the pattern goes where the clip goes)
    vec2 at = (obj_uv(uv) - 0.5) * obj_px();
    float aa = max(length(fwidth(at)) * 0.70710678, 0.001);
    float whole = angle + spin * time;
    vec2 moved = offset + turn_by(-whole) * (vec2(speed_x, speed_y) * time);   // (scrolls across the picture however the pattern is turned)
    vec2 p = turn_by(-whole) * at - moved;
    if (hard) p = (floor(p / max(pixel, 1.0)) + 0.5) * max(pixel, 1.0);

    // every layout is rows of dots, each row moved along from the one before
    vec2 cell = max(spacing, vec2(1.0));
    float shift = 0.0;
    if (arrange == 1) { cell.y *= 0.5; shift = 0.5; }
    else if (arrange == 2) { cell.y *= 0.8660254; shift = 0.5; }
    else if (arrange == 3) shift = brick_shift;

    float r = 0.5 * min(spacing.x, spacing.y) * size;
    // how far round to look: a dot may reach past its own cell
    float largest = r * (grad != 0 ? max(size_from, size_to) : 1.0);
    // how far a dot is moved from its place, in cells
    float stray = (arrange == 4 ? 0.4 : 0.0) + 0.5 * jitter_pos;
    ivec2 reach = ivec2(clamp(ceil((largest * 1.4143 + aa) / cell + stray), vec2(1.0), vec2(5.0)));
    int row0 = int(floor(p.y / cell.y));
    vec4 fore = dot_color, back = background;
    if (color_grad != 0) {
        float x = along_gradient(at, color_kind == 1 ? 2 : 1, color_angle);
        vec4 ramp = gradient_eval(color_ramp_p, color_ramp_c, color_ramp_n, x, 2, 0, 0);
        if (color_grad == 1) fore = ramp; else back = ramp;
    }
    vec4 ink = vec4(0.0);
    for (int j = -reach.y; j <= reach.y; j++) {
        int row = row0 + j;
        float along = fract(float(row) * shift) * cell.x;
        int col0 = int(floor((p.x - along) / cell.x));
        for (int i = -reach.x; i <= reach.x; i++) {
            vec2 centre = vec2((float(col0 + i) + 0.5) * cell.x + along, (float(row) + 0.5) * cell.y);
            ivec2 id = ivec2(col0 + i, row);
            vec4 chance = dot_hash(id, 0);
            centre += (chance.xy - 0.5) * cell * 2.0 * stray;
            vec2 q = p - centre;
            if (max(abs(q.x), abs(q.y)) > largest * 1.4143 + aa) continue;
            vec4 c = dot_ink(q, r * size_at(turn_by(whole) * (centre + moved), id), aa,
                             turn + (chance.z - 0.5) * 360.0 * jitter_turn, fore) * (1.0 - jitter_alpha * chance.w);
            ink = c + ink * (1.0 - c.a);
        }
    }

    vec4 drawn = ink + premultiply(back) * (1.0 - ink.a);
    vec4 under = src(uv);
    if (range == 0) return drawn * under.a;
    if (range == 1) return drawn * under.a + under * (1.0 - drawn.a);
    return drawn;
}
