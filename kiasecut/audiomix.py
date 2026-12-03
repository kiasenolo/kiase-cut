"""Preview audio: decode each sounding clip's source range once, mix per frame.

Follows the export rules (build.py / MLT): a clip plays source time source_start + t,
volume and fades apply as in build.Builder.audio, and an MP3's start_time (encoder delay)
shifts its sound later. A clip with a speed (project.speed) plays its source faster or slower
- resampled, so the pitch follows, as a tape would (with 保持音高, clip["keep_pitch"], it is
time-stretched once at its own pitch instead: stretch.stretch_all) - and so does everything inside a compound
clip with a speed; a frozen clip (凍結幀) is silent. Decoding runs in a background thread; clips not decoded yet are
silent until they are.

A project that processes its sound (soundfx.used: effects, buses, sends, pans) is mixed by
soundgraph.Engine, which takes each clip's sound from mix_window here and sends it through.
"""
import hashlib
import os
import subprocess
import threading
import time

import numpy as np

from . import curves, normalize, project, soundfx, soundgraph, stretch
from .build import audio_stream, audio_streams, find_ffmpeg, media_start

RATE, CHANNELS = 48000, 2
RETRY_S = 30.0                   # a file found to have no sound is tried again this long after (Mixer.failed)
SAVE_REST_S = 2.0                # a range cut out of one already read is written to the cache once the edits rest this long
US = 1_000_000


def Source_of(clip, start_us, win, rate):
    """The Source of a clip in a processed mix (its track's gain is the engine's fader)."""
    return Source(clip, start_us, win, 1.0, rate)


class Source:
    def __init__(self, clip, start_us, win, gain=1.0, rate=1.0):
        self.clip = clip
        self.gain = gain                      # track gains (and mute / solo) above it
        self.start_us = start_us              # clip start on the mixed timeline
        self.rate = rate                      # clip time per mixed time (compounds with a speed above it)
        self.win = win                        # (lo, hi) us where it may sound
        self.pcm = None                       # int16 [n, 2] once decoded
        self.offset = 0                       # samples of leading silence (encoder delay)
        sp = project.speed(clip)
        self.pitched = bool(clip.get("keep_pitch")) and abs(sp - 1.0) > 1e-9 and not clip.get("speed_curve")

    def key(self):
        return key_of(self.clip)

    def dkey(self):
        """What its decoded sound is kept under: the source range, and with 保持音高 the speed it
        was stretched to (that sound is already at the clip's pace)."""
        return self.key() + (("pitch", project.speed(self.clip)) if self.pitched else ())


def key_of(c):
    """(file, first source us, source us decoded, sound stream): the source range clip c plays."""
    return (c["media"]["path"], c.get("source_start_us", 0), round(c["duration_us"] * project.speed(c)),
            audio_stream(c))


def cache_path(cache_dir, key):
    """The file the decoded sound of a source range (key_of) is kept in."""
    path, src_us, dur_us, stream = key
    st = os.stat(path)
    name = hashlib.sha1(repr((path, st.st_size, st.st_mtime, src_us, dur_us)
                             + ((stream,) if stream else ())).encode()).hexdigest()[:16]
    return os.path.join(cache_dir, "audio", name + ".npy")


