# Copyright (C) 2023 The Qt Company Ltd.
# SPDX-License-Identifier: LicenseRef-Qt-Commercial OR LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only
# Qt-Security score:critical reason:handling-untrusted-data
from __future__ import annotations

import shutil
import zipfile
from pathlib import Path

from pythonforandroid.logger import info
from pythonforandroid.recipe import PythonRecipe

def safe_extractall(zip_ref: zipfile.ZipFile, target_path: Path) -> None:
    """
    Extract all members of zip_ref into target_path, checking that each entry
    resolves inside target_path to prevent path traversal attacks.
    """
    resolved_target = target_path.resolve()
    for member in zip_ref.infolist():
        member_path = (target_path / member.filename).resolve()
        if not member_path.is_relative_to(resolved_target):
            raise RuntimeError(
                f"Refusing to extract '{member.filename}': "
                f"path resolves outside the extraction directory"
            )
        zip_ref.extract(member, target_path)


# ---- KiaseCut: what of PySide6 goes into the APK -------------------------------------------------------------------
# The wheel holds all of Qt (3D, Quick, QML, Pdf, Charts, Location...): ~150 MB of libraries KiaseCut never loads, and
# the step below used to put them in the APK twice - once as the APK's own libraries (lib/arm64-v8a, what Qt's Java
# loader and Android's linker use) and once more inside the Python bundle (site-packages/PySide6/Qt/lib).
# Now: the APK gets the Qt libraries the bindings KiaseCut imports and the plugins it loads need (read from each .so's
# DT_NEEDED, as the linker would), and the bundle keeps no copy of them.
KEEP_BINDINGS = ("QtCore", "QtGui", "QtWidgets", "QtSvg", "QtSvgWidgets", "QtOpenGL", "QtOpenGLWidgets",
                 "QtMultimedia", "QtNetwork")          # (QtMultimedia's binding imports QtNetwork's)
KEEP_TRANSLATIONS = ("qtbase_zh_TW",)                  # (kiasecut/ui/qtlang.py)


def elf_needed(path):
    """The DT_NEEDED names of a 64-bit little-endian ELF file; [] if it is not one."""
    import struct
    with open(path, "rb") as f:
        data = f.read()
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        return []
    shoff, = struct.unpack_from("<Q", data, 0x28)
    shentsize, shnum = struct.unpack_from("<HH", data, 0x3A)
    sections = [struct.unpack_from("<IIQQQQIIQQ", data, shoff + i * shentsize) for i in range(shnum)]
    out = []
    for sh in sections:
        if sh[1] != 6:                                 # SHT_DYNAMIC
            continue
        strtab = sections[sh[6]]                       # (sh_link: its string table)
        for off in range(sh[4], sh[4] + sh[5], 16):
            tag, val = struct.unpack_from("<qQ", data, off)
            if tag == 0:
                break
            if tag == 1:                               # DT_NEEDED
                start = strtab[4] + val
                out.append(data[start:data.index(b"\0", start)].decode())
    return out


def needed_closure(roots, by_name):
    """Every file of by_name ({file name: path}) the files roots load, themselves included."""
    seen, todo = set(), list(roots)
    while todo:
        p = todo.pop()
        if p in seen:
            continue
        seen.add(p)
        todo += [by_name[n] for n in elf_needed(p) if n in by_name]
    return seen


