"""按鍵行為: what a mouse button (or the wheel) with keys held does, area by area - no widgets here, only the map, so it
can be shared by other programs later.

A binding is (area, button, modifiers, gesture) -> action:

    area      "all" (全部: everywhere, unless an area says otherwise) or one of AREAS
    button    left, middle, right, back (側鍵 1), forward (側鍵 2), wheel
    mods      a frozenset of "ctrl", "shift", "alt", "meta"
    gesture   drag (pressed and held / dragged), click, double, wheel
    action    "none" (不做事), a view's own (ACTIONS: pan, zoom, scroll...), "remap:<button>" (當成另一個鍵: the button
              is that one, for the whole press: 側鍵 1 = 中鍵) or "cmd:<command id>" (a command of shortcuts.py, 執行快速鍵指令)

Which binding a press means (`find`): only bindings of its button and gesture, in its area or in "all", whose keys are
all held. The one with the most keys wins (Ctrl+Shift+wheel, when there is one, beats Ctrl+wheel); with as many, the
area's beats "all"; then the one higher up in the list. So the keys held besides a binding's do not stop it
(Ctrl+Alt+wheel is Alt+wheel when there is no Ctrl+Alt+wheel), which is how the views worked before this map - except
in the areas of EXACT (the value fields), where only the very keys count. A view asks `candidates` and does the first
it can (a binding it has no use for, the next one).

A set is a list of bindings. The built-in ones (PRESETS: KiaseCut 預設 - exactly what the program did before there
was this map - and those of other programs) cannot be changed; the user's are files

    <root>/preset/mouse/<name>.json
        {"kiasecut_mouse": 1, "name": ..., "bindings": [{"area": ..., "button": ..., "mods": [...], "gesture": ...,
                                                          "action": ...}, ...]}

remembered in the settings as SETTING ("builtin", "preset:<id>", "user:<name>"), like keysets.py does it for the keys.
"""
import json
import os
from collections import namedtuple

from .i18n import N_, tr

Binding = namedtuple("Binding", "area button mods gesture action")

AREAS = (("all", N_("全部")), ("timeline", N_("時間線")), ("preview", N_("預覽")), ("view3d", N_("3D 視角")),
         ("node", N_("節點編輯器")), ("sound_node", N_("聲音節點編輯器")), ("curve", N_("曲線編輯器")),
         ("keysheet", N_("關鍵幀面板")), ("panel", N_("面板・清單")), ("fields", N_("數值欄位")))
AREA_IDS = tuple(a for a, _ in AREAS)
EXACT = frozenset({"fields"})          # (areas where only the very keys held count)

BUTTONS = (("left", N_("左鍵")), ("middle", N_("中鍵")), ("right", N_("右鍵")), ("back", N_("側鍵 1")),
           ("forward", N_("側鍵 2")), ("wheel", N_("滾輪")))
BUTTON_IDS = tuple(b for b, _ in BUTTONS)
PRESS_BUTTONS = BUTTON_IDS[:-1]

MODS = (("ctrl", "Ctrl"), ("shift", "Shift"), ("alt", "Alt"), ("meta", "Meta"))
MOD_IDS = tuple(m for m, _ in MODS)

GESTURES = (("drag", N_("拖曳")), ("click", N_("點擊")), ("double", N_("雙擊")), ("wheel", N_("滾動")))
GESTURE_IDS = tuple(g for g, _ in GESTURES)

# the views' own actions: id -> (words, the gestures it is for)
ACTIONS = {
    "pan": (N_("平移畫面"), ("drag",)),
    "zoom": (N_("縮放畫面"), ("drag", "wheel")),
    "orbit": (N_("3D 旋轉"), ("drag",)),
    "backdrop": (N_("移動背景圖"), ("drag",)),
    "scroll": (N_("捲動"), ("wheel",)),
    "hscroll": (N_("橫向捲動"), ("wheel",)),
    "zoom_v": (N_("縱向縮放"), ("wheel",)),         # (the timeline's track height, the curves' value range)
    "value": (N_("改值"), ("wheel",)),
}
NONE = "none"
NONE_TEXT = N_("不做事")
REMAP, COMMAND = "remap:", "cmd:"
REMAP_TEXT, COMMAND_TEXT = N_("當成另一個鍵"), N_("執行快速鍵指令")

