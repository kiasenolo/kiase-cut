# Start-up speed (2026-12-07)

Method: `python -m kiasecut` through a harness that times the points of `main_window.run()` (`splash.show`, each
`splash.step`, the project manager being called), a throwaway HOME / XDG_* per run (the user's Library and settings are
never touched), `KIASECUT_NO_WIKI_DEMOS=1`, the real display (Wayland), memory capped with `systemd-run -p MemoryMax=6G`.
6 runs each, A and B alternating, warm file cache; medians in ms since the process's first line. Cold disk, Windows and
Android were not measured.

| point | before | after |
|---|---|---|
| imports done (`kiasecut.ui.main_window`) | 2120 * | 570 |
| decoding the splash picture (5030 x 2010 PNG + scale) | 175 | 34 |
| `QSplashScreen.show()` | ~1000 | 2 |
| **splash visible** | 3400 | 630 |
| step 10 "Loading the panels" | 3500 | 710 |
| step 60 "Building the preview and properties" | 4440 | 1630 |
| step 70 "Building the menus and layout" | 4870 | 2060 |
| step 85 "Opening the window" | 5500 | 2690 |
| project manager called | 6040 | 3340 |

\* the "before" tree was a fresh checkout without byte code, so its imports are not comparable; compare the
distances instead: splash shown minus imports done is 1275 ms before and 60 ms after; imports done to the project
manager is 3900 before and 2770 after (the rest of the difference is the same 1.2 s).

## What cost what

* `QSplashScreen.show()` blocks about one second in Qt 6.12 on every platform plugin (xcb, wayland, offscreen; a plain
  `QWidget` with `Qt.SplashScreen` shows in 2 ms). The splash is now such a widget (`Splash(QWidget)`, same picture, text
  and window flags; `finish()` waits for the main window to be exposed, like QSplashScreen did).
* Decoding the 1.5–3.9 MB, 5030 x 2010 PNGs: 120–210 ms each. `images/boot-up/small/NN.png` are the same pictures at
  1886 x 752 (the splash picks them when the screen's pixels need no more; a bigger screen reads the original), 16–25 ms
  to decode, 0.44–1.06 MB. Largest difference to the original scaled in one step: 8 of 255 in a pixel, mean 0.1.
  The originals stay. Only the chosen picture is ever read.
* Python imports: 0.57 s warm, almost all numpy (0.22 s), PySide6 (0.16 s) and `assets`/`dashes` (numpy); none of it can
  go lazy without changing what a start does.
* Window construction (steps 10 → 85, ~2 s) and the manager after it (~0.65 s) is the rest; not touched (shaders and
  thumbnails were worked on earlier, see the memory notes).

## Not done

* Showing the splash before the big imports (it would appear ~0.5 s earlier, warm): `run()` reads settings through
  `MainWindow.SETTINGS`, and the GPU / scale / shared-GL choices must be made before the `QApplication` exists, so the
  order would have to be rebuilt. Not worth the risk for half a second.