class PySideRecipe(PythonRecipe):
    version = '6.12.0'
    wheel_path = '/mnt/kstore/wheels/pyside6-6.12.0-6.12.0-cp310-abi3-android_aarch64.whl'
    depends = ["shiboken6"]
    call_hostpython_via_targetpython = False
    install_in_hostpython = False

    def build_arch(self, arch):
        """Unzip the wheel and copy into site-packages of target"""

        info("Copying libc++_shared.so from SDK to be loaded on startup")
        libcpp_path = f"{self.ctx.ndk.sysroot_lib_dir}/{arch.command_prefix}/libc++_shared.so"
        shutil.copyfile(libcpp_path, Path(self.ctx.get_libs_dir(arch.arch)) / "libc++_shared.so")

        info(f"Installing {self.name} into site-packages")
        with zipfile.ZipFile(self.wheel_path, "r") as zip_ref:
            info("Unzip wheels and copy into {}".format(self.ctx.get_python_install_dir(arch.arch)))
            safe_extractall(zip_ref, Path(self.ctx.get_python_install_dir(arch.arch)))

        lib_dir = Path(f"{self.ctx.get_python_install_dir(arch.arch)}/PySide6/Qt/lib")

        info("Copying the Qt libraries KiaseCut loads to be loaded on startup")
        site = lib_dir.parent.parent
        by_name = {p.name: p for p in lib_dir.iterdir() if p.is_file()}
        roots = [site / f"{b}.abi3.so" for b in KEEP_BINDINGS] + [site / "libpyside6.abi3.so"]
        for sub, name in (("platforms", "qtforandroid"), ("imageformats", "qjpeg"), ("imageformats", "qsvg"),
                          ("imageformats", "qwebp"), ("imageformats", "qgif"), ("multimedia", "androidmediaplugin")):
            roots.append(lib_dir.parent / "plugins" / sub / f"libplugins_{sub}_{name}_{arch.arch}.so")
        roots = [p for p in roots if p.exists()]
        wanted = [p for p in needed_closure(roots, by_name) if p.parent == lib_dir]
        for p in wanted:
            shutil.copyfile(p, Path(self.ctx.get_libs_dir(arch.arch)) / p.name)
        info(f"  {len(wanted)} of {len(by_name)} Qt libraries")
        shutil.copyfile(lib_dir.parent.parent / "libpyside6.abi3.so",
                        Path(self.ctx.get_libs_dir(arch.arch)) / "libpyside6.abi3.so")

          # noqa: E999
        shutil.copyfile(lib_dir.parent.parent / f"QtCore.abi3.so",
                        Path(self.ctx.get_libs_dir(arch.arch)) / "QtCore.abi3.so")
          # noqa: E999
          # noqa: E999
        shutil.copyfile(lib_dir.parent.parent / f"QtGui.abi3.so",
                        Path(self.ctx.get_libs_dir(arch.arch)) / "QtGui.abi3.so")
          # noqa: E999
          # noqa: E999
        shutil.copyfile(lib_dir.parent.parent / f"QtWidgets.abi3.so",
                        Path(self.ctx.get_libs_dir(arch.arch)) / "QtWidgets.abi3.so")
          # noqa: E999
          # noqa: E999
        shutil.copyfile(lib_dir.parent.parent / f"QtSvg.abi3.so",
                        Path(self.ctx.get_libs_dir(arch.arch)) / "QtSvg.abi3.so")
          # noqa: E999
          # noqa: E999
        shutil.copyfile(lib_dir.parent.parent / f"QtMultimedia.abi3.so",
                        Path(self.ctx.get_libs_dir(arch.arch)) / "QtMultimedia.abi3.so")
          # noqa: E999
          # noqa: E999

          # noqa: E999

          # noqa: E999
        plugin_path = (lib_dir.parent / "plugins" / "platforms" /
                      f"libplugins_platforms_qtforandroid_{arch.arch}.so")
        if plugin_path.exists():
            shutil.copyfile(plugin_path,
                            (Path(self.ctx.get_libs_dir(arch.arch)) /
                             f"libplugins_platforms_qtforandroid_{arch.arch}.so"))
          # noqa: E999
        plugin_path = (lib_dir.parent / "plugins" / "imageformats" /
                      f"libplugins_imageformats_qjpeg_{arch.arch}.so")
        if plugin_path.exists():
            shutil.copyfile(plugin_path,
                            (Path(self.ctx.get_libs_dir(arch.arch)) /
                             f"libplugins_imageformats_qjpeg_{arch.arch}.so"))
          # noqa: E999
        plugin_path = (lib_dir.parent / "plugins" / "imageformats" /
                      f"libplugins_imageformats_qsvg_{arch.arch}.so")
        if plugin_path.exists():
            shutil.copyfile(plugin_path,
                            (Path(self.ctx.get_libs_dir(arch.arch)) /
                             f"libplugins_imageformats_qsvg_{arch.arch}.so"))
          # noqa: E999
        plugin_path = (lib_dir.parent / "plugins" / "imageformats" /
                      f"libplugins_imageformats_qwebp_{arch.arch}.so")
        if plugin_path.exists():
            shutil.copyfile(plugin_path,
                            (Path(self.ctx.get_libs_dir(arch.arch)) /
                             f"libplugins_imageformats_qwebp_{arch.arch}.so"))
          # noqa: E999
        plugin_path = (lib_dir.parent / "plugins" / "imageformats" /
                      f"libplugins_imageformats_qgif_{arch.arch}.so")
        if plugin_path.exists():
            shutil.copyfile(plugin_path,
                            (Path(self.ctx.get_libs_dir(arch.arch)) /
                             f"libplugins_imageformats_qgif_{arch.arch}.so"))
          # noqa: E999
        plugin_path = (lib_dir.parent / "plugins" / "multimedia" /
                      f"libplugins_multimedia_androidmediaplugin_{arch.arch}.so")
        if plugin_path.exists():
            shutil.copyfile(plugin_path,
                            (Path(self.ctx.get_libs_dir(arch.arch)) /
                             f"libplugins_multimedia_androidmediaplugin_{arch.arch}.so"))
          # noqa: E999

        info("Leaving out of the Python bundle what KiaseCut does not use (and Qt's libraries: the APK has them)")
        shutil.rmtree(lib_dir)                                   # (loaded from the APK: same file names, already in)
        for sub in ("qml", "metatypes", "libexec", "modules"):
            shutil.rmtree(lib_dir.parent / sub, ignore_errors=True)
        for sub in ("include", "typesystems", "glue", "scripts", "doc"):
            shutil.rmtree(site / sub, ignore_errors=True)
        for p in site.glob("*.abi3.so"):
            if p.name.split(".")[0] not in KEEP_BINDINGS and p.name != "libpyside6.abi3.so":
                p.unlink()
        for p in site.glob("*.pyi"):
            if p.stem not in KEEP_BINDINGS:
                p.unlink()
        trans = lib_dir.parent / "translations"
        if trans.is_dir():
            for p in trans.iterdir():
                if p.is_file() and not p.name.startswith(KEEP_TRANSLATIONS):
                    p.unlink()


recipe = PySideRecipe()