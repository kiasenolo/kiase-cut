"""Qt's own texts (the standard buttons of QDialogButtonBox / QMessageBox: OK, Cancel, Yes,
No…; a text field's right-click menu; Qt's file dialog) in the interface's language. Qt ships
them translated as qtbase_<language>.qm; without one installed they stay English. Texts the
program sets itself (tr()) are not touched."""
import os

from PySide6.QtCore import QLibraryInfo, QTranslator

from kiasecut import i18n

QT_NAMES = {"zh_TW": "qtbase_zh_TW"}        # i18n language -> Qt's file (English: none, Qt's own)
_installed = []                             # the translator in use (Qt does not keep it alive)


def folders():
    """Where Qt's .qm files may be: Qt's own path (a system Qt), else inside the PySide6
    package (PySide6/Qt/translations on Linux and Android, PySide6/translations on Windows)."""
    out = [QLibraryInfo.path(QLibraryInfo.TranslationsPath)]
    try:
        import PySide6
        base = os.path.dirname(os.path.abspath(PySide6.__file__))
        out += [os.path.join(base, "Qt", "translations"), os.path.join(base, "translations")]
    except Exception:
        pass
    return [d for d in out if d]


def install(app, language=None):
    """Put the translator for the language (default: i18n's) on the app, replacing one put on
    before. Returns whether one was found."""
    for t in _installed:
        app.removeTranslator(t)
    _installed.clear()
    name = QT_NAMES.get(language or i18n.language())
    if not name:
        return False
    for folder in folders():
        t = QTranslator(app)
        if t.load(name, folder):
            app.installTranslator(t)
            _installed.append(t)
            return True
    return False
