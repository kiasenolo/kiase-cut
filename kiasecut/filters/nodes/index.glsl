// @filter 索引
// @category 輸入
// @description 節點用：照 Blender 的「索引」節點（Index）：在逐項區域裡是第幾項／第幾份、在重複區域裡是第幾次（從 0 開始），「總數」是一共幾項／幾次。放在區域裡任何地方都可以，不用從區域的輸入拉線；區域外面是 0
// @output index "索引"
// @output total "總數"
// @param at int 0 0 2147483647 "目前"
// @param count int 0 0 2147483647 "總共"
// @show at at == -1
// @show count count == -1
// @socket out index int
// @socket out total int

// KiaseCut: Blender's Index node for zones. nodegraph/zones.py sets "at" / "count" on every copy of it when a zone is unrolled
// (the path nodes read it in render.number_of); they never show on the node.
// SPDX-License-Identifier: GPL-3.0-or-later

vec4 effect(vec2 uv) {
    return vec4(vec3(float(output_index == 0 ? at : count)), 1.0);
}
