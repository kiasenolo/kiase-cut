# KiaseDesign 骨架：撞牆清單

這是一個**實驗**，不是產品。用 KiaseCut 現有的 UI kit 拼出一個只有外殼的 KiaseDesign（像 Lunacy 的向量設計程式），
看看 kit 一離開 KiaseCut 會在哪裡壞掉。這份清單就是之後從 `kiasecut/ui/main_window.py`（約 10k 行）抽出
「editing session（編輯階段）」和「canvas interaction（畫布互動）」兩層時的計畫依據。

```bash
python -m kiasedesign
```

```bash
QT_QPA_PLATFORM=offscreen python -m kiasedesign --shot kiasedesign/shots
```

## 骨架有什麼

| 檔案 | 內容 |
|---|---|
| `document.py` | 寫死的小文件：一個 KiaseCut 專案，裡面一個靜態複合片段當「畫板」，有背景、矩形、橢圓、文字、群組（星形＋徽章，星形帶一個節點效果）、路徑運算群組（方形減圓）。全部用 core 的 `edit.*` / `assets.*` / `library.*` 建立。 |
| `session.py` | 最小的 editing session：文件、`edit.History`（undo / redo）、選取、拖曳中的暫時數值。**全部是從 `main_window.py` 改寫來的**（見牆 1、2、3）。 |
| `canvas.py` | 把 KiaseCut 的 `Preview` 當靜態畫布用：自己用 CPU renderer 畫圖推給它，把它的訊號轉成編輯（見牆 3）。 |
| `window.py` | Lunacy 版面：上方工具列、左邊圖層、中間畫布、右邊屬性；節點編輯器預設是浮動視窗，拖回主視窗可以停靠。全部是 KiaseCut 的 dock（`ui/docks.py` + 自己的 `Spec`）。 |
| `app.py` | 啟動 QApplication + KiaseCut 的外觀（見牆 8）。 |
| `shots.py`、`shots/` | 離屏截圖：預設版面、節點編輯器浮動、節點編輯器停靠回去。 |

選取在畫布 / 圖層 / 屬性三者之間同步、移動可以 undo / redo、屬性面板改數值、路徑運算、矩形 / 橢圓工具、鋼筆、加文字、
節點編輯器顯示選取物件的節點圖都能用（`tests/test_kiasedesign_skeleton.py`）。沒有檔案格式、不能存檔。

---

## 牆（依重要性排序）

每一面牆：**試了什麼** → **壞在哪**（KiaseCut 才有的假設）→ **骨架怎麼繞過** → **正確的修法在哪一層**
（core、UI kit、editing session、canvas interaction）。

### 1. 選取狀態住在「時間軸」這個元件裡　【editing session】

- **試了什麼**：畫布點一個形狀，圖層面板和屬性面板跟著選到它。
- **壞在哪**：KiaseCut 沒有獨立的選取模型。選取是 `Timeline` 元件自己的屬性（`timeline.selected_id`、`selected_ids`、
  `set_selection()`、`select()`、`selected_clips_primary_first()`）。`Preview.selectionPicked` 和 `LayerPanel.selectionPicked`
  都是由 MainWindow 轉給 `self.timeline.set_selection(...)`，再由 `refresh_inspector()` 從 timeline 讀回來發給 preview、
  inspector、layers。編輯後清掉已經不存在的片段（`after_edit()`）也是問 timeline（`level_clips()`、`locked_ids()`）。
  KiaseDesign 沒有時間軸 → 沒有選取。
- **骨架怎麼繞過**：`session.py` 的 `DesignSession.select / selected_clips / _prune` 重寫一份，三個面板都看它。
  「群組裡的物件被選到時，圖層列表把群組打開」（KiaseCut 的 `pick_in_group` 是打開**時間軸**的群組）也在
  `window.refresh()` 重寫。
- **正確修法**：editing session 層放一個只用 QtCore 的 `Selection`（ids、primary、打開的群組、鎖定過濾），
  Timeline、LayerPanel、Preview、Inspector 都只是它的 view。這是所有牆裡最根本的一面：其他面板的 glue 幾乎都繞著它。