def decode(cache_dir, key):
    """(int16 [n, 2] pcm, samples of leading silence) of a source range (key_of), decoded once
    into the cache's audio folder."""
    path, src_us, dur_us, stream = key
    cached = cache_path(cache_dir, key)
    lead = media_start(path, stream)                    # the stream's first sample time
    offset = max(0, round((lead - src_us / US) * RATE))
    if os.path.exists(cached):
        return np.load(cached), offset
    start = max(src_us / US, lead)
    r = subprocess.run([find_ffmpeg(), "-v", "error", "-ss", f"{start:.6f}", "-t", f"{dur_us / US + 0.1:.6f}",
                        "-i", path, "-map", f"0:a:{stream}", "-vn", "-f", "s16le", "-ac", str(CHANNELS), "-ar", str(RATE), "-"],
                       capture_output=True, timeout=120 + dur_us / US / 5)   # (an hour off a USB drive)
    if r.returncode != 0 and not r.stdout:
        raise RuntimeError(r.stderr.decode(errors="replace")[-300:])
    pcm = np.frombuffer(r.stdout, np.int16)
    pcm = pcm[: len(pcm) // CHANNELS * CHANNELS].reshape(-1, CHANNELS).copy()
    os.makedirs(os.path.dirname(cached), exist_ok=True)  # (the project's cache may have been cleared)
    np.save(cached, pcm)
    return pcm, offset


def sources(tracks, offset_us=0, win=(0, float("inf")), gain=1.0, only=None, rate=1.0, level=()):
    """Every clip that makes sound, compound clips included, with its timeline placement.
    only: one of tracks, to hear that track alone (as it sounds in the mix: an export's stem);
    level: the tracks 參考 tracks sound on (project.level_tracks).
    Inside a compound clip with a speed, its content's time runs rate times the mix's: a clip
    at content time s sounds at offset_us + s / rate."""
    out = []
    for tr in tracks:
        if only is not None and tr is not only:
            continue
        g = gain * project.sounds(tr, tracks, level)
        if g <= 0:
            continue
        for c in tr["clips"]:
            s = offset_us + c["start_us"] / rate
            e = s + c["duration_us"] / rate
            lo, hi = max(s, win[0]), min(e, win[1])
            if hi <= lo or project.frozen(c) is not None:            # (a frozen clip is silent)
                continue
            if c["type"] in ("audio", "video") and c.get("media"):
                out.append(Source(c, s, (lo, hi), g, rate))
            elif project.is_group(c):                                    # a group's clips: in its content's time
                out += sources(c["tracks"], s - c.get("source_start_us", 0) / rate, (lo, hi), g, rate=rate, level=level)
            elif c["type"] == "compound" and not project.is_static(c):     # a static one is a picture
                inner = rate * project.speed(c)
                out += sources(c["compound"]["tracks"], s - c.get("source_start_us", 0) / inner, (lo, hi), g,
                               rate=inner)
    return out


def _stamp(path):
    """(size, modified) of a file - what tells one file at a path from the next - or None when there is none."""
    try:
        st = os.stat(path)
    except OSError:
        return None
    return st.st_size, st.st_mtime


class Mixer:
    engine = None                             # soundgraph.Engine while the view processes its sound

    def __init__(self, cache_dir):
        self.cache_dir = cache_dir
        self.dir = os.path.join(cache_dir, "audio")
        os.makedirs(self.dir, exist_ok=True)
        self.decoded = {}                     # key -> (pcm, offset)
        self.stamps = {}                      # key -> its file's stamp when it was read
        self.unsaved = set()                  # keys cut out of another's sound, not in the cache folder yet
        self.saver = None                     # the timer that will write them
        self.failed = {}                      # key -> (its file's stamp, when) of the sources whose file has no sound (a silent video)
        self.sources = []
        self.lock = threading.Lock()
        self.queue = []
        self.decoding = False                 # one source is being decoded now
        self.thread = None
        self.master = 1.0                     # the project's master volume

    def set_view(self, view, only=None):
        """only: one of the view's tracks, to mix that track alone."""
        self.master = float(view.get("master_gain", 1.0))
        engine = None
        with self.lock:
            if soundfx.used(view) or view.get("meter_channels"):     # (the 聲音 page's meters need the engine)
                engine = self.engine or soundgraph.Engine(Source_of)
                engine.set_view(view, only["id"] if only is not None else None)
                srcs = engine.sources()
            else:
                srcs = sources(view["tracks"], only=only, level=project.level_tracks(view))
            self.engine = engine
            for s in srcs:
                k = s.dkey()
                if k in self.decoded or self._cut_out(s):
                    s.pcm, s.offset = self.decoded[k]
                elif k in self.failed:
                    # a file with no sound in it stays silent until it is another file (or RETRY_S have gone by): every edit
                    # and every tick of a drag comes through here, and each used to start ffmpeg again for every such video
                    stamp, when = self.failed[k]
                    if stamp == _stamp(k[0]) and time.monotonic() - when < RETRY_S:
                        s.pcm, s.offset = np.zeros((0, CHANNELS), np.int16), 0
                    else:
                        del self.failed[k]
            self.sources = srcs
            self.queue = [s for s in srcs if s.pcm is None]
        if self.queue and (self.thread is None or not self.thread.is_alive()):
            self.thread = threading.Thread(target=self._decode_all, daemon=True)
            self.thread.start()
        self._save_later()

    def _cut_out(self, s):
        """Take s's sound from a range already read that holds all of it (a clip just split or
        trimmed plays part of what was read), so it sounds at once. Call with the lock held."""
        k = s.dkey()
        path, src_us, dur_us, stream = k[:4]
        sp = k[5] if s.pitched else 1.0               # (保持音高: the kept sound is at the clip's pace)
        for o, (pcm, offset) in self.decoded.items():
            if o[0] != path or o[3] != stream or o[4:] != k[4:] or not len(pcm):
                continue
            lead = media_start(path, stream)
            a, held = max(src_us / US, lead), max(o[1] / US, lead)      # where each one's sound begins
            if a < held or a + dur_us / US > held + o[2] / US + 0.001 or self.stamps.get(o) != _stamp(path):
                continue
            i = round((a - held) * RATE / sp)
            part = pcm[i:i + round((dur_us / US + 0.1) * RATE / sp)]
            self.decoded[k] = (part, round(max(0, round((lead - src_us / US) * RATE)) / sp))
            self.stamps[k] = self.stamps[o]
            if not s.pitched:
                self.unsaved.add(k)
            return True
        return False

    def _save_later(self):
        """Write the ranges cut out of others to the cache folder, where the next opening of the
        project reads them - once the edits rest (a drag makes a new range at every tick)."""
        if self.saver is not None:
            self.saver.cancel()
            self.saver = None
        if self.unsaved:
            self.saver = threading.Timer(SAVE_REST_S, self._save)
            self.saver.daemon = True
            self.saver.start()

    def _save(self):
        with self.lock:
            keys = {s.dkey() for s in self.sources} & self.unsaved      # (those still in the project)
            parts = [(k, self.decoded[k][0]) for k in keys]
            self.unsaved = set()
        for k, pcm in parts:
            try:
                cached = cache_path(self.cache_dir, k)
                if not os.path.exists(cached):
                    os.makedirs(os.path.dirname(cached), exist_ok=True)
                    with open(cached + ".part", "wb") as fh:
                        np.save(fh, pcm)
                    os.replace(cached + ".part", cached)
            except OSError:                             # gone or no room: read from the file next time
                pass

    def pending(self):
        """How many sources' sound is still to be read."""
        with self.lock:
            return len(self.queue) + self.decoding

    def _decode_all(self):
        while True:
            with self.lock:
                self.decoding = False
                if not self.queue:
                    break
                s = self.queue.pop(0)
                if s.dkey() in self.decoded or self._cut_out(s):    # (a longer range may have arrived)
                    s.pcm, s.offset = self.decoded[s.dkey()]
                    continue
                self.decoding = True
            stamp = _stamp(s.key()[0])
            try:
                pcm, offset = self._decode(s)
            except Exception:                           # silent for now; the next set_view tries again...
                path = s.key()[0]
                mute = os.path.exists(path) and not audio_streams(path)     # ...but not a file that has no sound in it
                with self.lock:
                    if mute:
                        self.failed[s.dkey()] = (_stamp(path), time.monotonic())
                    for o in self.sources + [s]:
                        if o.pcm is None and o.dkey() == s.dkey():
                            o.pcm, o.offset = np.zeros((0, CHANNELS), np.int16), 0
                continue
            normalize.remember(s.key(), pcm)
            if s.pitched:                               # 保持音高: stretched to the clip's pace once
                sp = project.speed(s.clip)
                pcm, offset = stretch.stretch_all(pcm, sp), round(offset / sp)
            with self.lock:
                self.decoded[s.dkey()] = (pcm, offset)
                self.stamps[s.dkey()] = stamp
                for o in self.sources:
                    if o.dkey() == s.dkey():
                        o.pcm, o.offset = pcm, offset
        if self.unsaved:
            self._save_later()

    def _decode(self, s):
        return decode(self.cache_dir, s.key())

    def mix(self, frame, fps):
        """PCM bytes (s16 stereo) for one frame."""
        a = round(frame * RATE / fps)
        b = round((frame + 1) * RATE / fps)
        with self.lock:
            srcs = list(self.sources)
            if self.engine is not None:
                acc = self.engine.render(a, b) * (32768.0 * self.master)
                return np.clip(acc, -32768, 32767).astype(np.int16).tobytes()
        acc = mix_window(srcs, b - a, frame / fps * US, self.master)
        return np.clip(acc, -32768, 32767).astype(np.int16).tobytes()


def mix_window(srcs, n, t_us, master=1.0):
    """n samples (float32 [n, 2], not clipped) of the decoded sources srcs starting at mixed
    time t_us: volumes, fades, speeds and 標準化 as the clips sound."""
    acc = np.zeros((n, CHANNELS), np.float32)
    t_frame = t_us
    for s in srcs:
        if s.pcm is None or not (s.win[0] <= t_frame < s.win[1]):
            continue
        c = s.clip
        t = (t_frame - s.start_us) * s.rate         # time into the clip
        g = curves.value(c.get("volume", 1.0), t) * s.gain
        if normalize.target(c) is not None:         # 標準化: on top of 音量
            g *= normalize.gain_of(c, normalize.peak(s.key(), s.pcm))
        fi, fo, dur = c.get("fade_in_us", 0), c.get("fade_out_us", 0), c["duration_us"]
        if fi and t < fi:
            g *= max(0.0, t / fi)
        if fo and t > dur - fo:
            g *= max(0.0, (dur - t) / fo)
        if g <= 0:
            continue
        sp = 1.0 if s.pitched else project.speed(c)    # (保持音高: decoded at the clip's pace already)
        step = s.rate * sp                          # source samples per mixed sample
        if c.get("speed_curve"):                    # 曲線變速: each sample where the curve has got to
            pos = project.curve_source_offsets(c, t + np.arange(n) * s.rate * US / RATE) / US * RATE - s.offset
            ok = (pos >= 0) & (pos < len(s.pcm) - 1)
            if ok.any():
                i = pos[ok].astype(np.int64)
                f = (pos[ok] - i)[:, None]
                acc[ok] += (s.pcm[i] * (1 - f) + s.pcm[i + 1] * f) * g
        elif abs(step - 1.0) < 1e-9:
            i0 = round(t * sp / US * RATE) - s.offset    # sample index into the decoded range
            lo, hi = max(i0, 0), min(i0 + n, len(s.pcm))
            if hi > lo:
                acc[lo - i0:hi - i0] += s.pcm[lo:hi] * g
        else:                                       # faster / slower: resampled (pitch follows)
            pos = t * sp / US * RATE - s.offset + np.arange(n) * step
            ok = (pos >= 0) & (pos < len(s.pcm) - 1)
            if ok.any():
                i = pos[ok].astype(np.int64)
                f = (pos[ok] - i)[:, None]
                acc[ok] += (s.pcm[i] * (1 - f) + s.pcm[i + 1] * f) * g
    return acc * master


def stem_tracks(view):
    """The tracks heard in the mix (not muted, not silenced by another's solo) that have a
    clip making sound: one stem file each."""
    return [tr for tr in view["tracks"] if project.sounds(tr, view["tracks"]) > 0 and sources([tr])]
