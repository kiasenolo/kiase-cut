"""English of the main window: the menu bar, the toolbars, the layout tabs and the panels' titles.

As in the other files, a word another file already has is not repeated."""

TEXTS = {
    # -- the menu bar's titles (the letter after & opens the menu with Alt: the same as in Chinese) -------------
    "檔案(&F)": "&File",
    "編輯(&E)": "&Edit",
    "濾鏡(&T)": "Fil&ters",
    "工具(&O)": "T&ools",
    "視窗(&W)": "&Window",
    "檢視(&V)": "&View",
    "播放(&P)": "&Playback",
    "說明(&H)": "&Help",

    # -- File ------------------------------------------------------------------------------------------------
    "專案管理器…": "Project manager…",
    "新專案…": "New project…",
    "開啟專案…": "Open project…",
    "最近的專案": "Recent projects",
    "儲存專案": "Save project",
    "另存新檔…": "Save as…",
    "專案資訊…": "Project info…",
    "把目前畫面設為專案縮圖": "Use this frame as project thumbnail",
    "自己做縮圖": "Make a thumbnail",
    "開啟專案資料夾": "Open project folder",
    "整理素材到專案資料夾": "Collect media into project folder",
    "清除專案緩存…": "Clear project cache…",
    "設定…": "Settings…",
    "匯入剪映草稿…": "Import CapCut / Jianying draft…",
    "匯入素材…": "Import media…",
    "匯出影片…": "Export video…",
    "匯出目前畫面…": "Export current frame…",

    # -- Edit --------------------------------------------------------------------------------------------------
    "復原": "Undo",
    "重做": "Redo",
    "複製": "Copy",
    "剪下": "Cut",
    "用路徑／形狀當遮罩": "Use path / shape as mask",
    "路徑運算": "Path operations",
    "切換 BPM 對齊": "Toggle BPM alignment",
    "進階對齊編輯器…": "Advanced alignment editor…",
    "向左裁剪（刪掉播放頭之前）": "Trim start (delete before playhead)",
    "向右裁剪（刪掉播放頭之後）": "Trim end (delete after playhead)",
    "波紋向左裁剪（後面的片段補上）": "Ripple trim start (later clips move up)",
    "波紋向右裁剪（後面的片段補上）": "Ripple trim end (later clips move up)",
    "頭尾對齊拍子": "Snap ends to beats",
    "打亂順序": "Shuffle order",
    "反轉排序（上下顛倒）": "Reverse track order (upside down)",
    "波紋刪除（後面的片段補上空隙）": "Ripple delete (later clips close the gap)",
    "移到上面的軌道": "Move to track above",
    "移到下面的軌道": "Move to track below",
    "編輯遮罩（開／關）": "Edit mask (on / off)",
    "全選片段": "Select all clips",
    "取消選取": "Deselect",
    "新增文字": "Add text",
    "新增 Audio Visualizer": "Add audio visualizer",
    "清除空軌道": "Remove empty tracks",
    "建立群組": "Group",
    "解散群組": "Ungroup",
    "建立複合片段": "Make compound clip",
    "字體對應…": "Font replacement…",
    "重新掃描字體": "Rescan fonts",

    # -- Filters, Tools, Window --------------------------------------------------------------------------------------
    "新增濾鏡片段（在播放頭）": "Add filter clip (at playhead)",
    "新增自訂濾鏡檔…": "New custom filter file…",
    "檢查所有濾鏡": "Check all filters",
    "cubic-bezier 編輯器": "cubic-bezier editor",
    "調色盤": "Color palette",
    "批量裁切圖片": "Batch crop pictures",
    "window|佈局": "Layouts",
    "儲存目前佈局": "Save current layout",
    "另存為新佈局…": "Save as new layout…",
    "重設目前佈局": "Reset current layout",
    "開啟佈局資料夾": "Open layouts folder",
    "下一個佈局": "Next layout",
    "上一個佈局": "Previous layout",
    "關閉目前分頁": "Close current tab",
    "重設為檔案裡的排法": "Reset to the file's arrangement",
    "重設為預設排法": "Reset to default arrangement",
    "用目前的排法覆寫": "Overwrite with current arrangement",
    "重新命名…": "Rename…",
    "刪除…": "Delete…",
    "佈局：面板的排法（右鍵：重設、覆寫、重新命名、刪除）": "Layouts: how the panels are arranged (right-click: reset, overwrite, rename, delete)",
    "把目前的排法存成新佈局（存在 KiaseCut/preset/layout）": "Save this arrangement as a new layout (in KiaseCut/preset/layout)",
    "一般剪片": "Editing",
    "製圖": "Design",
    "剪輯": "Edit",

    # -- View, Playback, Help ----------------------------------------------------------------------------------------------
    "標尺": "Rulers",
    "格線": "Grid lines",
    "吸附到格線": "Snap to grid lines",
    "吸附到參考線": "Snap to guides",
    "格線間距…": "Grid spacing…",
    "清除所有參考線": "Clear all guides",
    "標記入點": "Mark in",
    "標記出點": "Mark out",
    "清除入出點": "Clear in / out",
    "新增時間線標記（選了軌道時：靜音）": "Add timeline marker (with tracks selected: mute)",
    "自動吸附": "Auto snapping",
    "跟隨播放頭": "Follow playhead",
    "設定 / 取消為參考軌道": "Set / unset as reference track",
    "隱藏 / 顯示軌道": "Hide / show track",
    "鎖定 / 解除鎖定軌道": "Lock / unlock track",
    "上一個剪輯點": "Previous cut",
    "下一個剪輯點": "Next cut",
    "後退一秒": "Back one second",
    "前進一秒": "Forward one second",
    "上一個關鍵幀": "Previous keyframe",
    "下一個關鍵幀": "Next keyframe",
    "時間軸放大": "Zoom timeline in",
    "時間軸縮小": "Zoom timeline out",
    "時間軸縮放至適合": "Zoom timeline to fit",
    "全螢幕預覽": "Fullscreen preview",
    "離開全螢幕（Esc）": "Leave fullscreen (Esc)",
    "返回上一層": "Up one level",
    "離線維基": "Offline Wiki",

    # -- the transport and the timeline's toolbar ---------------------------------------------------------------------------
    "播放 / 暫停（空白鍵）": "Play / pause (Space)",
    "全螢幕（F）": "Fullscreen (F)",
    "顯示 / 隱藏預覽上的外框和控制點（只看畫面）": "Show / hide outlines and handles on the preview (picture only)",
    "鋼筆工具（P，滑鼠在預覽上）：畫貝茲曲線路徑，變成一個可以改填色 / 外框的片段；雙擊路徑片段編輯節點":
        "Pen tool (P with the mouse over the preview): draws a Bezier path as a clip with fill and outline; "
        "double-click a path clip to edit its points",
    "3D 視角（只在開了攝影機的 3D 場景裡）：像 Blender 的 3D 視窗從外面看場景。中鍵環繞、Shift+中鍵平移、Ctrl+中鍵或滾輪推拉；小鍵盤 1 / 3 / 7 正面 / 右側 / 上方（Ctrl 反面），0 看攝影機，Home 看全部，小鍵盤 . 對準選取的片段":
        "3D view (only in a 3D scene with its camera on): look at the scene from outside, as in Blender's viewport. "
        "Middle drag orbits, Shift+middle pans, Ctrl+middle or the wheel dollies; numpad 1 / 3 / 7 front / right / "
        "top (Ctrl: the opposite), 0 the camera, Home everything, numpad . the selected clip",
    "顯示 / 隱藏畫布外的畫面（開：超出畫布的內容也畫出來，畫布外的部分壓暗；只影響預覽，不影響匯出）":
        "Show / hide what is outside the canvas (on: it is drawn too, dimmed; preview only, not the export)",
    "到開頭（Home）": "Go to start (Home)",
    "上一幀（←）": "Previous frame (←)",
    "下一幀（→）": "Next frame (→)",
    "到結尾（End）": "Go to end (End)",
    "播放速度：預覽播放得比原本慢或快（音高：旁邊的「保持音高」）。\n只影響預覽，不影響匯出。":
        "Playback speed: plays the preview slower or faster (pitch: Keep pitch beside it).\nPreview only, not the export.",
    "保持音高": "Keep pitch",
    "不是 1× 時，聲音保持原本的音高（開）\n或音高跟著速度變，像錄音帶（關）":
        "At speeds other than 1×, the sound keeps its pitch (on)\nor the pitch follows the speed, like tape (off)",
    "預覽音量：只影響預覽聽到的聲音，不影響匯出（匯出的音量看右邊的「輸出」）；按兩下回到 100%":
        "Preview volume: only what you hear in the preview, not the export (the export's level is the Output on the "
        "right). Double-click for 100%",
    "預覽音量": "Preview volume",
    "播放速度": "Playback speed",
    "播放設定": "Playback settings",
    "預覽的播放設定：預覽音量、播放速度（保持音高）。只影響預覽，不影響匯出。":
        "Playback settings of the preview: volume, speed (keep pitch). Preview only, not the export.",
    "預覽畫質：預覽畫面畫成專案解析度的幾分之幾。\n1× 是完整解析度，1/2×、1/4× 比較不吃力；自動依預覽視窗的大小。\n":
        "Preview quality: what fraction of the project's resolution the preview is drawn at.\n1× is full; 1/2× and "
        "1/4× are lighter; Auto goes by the preview's size.\n",
    "自動時，播放或拖曳中來不及畫的畫面先畫成一半大小，停下來再畫清楚。\n":
        "On Auto, frames that cannot be drawn in time while playing or dragging are drawn at half size, then sharp "
        "when you stop.\n",
    "只影響預覽，不影響匯出。": "Preview only, not the export.",
    " 返回上一層": " Up one level",
    "轉為靜態複合片段": "Make static compound",
    "裡面的東西全部從頭開始、長度一樣：變成靜態片段，像圖片一樣使用（只顯示第一幀，長度隨意），用圖層編輯":
        "Everything inside starts at the beginning with the same length: it becomes a static clip, used like a picture "
        "(only the first frame, any length) and edited as layers",
    "新增時間線": "New timeline",
    "復原（Ctrl+Z）": "Undo (Ctrl+Z)",
    "重做（Ctrl+Y）": "Redo (Ctrl+Y)",
    "在播放頭分割（Ctrl+B）": "Split at playhead (Ctrl+B)",
    "刪除（Delete）": "Delete (Delete)",
    "新增文字（Ctrl+T）": "Add text (Ctrl+T)",
    "播放": "Playback",
    "停在暫停處": "Stay where paused",
    "回到開始處": "Return to start",
    "按空白鍵停止播放時：停在當下的位置，或回到這次開始播放的位置":
        "When Space stops playback: stay there, or go back to where this playback began",
    "精度": "Precision",
    "跟專案": "Project",
    " 格/秒": " fps",
    "時間線每秒幾格（時基 BPM：每拍幾格，BPM 改了也維持）：播放頭、關鍵幀、分割、步進（←/→）的最小單位。\n只影響剪輯，不影響輸出：匯出照專案（或匯出設定）的幀率。":
        "Timeline frames per second (BPM time base: frames per beat, kept when BPM changes): the smallest step of the "
        "playhead, keyframes, splits and ←/→.\nEditing only: exports use the project's (or export settings') frame rate.",
    "時基": "Time base",
    "時間尺和播放時間怎麼數：時間（分:秒.格）或 BPM（小節.拍.格，含細分、拍號、偏移）。\n只是顯示，不會吸附。":
        "How the ruler and playback time count: time (min:sec.frame) or BPM (bar.beat.frame, with subdivision, time "
        "signature and offset).\nDisplay only; it does not snap.",
    "自動吸附（N）：移動、裁切時對齊播放頭和其他片段的邊緣": "Auto snapping (N): moving and trimming snap to the playhead and other clips' edges",
    "跟隨播放頭：播放時時間線連續捲動，播放頭停在畫面左邊約三成處。\n播放中拖動或左右捲動時間線會自動關掉":
        "Follow playhead: the timeline scrolls while playing, the playhead about a third from the left.\nDragging or "
        "scrolling the timeline while playing turns it off",
    "軌道高度": "Track height",
    "也可以在時間軸上 Alt+滾輪；拖曳軌道名稱下方的線調整單一軌道":
        "Or Alt+wheel over the timeline; drag the line under a track's name to size one track",
    "檔案 > 新專案…（或開啟最近的專案、匯入剪映草稿）": "File > New project… (or open a recent one, or import a draft)",

    # -- the panels (ui/docks.py) ------------------------------------------------------------------------------------------------
    "素材": "Media",
    "基礎物件": "Basic objects",
    "預覽": "Preview",
    "屬性": "Properties",
    "節拍": "Beats",
    "字幕": "Subtitles",
    "關鍵幀曲線": "Keyframe curves",
    "全局參數架": "Global parameters",
    # (shorter on the panels' tabs, where seven of them share the side of the window)
    "tab|屬性": "Props",
    "tab|效果": "FX",
    "tab|字幕": "Subs",
    "tab|關鍵幀曲線": "Curves",
    "tab|全局參數架": "Globals",
    "這個專案沒有複合片段": "This project has no compound clips",
    "選取的片段沒有效果可用": "The selected clip takes no effects",
    "選取的片段不能加遮罩": "The selected clip cannot be masked",
    "選取一個有聲音的片段": "Select a clip with sound",
    "選取文字片段": "Select a text clip",
    "選取一個片段": "Select a clip",
    "選取有節點效果的片段": "Select a clip with a node effect",
    "浮動視窗 / 放回主視窗（也可以雙擊標題）": "Float / dock back (or double-click the title)",
    "關閉（視窗選單可以再打開）": "Close (reopen from the Window menu)",
    "拖分頁：只拿出這一頁；拖分頁旁的空白：整組一起移動": "Drag a tab to take out one page; drag the space beside the tabs to move the group",
    "拖這裡移動整組（拖進主視窗：整組放回去）": "Drag here to move the group (into the main window to dock it back)",
    "新增分頁": "New tab",
    "新分頁": "New tab",
    "選擇要在此分頁開啟的時間線或複合片段": "Pick a timeline or compound to open in this tab",
    "關閉這個分頁": "Close this tab",
    "關閉分頁": "Close tab",
    "播放入出點區段": "Play in-to-out range",
    "時間軸縮放至整個專案": "Zoom timeline to whole project",
    "播放速度：{rate}×": "Playback speed: {rate}×",
    "請先設定入點或出點": "Set an in or out point first",
}
