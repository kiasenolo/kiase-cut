"""Themes (主題): the colours of the whole program as named roles (design/theme-editor.md).

The built-in theme is the look the program always had (read-only). The user's own are files

    <root>/preset/theme/<name>.json
        {"format": "kiasecut-theme", "version": 1, "name": ..., "colors": {"accent": "#ff3355", ...}}

colors: only the roles that differ from the default; a role's value is "#rgb", "#rrggbb" or "#rrggbbaa"
(accent: also "auto", the system's accent colour). The one in use is remembered in the settings ("theme":
"builtin" or "user:<name>"). hex(role) / q(role) are what painters read; apply() puts a theme in use
(the painters' module constants are set again by refresh()).
"""
import json
import os
import re
import sys

from .i18n import N_, tr

SUBDIR = os.path.join("preset", "theme")
EXT = ".json"
FORMAT = "kiasecut-theme"
VERSION = 1
BUILTIN = "builtin"
BUILTIN_NAME = N_("預設")
SETTING = "theme"
BAD_CHARS = '\\/:*?"<>|'
AUTO = "auto"

# (group, [(id, 中文, English, default)])
GROUPS = [
    (N_("背景"), [
        ("window", N_("視窗底"), "Window", "#050505"),
        ("panel", N_("面板"), "Panel", "#111111"),
        ("panel_alt", N_("面板（交替列）"), "Panel, alternate", "#1a1a1a"),
        ("bar", N_("列"), "Bar", "#161616"),
        ("chrome", N_("選單列與狀態列"), "Menu and status bars", "#0b0b0b"),
        ("raised", N_("浮起的面板"), "Raised (menus, tips)", "#1a1a1a"),
        ("line", N_("分隔線"), "Separator", "#000000"),
        ("border", N_("方塊的邊框"), "Group border", "#262626"),
        ("frame", N_("控制項的框"), "Control frame", "#404042"),
        ("groove", N_("滑桿的溝"), "Slider groove", "#4d4d4d"),
        ("handle", N_("把手、分隔線上的滑鼠"), "Handles and hovered sashes", "#808080"),
    ]),
    (N_("文字"), [
        ("text", N_("文字"), "Text", "#ffffff"),
        ("text_muted", N_("次要文字"), "Muted text", "#8e8e94"),
        ("text_faint", N_("淡文字（刻度）"), "Faint text (ticks)", "#6a6a72"),
    ]),
    (N_("強調與狀態"), [
        ("accent", N_("強調色"), "Accent", AUTO),
        ("danger", N_("危險、播放頭"), "Danger, playhead", "#ff4d4f"),
        ("warning", N_("警告"), "Warning", "#ffb020"),
        ("info", N_("資訊"), "Info", "#6fb3ff"),
        ("ok", N_("正常"), "OK", "#52ffae"),
        ("marker", N_("提示、吸附線"), "Hint, snap line", "#ffd34d"),
    ]),
    (N_("時間軸"), [
        ("tl_ruler", N_("尺規"), "Ruler", "#1e1e21"),
        ("tl_header", N_("軌道標頭"), "Track header", "#242427"),
        ("tl_header_sel", N_("選取的軌道標頭"), "Selected track header", "#3a3a42"),
        ("tl_guide", N_("拖放的輔助線"), "Drop guides", "#e6e6e6"),
    ]),
    (N_("節點編輯器"), [
        ("ne_canvas", N_("畫布"), "Canvas", "#080808"),
        ("ne_body", N_("節點的身體"), "Node body", "#1a1a1a"),
        ("ne_head", N_("轉接點的身體"), "Reroute body", "#262626"),
        ("ne_field", N_("欄位底"), "Field", "#0a0a0a"),
        ("ne_link", N_("連線"), "Link", "#b3b3b3"),
    ]),
    (N_("預覽"), [
        ("pv_surround", N_("畫布外"), "Outside the canvas", "#2a2a2f"),
        ("pv_edge", N_("畫布邊緣"), "Canvas edge", "#5a5a62"),
        ("pv_gizmo", N_("控制點"), "Gizmos", "#4fc3f7"),
        ("pv_guide", N_("參考線"), "Guides", "#00eeff"),
    ]),
]
ROLES = [r[0] for _, rows in GROUPS for r in rows]
DEFAULT = {r[0]: r[3] for _, rows in GROUPS for r in rows}
NAMES = {r[0]: (r[1], r[2]) for _, rows in GROUPS for r in rows}

