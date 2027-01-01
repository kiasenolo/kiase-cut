"""What of a project saved by an older KiaseCut may look or sound different now, clip by clip: found() goes through the project (a clip at
a time: the interface does it bit by bit) and looked() asks the files that some of it turns on (a question to ffprobe each: not on the interface's thread).

Each kind was settled at a version of the file format (UNTIL): a project saved at it or after was made with things as they are now.

Only the sound can be given back what it was: more than two channels used to be turned down to fit (5.1: 7.7 dB) in the preview and in
KiaseCut's own exports, though not in MLT's. quieter() is the volume that sounds as that did. The others were drawn wrong, or by other
times than the file's own, and nothing in a project says that."""
import copy
import dataclasses
import os
import re
import subprocess
import sys

from PySide6.QtGui import QTransform

from . import build, canvasgeo, curves, fx, fxreach, lfo, normalize, project, render, soundfx, videoreader
from .i18n import N_

SOUND, RATE, REACH, SOURCE, LFO = "sound", "rate", "reach", "source", "lfo"
UNTIL = {SOUND: 22, RATE: 22, REACH: 24, SOURCE: 24, LFO: 14}
WHY = {SOUND: N_("多聲道的聲音變大"),
       RATE: N_("可變幀率：畫面可能差幾格"),
       REACH: N_("效果拿得到畫布外的內容，邊緣可能不同"),
       SOURCE: N_("節點圖裡的複合片段，效果的位置可能不同"),
       LFO: N_("LFO 在結尾停頓時完全不動")}
MOMENTS = 12                          # at most so many moments of a clip are looked at for REACH


@dataclasses.dataclass(frozen=True)
class Found:
    kid: str                          # the compound the clip is in
    cid: str
    kind: str
    path: str = ""                    # the file it turns on (SOUND, RATE)
    stream: int = 0
    level: float = 1.0                # SOUND: how loud it was, of what it is now


