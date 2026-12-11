"""The library boundary (kiasecut/LIB.md): the core - every module of kiasecut outside kiasecut/ui/ - never loads Qt's widgets
(PySide6.QtWidgets, QtOpenGLWidgets or any other Qt*Widgets module) and never imports kiasecut.ui; only the app layer
(APP_LAYER below) may. Checked twice: in the source (every import, also those inside functions), and by importing every core
module in a fresh process and then drawing a frame of a small project headless, through the core only."""
import ast
import json
import os
import subprocess
import sys
import textwrap
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PKG = os.path.join(ROOT, "kiasecut")

# The app layer: entry points that start the editor's window. They may import kiasecut.ui; nothing else outside ui/ may.
# (cli.py is core: `python -m kiasecut render` draws without a window and imports no ui.)
APP_LAYER = {"kiasecut.__main__"}


def core_modules():
    """{module name: path} of every .py of the package outside ui/ (subpackages included), the app layer left out."""
    out = {}
    for folder, dirs, files in os.walk(PKG):
        rel = os.path.relpath(folder, PKG)
        parts = [] if rel == "." else rel.split(os.sep)
        if parts[:1] == ["ui"]:
            dirs[:] = []
            continue
        dirs[:] = sorted(d for d in dirs if d != "__pycache__")
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            stem = name[:-3]
            mod = ".".join(["kiasecut", *parts] + ([] if stem == "__init__" else [stem]))
            if mod not in APP_LAYER:
                out[mod] = os.path.join(folder, name)
    return out


def widgets_module(name):
    """Whether a module name is one of Qt's widget modules (PySide6.QtWidgets, PySide6.QtOpenGLWidgets, ...)."""
    head, _, rest = name.partition(".")
    return head == "PySide6" and rest.split(".")[0].startswith("Qt") and rest.split(".")[0].endswith("Widgets")


def ui_module(name):
    return name == "kiasecut.ui" or name.startswith("kiasecut.ui.")


def forbidden(name):
    return widgets_module(name) or ui_module(name)


def bad_imports(mod, path):
    """[(line, what)] of the imports of one module that cross the boundary."""
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), path)
    package = mod.split(".") if path.endswith("__init__.py") else mod.split(".")[:-1]
    out = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            out += [(node.lineno, a.name) for a in node.names if forbidden(a.name)]
        elif isinstance(node, ast.ImportFrom):
            if node.level:
                base = package[:len(package) - (node.level - 1)]
                base_name = ".".join(base + ([node.module] if node.module else []))
            else:
                base_name = node.module or ""
            names = [base_name] + [f"{base_name}.{a.name}" for a in node.names]      # (from PySide6 import QtWidgets; from .. import ui)
            out += [(node.lineno, n) for n in names if forbidden(n)][:1]
        elif isinstance(node, ast.Call):                                              # importlib.import_module("..."), __import__("...")
            f = node.func
            called = f.attr if isinstance(f, ast.Attribute) else f.id if isinstance(f, ast.Name) else ""
            if called in ("import_module", "__import__") and node.args and isinstance(node.args[0], ast.Constant) \
                    and isinstance(node.args[0].value, str) and forbidden(node.args[0].value):
                out.append((node.lineno, node.args[0].value))
    return out


