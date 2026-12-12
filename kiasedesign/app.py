"""Starting the application: what KiaseCut's run() (kiasecut/ui/main_window.py) does before it makes its window, cut down
to what the kit needs (WALLS.md #9: there is no library function for it; the list lives in main_window.run)."""
import os
import sys

from PySide6.QtWidgets import QApplication

from kiasecut import i18n


def make_app(argv=None):
    """The QApplication with KiaseCut's look (style, palette, style sheet) and the app-wide helpers the widgets assume."""
    i18n.set_language(os.environ.get("KIASECUT_LANG") or i18n.SOURCE)     # (KiaseCut reads it from ITS settings: ui_language())
    app = QApplication.instance() or QApplication(list(argv or sys.argv))
    from kiasecut.ui import escapekey, fontkeep, look, middledrag, symbolfont
    look.apply(app, sheet=True)
    symbolfont.install()
    middledrag.install()
    fontkeep.install()
    escapekey.install()
    app.setApplicationName("KiaseDesign")
    app.setDesktopFileName("kiasedesign")               # (Wayland desktops take the taskbar icon from kiasedesign.desktop: start_kiasecut.sh)
    from PySide6.QtGui import QIcon

    from kiasecut import logo
    if logo.path("kiase-design"):
        app.setWindowIcon(QIcon(logo.path("kiase-design")))
    return app