### 2. 「做一次編輯」的流程全在 MainWindow　【editing session】

- **試了什麼**：移動、改數值、群組、路徑運算都要能 undo。
- **壞在哪**：`edit.History`（core）本身可以直接用，**但**「編輯 → 靜態複合片段要 `flatten_static` → 失敗時狀態列訊息 →
  重新整理每個 view → 選取保持有效」這條路是 `MainWindow.apply / apply_root / _do / after_edit`；「現在打開的是哪一層」
  是 `path_ids` / `container()` / `view()` / `editing_static()`。這些全部綁在 window 物件上，不能單獨拿來用。
- **骨架怎麼繞過**：`DesignSession.apply / apply_root / undo / redo / view / level` 抄了需要的部分（約 60 行）。
  `view()` 是 `MainWindow.view()` 對「打開一個複合片段」那一支的複製。
- **正確修法**：editing session 層的 `Session(root, path)`：`apply()`、`undo()`、`redo()`、`container()`、`view()`、`changed`
  訊號。MainWindow 改成委派給它。KiaseCut 和 KiaseDesign 共用同一份。

### 3. Preview 自己不畫圖：要有 Player / worker 和 MainWindow.snapshot　【canvas interaction + editing session】

- **試了什麼**：把 `ui/preview.py` 的 `Preview` 當靜態畫布，不要時間軸、不要播放頭。
- **壞在哪**：
  - `Preview` 只負責「顯示一張圖 + 畫控制點 + 發訊號」；圖是 KiaseCut 的 `Player`（`ui/player.py`）的背景執行緒從
    `MainWindow.snapshot()` 畫出來再 `show_image()` / `show_texture()` 推過來的。沒有 player 就是黑的。
  - 圖要帶 `"margin"` 文字（畫布外面畫了多少），要跟著 `renderWidth` / `regionChanged` 重畫，這些約定只寫在 player 裡。
  - 拖曳中的數值（`paramsLive` / `movesLive`）要先套進畫面：KiaseCut 是 `MainWindow.sync.holds`（`livesync.py`）在
    `snapshot()` 時套上去。沒有它，拖曳時物件不會跟著動，放開才跳過去。
  - GPU 路徑要 player 的 GL context；`gpu.enabled` 是全域開關。
- **骨架怎麼繞過**：`canvas.py` 同步用 `render.Renderer`（CPU）照 `renderWidth` 的大小畫，自己加 margin；
  拖曳中的數值由 `DesignSession.shown_view()` 深拷貝畫板再套上去。畫的時候暫時把 `gpu.enabled` 關掉。
- **正確修法**：canvas interaction 層定義「畫面來源」介面（`FrameSource`：要畫什麼、多大、要不要 margin / region），
  KiaseCut 給 player 版、KiaseDesign 給同步靜態版，Preview 只認這個介面。拖曳中的暫時數值（holds）搬到 editing session
  （不碰 widget），snapshot 也是 session 的方法。

### 4. 屬性面板處處假設有時間　【UI kit】

- **試了什麼**：用 `ui/inspector.py` 的 `Inspector` 顯示選取的形狀。
- **能用的**：`show_clips()` 建出表單，「素材參數」（寬高、角數、填色、外框…）改了會發 `paramEdited`，接上
  `edit.set_param` 就能 undo。對齊按鈕（`alignRequested`）接 `Preview.align_moves()` 也能用。
