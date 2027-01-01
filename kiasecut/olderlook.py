"""What of a project saved by an older KiaseCut may look or sound different now, clip by clip: found() goes through the project and
looked() asks the files that some of it turns on (a question to ffprobe each: not on the interface's thread).

Each kind was settled at a version of the file format (UNTIL): a project saved at it or after was made with things as they are now.

Only the sound can be given back what it was: more than two channels used to be turned down to fit (5.1: 7.7 dB) in the preview and in
KiaseCut's own exports, though not in MLT's. quieter() is the volume that sounds as that did. The others were drawn wrong, or by other
times than the file's own, and nothing in a project says that."""
import copy
import dataclasses
import os
import subprocess
import sys

from PySide6.QtGui import QTransform

from . import build, canvasgeo, curves, fxreach, lfo, normalize, project, render, soundfx, videoreader
from .i18n import N_

SOUND, RATE, REACH, SOURCE, LFO = "sound", "rate", "reach", "source", "lfo"
UNTIL = {SOUND: 22, RATE: 22, REACH: 24, SOURCE: 24, LFO: 14}
WHY = {SOUND: N_("多聲道的聲音變大"),
       RATE: N_("可變幀率：畫面可能差幾格"),
       REACH: N_("效果會畫出畫布外的內容，邊緣不一樣"),
       SOURCE: N_("節點圖裡的複合片段，效果的位置改正了"),
       LFO: N_("LFO 淡出在結尾停頓前就結束")}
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
    for t in _moments(c):
        b = canvasgeo.layer_box(c, W, H, t, fps)
        if b.w > 0 and b.h > 0 and render.room_round(c, effects, t, QTransform().translate(b.cx, b.cy).rotateRadians(b.rot),
                                                     (b.w, b.h), W, H, 1.0) is not None:
            return True
    return False


def _has_effects(p, kid, seen):
    """Whether something in compound kid, or in one shown there, has an effect."""
    if kid in seen or kid not in p["compounds"]:
        return False
    seen.add(kid)
    return any(any(project.effect_on(e) for e in c.get("effects") or ()) or c["type"] == "filter" or _has_effects(p, project.ref_of(c), seen)
               for t in project.all_tracks(p["compounds"][kid]["tracks"], inline=False) for c in t["clips"])


def _sourced(p, c):
    """Whether a node graph of clip c with a reach (延伸範圍) has a compound with effects for a source."""
    for e in c.get("effects") or ():
        kids = [s.get("compound_id") for s in (e.get("sources") or {}).values() if isinstance(s, dict) and s.get("kind") == "compound"]
        if kids and project.effect_on(e) and fxreach.graph_margin(e) and any(_has_effects(p, kid, set()) for kid in kids):
            return True
    return False


def _held_fade(c):
    """Whether an LFO of clip c fades out and stands still at its end."""
    specs = list((c.get("expr") or {}).values())
    for _path, e in soundfx.entries(c.get("sound_effects")):
        specs += (e.get("expr") or {}).values()
    return any(lfo.is_lfo(s) and s.get("fade_out", 0) > 0 and s.get("hold", 0) > 0 for s in specs)


def found(p, was):
    """[Found] of project p, loaded from a file of version was: SOUND and RATE of every clip whose file may be of the kind (looked() tells)."""
    kinds = {k for k, until in UNTIL.items() if was < until}
    out = []
    if not kinds:
        return out
    for kid, comp in p["compounds"].items():
        W, H = comp.get("width") or p["width"], comp.get("height") or p["height"]
        if comp.get("canvas") == "parent":                    # (a group's: the canvas is that of the level it is on)
            W, H = p["width"], p["height"]
        clips = [c for t in project.all_tracks(comp["tracks"], inline=False) for c in t["clips"]]
        for c in sorted(clips, key=lambda c: c["start_us"]):
            path = (c.get("media") or {}).get("path") or ""
            if SOUND in kinds and path and c["type"] in ("audio", "video") and "volume" in c and normalize.target(c) is None:
                out.append(Found(kid, c["id"], SOUND, path, c.get("audio_stream", 0)))
            if RATE in kinds and path and c["type"] == "video":
                out.append(Found(kid, c["id"], RATE, path))
            for kind, test in ((REACH, lambda: _reaches(c, W, H, p["fps"])), (SOURCE, lambda: _sourced(p, c)), (LFO, lambda: _held_fade(c))):
                if kind in kinds and test():
                    out.append(Found(kid, c["id"], kind))
    return out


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
def volume_of(c):
    """What clip c's volume is made of: (the number or its keyframes, what it follows or None), a copy."""
    return copy.deepcopy((c.get("volume", 1.0), (c.get("expr") or {}).get("clip.volume")))


def quieter(volume, k):
    """volume_of() times k; None when it cannot be told (it follows a parameter)."""
    v, follows = copy.deepcopy(volume)
    if curves.is_animated(v):
        for key in v["keys"]:
            for i in (1, 3, 5):                               # (its value and how far up its handles go)
                if len(key) > i:
                    key[i] *= k
    elif isinstance(v, dict):
        v["value"] = v.get("value", 0.0) * k
    else:
        v *= k
    if lfo.is_lfo(follows):
        follows["amp"] *= k
        follows["offset"] = follows.get("offset", 0.0) * k
    elif isinstance(follows, str):
        if "value" in follows:                                # (it reads the number, which is turned down already)
            return None
        follows = f"({follows}) * {k:.6f}"
    elif follows is not None:
        return None
    return v, follows


def put_volume(p, wanted):
    """The clips of project p in wanted {(compound id, clip id): volume_of()} get that volume. How many did."""
    n = 0
    for kid, comp in p["compounds"].items():
        for t in project.all_tracks(comp["tracks"], inline=False):
            for c in t["clips"]:
                if (kid, c["id"]) in wanted:
                    v, follows = copy.deepcopy(wanted[kid, c["id"]])
                    c["volume"] = v
                    if follows is not None:
                        c["expr"]["clip.volume"] = follows
                    n += 1
    return n
