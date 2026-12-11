"""python -m kiasedesign [--shot FOLDER]: the KiaseDesign shell (an experiment: see kiasedesign/WALLS.md).

--shot FOLDER: build the window offscreen-capable, save screenshots (default layout, node editor floating) and quit."""
import sys


def main(argv=None):
    argv = list(sys.argv if argv is None else argv)
    from .app import make_app
    app = make_app(argv)
    from .window import DesignWindow
    win = DesignWindow()
    if "--shot" in argv:
        from . import shots
        shots.save(win, argv[argv.index("--shot") + 1])
        return 0
    win.show()
    for w in win.panels.windows.values():
        w.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