# what each area's view can do (the editor offers these; "all" offers every one)
AREA_ACTIONS = {
    "timeline": ("pan", "zoom", "scroll", "hscroll", "zoom_v"),
    "preview": ("pan", "zoom", "scroll", "hscroll"),
    "view3d": ("orbit", "pan", "zoom", "scroll", "hscroll"),
    "node": ("pan", "zoom", "backdrop", "scroll", "hscroll"),
    "sound_node": ("pan", "zoom", "scroll", "hscroll"),
    "curve": ("pan", "zoom", "scroll", "hscroll", "zoom_v"),
    "keysheet": ("pan", "zoom", "scroll", "hscroll", "zoom_v"),
    "panel": ("pan",),
    "fields": ("value",),
    "all": tuple(ACTIONS),
}

CANNOT = {("keysheet", "zoom", "drag")}               # (the keyframe panel zooms with the wheel only)


def can(area, action, gesture):
    """Whether the view of area does action on gesture (a view's own action; "all": whichever view does it)."""
    return (action in AREA_ACTIONS.get(area, ()) and gesture in ACTIONS[action][1]
            and (area, action, gesture) not in CANNOT)


def B(area, button, mods, gesture, action):
    """A binding; mods as "ctrl+shift" or "" (the tables below)."""
    return Binding(area, button, frozenset(m for m in mods.split("+") if m), gesture, action)


def W(area, mods, action):
    return B(area, "wheel", mods, "wheel", action)


def M(area, mods, action):
    return B(area, "middle", mods, "drag", action)


# --- KiaseCut 預設: what each view did before (the order matters where two bindings of as many keys are both held) ---
_DEFAULT = (
    M("timeline", "ctrl", "zoom"), M("timeline", "", "pan"),
    W("timeline", "alt", "zoom_v"), W("timeline", "ctrl", "zoom"), W("timeline", "shift", "hscroll"), W("timeline", "", "scroll"),
    M("preview", "ctrl", "zoom"), M("preview", "", "pan"),
    W("preview", "", "zoom"),
    M("view3d", "ctrl", "zoom"), M("view3d", "shift", "pan"), M("view3d", "", "orbit"),
    W("view3d", "shift", "scroll"), W("view3d", "ctrl", "hscroll"), W("view3d", "", "zoom"),
    M("node", "alt", "backdrop"), M("node", "", "pan"),
    W("node", "shift", "hscroll"), W("node", "ctrl", "scroll"), W("node", "", "zoom"),
    M("sound_node", "", "pan"),
    W("sound_node", "shift", "hscroll"), W("sound_node", "ctrl", "scroll"), W("sound_node", "", "zoom"),
    M("curve", "ctrl", "zoom"), M("curve", "", "pan"),
    W("curve", "alt", "zoom_v"), W("curve", "ctrl", "zoom"), W("curve", "shift", "hscroll"), W("curve", "", "scroll"),
    M("keysheet", "", "pan"),
    W("keysheet", "alt", "zoom_v"), W("keysheet", "ctrl", "zoom"), W("keysheet", "shift", "hscroll"), W("keysheet", "", "scroll"),
    M("panel", "", "pan"),
    W("fields", "ctrl", "value"),
)

# the node editors' wheel as 使用習慣's 「捲動畫面，Ctrl+滾輪縮放」 had it (old settings are moved over: `migrate`)
NODE_SCROLL = {area: (W(area, "ctrl", "zoom"), W(area, "shift", "hscroll"), W(area, "", "scroll"))
               for area in ("node", "sound_node")}
VALUE_DIRECT = W("fields", "", "value")              # (使用習慣's 「直接改」: the wheel alone changes a value too)


def _with(base, areas, rows):
    """base with the wheel / middle-drag bindings of these areas replaced by rows (a preset of another program)."""
    out = [b for b in base if not (b.area in areas and (b.button, b.gesture) in (("wheel", "wheel"), ("middle", "drag")))]
    return tuple(out) + tuple(rows)