# Run in a fresh process: imports every core module, then draws one frame of a small project with the core alone (the CPU
# renderer the exports and `python -m kiasecut render` use), and renders one PNG through cli.py when ffmpeg is there.
CHILD = textwrap.dedent("""
    import importlib, json, os, shutil, sys, tempfile
    mods = json.loads(sys.argv[1])
    failed = {}
    for m in mods:
        try:
            importlib.import_module(m)
        except Exception as e:
            failed[m] = f"{type(e).__name__}: {e}"
    from PySide6.QtGui import QGuiApplication
    app = QGuiApplication.instance() or QGuiApplication([])
    from kiasecut import cli, edit, gpu, project, render
    from kiasecut.build import find_ffmpeg
    gpu.enabled = False
    p = project.new(160, 90, 10)
    edit.add_text(p, 0, "KiaseCut", 1_000_000)
    project.refresh_duration(p)
    img = render.Renderer().render(p, 0, 160, 90)
    a = render.image_to_array(img)
    lit = int((a[..., :3] > 0).sum())
    png = None
    if find_ffmpeg():
        folder = tempfile.mkdtemp()
        path = os.path.join(folder, "boot.kiasecut.json")
        project.save(p, path)
        code = cli.main(["render", path, "-o", os.path.join(folder, "one"), "-f", "png_seq"])
        png = {"code": code, "files": sorted(os.listdir(os.path.join(folder, "one"))) if code == 0 else []}
        shutil.rmtree(folder, ignore_errors=True)
    loaded = sorted(k for k in sys.modules if k.startswith("PySide6.") or k.startswith("kiasecut.ui"))
    print("RESULT " + json.dumps({"failed": failed, "loaded": loaded, "size": [img.width(), img.height()], "lit": lit, "png": png}))
""")


class BoundaryTests(unittest.TestCase):
    def test_the_core_imports_no_widgets_and_no_ui_in_its_source(self):
        mods = core_modules()
        self.assertIn("kiasecut.render", mods)
        self.assertIn("kiasecut.nodegraph.kinds", mods)
        found = [f"{os.path.relpath(path, ROOT)}:{line} imports {what}"
                 for mod, path in mods.items() for line, what in bad_imports(mod, path)]
        self.assertEqual(found, [], "core modules must not load Qt widgets or kiasecut.ui (kiasecut/LIB.md):\n" + "\n".join(found))

    def test_the_checker_sees_every_way_of_importing(self):
        import tempfile
        cases = {"from PySide6.QtWidgets import QApplication": True, "import PySide6.QtWidgets": True,
                 "from PySide6 import QtWidgets": True, "from PySide6.QtOpenGLWidgets import QOpenGLWidget": True,
                 "def f():\n    from .ui.params import clip_name": True, "from .ui import look": True, "from . import ui": True,
                 "from kiasecut.ui.main_window import run": True, "importlib.import_module('PySide6.QtWidgets')": True,
                 "from PySide6.QtGui import QImage": False, "from . import project": False, "from .nodegraph import kinds": False,
                 "from PySide6 import QtCore, QtGui": False}
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "m.py")
            for source, bad in cases.items():
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(source + "\n")
                self.assertEqual(bool(bad_imports("kiasecut.m", path)), bad, source)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("from ..ui import look\n")
            self.assertTrue(bad_imports("kiasecut.dsp.m", path))           # (from a subpackage: two dots up)

    def test_importing_the_core_loads_no_widgets_and_a_frame_draws_headless(self):
        env = dict(os.environ, QT_QPA_PLATFORM="offscreen", PYTHONPATH=ROOT + os.pathsep + os.environ.get("PYTHONPATH", ""))
        mods = sorted(core_modules())
        run = subprocess.run([sys.executable, "-c", CHILD, json.dumps(mods)], cwd=ROOT, env=env, capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=300)
        lines = [ln for ln in run.stdout.splitlines() if ln.startswith("RESULT ")]
        self.assertEqual(run.returncode, 0, run.stderr[-4000:])
        self.assertTrue(lines, run.stdout[-2000:] + run.stderr[-4000:])
        got = json.loads(lines[-1][len("RESULT "):])
        self.assertEqual(got["failed"], {})
        leaked = [m for m in got["loaded"] if forbidden(m)]
        self.assertEqual(leaked, [], "importing the core loaded Qt widgets or kiasecut.ui (kiasecut/LIB.md)")
        self.assertEqual(got["size"], [160, 90])
        self.assertGreater(got["lit"], 0, "the frame drawn headless is all black")
        if got["png"] is not None:
            self.assertEqual(got["png"]["code"], 0)
            self.assertTrue(got["png"]["files"], "cli.py rendered no picture")
            self.assertTrue(all(f.endswith(".png") for f in got["png"]["files"]), got["png"]["files"])


if __name__ == "__main__":
    unittest.main()
