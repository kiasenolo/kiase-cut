// @filter My filter
// @category Custom
// @description This is the template: it darkens the picture and adds some color. The rules are in FORMAT.md in the same folder
// @param amount float 0.5 0 1 "Strength"
// @param tint color #ff8800 "Color"

// effect() is called once for every pixel. uv is a coordinate from 0 to 1, with (0,0) at the top left of the picture.
// src(uv) reads the picture as it was; what is returned is the new color (premultiplied alpha).
vec4 effect(vec2 uv) {
    vec4 c = src(uv);                          // premultiplied RGBA
    vec3 shade = mix(c.rgb, c.rgb * tint.rgb, amount);   // multiply by the color
    return vec4(shade * (1.0 - 0.3 * amount), c.a);
}