- **壞在哪**（KiaseCut 才有的）：
  - 最上面固定有「開始 00:00.00」「長度 0.03 秒」（靜態複合片段的圖層只有一格長，見牆 6）。
  - 每一列都有 ◆ 關鍵幀按鈕，還有「關鍵幀 / 曲線」區段；KiaseDesign 是靜態的，按 ◆ 沒有東西接（`keyToggled` 沒接）。
  - 什麼都沒選時寫「在時間軸上選一個片段」。形狀的「類型」顯示「圖片」（形狀在模型裡就是圖片片段，見牆 5）。
  - `show_clips(clips, t_us, fps, times)` 一定要播放頭時間和 fps。
  - 狀態放在類別上（`use_categories`、`folded_sections`、`pk`、`pivot_units`、`scene_check`）：兩個 app 會共用同一份。
  - 56 個訊號；KiaseCut 的 MainWindow 每個都有一段處理（`on_param_edited` 還有批量、中心點換算、`take_commit`…）。骨架只接了 3 個。
- **骨架怎麼繞過**：照原樣顯示（截圖裡看得到這些列）；`paramEdited` / `textEdited` / `alignRequested` 用簡化版接上。
- **正確修法**：UI kit 的 Inspector 要有「設定檔」（例如 `Inspector(features={"time": False, "keys": False})`），表單的區段改成
  可以選的清單；提示文字由 app 給。數值變更的 glue（批量、中心點換算）搬到 editing session，讓 56 個訊號不用每個 app 各接一次。

### 5. 形狀是「圖片檔」，建立形狀的步驟在 MainWindow　【core】

- **試了什麼**：在文件裡、用矩形 / 橢圓工具、用鋼筆建立形狀。
- **壞在哪**：內建形狀 = 一個 image 片段 + `assets.store()` 寫到**專案資料夾** `Media/.內建素材` 的 SVG 檔 + MainWindow 事後補上
  `c["asset"] = params` + 把畫布像素換成 transform 單位（`on_shape_drawn`、`place_asset`、`new_asset`、`store_asset`、
  `add_path_clips`）。KiaseDesign 沒有專案資料夾。單位也不一致：形狀尺寸是畫布 px，文字大小是畫面高度的百分比，
  素材顏色是 `#rrggbb` 字串、文字顏色是 `[r, g, b]` 0–1。
- **骨架怎麼繞過**：SVG 寫到暫存資料夾（`document._media_dir()`）；三處建立形狀的 glue（`document._shape`、`window.add_shape`、
  `window.on_pen_finished`）都是抄 MainWindow 的。
- **正確修法**：core 加 `edit.add_shape(level, params, rect=None)` / `edit.add_path(level, parts, color)`：不需要檔案就能建立
  （renderer 本來就是照 `asset` 參數畫的，測試裡用 `/none.svg` 也畫得出來），SVG 只在匯出時才產生。單位在 core 統一。

### 6. 靜態 = 只有 t=0 那一格：沒辦法「凍結在選定的影格」　【core】

- **試了什麼**：KiaseDesign 是靜態的，會隨時間變的效果要停在使用者選的影格。
- **壞在哪**：`edit.flatten_static()` 把靜態複合片段裡每個圖層都設成從 0 開始、長一格。實測：畫第 0 格有 28800 個亮的像素，
  第 1 格、第 30 格都是 0（全黑）。所以「選定的影格」只能是 0；屬性面板的「長度 0.03 秒」也是這個原因。
- **骨架怎麼繞過**：`DesignSession.frame_us` 固定 0，註解寫明。
- **正確修法**：core 給靜態層級一個「設計時間」（例如 `compound["still_at_us"]`），renderer 用它當每個圖層的片段內時間，
  圖層的時間範圍仍然只有一格。KiaseCut 已有的每片段「凍結幀」（`Inspector.freezeChosen`）可以參考，但要變成整份文件的設定。

### 7. 工具列和工具的邏輯綁死 MainWindow　【canvas interaction】

- **試了什麼**：重用 `ui/toolstrip.py` 的 `ToolStrip` 當上方工具列。
- **壞在哪**：`ToolStrip(win)` 直接讀 `win.pen_btn`、`win.guides_btn`、`win.overflow_btn`、`win.mask_panel`、`win.do_text`、
  `win.toggle_mask_edit`、`win.settings()`、`win.preview`。工具本身的邏輯也在 MainWindow：`select_tool`、`toggle_pen`
  （結束鋼筆時要不要保留路徑）、`on_shape_drawn`、`on_pen_finished`、`path_boolean`。
