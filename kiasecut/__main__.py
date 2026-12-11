"""python -m kiasecut [project.kiasecut.json | draft_content.json]
python -m kiasecut render | marks ...   (without a window: cli.py)

The app layer (LIB.md): the one module outside ui/ that may import kiasecut.ui."""
import sys


def main():
    from . import winjob
    winjob.kill_children_on_exit()                   # (Windows: the programs started from here end with this one)
    from . import cli
    if len(sys.argv) > 1 and sys.argv[1] in cli.COMMANDS:
        sys.exit(cli.main(sys.argv[1:]))
    from .ui.main_window import run
    code = run(sys.argv)
    winjob.exit_watchdog()                           # (Windows: a thread that never ends must not keep the process)
    sys.exit(code)


if __name__ == "__main__":
    main()
