"""Expressions on a clip's own numbers (表達式): clip["expr"] {"group.key": expression}, the props of
components.number_props_of (position, scale, rotation, opacity, a text's size, a mask's numbers,
volume, a shape's numbers). The expression replaces the number: it reads

    value       the number as the clip has it (its keyframes included), as the inspector shows it
    time        seconds into the clip      progress  0 - 1 along the clip      duration  its seconds
    ... and the names the renderer gives it (the parameter rack, rack.py)

so `value + wiggle(2, 30)` shakes a keyframed position, `100 * Math.abs(Math.sin(time))` pulses an
opacity. A broken expression, or one that gives no number, leaves the number as it is. Both
renderers draw the clip given by at() (a static compound's layer reads the moment it was made at: clip["expr_clock"],
project.expr_time); the editor's boxes and handles keep to the clip's own numbers.
"""
import math

from . import components, curves, expr, lfo, mapping, project, rack, racklinks


def exprs_of(c):
    """{prop: expression} of clip c that still apply (props it has)."""
    e = c.get("expr")
    return e if e else {}


def at(c, t_us, names=None):
    """Clip c as it is drawn t_us into it: the very clip when it has none of this, else a copy
    with each expression's number put in, and what its links (racklinks.py) take from the rack - and with its keyframed
    switches as they are then (project.at_switches)."""
    if c.get("links"):
        c = racklinks.apply(c, names)
    c = project.at_switches(c, t_us)
    e = exprs_of(c)
    if not e:
        return c
    out = c
    for prop, text in e.items():
        v = _followed(c, prop, text, t_us, names)
        if v is not None:
            out = components._put(out, prop, v)
    return out


def _followed(c, prop, text, t_us, names):
    """What number prop of clip c is t_us into it under text; None: the clip has not got it any more."""
    t, dur = project.expr_time(c, prop, t_us, max(c.get("duration_us") or 1, 1))
    base = {"time": t / curves.US, "progress": min(1.0, max(0.0, t / dur)), "duration": dur / curves.US, **(names or {})}
    try:
        cur = components.number_at(c, prop, t_us)
    except (KeyError, ValueError, TypeError, StopIteration):
        return None
    start = None
    if lfo.is_lfo(text) and lfo.names(text) and names is not None:
        start = getattr(names, "t_us", t_us) - t             # (where the timeline is when the LFO's clock starts; the clip's own
        if abs(start - (c["start_us"] + t_us - t)) < curves.US / 10:   # start, near it: a blurred frame is drawn at moments beside
            start = c["start_us"] + t_us - t                  # the one the names were read at)
    return follow(text, cur, base, names, t / curves.US, dur / curves.US, start)


VOLUME = "clip.volume"


def volume(c, t_us, names=None):
    """The 音量 of clip c t_us into it (1: as recorded), as the mixers hear it: its keyframes, and what it follows."""
    text = exprs_of(c).get(VOLUME)
    if text:
        v = _followed(c, VOLUME, text, t_us, names)
        if v is not None and math.isfinite(v):
            return max(0.0, v / 100)
    return curves.value(c.get("volume", 1.0), t_us)


def follow(text, cur, env, names, seconds, duration, start=None):
    """What a number that is cur becomes under text (an expression, a 映射 or an LFO); env: the
    names it reads (the rack's among them: names), seconds into what it is on, which starts at `start` of the timeline (us)."""
    if lfo.is_lfo(text):                              # an LFO of its own (lfo.py)
        return lfo.safe(text, seconds, cur, duration, rack.clock(names, start) if start is not None else None)
    if mapping.is_mapping(text):                      # bound to a parameter of the rack, through a 映射
        x = (names or {}).get(text.get("src", ""))
        if not isinstance(x, (int, float)):               # (a vector, a colour or words are no number to map)
            x = None
        return cur if x is None and text["mode"] != "js" and text.get("src") else \
            mapping.apply(text, cur if x is None else x, dict(env, value=cur))
    return expr.safe(text, dict(env, value=cur), default=cur)