- **骨架怎麼繞過**：自己寫 `window.ToolBar`（選取、畫板、矩形、橢圓、鋼筆、文字、四種路徑運算），直接呼叫 Preview 的
  `shape_begin` / `pen_begin` / `_pen_finish`；`path_boolean` 抄成 `window.boolean`。「畫板」按鈕只顯示說明（見牆 10）。
- **正確修法**：canvas interaction 層的 `Tools` 物件（目前工具、開始 / 結束、工具的結果變成 session 的編輯），
  ToolStrip 和 KiaseDesign 的工具列都綁它，不綁 window。

### 8. 啟動流程和設定都是 KiaseCut 的　【UI kit】

- **試了什麼**：在 KiaseCut 之外開一個有同樣外觀的 QApplication。
- **壞在哪**：
  - 啟動要做的事（`look.apply`、`symbolfont / middledrag / fontkeep / escapekey ... .install()`、介面語言、縮放）寫在
    `main_window.run()` 裡，沒有函式可以叫；語言和縮放是從 KiaseCut 的設定讀（`ui_language()`、`ui_scale()`）。
  - 設定的組織 / 程式名稱寫死成 `QSettings("KiaseCut", "KiaseCut")`：`preview._gl_wanted()`（`preview_gl`，**import 時**就決定
    Preview 的基底類別）、`node_editor`（`node_param_panel`）。快速鍵用的是 KiaseCut 的登錄表（Preview 的 V / P 是
    `shortcuts.matches("preview.select")`…），和 app 自己的鍵會撞。`habits.state` 是全域的，要 MainWindow 去 `load()`。
  - 結果：KiaseDesign 會讀寫 KiaseCut 的設定。
- **骨架怎麼繞過**：`app.py` 抄了需要的那幾行；設定沒動（共用 KiaseCut 的）；把 Preview 的 `selectToolRequested` 接到自己的工具。
- **正確修法**：UI kit 給 `kiasecut.ui.boot(app, settings)`；設定物件由 app 傳入（或用 `QCoreApplication` 的組織 / 程式名稱 +
  `QSettings()`），鍵依 app 分開；快速鍵登錄表可以由 app 註冊自己的指令。

### 9. Dock 系統：幾乎可以直接用，只有幾個小縫　【UI kit】

- **試了什麼**：用 `ui/docks.py` 的 `Panels` 加自己的 `Spec` 排出 Lunacy 版面；節點編輯器預設浮動，可以拖回去停靠。
- **能用的**：`Spec` 本來就不只 KiaseCut 主視窗在用（「聲音」頁有自己的 `AUDIO`），所以自己的面板名、標題、家族、排列都能給；浮動、停靠回去、
  分頁、關閉都正常（測試有驗）。這是重用得最乾淨的一塊。
- **小縫**：
  - `Spec.arrange(ident)` 只能回傳 `(root, closed)`，沒辦法說「這個面板預設浮動」→ 骨架在 `arrange()` 之後再 `float_dock()`，
    自己設浮動視窗的位置。
  - 視窗關掉時 Qt 拆 Dock，`visibilityChanged` 的 lambda 還會打到已經刪掉的 `Panels`：`RuntimeError: Signal source has been
    deleted`。→ 骨架在 `shutdown()` 先把 `panels.restoring` 設成 True。
  - 停靠回去時出現 `QStackedWidget::setCurrentWidget: widget ... not contained in stack` 警告（不影響功能）。
  - 工具列要「橫躺 / 直立」靠的是 duck typing（widget 有沒有 `set_lying`），沒寫在文件裡。
- **正確修法**：UI kit：`arrange` 回傳一個 `Layout`（含 floats 與位置）；`Panels` 在 `destroyed` 時斷開 Dock 的訊號；
  工具列的介面寫進 `Spec.bars` 的說明。

