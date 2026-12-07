# 節點編輯器批次 (#03), 2026-12-07

Sessions run one at a time (all touch `kiasecut/ui/node_editor.py` / `kiasecut/nodegraph.py`). One commit per feature, tests with `timeout`, translations (`python tools/i18n_check.py`) and wiki updated each time. Ask the user in 繁體中文.

| # | Session | Goal | Main files | Hand-off |
|---|---------|------|-----------|----------|
| 1 | 小修正 | (a) dragging a link off its old socket to another leaves the old link: it must move, not copy; (b) a 選單 (menu) node/parameter gets a default option when created | `ui/node_editor.py` (link drag in `mousePressEvent`/`mouseReleaseEvent`), `nodegraph.py` | tests in `tests/test_node_editor.py` |
| 2 | 常值 Menu / Curve | Constant nodes 選單 and 曲線 next to the float/int/colour constants; the Menu's items are taken from the first socket it is linked into (and stay defined by it) | `nodegraph.py`, `ui/node_editor.py` (`KINDS`, ~l.2209), `nodemenu.py` | defines how a constant adopts a menu's items; session 5 reuses nothing from it |
| 3 | 節點右鍵與重新命名 | Right-click on a node = node menu (delete, duplicate, rename, group, mute ...; for a VFX Node group later: 設為獨立); right-click on empty = the add menu as now; F2 / double-click label renames a node inline | `ui/node_editor.py`, `nodemenu.py` | leave a hook for session 5's 設為獨立 entry |
| 4 | 節點編輯器分頁 + VFX Node 列表 | Tabs in the node editor like the timeline's (one per open VFX Node / node effect, X to close); rename a whole VFX Node in the editor; in the add-VFX menu 「新增 VFX」 first, then existing VFX Nodes below; the VFX Node list (`ui/vfxnodes.py`) gets folders | `ui/node_editor.py`, `ui/vfxnodes.py`, `project.py` (`vfx_nodes`), `edit.py` (`new_vfx_node` ...) | folders stored in the project; tab state like `open_tls` in `main_window.py` |
| 5 | VFX Node = 群組 (Blender ID datablock) | Unify: Ctrl+G group becomes a VFX Node (one data-block, a tree with an ID in `proj["vfx_nodes"]`; the group node holds only the ID). Copying the group shares the same ID; right-click 設為獨立 = deep copy with a new ID (Blender's Single-user). Enter = edit the VFX Node, shared by every user. Old projects convert on load | `nodegraph.py` (`flatten`, group storage), `project.py` (`_share_vfx`, `sync_vfx`), `edit.py`, `ui/node_editor.py` | biggest; design first (write to `design/`), convert old per-effect groups; library save/load of VFX Nodes keeps working |

# 優先度低、排最後 (#04) — 還沒開工

Run only after #01–#03 are done. Order matters: 1 before 3.

| # | 項目 | 內容 | 前提 / 備註 |
|---|------|------|------------|
| 1 | 設定界面大改 | 左側分類、右側選項（現在 `ui/settings_dialog.py` 是一頁表單）；可以建議新的設定，但要先跟使用者確認再做 | 其他三項的基礎 |
| 2 | 主題編輯器 | 改整個 KiaseCut 的配色；儲存自己的主題、複製、匯出（也應匯入） | 配色現在散在 `look/` 的 CSS 與各面板的寫死色碼，先盤點 |
| 3 | 快速鍵編輯器 | 照抄 Premiere 的邏輯；可存自己的預設、匯出 | 需要設定界面（1）；快速鍵現在寫在 `main_window.py` 的 `add(m, N_(...), "Key", fn)` 與 `ui/menukeys.py` |
| 4 | 「系統」分類 | 選顯卡、開／關 GPU 加速；朋友回報 KiaseCut 沒用到他的顯卡 | 先查 GPU 選擇的程式（`gpu.py`、`sharedgl.py`、NVIDIA vs Intel 的修正記錄），釐清朋友的情況（Windows? 筆電雙顯卡?）再設計 |
| 5 | 屬性面板分類 | 屬性面板上方加小分類標籤（參數、形變…）；素材有特殊屬性時比較好處理 | `ui/inspector.py`，與設定無關，可獨立做 |
