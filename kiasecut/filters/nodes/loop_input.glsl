// @filter 迴圈輸入
// @category 迴圈
// @description 節點用：迴圈區域的輸入，和「迴圈輸出」成對，中間的節點做「次數」輪。每一輪：「輸入」是接進來的東西（圖像、路徑、數值、字串、列表都可以，每一輪都一樣），「上一次的輸出」是上一輪迴圈輸出拿到的結果（第一輪是空的），「第幾次」從 0 開始。迴圈輸出給的是最後一輪的結果；想把每一輪都留著，就在裡面把上一次的輸出和這一輪的疊起來
// @source 輸入
// @output element "輸入"
// @output prev "上一次的輸出"
// @output index "第幾次"
// @param count int 5 0 200 "次數"
// @socket out index int

// KiaseCut: a loop zone (Blender's Repeat Zone with the input kept apart from the state) for whatever is linked in. For pictures
// the zone is unrolled before the graph runs (nodegraph/zones.py), outlines and values go round on the CPU; on its own the node hands its picture on, says round 0 and has no previous result.
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return output_index == 0 ? src(uv) : output_index == 1 ? vec4(0.0) : vec4(vec3(0.0), 1.0);
}