_HEX = re.compile(r"^#([0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
SYSTEM_ACCENT = "#a4fef8"          # (look.apply sets the platform's)

_theme = dict(DEFAULT)             # role -> the colour in use (accent resolved)
_changes = {}                      # the roles of the theme in use that differ from the default
_name = BUILTIN


def norm(value):
    """A colour as '#rrggbb' or '#rrggbbaa' (lower case, 3 digits widened); ValueError when it is not one."""
    if not isinstance(value, str):
        raise ValueError(str(value))
    v = value.strip()
    if v.lower() == AUTO:
        return AUTO
    m = _HEX.match(v)
    if not m:
        raise ValueError(value)
    d = m.group(1).lower()
    if len(d) == 3:
        d = "".join(c * 2 for c in d)
    return "#" + d


def qcolor(value):
    """The QColor of '#rrggbb[aa]' (Qt's own 8-digit form is #aarrggbb: not used here)."""
    from PySide6.QtGui import QColor
    if len(value) == 9:
        return QColor(int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16), int(value[7:9], 16))
    return QColor(value)


def hex(role):
    return _theme[role]


def q(role):
    """A new QColor of the role's colour in the theme in use."""
    return qcolor(_theme[role])


def css(role):
    """The role's colour for a style sheet."""
    v = _theme[role]
    if len(v) == 9:
        return "rgba(%d, %d, %d, %d)" % (int(v[1:3], 16), int(v[3:5], 16), int(v[5:7], 16), int(v[7:9], 16))
    return v


def resolved(colors):
    out = dict(DEFAULT)
    out.update(colors)
    if out["accent"] == AUTO:
        out["accent"] = SYSTEM_ACCENT
    return out


def set_system_accent(colour):
    global SYSTEM_ACCENT
    SYSTEM_ACCENT = colour
    use(_changes, _name)


def use(colors, name=BUILTIN):
    """Put the theme `colors` (the changes from the default) in use; refresh() sets the painters' constants."""
    global _theme, _changes, _name
    _changes, _name = dict(colors), name
    _theme = resolved(_changes)
    refresh()


def current():
    return dict(_changes)


def current_name():
    return _name


# --- painters' module constants: module -> {constant: (role, kind)}; kind "hex" a string, "q" a QColor ---
BINDINGS = {}


def bind(module, **constants):
    """The constants of `module` that follow a role: NAME="role" or NAME=("role", "q")."""
    BINDINGS.setdefault(module, {}).update(constants)
    _set_module(module)


def _set_module(module):
    mod = sys.modules.get(module)
    if mod is None:
        return
    for name, spec in BINDINGS[module].items():
        role, kind = (spec, "hex") if isinstance(spec, str) else spec
        setattr(mod, name, q(role) if kind == "q" else _theme[role])


_listeners = []


def on_change(method):
    """Call the bound method when a theme is put in use (for what keeps a colour in a Qt object: a view's background)."""
    import weakref
    _listeners.append(weakref.WeakMethod(method))


def refresh():
    for module in BINDINGS:
        _set_module(module)
    for ref in list(_listeners):
        fn = ref()
        if fn is None:
            _listeners.remove(ref)
        else:
            try:
                fn()
            except RuntimeError:                  # (a Qt object already deleted)
                _listeners.remove(ref)


# --- the style sheet and palette ---
_MARK = re.compile(r"@([a-z][a-z_]*)\b")
OLD_TEXT = "#ffffff"


def sheet(template):
    """`template`'s @role marks filled with the theme's colours; @text_rgb: the text's "r, g, b"."""
    def fill(m):
        role = m.group(1)
        if role == "text_rgb":
            c = qcolor(_theme["text"])
            return "%d, %d, %d" % (c.red(), c.green(), c.blue())
        if role == "accent_dim":
            return dim(_theme["accent"], 0.3, _theme["panel"])
        return css(role) if role in _theme else m.group(0)
    return _MARK.sub(fill, template)


def dim(colour, part=0.3, under="#111111"):
    a, b = qcolor(colour), qcolor(under)
    from PySide6.QtGui import QColor
    return QColor(*(round(y + (x - y) * part) for x, y in zip(a.getRgb()[:3], b.getRgb()[:3]))).name()


