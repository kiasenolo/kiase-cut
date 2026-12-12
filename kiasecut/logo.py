"""The programs' logos: icon/app-icon/<program>/ beside the package (the repository; a packaged build carries the folder).

    app-Icon.svg               the logo (the window icon, the installers' and the desktop entry's icon)
    app-Icon-stable.svg        the one for stable releases
    android-app-Icon-bg.svg    the background layer of Android's adaptive icon
    _icon.free                 the Lunacy document they are drawn in
"""
import os

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "icon", "app-icon")
PROGRAMS = ("kiase-cut", "kiase-design")


def path(program="kiase-cut", name="app-Icon.svg"):
    """The file of a program's logo, or None when it is not there."""
    p = os.path.join(ROOT, program, name)
    return p if os.path.isfile(p) else None