# --- other programs (their defaults on Windows / Linux; what has no counterpart here is KiaseCut's) ---
# Lunacy / Figma: the canvas scrolls with the wheel (Shift: sideways), Ctrl + wheel zooms, the middle button drags it
# (Space + drag stays as it is). For the preview and both node editors.
_CANVAS = ("preview", "node", "sound_node")
_LUNACY = _with(_DEFAULT, _CANVAS, [x for a in _CANVAS for x in (
    M(a, "alt", "backdrop") if a == "node" else None, M(a, "", "pan"),
    W(a, "ctrl", "zoom"), W(a, "shift", "hscroll"), W(a, "", "scroll")) if x is not None])
# Blender: the wheel zooms, Ctrl + wheel scrolls sideways, Shift + wheel up and down, the middle button pans the 2D
# views (orbits the 3D one; Shift + it pans), Ctrl + middle drag zooms. The keyframe panel has no drag zoom.
_BLENDER_2D = ("timeline", "preview", "node", "sound_node", "curve", "keysheet")
_BLENDER = _with(_DEFAULT, _BLENDER_2D, [x for a in _BLENDER_2D for x in (
    M(a, "ctrl", "zoom") if a != "keysheet" else None, M(a, "alt", "backdrop") if a == "node" else None, M(a, "", "pan"),
    W(a, "ctrl", "hscroll"), W(a, "shift", "scroll"), W(a, "", "zoom")) if x is not None])
# Premiere Pro / DaVinci Resolve: on the timeline the wheel scrolls along time, Alt + wheel zooms it, Ctrl + wheel
# (Premiere) and Shift + wheel (Resolve) scroll the tracks up and down.
_PREMIERE = _with(_DEFAULT, ("timeline",), [
    M("timeline", "ctrl", "zoom"), M("timeline", "", "pan"),
    W("timeline", "alt", "zoom"), W("timeline", "ctrl", "scroll"), W("timeline", "shift", "scroll"),
    W("timeline", "", "hscroll")])

BUILTIN = "builtin"
BUILTIN_NAME = N_("KiaseCut 預設")
PRESETS = (("lunacy", "Lunacy / Figma", _LUNACY), ("blender", "Blender", _BLENDER),
           ("premiere", "Premiere / Resolve", _PREMIERE))
BY_KEY = {pid: (title_, rows) for pid, title_, rows in PRESETS}

SUBDIR = os.path.join("preset", "mouse")
EXT = ".json"
FORMAT = 1
SETTING = "mouse_set"
BAD_CHARS = '\\/:*?"<>|'


def preset_key(pid):
    return "preset:" + pid


def user_key(name):
    return "user:" + name


PRESET_KEYS = tuple(preset_key(pid) for pid, _t, _r in PRESETS)


def built_in(key):
    return key == BUILTIN or key in PRESET_KEYS


def preset_rows(key):
    """The bindings of a built-in set (KiaseCut 預設 for anything else)."""
    if key.startswith("preset:") and key[7:] in BY_KEY:
        return list(BY_KEY[key[7:]][1])
    return list(_DEFAULT)


def default():
    return list(_DEFAULT)


def title(key):
    kind, _, rest = key.partition(":")
    if kind == "preset" and rest in BY_KEY:
        return tr(BY_KEY[rest][0])
    return tr(BUILTIN_NAME) if kind == BUILTIN else rest


# --- the words --------------------------------------------------------------------------------------
def area_text(area):
    return tr(dict(AREAS).get(area, area))


def button_text(button):
    return tr(dict(BUTTONS).get(button, button))


def gesture_text(gesture):
    return tr(dict(GESTURES).get(gesture, gesture))


def mods_text(mods):
    return "+".join(name for m, name in MODS if m in mods)


def action_text(action):
    """The action as written in the table (a command by its label, a remap by the button)."""
    if action == NONE:
        return tr(NONE_TEXT)
    if action.startswith(REMAP):
        return tr("當成{button}").format(button=button_text(action[len(REMAP):]))
    if action.startswith(COMMAND):
        from . import shortcuts
        cmd = shortcuts.BY_ID.get(action[len(COMMAND):])
        return tr("指令：{name}").format(name=tr(cmd.label) if cmd else action[len(COMMAND):])
    return tr(ACTIONS[action][0]) if action in ACTIONS else action


