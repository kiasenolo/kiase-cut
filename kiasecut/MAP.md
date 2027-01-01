# 程式地圖：要改什麼，先看哪裡

給 Claude（和人）用的捷徑。程式約 22 萬行，含測試 35 萬，**不要為了找路而整檔讀大檔**：從這裡找到檔名和函式名，`grep -n` 定位，只讀那一段。

- 每個模組開頭的說明都寫了它做什麼、資料長怎樣：`sed -n 1,40p 檔案` 通常就夠。
- 超過 2000 行的檔（`kiasecut/edit.py`、`kiasecut/ui/main_window.py`、`kiasecut/ui/preview.py`、`kiasecut/ui/timeline.py`、`kiasecut/render.py`、`kiasecut/ui/inspector.py`、`kiasecut/vector.py`、`kiasecut/nodegraph/graph.py`、`kiasecut/glrender.py`、`kiasecut/fx.py`、`kiasecut/ui/node_editor.py`、`kiasedesign/window.py`）一律先 `grep -n "def 名字"`。
- 找介面上的字：`grep -rn "中文字" kiasecut --include=*.py | grep -v "i18n\|wiki"`，找到的就是入口。
- 這份檔提到的檔名和函式名由 `tests/test_map.py` 檢查，改名時要一起改。

## 一格畫面、一聲是怎麼來的

```
專案（JSON dict，project.py）
  └ 每個改動：edit.py 的函式(level, 片段 id, …) ← Session.run（session.py，存復原）← MainWindow.apply
預覽：ui/player.py 的執行緒 → glrender.GLRenderer（沒有顯示卡：render.Renderer）→ ui/preview.py
匯出：ui/window_export.py → renderexport.export（同一個渲染器）
聲音：audiomix.Mixer → audiomix.mix_window；用了聲音效果時改走 soundgraph.py
影片檔：videoreader.Readers 開 ffmpeg 讀畫面；代理檔 proxies.py；聲音 build.sound_input
```

- MLT 預設不用，只有在設定裡勾回去（`mltlib.use`）才會：那時跳格和簡單專案的匯出走 `kiasecut/build.py` → `kiasecut/client.py` → `kiasecut/engine.py`（`renderexport.beyond_mlt`、`renderexport.uses_mlt`），**聲音也是 MLT 做的**（`kiasecut/build.py` 的 `audio`），改 `kiasecut/audiomix.py` 不會改到那條路。
- 時間一律是整數微秒；格 → 微秒是 `round(格 * 1000000 / fps)`，所以片段開頭可能比那一格晚不到 1 微秒，比較時要留餘地。
- 片段在 t 放到素材的哪裡：`project.source_time`。含速度、曲線變速、停格。
- 「時間線」也是複合片段（`fit`）。群組是 `canvas: "parent"` 的複合片段。走過一層裡的所有軌道（含群組）用 `project.all_tracks`，整個專案用 `project.all_clips`。

## 想改什麼 → 看哪裡