### 10. 模型裡沒有「畫板 / 頁面」　【core + canvas interaction】

- **試了什麼**：畫板（Frame）工具；Lunacy 一頁上有很多畫板，畫布是無限的。
- **壞在哪**：KiaseCut 的模型裡，一張圖 = 一個靜態複合片段，它的寬高就是「畫板」。`Preview.set_scene()` 一次只顯示一個層級，
  而且縮放以「整個畫布剛好放進視窗」為 1。沒有「一頁上放好幾個複合片段」的東西，也沒有圖層裡的「框架」物件
  （最接近的是群組的「畫布：自己的大小」）。
- **骨架怎麼繞過**：只有一個畫板；「畫板」按鈕顯示說明。
- **正確修法**：core 加「頁面」：多個畫板（複合片段）放在頁面座標上；canvas interaction 讓 Preview 能顯示整頁（多個層級）並在
  畫板之間切換編輯目標。

### 11. 節點編輯器：元件可以用，但 62 段 glue 在 MainWindow　【editing session】

- **試了什麼**：浮動的節點編輯器顯示選取物件的節點效果，可以編輯。
- **能用的**：`NodeEditor.show_clip()` 直接能用，圖畫得出來，浮動 / 停靠都正常。
- **壞在哪**：它有 69 個訊號，MainWindow 接了 62 個，而且處理裡有邏輯：`node_clip()`（哪個片段的圖）、`fx_each`（批量）、
  新增節點後 `carry()`、VFX data-block、`set_media` / `set_sounds`（要素材庫）、節點縮圖要 player 送 `thumbs`。
  「全螢幕」按鈕只發 `fullscreenRequested` 給 window。
- **骨架怎麼繞過**：只接了 6 個（移動、連接、斷開、刪除、新增、改參數）。
- **正確修法**：editing session 層放一個 `NodeGraphController(session)`，把編輯器的訊號變成 `edit.*` 呼叫，兩個 app 共用。

### 12. 圖層面板：重用得不錯，但 hook 和動作在外面　【UI kit + editing session】

- **能用的**：`LayerPanel.set_layers(level, selected, primary)` 加上它的訊號就是一個完整的圖層列表（群組展開、眼睛、鎖、拖曳排序、
  右鍵選單裡的路徑運算）。
- **壞在哪**：
  - 縮圖是 hook：`lp.thumb = MainWindow.layer_thumb`（有快取、背景執行緒、GPU 鎖）。沒接就是空白。
  - 25 個訊號的處理（`layer_action`、`restack_layers`、`move_into_group`、`layer_drop`、參數綁定…）都在 MainWindow。
  - 「不用時間軸」做不到：`layers.py` import 了 `ui/timeline.py`（`FX_MIME`、`MEDIA_MIME`、`group_menu`）。
    Preview 也 import `timeline.timecode`。時間軸**元件**不用建，但**模組**一定會載入。
  - 面板沒內容時的提示寫「開啟靜態片段（一張圖片）才有圖層」。
- **骨架怎麼繞過**：同步版的縮圖（`window.layer_thumb`）；抄了上移 / 下移 / 群組 / 刪除 / 路徑運算 / 文字。
- **正確修法**：UI kit：MIME 常數和 `group_menu` 搬出 `timeline.py`；縮圖服務放 canvas interaction。editing session：
  圖層操作（排序、上下移、移入群組）變成 session 的方法。

### 13. Preview 其他的 KiaseCut 習慣（小）　【canvas interaction】

- 右鍵（`contextRequested`）只發訊號，選單是 window 的 → 骨架沒有右鍵選單。
- `accept_media` 由 window 設（KiaseCut 在 `_update_layers` 裡設）。
- 文字在畫布上直接打字（`textEdited`）接得起來；但 KiaseCut 版本還會 `keep_aligned_edge`、批量，骨架沒抄。
- 「預覽更新已停用（CapsLock）」、3D 視角、遮罩模式都還在 Preview 裡，靜態設計 app 用不到但會一起載入。

---