def describe(b):
    """One binding in words: 「時間線：Ctrl+中鍵 拖曳 → 縮放」."""
    keys = "+".join(([mods_text(b.mods)] if b.mods else []) + [button_text(b.button)])
    return tr("{area}：{keys} {gesture} → {action}").format(area=area_text(b.area), keys=keys,
                                                           gesture=gesture_text(b.gesture), action=action_text(b.action))


# --- checking -----------------------------------------------------------------------------------------
def gestures_of(button):
    return ("wheel",) if button == "wheel" else ("drag", "click", "double")


def valid(b):
    """Whether binding b makes sense (a known area / button / key / gesture / action, the action fit for the gesture)."""
    if b.area not in AREA_IDS or b.button not in BUTTON_IDS or b.gesture not in gestures_of(b.button):
        return False
    if not set(b.mods) <= set(MOD_IDS):
        return False
    a = b.action
    if a == NONE:
        return True
    if a.startswith(REMAP):
        return b.gesture == "drag" and a[len(REMAP):] in PRESS_BUTTONS and a[len(REMAP):] != b.button
    if a.startswith(COMMAND):
        from . import shortcuts
        return a[len(COMMAND):] in shortcuts.BY_ID
    return a in ACTIONS and b.gesture in ACTIONS[a][1]


def slot(b):
    return (b.area, b.button, b.mods, b.gesture)


def conflicts(rows):
    """The indexes of rows that share area, button, keys and gesture with another row."""
    seen = {}
    for i, b in enumerate(rows):
        seen.setdefault(slot(b), []).append(i)
    return {i for idx in seen.values() if len(idx) > 1 for i in idx}


# --- which binding a press means ----------------------------------------------------------------------
def candidates(rows, area, button, mods, gesture):
    """The bindings a press means, the best first (see the module's text)."""
    mods = frozenset(mods)
    exact = area in EXACT
    found = []
    for i, b in enumerate(rows):
        if b.button != button or b.gesture != gesture or b.area not in (area, "all"):
            continue
        if not (b.mods == mods if exact else b.mods <= mods):
            continue
        found.append((-len(b.mods), b.area != area, i, b))
    found.sort(key=lambda x: x[:3])
    return [x[3] for x in found]


def find(rows, area, button, mods, gesture):
    """The action of the best binding, or None (no binding: the view does what it always does)."""
    got = candidates(rows, area, button, mods, gesture)
    return got[0].action if got else None


# --- the map in use ------------------------------------------------------------------------------------
class State:
    def __init__(self):
        self.key = BUILTIN
        self.rows = default()
        self.listeners = []

    def set(self, key, rows):
        self.key = key
        self.rows = [b for b in rows if valid(b)]
        for fn in list(self.listeners):
            fn()


state = State()


def rows():
    return state.rows


def actions(area, button, mods, gesture):
    """The actions of the bindings for this press in the map in use, the best first."""
    return [b.action for b in candidates(state.rows, area, button, mods, gesture)]


# --- files ----------------------------------------------------------------------------------------------
def folder_in(root):
    return os.path.join(root, SUBDIR)


def to_data(name, rows_):
    return {"kiasecut_mouse": FORMAT, "name": name,
            "bindings": [{"area": b.area, "button": b.button, "mods": [m for m in MOD_IDS if m in b.mods],
                          "gesture": b.gesture, "action": b.action} for b in rows_]}


def parse(data):
    """(bindings, notes) of a set's stored form; ValueError when it is not one. A binding this program cannot use is
    left out, with a note."""
    if not isinstance(data, dict) or "kiasecut_mouse" not in data:
        raise ValueError(tr("不是 KiaseCut 的按鍵行為檔"))
    if data["kiasecut_mouse"] != FORMAT:
        raise ValueError(tr("這個按鍵行為檔的版本（{v}）這個程式讀不了").format(v=data["kiasecut_mouse"]))
    items = data.get("bindings")
    if not isinstance(items, list):
        raise ValueError(tr("按鍵行為檔裡沒有 bindings"))
    out, notes = [], []
    for item in items:
        try:
            b = Binding(str(item["area"]), str(item["button"]), frozenset(str(m) for m in item.get("mods", ())),
                        str(item["gesture"]), str(item["action"]))
        except (KeyError, TypeError):
            notes.append(tr("看不懂的一行，略過"))
            continue
        if not valid(b):
            notes.append(tr("用不了的「{what}」，略過").format(what=f"{b.area} {b.button} {b.gesture} {b.action}"))
            continue
        out.append(b)
    return out, notes