| 想改 | 核心 | 介面 | 測試 |
|---|---|---|---|
| 專案格式、存檔、版本升級 | `kiasecut/project.py`（`load`、`VERSION`） | `kiasecut/ui/window_project.py` | `tests/test_project_version.py` |
| 剪輯動作（切、修、搬、群組） | `kiasecut/edit.py` | `kiasecut/ui/timeline.py` | `tests/test_stress_undo.py` |
| 復原、選取、開哪一層 | `kiasecut/session.py`、`kiasecut/clipstore.py` | `kiasecut/ui/main_window.py` | `tests/test_session.py` |
| 關鍵幀、曲線 | `kiasecut/curves.py` | `kiasecut/ui/keysheet.py`、`kiasecut/ui/curve_editor.py`、`kiasecut/ui/window_keys.py` | `tests/test_curve_view.py` |
| 位置、縮放的把手 | `kiasecut/canvasgeo.py` | `kiasecut/ui/preview.py`、`kiasecut/ui/canvas.py` | `tests/test_drag_keys.py` |
| 右邊的屬性欄 | `kiasecut/numberinfo.py` | `kiasecut/ui/inspector.py` | |
| 視覺效果 | `kiasecut/fx.py`、`kiasecut/filters/` | `kiasecut/ui/effects_panel.py`、`kiasecut/ui/vfx_panel.py` | `tests/test_merge_effects.py` |
| 節點圖（資料） | `kiasecut/nodegraph/graph.py` | `kiasecut/ui/node_editor.py`、`kiasecut/ui/node_view.py`、`kiasecut/ui/node_items.py` | `tests/test_node_editor.py` |
| 節點圖（算圖、算數值） | `kiasecut/nodegraph/evaluate.py`、`kiasecut/nodegraph/values.py` | | `tests/test_graph_cache.py` |
| 路徑效果、路徑節點 | `kiasecut/vector.py`、`kiasecut/render.py`（`vector_layers`） | `kiasecut/ui/path_vfx.py` | `tests/test_path_effect.py`、`tests/test_path_vfx.py` |
| 形狀、內建素材 | `kiasecut/assets.py` | `kiasecut/ui/shapehandles.py`、`kiasecut/ui/assets_panel.py` | |
| 鋼筆、鉛筆 | | `kiasecut/ui/pentool.py`、`kiasecut/ui/pencil.py`、`kiasecut/ui/window_paths.py` | `tests/test_pen_tool.py` |
| 遮罩、去背 | `kiasecut/masks.py`、`kiasecut/matting.py` | `kiasecut/ui/window_masks.py` | `tests/test_matting.py` |
| 文字 | `kiasecut/textlayout.py`、`kiasecut/textanim.py`、`kiasecut/fonts.py` | `kiasecut/ui/window_text.py` | |
| 轉場 | `kiasecut/transitions.py` | `kiasecut/ui/window_transitions.py` | `tests/test_transitions_sound.py` |
| 混音、淡入淡出、音量 | `kiasecut/audiomix.py`；MLT 匯出是 `kiasecut/build.py` | `kiasecut/ui/audio_page.py` | `tests/test_sound_times.py` |
| 聲音效果、混音器 | `kiasecut/soundfx.py`、`kiasecut/soundgraph.py`、`kiasecut/soundedit.py` | `kiasecut/ui/audio_page.py` | `tests/test_soundgraph.py` |
| 自動化線 | `kiasecut/soundauto.py` | `kiasecut/ui/autolanes.py` | `tests/test_soundauto.py` |
| 讀影片、可變幀率、隔行 | `kiasecut/videoreader.py`、`kiasecut/framecount.py` | | `tests/test_same_frame.py` |
| 直拍、轉正 | `kiasecut/upright.py` | `kiasecut/ui/uprights.py` | `tests/test_upright.py` |
| 預覽快取（RAM、硬碟） | `kiasecut/framecache.py`、`kiasecut/framestore.py`、`kiasecut/stillspans.py` | `kiasecut/ui/player.py` | |
| 匯出、讀不到的檔 | `kiasecut/renderexport.py`、`kiasecut/formats.py`、`kiasecut/unread.py` | `kiasecut/ui/window_export.py`、`kiasecut/ui/export_dialog.py` | `tests/test_renderer_unread.py` |
| 跟別的軟體交換專案 | `kiasecut/interchange/` | `kiasecut/ui/window_project.py` | |
| 複合片段、元件、參數 | `kiasecut/components.py` | `kiasecut/ui/window_compounds.py`、`kiasecut/ui/params.py` | |
| 全局參數、表達式、LFO | `kiasecut/rack.py`、`kiasecut/expr.py`、`kiasecut/propexpr.py`、`kiasecut/lfo.py` | `kiasecut/ui/window_numbers.py` | |
| 自動排版 | `kiasecut/autolayout.py`、`kiasecut/layoutrun.py` | `kiasecut/ui/layout_control.py` | |
| 素材庫、Library | `kiasecut/library.py`、`kiasecut/userlib.py`、`kiasecut/librarymove.py` | `kiasecut/ui/window_media.py`、`kiasecut/ui/window_library.py` | |
| 面板怎麼排、每一頁看到什麼 | `kiasecut/layouts.py` | `kiasecut/ui/docks.py`、`kiasecut/ui/page_rules.py` | `tests/test_page_panels.py` |
| 設定視窗 | | `kiasecut/ui/settings_dialog.py`、`kiasecut/ui/habits.py` | |
| 快速鍵、滑鼠按鍵 | `kiasecut/shortcuts.py`、`kiasecut/mousemap.py` | `kiasecut/ui/shortcut_editor.py`、`kiasecut/ui/mousebind.py` | |
| 說明 Wiki | `kiasecut/wikidata.py`（中）、`kiasecut/wikidata_en.py`（英） | `kiasecut/ui/wiki_window.py` | `tests/test_wiki.py` |
| Android | `kiasecut/gles.py`、`packaging/android/` | `kiasecut/ui/touch.py`、`kiasecut/ui/softkeyboard.py` | `tests/test_gpusync_android.py` |
| KiaseDesign | `kiasedesign/`，畫布和渲染都用 `kiasecut/` 的 | `kiasedesign/window.py`，拖圖片進來、取代圖片是 `kiasedesign/imagedrop.py`，匯出檔案是 `kiasedesign/exporter.py` | `tests/test_kdesign_board_fx.py`、`tests/test_kdesign_image_drop.py` |
| KiaseLive（OBS） | `kiaselive/`，先看 `kiaselive/README.md` | | `tests/test_kiaselive.py` |

