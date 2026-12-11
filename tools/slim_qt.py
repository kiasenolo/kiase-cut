"""What of PySide6 a built KiaseCut leaves out (packaging/kiasecut.spec; packaging/android/stage.sh uses the same rules).

PyInstaller's PySide6 hooks take every Qt library a collected plugin needs. Some plugins pull in big parts of Qt the
program never uses:
  * multimedia/ffmpegmediaplugin: Qt's own FFmpeg (avcodec...), Qt Quick and QML. KiaseCut uses QtMultimedia only for
    QAudioSink / QMediaDevices, which Qt provides without any media backend ("No QtMultimedia backends found. Only
    QMediaDevices, QAudioDevice, QSoundEffect, QAudioSink, and QAudioSource are available": tried, it plays);
  * imageformats/qpdf: Qt Pdf;  platforminputcontexts/qtvirtualkeyboard: the on-screen keyboard and QML;
  * tls, networkinformation: networking the program does not do (Qt Network itself stays: Qt Multimedia links it).
Bindings of modules never imported (QtDBus, QtConcurrent...) go too - not QtNetwork's: QtMultimedia's imports it -
and Qt's translations but the one qtlang.py loads.
`drop(path)` answers for one file, by its path in the built folder (forward or back slashes)."""
import re

# file names (lower case, without the version / platform suffix) of Qt libraries not wanted
_LIBS = r"(lib)?qt6(quick\w*|qml\w*|pdf\w*|virtualkeyboard\w*|multimediawidgets|labs\w*|shadertools|ffmpegstub\S*)"
_FFMPEG = r"(lib)?(avcodec|avformat|avutil|avfilter|avdevice|swscale|swresample)"        # (Qt's own: in PySide6)
_BINDINGS = r"qt(dbus|concurrent|multimediawidgets|qml|quick\w*|pdf\w*|virtualkeyboard|httpserver|websockets)"
_PLUGIN_DIRS = ("multimedia", "tls", "networkinformation", "qmltooling", "qmllint", "qmlls")
KEEP_TRANSLATIONS = ("qtbase_zh_tw",)                 # (qtlang.QT_NAMES)


def drop(path):
    """Whether the file at `path` (inside the built folder) is left out."""
    p = path.replace("\\", "/").lower()
    if "pyside6/" not in p:
        return False                                   # (numpy, Pillow, Python's own: as they are)
    name = p.rsplit("/", 1)[-1]
    stem = re.sub(r"(_arm64-v8a)?(\.so(\.\d+)*|\.dll|\.pyd|\.abi3\.so|\.\d+)*$", "", name)
    stem = re.sub(r"\.abi3$", "", stem)
    if "/qt/qml/" in p or p.endswith("/qt/qml") or "/pyside6/qml/" in p:
        return True                                    # (QML modules: no QML here)
    m = re.search(r"/plugins/([^/]+)/", p)
    if m:
        if m.group(1) in _PLUGIN_DIRS:
            return True
        if "qpdf" in name or "virtualkeyboard" in name:
            return True
        return False
    if "/translations/" in p:
        return name.endswith(".qm") and not name.startswith(KEEP_TRANSLATIONS)
    if re.fullmatch(_LIBS, stem) or re.fullmatch(_FFMPEG + r"(-\d+)?", stem):
        return True
    if re.fullmatch(_BINDINGS, stem):
        return True
    return False


def keep_toc(toc):
    """A PyInstaller TOC (binaries / datas: (path in the folder, source, kind)) without what drop() leaves out."""
    # (a SYMLINK entry - Linux: libQt6Quick.so.6 beside the program, pointing into PySide6/ - goes with its target)
    return [e for e in toc if not drop(e[0]) and not (len(e) > 2 and e[2] == "SYMLINK" and drop(str(e[1])))]
