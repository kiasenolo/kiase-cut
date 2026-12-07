# 屬性面板分類 (Inspector categories)

Today `Inspector._build` makes one long `QFormLayout`; sections are only `section()` title labels.
The mask panel (`Inspector(part="mask")`), the 效果 dock and the 遮罩 tab are separate and are not touched.

## What is built today (order, per selected thing)

Common head: align buttons (not filters) · 類型 / 開始 / 長度 (info rows).

| order | section / rows | builder | when |
|---|---|---|---|
| 1 | 文字: 內容, 變數, 字體, 對齊, 文字框, 框大小 | `_build` | text |
| 2 | 填充, 外框 (+線型, 位置), 陰影, 背景 | `_build` | text |
| 3 | 字號, 字距, 行距, 斜體 … | `_build` | text |
| 4 | 濾鏡 (強度) | `_build` | filter clip |
| 5 | 素材參數 (+family sections) | `_build_asset` | shape / particles / noise … |
| 6 | Audio Visualizer | `_build_viz` | viz clip |
| 7 | 元件參數 | `_build_params` | component clip |
| 8 | 畫面: 位置 縮放 旋轉 (3D z/rot) 錨點 中心點, 不透明度 | `_rows` | has transform |
| 9 | 錨點 9-grid, 翻轉, 父物件 | | |
| 10 | 立體 (3D object), 3D 陰影 | `_build_solid`, `_build_shade` | in a camera scene |
| 11 | 路徑跟隨 / 文字沿路徑 | `_build_path_follow` | |
| 12 | 圓角, 陰影 | `_build_corners`, `_build_shadow` | |
| 13 | 混合模式, 讀取時間 | `_build` | |
| 14 | 攝影機 / 相機 / 燈光 | `_build_camera`, `_build_light` | group, compound, camera, light |
| 15 | 畫布, 群組, 複合片段 (效果穿透) | | group / compound |
| 16 | 速度 (倍率, 目標長度, 保持音高, 曲線變速, 凍結幀) | `_build_time` | timed |
| 17 | 聲音: 音軌, 音量, 標準化 | `_build` | has volume |
| 18 | 關鍵幀: 曲線 (easing) | `_key_section` | always |

## Categories (5; only those with content for the selection show, a single one hides the row)

1. **參數** – what is specific to this clip: text content/font/layout/size/spacing, path text, 濾鏡 strength, 素材參數, Audio Visualizer, 元件參數, 攝影機 / 相機 / 燈光, 畫布, 群組, 複合片段.
2. **形變** – align buttons, 位置 / 縮放 / 旋轉 / 錨點 / 中心點 (incl. 3D Z, X/Y turns), 錨點 grid, 翻轉, 父物件, 路徑跟隨.
3. **外觀** – 不透明度, 混合模式, 讀取時間, 圓角, 陰影, 立體, 3D 陰影, text 填充 / 外框 / 陰影 / 背景.
4. **時間** – 速度, 目標長度, 保持音高, 曲線變速, 凍結幀.
5. **聲音** – 音軌, 音量, 標準化.

Always shown, outside the pages: the info rows (類型 / 開始 / 長度) and 關鍵幀 曲線 (it applies to every page).
Not categories: 效果 (own dock), 遮罩 (own panel).

## Per clip type

| type | categories |
|---|---|
| text | 參數 形變 外觀 |
| shape / path / particles (asset) | 參數 形變 外觀 |
| image | 形變 外觀 |
| video | 形變 外觀 時間 聲音 |
| audio (sound) | 時間 聲音 |
| compound / group | 參數 形變 外觀 時間 (聲音 when it has volume) |
| component clip | 參數 形變 外觀 … |
| filter clip | 參數 |
| 3D object | 形變 外觀 (立體 in 外觀) |
| camera / light object | 參數 形變 |
| Audio Visualizer | 參數 形變 外觀 |

The chosen category is remembered per clip *type* (and falls back to the first available).
Doesn't fit: 關鍵幀 曲線 (always visible), the info rows (always visible).

## Mechanism

`CatForm` replaces the `QFormLayout` handed to the builders. It has one page widget (with its own `QFormLayout`) per category;
`form.cat = "look"` switches where the following `addRow` goes, `setRowVisible(widget, on)` finds the page that holds the widget.
The builders keep their code, only gain `form.cat = …` lines. The tab row is shown above the pages; the active page is shown, the others hidden.
