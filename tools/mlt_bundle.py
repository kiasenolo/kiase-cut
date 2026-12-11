"""Copy from a Kdenlive (or Shotcut) install only what KiaseCut's MLT and ffmpeg need (Windows builds).

  python tools/mlt_bundle.py KDENLIVE_DIR DEST_DIR          (build_exec.bat --bundle-mlt)
  python tools/mlt_bundle.py KDENLIVE_DIR --list            (what would be copied, and the size)

Kdenlive's bin folder is ~500 MB: its own Qt Quick / QML, KDE Frameworks, OpenCV, kdenlive.exe and its data. KiaseCut
runs melt / libmlt (export, video reading), ffmpeg and ffprobe. So this copies:
  * those programs and libraries, MLT's modules (lib/mlt, all but SKIP_MODULES), the Qt plugins MLT's qt module loads
    (offscreen platform, image formats), and every DLL they load - found by reading each file's import tables (and its
    delay-load ones), as Windows' loader would, so nothing needs to be listed by hand;
  * share/mlt (MLT's profiles, presets and service descriptions).
A DLL Windows supplies itself (KERNEL32, api-ms-win-*...) is simply not in the folder and is left out.
Pure Python, no packages: it runs on the build machine before PyInstaller's output is put in the installer."""
import os
import shutil
import struct
import sys

PROGRAMS = ("melt.exe", "ffmpeg.exe", "ffprobe.exe", "libmlt-7.dll", "libmlt++-7.dll")
# MLT modules that bring in big libraries for services KiaseCut never asks for
# (build.py uses avformat, xml, color, mix, volume, shape: core; qimage, qtblend: qt6; rotoscoping: plusgpl)
SKIP_MODULES = ("libmltopencv.dll", "libmltglaxnimate-qt6.dll", "libmltopenfx.dll")
# the Qt plugins MLT's qt module (qimage, qtblend) may load; None: every one in the folder. All platforms, not only
# offscreen (mltlib.env asks for it): under Wine melt still loaded qwindows, and Qt without the platform it picks aborts.
# Styles: Windows' own only (Kdenlive's breeze6 brings Qt Quick and QML along, ~30 MB).
QT_PLUGINS = {"platforms": None, "styles": ("qmodernwindowsstyle.dll",), "imageformats": None}


def pe_imports(path):
    """The DLL names a PE file (exe / dll) imports, normal and delay-loaded, lower case; [] if it is no PE file."""
    with open(path, "rb") as f:
        data = f.read()
    try:
        if data[:2] != b"MZ":
            return []
        pe = struct.unpack_from("<I", data, 0x3C)[0]
        if data[pe:pe + 4] != b"PE\0\0":
            return []
        sections, opt_size = struct.unpack_from("<H", data, pe + 6)[0], struct.unpack_from("<H", data, pe + 20)[0]
        opt = pe + 24
        magic = struct.unpack_from("<H", data, opt)[0]
        dirs = opt + (112 if magic == 0x20B else 96)          # PE32+ / PE32: where the data directories start
        count = struct.unpack_from("<I", data, dirs - 4)[0]
        table = []
        sec = opt + opt_size
        for i in range(sections):
            vsize, va, rsize, raw = struct.unpack_from("<IIII", data, sec + 40 * i + 8)
            table.append((va, max(vsize, rsize), raw))

        def off(rva):
            for va, size, raw in table:
                if va <= rva < va + size:
                    return rva - va + raw
            return None

        def cstr(o):
            return data[o:data.index(b"\0", o)].decode("ascii", "replace").lower()

        names = []
        for idx, step, name_at in ((1, 20, 12), (13, 32, 4)):     # import table / delay-load import table
            if idx >= count:
                continue
            rva = struct.unpack_from("<I", data, dirs + 8 * idx)[0]
            o = off(rva) if rva else None
            while o is not None and o + step <= len(data):
                entry = data[o:o + step]
                if not entry.strip(b"\0"):
                    break
                n = off(struct.unpack_from("<I", entry, name_at)[0])
                if n is not None:
                    names.append(cstr(n))
                o += step
        return names
    except (struct.error, ValueError, IndexError):
        return []


def wanted(src):
    """{path relative to src: size} of everything to copy from a Kdenlive install at src."""
    bin_dir = os.path.join(src, "bin")
    by_name = {}
    for d, _subs, files in os.walk(bin_dir):
        for f in files:
            by_name.setdefault(f.lower(), os.path.join(d, f))   # (bin itself first: Windows looks there)
    roots = [os.path.join(bin_dir, p) for p in PROGRAMS]
    missing = [p for p in roots if not os.path.exists(p)]
    if missing:
        raise SystemExit("not in this Kdenlive install: " + ", ".join(missing))
    modules = os.path.join(src, "lib", "mlt")
    for f in sorted(os.listdir(modules)):
        if f.lower() not in SKIP_MODULES:
            roots.append(os.path.join(modules, f))               # (non-DLL files there are copied as they are)
    for sub, keep in QT_PLUGINS.items():
        d = os.path.join(bin_dir, sub)
        if os.path.isdir(d):
            roots += [os.path.join(d, f) for f in sorted(os.listdir(d)) if keep is None or f.lower() in keep]
    for f in ("qt.conf",):
        if os.path.exists(os.path.join(bin_dir, f)):
            roots.append(os.path.join(bin_dir, f))
    seen, todo = set(), list(roots)
    while todo:
        p = os.path.normpath(todo.pop())
        if p in seen:
            continue
        seen.add(p)
        if p.lower().endswith((".dll", ".exe")):
            todo += [by_name[n] for n in pe_imports(p) if n in by_name]
    share = os.path.join(src, "share", "mlt")
    for d, _subs, files in os.walk(share):
        seen.update(os.path.join(d, f) for f in files)
    return {os.path.relpath(p, src): os.path.getsize(p) for p in seen}


def main(argv):
    if len(argv) != 2:
        print(__doc__)
        return 2
    src, dest = argv
    files = wanted(src)
    total = sum(files.values())
    if dest == "--list":
        for rel in sorted(files):
            print(f"{files[rel] / 1048576:8.2f} MB  {rel}")
        print(f"{len(files)} files, {total / 1048576:.1f} MB")
        return 0
    for rel in files:
        out = os.path.join(dest, rel)
        os.makedirs(os.path.dirname(out), exist_ok=True)
        shutil.copy2(os.path.join(src, rel), out)
    print(f"MLT + ffmpeg: {len(files)} files, {total / 1048576:.1f} MB copied to {dest}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