## 常做的事要動哪些檔

**新的內建效果**：`kiasecut/filters/名字.glsl`（格式看 `kiasecut/filters/FORMAT.md`）→ 英文在 `kiasecut/i18n_en_filters.py`。會動的畫面要看 `kiasecut/stillspans.py`；會搬動畫面位置的要看 `kiasecut/fxreach.py`。

**新的數值節點**：`kiasecut/nodegraph/valuenodes.py` → 選單 `kiasecut/nodemenu.py` → 英文 `kiasecut/i18n_en_nodes.py` → 說明 `kiasecut/wikidata.py`、`kiasecut/wikidata_en.py`、`kiasecut/i18n_en_help.py`。開新檔時在 `kiasecut/nodegraph/__init__.py` 匯入；會隨時間變的要看 `kiasecut/stillspans.py`。範本：`kiasecut/nodegraph/timenodes.py`。

**新的路徑節點**：`kiasecut/nodegraph/graph.py`（`VECOPS`）→ 怎麼算 `kiasecut/vector.py`、`kiasecut/render.py`（`_vector_layers`）→ 選單、英文同上 → 一句話說明在 `kiasecut/wiki.py` 和 `kiasecut/i18n_en_help.py`。

**新的視窗功能**：自己一個檔放 `kiasecut/ui/`，做成持有視窗參照的物件（照 `kiasecut/ui/track_control.py`），在 `kiasecut/ui/main_window.py` 只建立它和加選單。會自己開的視窗要在 `tests/test_dialog_flows.py` 的 `TESTED` 登記一個測試。

**新的快速鍵**：`kiasecut/shortcuts.py` 登記 id → 說明裡用 `{{key:id|K}}`。

**改了使用者看得到的字**：中文直接寫在程式裡並包 `tr()` → 英文放 `kiasecut/i18n_en_*.py` → `tests/test_i18n.py` 會抓漏。

**改了專案裡存的東西**：`kiasecut/project.py` 的 `VERSION` 加一，舊檔要照樣能開（`load`）；畫面或聲音會跟以前不同 → `kiasecut/olderlook.py`。

## 容易踩到的

- 預覽和匯出有兩個渲染器：`kiasecut/glrender.py`（顯示卡）繼承 `kiasecut/render.py`（CPU）。改其中一個的算法，另一個也要對，並用測試比對。
- 節點圖編輯中的「預覽」節點只有編輯時有效（`view["editing"]`），匯出只看「輸出」。
- 拖曳中的數值還不是專案的改動：`kiasecut/liveedit.py`、`kiasecut/ui/livesync.py`。拖曳要從拖之前的狀態算。
- 非模態視窗關掉後會被回收（`kiasecut/ui/closedwindows.py`），不要留著舊的參照。
- 背景執行緒做完時，專案可能已經換了或片段被刪了。

## 省額度的做法

1. 先看這份和 `CLAUDE.md`，用 `grep` 定位，只讀需要的函式。
2. 只跑表裡那一個測試：`QT_QPA_PLATFORM=offscreen timeout 290 python tools/run_tests.py tests/test_x.py`。整套交給 CI。
3. 一次只做一件事，做完 commit，開新的工作階段做下一件。
4. 看歷史比猜快：`git log --oneline -S"函式名" -- 檔案`、`git show --stat 某個做過類似功能的 commit`。