def _moments(c):
    """Clip times to look at clip c at: its beginning, middle and end, and its position's keyframes."""
    dur = c.get("duration_us") or 0
    at = {0, dur // 2, max(0, dur - 1)}
    for v in (c.get("transform") or {}).values():
        if curves.is_animated(v):
            at |= {k[0] for k in v["keys"] if 0 <= k[0] < dur}
    at = sorted(at)
    return at if len(at) <= MOMENTS else [at[i * (len(at) - 1) // (MOMENTS - 1)] for i in range(MOMENTS)]


def _reaches(c, W, H, fps):
    """Whether an effect of clip c brings in something of it that lies off the canvas (render.room_round)."""
    effects = c.get("effects") or []
    if c.get("transform") is None or not any(project.effect_on(e) and fxreach.moves(e) for e in effects):
        return False
    if c.get("parent") or c.get("links") or any(str(k).startswith("transform.") for k in c.get("expr") or ()):
        return True                                           # (something else moves it: where to is not worked out here)
    for t in _moments(c):
        b = canvasgeo.layer_box(c, W, H, t, fps)
        if b.w > 0 and b.h > 0 and render.room_round(c, effects, t, QTransform().translate(b.cx, b.cy).rotateRadians(b.rot),
                                                     (b.w, b.h), W, H, 1.0) is not None:
            return True
    return False


_SAME = re.compile(r"vec4 effect\(vec2 uv\)|src\(uv\)|//.*")        # what of a shader only says that it reads the pixel it draws


def _placed(e):
    """Whether effect e draws by where a pixel is in the frame, not only by what is round it."""
    try:
        refs = [n["ref"] for n in e["graph"]["nodes"].values() if n.get("type") == "filter"] if e.get("graph") else [e["filter"]]
        return any(re.search(r"\buv\b|\bresolution\b", _SAME.sub("", fx.get(r).code or "")) for r in refs)
    except (KeyError, fx.FilterError):
        return True


def _has_effects(p, kid, seen):
    """Whether something in compound kid, or in one shown there, has an effect that goes by the place in the picture (暗角, 像素化): those
    were put in the wrong one."""
    if kid in seen or kid not in p["compounds"]:
        return False
    seen.add(kid)
    return any(any(project.effect_on(e) and _placed(e) for e in c.get("effects") or ()) or _has_effects(p, project.ref_of(c), seen)
               for t in project.all_tracks(p["compounds"][kid]["tracks"], inline=False) for c in t["clips"])


def _sourced(p, c):
    """Whether a node graph of clip c with a reach (延伸範圍) has a compound with effects for a source."""
    for e in c.get("effects") or ():
        kids = [s.get("compound_id") for s in (e.get("sources") or {}).values() if isinstance(s, dict) and s.get("kind") == "compound"]
        if kids and project.effect_on(e) and fxreach.graph_margin(e) and any(_has_effects(p, kid, set()) for kid in kids):
            return True
    return False


def _held_fade(c):
    """Whether an LFO of clip c stands still at its end while it fades out, or is not faded in yet."""
    specs = list((c.get("expr") or {}).values())
    for _path, e in soundfx.entries(c.get("sound_effects")):
        specs += (e.get("expr") or {}).values()
    return any(lfo.is_lfo(s) and s.get("amp") and s.get("hold", 0) > 0 and
               (s.get("fade_out", 0) > 0 or s.get("fade", 0) + s["hold"] > c["duration_us"] / curves.US) for s in specs)


def clips_of(p):
    """[(compound id, clip, the size of the canvas it is on, where the clip's level begins on the one it is seen in)] of project p."""
    comps, held = p["compounds"], {}
    for kid, comp in comps.items():
        for t in project.all_tracks(comp["tracks"], inline=False):
            for c in t["clips"]:
                if project.is_group(c) and c.get("compound_id"):
                    held.setdefault(c["compound_id"], (kid, c))
    out = []
    for kid, comp in comps.items():
        up, at, seen = kid, 0, set()
        while comps[up].get("canvas") == "parent" and up in held and up not in seen:       # (a group's: the level the group is on)
            seen.add(up)
            up, g = held[up]
            at += g["start_us"] - (g.get("source_start_us") or 0)
        size = comps[up].get("width") or p["width"], comps[up].get("height") or p["height"]
        clips = [c for t in project.all_tracks(comp["tracks"], inline=False) for c in t["clips"]]
        out += [(kid, c, size, at) for c in sorted(clips, key=lambda c: c["start_us"])]
    return out


def found(p, was, clips=None):
    """Project p, loaded from a file of version was, gone through: after each of its clips (clips_of) the [Found] of it - SOUND and RATE of
    every one whose file may be of the kind (looked() tells). A clip that is not as it should be is passed over: the project opens all the same."""
    kinds = {k for k, until in UNTIL.items() if was < until}
    odd = 0
    for kid, c, size, _at in (clips_of(p) if clips is None else clips) if kinds else ():
        out = []
        try:
            path = (c.get("media") or {}).get("path") or ""
            if SOUND in kinds and path and c["type"] in ("audio", "video") and "volume" in c and c["volume"] != 0 and normalize.target(c) is None:
                out.append(Found(kid, c["id"], SOUND, path, int(c.get("audio_stream") or 0)))
            if RATE in kinds and path and c["type"] == "video":
                out.append(Found(kid, c["id"], RATE, path))
            for kind, test in ((REACH, lambda: _reaches(c, *size, p["fps"])), (SOURCE, lambda: _sourced(p, c)), (LFO, lambda: _held_fade(c))):
                if kind in kinds and test():
                    out.append(Found(kid, c["id"], kind))
        except Exception as exc:
            odd += 1
            if odd <= 3:                                      # (a project that is odd all over does not fill the log)
                print(f"kiasecut: clip {c.get('id')}: whether it looks as before could not be found out ({type(exc).__name__}: {exc})", file=sys.stderr)
        yield out


_levels = {}                          # channel layout -> was_level's answer
USUAL = {3: "2.1", 4: "4.0", 5: "5.0", 6: "5.1", 7: "6.1", 8: "7.1"}              # (what ffmpeg takes so many channels for when the file does not say)


def _layout(path, stream, channels):
    _code, out, _err = build.run([build.find_ffprobe(), "-v", "error", "-select_streams", f"a:{stream}", "-show_entries", "stream=channel_layout",
                                  "-of", "default=nk=1:nw=1", path], timeout=30)
    said = out.decode("utf-8", "replace").strip()
    return said if said and said != "unknown" else USUAL.get(channels, f"{channels}c")


def was_level(layout, channels):
    """How loud sound of that channel layout was of what it is now: ffmpeg folds one short sound both ways, as it did for the 16 bits it was
    read as then (turned down so that all channels fit) and as build.sound_input has it now."""
    if layout not in _levels:
        each = "|".join(["0.02"] * channels)
        top = []
        for fmt in ("s16", "flt"):
            _code, out, err = build.run([build.find_ffmpeg(), "-v", "error", "-f", "lavfi", "-i", f"aevalsrc={each}:c={layout}:s=48000:d=0.1",
                                         "-af", f"aformat=sample_fmts={fmt}:channel_layouts=stereo", "-f", "f32le", "-"], timeout=30)
            got = memoryview(out[:len(out) // 4 * 4]).cast("f")
            if not len(got):
                raise ValueError(err.decode("utf-8", "replace").strip() or f"no sound of {layout}")
            top.append(max(map(abs, got)))
        _levels[layout] = top[0] / top[1]
    return _levels[layout]


def looked(rows):
    """(the rows that are so, now that their files were looked at; how many files are not there to look at)."""
    out, gone, told = [], set(), {}
    for r in rows:
        if not r.path:
            out.append(r)
            continue
        if not os.path.exists(r.path):
            gone.add(r.path)
            continue
        key = (r.kind, r.path, r.stream)
        if key not in told:
            told[key] = None
            try:
                if r.kind == RATE:
                    told[key] = 1.0 if (videoreader.info(r.path) or {}).get("uneven") else None
                else:
                    stream = r.stream if r.stream < len(build.audio_streams(r.path)) else 0          # (as build.audio_stream)
                    n = build.sound_info(r.path, stream)["channels"]
                    told[key] = was_level(_layout(r.path, stream, n), n) if n > 2 else None
            except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
                print(f"kiasecut: {r.path}: whether it is shown or heard as before could not be found out ({exc})", file=sys.stderr)
        if told[key] is not None:
            out.append(dataclasses.replace(r, level=told[key]))
    return out, len(gone)


# -- the volume as it was ----------------------------------------------------------------------------
def quieter(volume, k):
    """A clip's volume (a number, or its keyframes) times k, a copy."""
    v = copy.deepcopy(volume)
    if curves.is_animated(v):
        for key in v["keys"]:
            for i in (1, 3, 5):                               # (its value and how far up its handles go)
                if len(key) > i:
                    key[i] *= k
        return v
    if isinstance(v, dict):
        return dict(v, value=v.get("value", 0.0) * k)
    return v * k


def put_volume(p, wanted):
    """The clips of project p in wanted {(compound id, clip id): volume} get that volume."""
    for kid, comp in p["compounds"].items():
        for t in project.all_tracks(comp["tracks"], inline=False):
            for c in t["clips"]:
                if (kid, c["id"]) in wanted:
                    c["volume"] = copy.deepcopy(wanted[kid, c["id"]])
