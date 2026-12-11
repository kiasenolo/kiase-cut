# The library boundary: core, ui, app layer

KiaseCut is the first of a family of programs built on one shared library (KiaseDesign, a vector design app; KiaseLive, an
OBS plugin whose Python helper must not load a widget toolkit it does not use). The library is not split into packages yet:
the boundary runs inside the `kiasecut` package, and `tests/test_lib_boundary.py` holds it.

## The three layers

| Layer | What | May import |
|---|---|---|
| **core** | every module of `kiasecut/` outside `kiasecut/ui/`: the top-level modules (`project`, `edit`, `render`, `glrender`, `renderexport`, `cli`, `assets`, `theme`, `wiki`, `session` (the editing session: project, history, open level, selection), `canvasgeo` (the canvas geometry), ...) and the subpackages `nodegraph/`, `filters/`, `dsp/`, `importers/` (`look/` and `wikishots/` hold only data). Project data, rendering, effects, nodes, sound, text, the help's text. | Python, numpy, moderngl, pyclipper (`pathops`, optional: Qt's booleans without it), **QtCore, QtGui** (and other non-widget Qt modules such as QtSvg), other core modules. |
| **ui** | `kiasecut/ui/`: the widgets kit (with `canvas.py`, the canvas interaction layer round a Preview) and KiaseCut's own window (`main_window.py`), and the tools that drive that window (`ui/wikishots.py`). | Everything: the core, QtWidgets, QtOpenGLWidgets, ... |
| **app layer** | the entry points that start the window: `kiasecut/__main__.py` only. | Everything. |

The rule: **a core module never loads Qt's widgets** (`PySide6.QtWidgets`, `PySide6.QtOpenGLWidgets` or any other
`PySide6.Qt*Widgets`) **and never imports `kiasecut.ui`** - not at the top, not inside a function, not through
`importlib`. The ui imports the core, never the other way round.

`cli.py` (`python -m kiasecut render | marks`) is **core**: it draws without a window and imports no ui. `__main__.py`
hands `render` / `marks` to it and only then imports `ui.main_window`.

## When the core needs something from the ui

- **Data the ui and the core both use lives in the core**, and the ui imports it from there. Examples:
  `project.clip_name` (what a clip is called in the lists; `ui/params.py` re-exports it),
  `nodegraph.kinds.SOCKET_COLORS` (the socket colours the node editor draws and the help's legend shows;
  `ui/node_style.py` re-exports it).
- **A Qt call that only looks like a widgets call**: use the QtCore / QtGui class it comes from
  (`QCoreApplication.setAttribute` is what `QApplication.setAttribute` is; `QGuiApplication.instance()` tells whether
  there is an application). To ask whether a widget module is installed without loading it:
  `importlib.util.find_spec("PySide6.QtOpenGLWidgets")` (`sharedgl.wanted`).
- **A real widget the core would need** (a message box, a dialog): the core takes a callback or a hook that the ui sets at
  start-up, or the call moves into the ui caller. The core does not import the ui to get it.
- **A module that is really a UI** (it builds or drives widgets) moves into `kiasecut/ui/`, as `wikishots.py` did.

## How the test enforces it

`tests/test_lib_boundary.py`:

1. **Static**: parses every core module with `ast` and fails on any import of a Qt widget module or of `kiasecut.ui`
   (absolute or relative, at the top or inside a function, or an `importlib.import_module` / `__import__` of such a
   name), naming the file and line. The app layer is the explicit `APP_LAYER` set in the test.
2. **Dynamic**: in a fresh process with `QT_QPA_PLATFORM=offscreen`, imports every core module, then checks that
   neither `PySide6.QtWidgets` (nor another widget module) nor any `kiasecut.ui.*` is in `sys.modules`. It then draws one
   frame of a small project through the core alone (a `QGuiApplication`, `render.Renderer`, the CPU renderer the exports
   use) and checks that it has pixels, and renders a PNG sequence through `cli.py` when ffmpeg is there.

A new module outside `ui/` is core by default and is checked by both. If it truly needs widgets, it belongs in `ui/`
(or, if it is a new entry point, in `APP_LAYER`, with a reason written next to it).