## 直接重用、沒有撞牆的

- **core**：`edit.History`（undo / redo）、`edit.make_group`、`set_group_boolean`、`set_param`、`pivot_value`、`set_layer_order`、
  `set_track_flag`、`delete_many`、`add_text`、`add_effect`、節點圖的 `edit.*`、`assets.make / store / item / path_params`、
  `library.place_item`、`render.Renderer`（不開視窗也能畫）。
- **UI kit**：`look.apply` + `theme`（整個外觀一行搞定）、`docks.Panels` / `Spec` / `dockmodel`（見牆 9）、
  `LayerPanel.set_layers`、`Inspector.show_clips` 和素材參數的編輯、`Preview` 的選取 / 控制點 / 拖曳 / 對齊 / 形狀工具 / 鋼筆
  （全部用訊號講話）、`NodeEditor.show_clip`、`icons.icon`、`pentool.OPS`、`i18n.tr`。
- 沒有建立、也不需要：`MainWindow`、`Timeline` 元件、`Player`。

## 抄了 / 重寫了 main_window.py 的哪些 glue

| 骨架裡 | 對應 main_window.py | 牆 |
|---|---|---|
| `DesignSession.select / selected_clips / _prune` | `timeline.set_selection`、`refresh_inspector`、`after_edit` | 1 |
| `DesignSession.apply / apply_root / undo / redo` | `apply`、`apply_root`、`_do`、`after_edit`、`undo`、`redo` | 2 |
| `DesignSession.view / level` | `view`、`container` | 2 |
| `DesignSession.set_live / shown_view` | `sync.holds`（livesync）、`snapshot` | 3 |
| `Canvas.redraw` | `Player` / worker 的畫圖、`set_render_width` | 3 |
| `Canvas.on_params / on_moves` | `on_preview_params`、`on_preview_moves`（去掉 parenting / 批量 / take_commit） | 3 |
| `window.on_param_edited`、`textEdited` | `on_param_edited`、`on_text_edited` | 4 |
| `document._shape`、`window.add_shape`、`on_pen_finished` | `on_shape_drawn`、`place_asset`、`new_asset`、`store_asset`、`add_path_clips` | 5 |
| `window.ToolBar`、`use_tool`、`boolean` | `ToolStrip`、`select_tool`、`toggle_pen`、`path_boolean` | 7 |
| `app.make_app` | `run`、`ui_language` | 8 |
| `window.shutdown`、`_place_floats` | （KiaseCut 沒有，Dock 的縫） | 9 |
| `window.node_edit` + 6 個連線 | `node_clip`、`on_node_*`、`fx_each` | 11 |
| `window.layer_thumb`、`layer_action`、`restack`、群組展開 | `layer_thumb`、`layer_action`、`restack_layers`、`pick_in_group` | 12 |
| `window.refresh` | `refresh_inspector`、`_update_layers` | 1、4、12 |

## 抽取計畫（從這份清單推出來的）

1. **editing session 層**（只用 QtCore，可以放 core）：`Session`（文件、打開的層級、`apply` / undo / redo、`changed`）、`Selection`、
   拖曳中的暫時數值（holds）、`snapshot`、圖層操作、`NodeGraphController`、批量 / 中心點換算的數值寫入。→ 牆 1、2、3、4、11、12。
2. **core 補洞**：`edit.add_shape` / `add_path` 不需要檔案、單位統一、靜態層級的「設計時間」、頁面與多畫板。→ 牆 5、6、10。
3. **canvas interaction 層**（UI）：`FrameSource`（player 版 / 同步靜態版）、`Tools`、縮圖服務、Preview 的右鍵選單與快速鍵由 app 提供。→ 牆 3、7、12、13。
4. **UI kit 小修**：`ui.boot()`、設定由 app 傳入、Inspector 設定檔（不要時間 / 關鍵幀）、`Spec.arrange` 可描述浮動、`Panels` 拆除時斷訊號、
   MIME 常數搬出 timeline。→ 牆 4、8、9、12。
