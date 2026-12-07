# 主題編輯器 / Theme editor — design

## Audit (2026-12-07)

* The look is `kiasecut/ui/look.py`: `STYLE` (a template with `@ARROW @FRAME @BAR @ACCENT @DIM @SASH` markers),
  `COLOURS`/`DISABLED` (the QPalette, KDE's values), `ACCENT` (the system accent, read in `apply()`),
  `FRAME`, `BAR`. `apply(app, sheet=False)` sets style + palette early, `finish()` puts the style sheet on the
  app after the main window is built (startup: -0.5 s; **must stay that way**).
* ~520 `#rrggbb` literals in `kiasecut/ui/*.py` (timeline 85 lines, preview 96, node_editor 65, ...). Most are module
  constants read **at paint time** (`ROW_BG`, `CANVAS`, `NODE_BODY`, `SURROUND` ...) or literals inside `paintEvent`.
* Widgets with a per-state `setStyleSheet` (`look.set_sheet`: lfo blue, sound red/green, expression orange,
  colour buttons) use status colours.

## Approach

`kiasecut/theme.py` owns the roles and the active theme. Three consumers:

1. **Style sheet + palette**: `look.STYLE` literals become `@role` markers, filled from the active theme. The default
   theme must reproduce today's text byte for byte (golden test).
2. **Module constants** of painted widgets (`timeline.ROW_BG`, `node_editor.CANVAS` ...): `theme.apply()` re-assigns
   them (a table `module.NAME -> role`), then repaints. Because they are read when painting, this is live.
3. **Literals in paintEvent**: replaced by `theme.color("role")` (a dict lookup; cheap) where the colour is one of
   the roles below; all others stay.

## Roles (names: Chinese / English; default = today's value)

背景 Surfaces
| id | name | default | used for |
|---|---|---|---|
| window | 視窗底 Window | #050505 | QMainWindow, behind panels |
| panel | 面板 Panel | #111111 | QWidget/dialog/list background, sliders' text bg |
| panel_alt | 面板交替 Panel alt | #141414 | alternate rows, timeline ROW_BG, blank list |
| bar | 列 Bar | #161616 | BAR, header sections, ruler-ish rows |
| chrome | 外框 Chrome | #0b0b0b | menu bar, tab bar, status bar, dock title, timeline gutter |
| raised | 浮起 Raised | #1a1a1a | menus, popups, tooltips, node body |
| line | 分隔線 Line | #000000 | separators, header edges |
| frame | 框線 Frame | #404042 | tool-bar separators, scroll-area frames |
| groove | 溝 Groove | #4d4d4d | slider grooves, menu separator, node field line |
| handle | 把手 Handle | #808080 | splitter hover, slider fill, node hot line |
文字 Text
| text | 文字 Text | #ffffff | text |
| text_muted | 次要文字 Muted text | #8e8e94 | titles, status bar, header sections |
| text_faint | 淡文字 Faint text | #6a6a72 | ruler ticks, timeline tick marks |
強調 Accent / status
| accent | 強調色 Accent | system accent (`auto`; fallback #a4fef8) | selection, hover frame, progress, palette Highlight |
| select_fill | 選取底 Selection fill | #ffffff @ 15% | list/menu selection (rgba white 38/26) -- derived from text with alpha, not a role |
| danger | 危險 Danger | #ff4d4f | playhead, lost, errors (#ff6b6b, #e0433f get the same) |
| warning | 警告 Warning | #ffb020 | expression/orange hints, selection boxes (#e0a030 same) |
| info | 資訊 Info | #6fb3ff | LFO / reset-to-own hints |
| ok | 正常 OK | #52ffae | sound heard, green hints |
| marker | 提示 Highlight | #ffd34d | snap line, beat, timeline hint text |
時間軸 Timeline
| tl_ruler | 尺規 Ruler | #1e1e21 | ruler background |
| tl_header | 軌道標頭 Track header | #242427 | (selected: #3a3a42 = tl_header_sel) |
| tl_header_sel | 選取的軌道標頭 | #3a3a42 | |
| tl_guide | 輔助線 Guide | #e6e6e6 | drop lines, selection dashes |
節點編輯器 Node editor
| ne_canvas | 節點畫布 Canvas | #080808 | |
| ne_body | 節點身 Node body | #1a1a1a | |
| ne_head | 節點頭(重導) Reroute/head | #262626 | |
| ne_field | 欄位 Field | #0a0a0a | |
| ne_link | 連線 Link | #b3b3b3 | untyped link |
預覽 Preview
| pv_surround | 預覽周圍 Surround | #2a2a2f | outside the canvas |
| pv_edge | 畫布邊 Canvas edge | #5a5a62 | |
| pv_gizmo | 控制點 Gizmo | #4fc3f7 | gizmo lines (GIZMO_COLOR) |
| pv_guide | 參考線 Guide | #00eeff | user reference lines |

(= 36 roles.)  `select_fill`/hover/disabled colours are derived: text colour at alpha 15%/10%/50% (exactly the
current rgba values 38, 26, 13, 128 over white text; with other text colours the same alpha is used).

## Stays fixed (decided per group)

* **Clip colours by type** (video, audio, text, filter, group, compound, component) and track colours: they carry
  meaning and are stored per track/clip in projects. Fixed.
* **Node socket/type colours, node header categories, frame colours**: Blender's, carry the data type. Fixed.
* **Beat colours, marker colours, mask/overlay tints, meters (green/yellow/red), waveform colours, curve channel
  colours (R/G/B)**: data meaning. Fixed.
* Black/white contrast literals (drop shadows, outlines `#070707`, `#000`): fixed.
* Wiki window, colour picker dialogs, 3D view: keep their own colours (listed in the final report if they clash).
* Coloured svg glyphs/icons (`look/icons`, arrows): white-on-dark Breeze Dark; **not recoloured**. A light
  theme would need them recoloured -> no light built-in theme in this pass.

## Data model

```json
{"format": "kiasecut-theme", "version": 1, "name": "我的主題",
 "colors": {"accent": "#ff3355", "panel": "#101018", "text": "#ffffffcc"}}
```
* Roles are keys of `colors`; missing roles = default theme's value; unknown roles ignored on import;
  a malformed colour (not `#rgb`, `#rrggbb`, `#rrggbbaa`) refuses the file with a message.
* `accent` may be the string `"auto"` = the system's accent colour (the default theme).
* Files: `<settings folder>/themes/<slug>.json` (like layouts/keysets); active theme name in QSettings
  `theme/active`. The built-in `預設` theme is read-only.

## Live vs restart

Apply = rebuild style sheet + palette, re-assign module constants, repaint all widgets. Colour-button style sheets
set from state (`look.set_sheet`) pick up the new colours on their next refresh. Widgets that cache a pixmap or bake
a colour at construction are listed in the final report; the page says "applies after restart" only for those.