def _load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError) as exc:
        raise ValueError(tr("讀不到按鍵行為檔：{exc}").format(exc=exc)) from exc


def path_of(where, name):
    return os.path.join(where, name + EXT)


def list_user(where):
    try:
        names = [f[:-len(EXT)] for f in os.listdir(where) if f.lower().endswith(EXT) and not f.startswith(".")]
    except OSError:
        return []
    return sorted(names, key=str.casefold)


def read(where, name):
    return parse(_load(path_of(where, name)))


def _write_file(path, name, rows_):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(to_data(name, rows_), fh, ensure_ascii=False, indent=1)
    os.replace(tmp, path)
    return path


def write(where, name, rows_):
    return _write_file(path_of(where, name), name, rows_)


def remove(where, name):
    os.remove(path_of(where, name))


def export_to(path, name, rows_):
    _write_file(path, name, rows_)


def _built_in_names():
    names = {BUILTIN_NAME, tr(BUILTIN_NAME)}
    for _pid, t, _r in PRESETS:
        names |= {t, tr(t)}
    return names


def clean_name(name):
    """A set name fit for a file name, or ValueError."""
    name = "".join("_" if ch in BAD_CHARS or ord(ch) < 32 else ch for ch in name).strip().strip(".")
    if not name:
        raise ValueError(tr("名稱不能是空的"))
    if name in _built_in_names():
        raise ValueError(tr("「{name}」是內建的組的名稱").format(name=name))
    return name


def free_name(taken, base):
    """base, or base 2, base 3 ... the first not in taken (names) nor a built-in one's."""
    taken = {n.casefold() for n in taken}
    name, i = base, 1
    while name.casefold() in taken or name in _built_in_names():
        i += 1
        name = f"{base} {i}"
    return name


def import_from(where, path):
    """Copy the set file at path into the user's sets under its own name (made free): (name, notes)."""
    data = _load(path)
    rows_, notes = parse(data)
    base = clean_name(str(data.get("name") or os.path.splitext(os.path.basename(path))[0]))
    name = free_name(list_user(where), base)
    write(where, name, rows_)
    return name, notes


# --- the settings ------------------------------------------------------------------------------------------
MIGRATED_NAME = N_("我的按鍵行為")


def migrate(where, settings):
    """使用習慣 had two of these choices (the node editors' wheel, the wheel on a value) before there was this map: a
    user who changed them gets a set of their own with them, in use, so nothing they had changes. The key of that set, or
    None (nothing to move over; done once: the settings then remember a set)."""
    if settings.value(SETTING, None) not in (None, ""):
        return None
    node = str(settings.value("habit_node_wheel", "zoom") or "zoom")
    value = str(settings.value("habit_value_wheel", "ctrl") or "ctrl")
    if node != "scroll" and value != "direct":
        return None
    rows_ = default()
    if node == "scroll":
        for area, new in NODE_SCROLL.items():
            rows_ = list(_with(rows_, (area,), [b for b in rows_ if b.area == area and b.button == "middle"] + list(new)))
    if value == "direct":
        rows_.append(VALUE_DIRECT)
    name = tr(MIGRATED_NAME)
    if where:
        name = free_name(list_user(where), name)
        try:
            write(where, name, rows_)
        except OSError:
            state.set(user_key(name), rows_)          # (in use for now all the same)
            return user_key(name)
    settings.setValue(SETTING, user_key(name))
    state.set(user_key(name), rows_)
    return user_key(name)


def load_active(where, settings):
    """Use the set the settings remember (KiaseCut 預設 when it is gone or broken): its key."""
    moved = migrate(where, settings)
    if moved is not None:
        return moved
    key = str(settings.value(SETTING, BUILTIN) or BUILTIN)
    rows_ = default()
    if key.startswith("user:"):
        try:
            rows_, _ = read(where, key[5:])
        except (ValueError, OSError):
            key, rows_ = BUILTIN, default()
    elif key in PRESET_KEYS:
        rows_ = preset_rows(key)
    else:
        key = BUILTIN
    state.set(key, rows_)
    return key
