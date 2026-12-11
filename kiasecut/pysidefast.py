"""Import PySide6 without its per-module source scan.

PySide6 (6.x) hooks every `import`: the first time a module imports anything, shibokensupport.feature asks whether
that module uses PySide by reading its whole source (inspect.getsource) and looking for "PySide6", so it knows which
modules `from __feature__ import snake_case, true_property` may switch. KiaseCut never imports __feature__, so the
answer changes nothing: every module runs with the default (no) features. Reading the source of ~250 modules (some
10 000 lines long) took ~110 ms of the start.

The answer is now "uses PySide" for every module, without reading it (0 in pyside_feature_dict: the default feature
set, which is the only one there is here). If a later PySide has no such hook, nothing is changed."""
import PySide6.QtCore  # noqa: F401  (loads shibokensupport)
import sys


def _uses_pyside(_module):
    return True


_feature = sys.modules.get("shibokensupport.feature")
if _feature is not None and callable(getattr(_feature, "_mod_uses_pyside", None)):
    _feature._mod_uses_pyside = _uses_pyside
