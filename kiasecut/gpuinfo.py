"""What the graphics side of this run really is, for the 系統 page of the settings (read-only).

Every OpenGL context is in the UI process (the engine subprocess is MLT, with no GL): the preview's renderer
records the card it drew on (note), and the 測試 button asks a hidden context of the filters' own (probe).
Nothing here makes a context unless probe() is called.
"""
from .i18n import tr

SOFTWARE = ("llvmpipe", "softpipe", "swrast", "software", "basic render", "gdi generic", "microsoft basic")
HARDWARE_KEYS = ("nvenc", "qsv", "vaapi", "amf", "videotoolbox", "_mf")       # ffmpeg encoder name parts
_seen = {}                                   # "preview" / "filters" -> {"renderer", "vendor", "version"}, or {"cpu": True}


def is_software(renderer):
    """Whether a GL_RENDERER string names a renderer drawn by the CPU (llvmpipe, Microsoft Basic Render Driver...)."""
    n = (renderer or "").lower()
    return any(k in n for k in SOFTWARE)


def note(kind, info):
    """Record what the context of kind ("preview", "filters") is: info = a moderngl/gles ctx.info dict, or None for none
    (the preview drawn with QPainter on the CPU)."""
    if info is None:
        _seen[kind] = {"cpu": True}
    else:
        _seen[kind] = {"renderer": info.get("GL_RENDERER", ""), "vendor": info.get("GL_VENDOR", ""),
                       "version": info.get("GL_VERSION", "")}


def seen():
    return dict(_seen)


def probe():
    """Make a hidden context of the filters' (the way fx.check does), record it as "filters". The error text, or None."""
    try:
        from . import fx
        mgl, ctx = fx.make_context()
    except Exception as exc:
        return str(exc)
    try:
        note("filters", ctx.info)
    finally:
        ctx.release()
    return None


def hardware_encoders(names):
    """ffmpeg's hardware video encoders among names (the encoder names of formats.encoders()), sorted; [] when None."""
    return sorted(n for n in (names or ()) if any(k in n for k in HARDWARE_KEYS) and
                  any(c in n for c in ("264", "hevc", "265", "av1")))


def describe_context(c):
    if c.get("cpu"):
        return tr("CPU（QPainter，沒有用 GPU 繪圖）")
    parts = [c.get("renderer") or "?"]
    if c.get("vendor"):
        parts.append(c["vendor"])
    if c.get("version"):
        parts.append(c["version"])
    return " · ".join(parts)


def report(seen_, encoders, enabled=True):
    """([(label, text)], warning or ""): the lines of the block. seen_: seen(); encoders: formats.encoders() (a set or None)."""
    rows = []
    for kind, label in (("preview", tr("預覽")), ("filters", tr("濾鏡與匯出"))):
        c = seen_.get(kind)
        if c:
            rows.append((label, describe_context(c)))
    if not rows:
        rows.append((tr("繪圖"), tr("還沒有用到（開啟專案並預覽後出現，或按「測試」）")))
    hw = hardware_encoders(encoders)
    rows.append((tr("ffmpeg 硬體編碼"), tr("、", "list").join(hw) if hw else (tr("沒有") if encoders is not None else tr("查不到"))))
    warning = ""
    soft = [c for c in seen_.values() if not c.get("cpu") and is_software(c.get("renderer"))]
    if soft:
        warning = tr("正在用軟體繪圖（CPU 在畫）：{r}。常見原因：沒有安裝顯卡驅動、遠端桌面或虛擬機器、"
                     "Windows 的「Microsoft Basic Render Driver」，或 Linux 上的 llvmpipe。").format(r=soft[0].get("renderer", ""))
    elif not enabled or any(c.get("cpu") for c in seen_.values()):
        warning = tr("目前用 CPU 繪圖。確認上面的「使用 GPU 加速」有勾，且電腦支援 OpenGL 3.3。")
    return rows, warning