def follows(role, old):
    """The palette colour `old` (KDE's) while the role still has the default colour, else the theme's."""
    return old if _theme[role] == DEFAULT[role] or (role == "accent" and _theme[role] == SYSTEM_ACCENT) else _theme[role]


# --- the user's themes (files) ---
def folder_in(root):
    return os.path.join(root, SUBDIR)


def user_key(name):
    return "user:" + name


def title(key):
    kind, _, rest = key.partition(":")
    return tr(BUILTIN_NAME) if kind == BUILTIN else rest


def clean_name(name):
    name = "".join("_" if ch in BAD_CHARS or ord(ch) < 32 else ch for ch in name).strip().strip(".")
    if not name:
        raise ValueError(tr("名稱不能是空的"))
    if name in (BUILTIN_NAME, tr(BUILTIN_NAME)):
        raise ValueError(tr("「{name}」是內建的主題的名稱").format(name=name))
    return name


def path_of(where, name):
    return os.path.join(where, name + EXT)


def list_user(where):
    try:
        names = [f[:-len(EXT)] for f in os.listdir(where) if f.lower().endswith(EXT) and not f.startswith(".")]
    except OSError:
        return []
    return sorted(names, key=str.casefold)


def differences(colors):
    """The part of a colour map that differs from the default, as it is stored."""
    return {r: v for r, v in colors.items() if r in DEFAULT and norm(v) != DEFAULT[r]}


def parse(data):
    """(colors, notes) of a theme's stored form; ValueError when it is not one or a colour is malformed.
    Roles this program does not know are left out, with a note."""
    if not isinstance(data, dict) or data.get("format") != FORMAT:
        raise ValueError(tr("不是 KiaseCut 的主題檔"))
    if data.get("version") != VERSION:
        raise ValueError(tr("這個主題檔的版本（{v}）這個程式讀不了").format(v=data.get("version")))
    colors = data.get("colors")
    if not isinstance(colors, dict):
        raise ValueError(tr("主題檔裡沒有 colors"))
    out, notes = {}, []
    for role, value in colors.items():
        if role not in DEFAULT:
            notes.append(tr("不認得的顏色「{role}」，略過").format(role=role))
            continue
        try:
            v = norm(value)
        except ValueError:
            raise ValueError(tr("「{role}」的顏色「{v}」格式不對（要 #rrggbb 或 #rrggbbaa）").format(role=role, v=value)) from None
        if role != "accent" and v == AUTO:
            raise ValueError(tr("「{role}」的顏色「{v}」格式不對（要 #rrggbb 或 #rrggbbaa）").format(role=role, v=value))
        if v != DEFAULT[role]:
            out[role] = v
    return out, notes


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        raise ValueError(tr("讀不到主題檔：{exc}").format(exc=exc)) from exc


def read(where, name):
    return parse(_load(path_of(where, name)))


def _write_file(path, name, colors):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    data = {"format": FORMAT, "version": VERSION, "name": name, "colors": dict(sorted(colors.items()))}
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return path


def write(where, name, colors):
    return _write_file(path_of(where, name), name, colors)


def rename(where, old, new):
    if os.path.exists(path_of(where, new)):
        raise ValueError(tr("已經有叫「{new}」的主題").format(new=new))
    colors, _ = read(where, old)
    write(where, new, colors)
    os.remove(path_of(where, old))


def remove(where, name):
    os.remove(path_of(where, name))


def free_name(where, base):
    taken = {n.casefold() for n in list_user(where)}
    name, i = base, 1
    while name.casefold() in taken or name in (BUILTIN_NAME, tr(BUILTIN_NAME)):
        i += 1
        name = f"{base} {i}"
    return name


def export_to(path, name, colors):
    _write_file(path, name, colors)


def import_from(where, path):
    """Copy the theme file at path into the user's themes under its own name (made free); (name, notes)."""
    data = _load(path)
    colors, notes = parse(data)
    base = clean_name(str(data.get("name") or os.path.splitext(os.path.basename(path))[0]))
    name = free_name(where, base)
    write(where, name, colors)
    return name, notes


def load_active(where, settings):
    """Use the theme the settings remember (the default when it is gone or broken): its key."""
    key = str(settings.value(SETTING, BUILTIN) or BUILTIN)
    colors = {}
    if key.startswith("user:"):
        try:
            colors, _ = read(where, key[5:])
        except (ValueError, OSError):
            key = BUILTIN
    else:
        key = BUILTIN
    use(colors, key)
    return key
