"""Shader prewarm: after the program starts, the filters' shaders are compiled ahead by a process of their own
(python -m kiasecut.prewarm), so the first use of a filter waits less.

Nothing is handed back: what the graphics driver compiles stays in its own disk cache, and the program's compile of the
same source later is read from there. A process rather than a thread: it never holds this program's Python lock, never
touches its GL contexts, a driver that crashes in it takes only it along, and it is simply ended when the program closes.
So the source must be the very one the renderer compiles (fx.shader_source with the same sampled parameters and @bake
constants). Fused node shaders (fuse.py) are not prewarmed: which nodes are glued together is only known while drawing.

Prewarm (the program's end) sends one job at a time and sends none while the user or the preview is at work. Where it
cannot run - OpenGL ES / Android, the driver's disk cache switched off, no context in the other process, or that
process on another card than the preview's - nothing happens and everything is as it was.

Protocol (a line of JSON each way). The process first writes {"renderer": GL_RENDERER}; then for each job
{"ref": ..., "items": [...] or null, "sampled": [...], "baked": [[name, value], ...] or null, "variants": bool}
it writes {"ok": bool}. baked null: the filter's defaults; variants: not those settings but each one that differs from
them in one @bake menu or tick.
"""
import collections
import glob
import json
import os
import subprocess
import sys
import threading
import time

from . import fx, sysmem

START_DELAY_S = 4.0                 # the program (and the project it opens) goes first
BUSY_POLL_S = 0.25
PAUSE_CLOSE_S = 20.0                # kept waiting this long, the process is closed (it holds 150 - 250 MB)
NEEDED_FREE = 1536 << 20            # with less of the system's memory free than this, it waits
CHILD_MAX_RSS = 1536 << 20          # the process ends itself past this (a runaway shader compile once took 10 GB)
CHILD_MAX_JOB_S = 120.0             # ... or when one job takes longer
MAX_RESTARTS = 3                    # the process may die this often (the job it died at is left out)


def allowed():
    """Whether prewarming is worth trying here at all."""
    if sys.platform == "android" or fx.use_gles() or os.environ.get("KIASECUT_PREWARM") == "0":
        return False
    on = ("1", "true", "yes")
    if any(os.environ.get(k, "").lower() in on for k in ("MESA_SHADER_CACHE_DISABLE", "MESA_GLSL_CACHE_DISABLE")):
        return False                                    # (nothing would be kept: the compiling would only be done twice)
    if os.environ.get("__GL_SHADER_DISK_CACHE") == "0":
        return False
    return fx.missing() is None


# -- what to compile --------------------------------------------------------------------------------------------
def job(ref, items=None, sampled=(), baked=None, variants=False):
    return {"ref": ref, "items": list(items) if items else None, "sampled": sorted(sampled),
            "baked": None if baked is None else [[n, v] for n, v in baked], "variants": bool(variants)}


def _bakes(path):
    """Whether the filter file at path may have @bake settings (read as text: it is the other process that parses it)."""
    try:
        with open(path, encoding="utf-8") as fh:
            return "@bake" in fh.read()
    except (OSError, UnicodeDecodeError):
        return False


def builtin_jobs():
    """Every filter that comes with the program: at its default settings the node editor's first, then the library's (the
    effects panel's thumbnails compile most of those anyway: fxthumbs.py) and the helpers a graph runs by itself; last the
    other settings of the ones with @bake."""
    def files(folder, helpers):
        prefix = folder + "/" if folder else ""
        for path in sorted(glob.glob(os.path.join(fx.PKG, folder, "*.glsl"))):
            name = os.path.splitext(os.path.basename(path))[0]
            if not name.startswith("_template") and name.startswith("_") == helpers:
                yield path, fx.BUILTIN + prefix + name
    found = [x for folder, helpers in (("nodes", False), ("", False), ("", True)) for x in files(folder, helpers)]
    return [job(ref) for _p, ref in found] + [job(ref, variants=True) for path, ref in found if _bakes(path)]


def project_jobs(proj):
    """The shaders project proj's effects run, with the settings they have: plain effects with their pictures read as
    colours or numbers, and every filter node of the node effects. (Settings as at each clip's start.)"""
    from . import nodegraph, project

    def settings(d, stored):
        return fx.baked_values(d, {p.name: fx.uniform_value(p, stored(p.name), 0.0) for p in d.params if p.name in d.bakes})

    out = []
    for c in project.all_clips(proj):
        for e in c.get("effects") or ():
            try:
                params = e.get("params") or {}
                if e.get("filter") == fx.GRAPH:
                    graph = nodegraph.flatten(e["graph"])
                    linked = {}                          # node -> the sockets of it something that gives a picture is linked to
                    for link in graph["links"]:
                        src = graph["nodes"].get(link["from"])
                        if src is None or nodegraph.gives_params(src, link.get("out")) or src["type"] in nodegraph.WORDS \
                                or src["type"] == nodegraph.SOUND_SOURCE:
                            continue
                        linked.setdefault(link["to"], set()).add(link["socket"])
                    for nid, node in graph["nodes"].items():
                        if node["type"] == nodegraph.SOUND_LEVEL:           # (drawn as a 數值 node)
                            node = {"type": nodegraph.FILTER, "ref": nodegraph.CONSTANTS["float"]}
                        if node["type"] != nodegraph.FILTER or node.get("mute"):
                            continue
                        d = fx.for_node(node)
                        if d.error or getattr(d, "cpu_only", False):       # (a value node has no shader)
                            continue
                        sampled = [p.name for p in d.params
                                   if p.type in fx.SOURCE_TYPES and p.type not in nodegraph.CONTROL_TYPES
                                   and nodegraph.PARAM + p.name in linked.get(nid, ())]
                        out.append(job(node["ref"], node.get("items") if d.dynamic or node.get("items") else None, sampled,
                                       settings(d, lambda name, nid=nid: params.get(nodegraph.param_key(nid, name)))))
                else:
                    d = fx.get(e["filter"])
                    if d.error:
                        continue                         # (a sound effect, or a filter file that is gone or broken)
                    types = {p.name: p.type for p in d.params}
                    sampled = [n for n in e.get("sources") or {} if types.get(n) in fx.SOURCE_TYPES]
                    out.append(job(e["filter"], None, sampled, settings(d, params.get)))
            except Exception:                            # (one effect that cannot be read must not stop the rest)
                continue
    return out


def key_of(j):
    """What tells job j from another: a filter file's size and time are part of it (an edited file is compiled again)."""
    stamp = None
    if not j["ref"].startswith(fx.BUILTIN):
        try:
            st = os.stat(j["ref"])
            stamp = [st.st_mtime_ns, st.st_size]
        except OSError:
            pass
    return json.dumps([j, stamp], sort_keys=True, ensure_ascii=False)


def _one_change_away(d, baked):
    """The settings of filter d's @bake menus and ticks that differ from baked in one of them (all their combinations are
    far too many - a Voronoi texture has 160 - and a node is changed one menu at a time)."""
    by = {p.name: p for p in d.params}
    out = []
    for i, (name, now) in enumerate(baked):
        p = by[name]
        choices = range(len(p.items)) if p.type == "menu" else (0, 1) if p.type == "bool" else ()
        out += [baked[:i] + ((name, v),) + baked[i + 1:] for v in choices if v != now]
    return out


def sources(j):
    """[(fragment shader, vertex shader or None)] of job j: the very texts fx.Engine compiles."""
    node = {"ref": j["ref"]}
    if j.get("items"):
        node["items"] = j["items"]
    d = fx.for_node(node)
    if d.error:
        raise fx.FilterError(d.error)
    types = {p.name: p.type for p in d.params}
    sampled = tuple(sorted(n for n in j.get("sampled") or () if types.get(n) in fx.SOURCE_TYPES))
    first = tuple((n, v) for n, v in j["baked"]) if j.get("baked") is not None else fx.baked_values(d, {})
    settings = _one_change_away(d, first) if j.get("variants") else [first]
    out = []
    for baked in settings:
        out.append((fx.shader_source(d, sampled, baked), None))
        if d.particles:
            vertex, fragment = fx.particle_sources(d, sampled, baked)
            out.append((fragment, vertex))
    return out


# -- the program's end ------------------------------------------------------------------------------------------
class Prewarm:
    """Compiles jobs ahead. busy(): whether the user or the preview is at work now (asked from this object's thread);
    card(): the GL_RENDERER the preview draws on, or None when that is not known."""

    def __init__(self, busy=None, card=None, delay=START_DELAY_S):
        self.busy = busy or (lambda: False)
        self.card = card or (lambda: None)
        self.delay = delay
        self.cv = threading.Condition()
        self.queues = (collections.deque(), collections.deque(), collections.deque())      # the project's, the user's, the built-in ones
        self.seen = set()               # keys of the jobs done or waiting
        self.total = self.done = 0      # of the jobs given since the queues were last empty
        self.failed = 0
        self.proc = None
        self.given_up = False           # it cannot run here
        self.quit = False
        self.restarts = 0
        self.thread = None
        self.working = False            # a job is being compiled, or the next is about to be

    # -- called from the UI thread ------------------------------------------------------------------------------
    def _add(self, rank, jobs, first=False):
        with self.cv:
            if self.quit or self.given_up:
                return
            fresh = []
            for j in jobs:
                k = key_of(j)
                if k not in self.seen:
                    self.seen.add(k)
                    fresh.append(j)
                elif first:                       # (waiting further back: it comes forward)
                    for q in self.queues[rank:]:
                        same = next((x for x in q if x == j), None)
                        if same is not None:
                            q.remove(same)
                            self.total -= 1
                            fresh.append(same)
                            break
            if not fresh:
                return
            if first:
                self.queues[rank].extendleft(reversed(fresh))
            else:
                self.queues[rank].extend(fresh)
            self.total += len(fresh)
            if self.thread is None:
                self.thread = threading.Thread(target=self._run, name="shader prewarm", daemon=True)
                self.thread.start()
            self.cv.notify()

    def builtins(self):
        self._add(2, builtin_jobs())

    def user_filters(self, paths):
        """The Library's filter files (told again whenever the list is read again: only new and edited ones are compiled)."""
        self._add(1, [job(p) for p in paths] + [job(p, variants=True) for p in paths if _bakes(p)])

    def project(self, proj):
        """A project was opened: what it uses comes first."""
        try:
            jobs = project_jobs(proj)
        except Exception:
            return
        self._add(0, jobs, first=True)

    def progress(self):
        """(jobs done, jobs in all) while there is work, else None."""
        with self.cv:
            return (self.done, self.total) if self.working and self.total else None

    def stop(self):
        with self.cv:
            self.quit = True
            proc = self.proc
            self.cv.notify_all()
        if proc is not None:
            try:
                proc.kill()                 # (the driver's cache is written whole or not at all)
            except OSError:
                pass
        if self.thread is not None:
            self.thread.join(2.0)
        if proc is not None:
            try:
                proc.wait(2.0)
            except (OSError, subprocess.SubprocessError):
                pass

    # -- this object's thread -----------------------------------------------------------------------------------
    def _wait(self, seconds):
        with self.cv:
            if not self.quit:
                self.cv.wait(seconds)

    def _held(self):
        """Whether no job is to be sent now."""
        try:
            if self.busy():
                return True
        except Exception:
            return True
        free = sysmem.available()
        return free is not None and free[0] < NEEDED_FREE

    def _start(self):
        env = dict(os.environ)
        pkg_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        env["PYTHONPATH"] = pkg_root + os.pathsep + env.get("PYTHONPATH", "")
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0)
        proc = subprocess.Popen([sys.executable, "-m", "kiasecut.prewarm"], env=env, stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, creationflags=flags)
        with self.cv:
            if self.quit:
                proc.kill()
            self.proc = proc
        hello = json.loads(proc.stdout.readline() or b"null")
        if not hello:
            raise OSError("no OpenGL in the prewarm process")
        card = self.card()
        if card and hello["renderer"] != card:          # (another card than the preview's: what it compiles would not be used)
            self.given_up = True
            raise OSError(f"the prewarm process is on {hello['renderer']}, the preview on {card}")

    def _end_process(self, kill=False):
        with self.cv:
            proc, self.proc = self.proc, None
        if proc is None:
            return
        try:
            if kill:
                proc.kill()
            proc.stdin.close()                          # (it ends by itself: the driver writes its cache out first)
            proc.wait(10.0)
        except (OSError, ValueError, subprocess.SubprocessError):
            try:
                proc.kill()
                proc.wait(2.0)
            except (OSError, subprocess.SubprocessError):
                pass
        finally:
            proc.stdout.close()

    def _next(self):
        with self.cv:
            return next(((rank, q.popleft()) for rank, q in enumerate(self.queues) if q), None)

    def _run(self):
        try:
            end = time.monotonic() + self.delay
            while not self.quit and time.monotonic() < end:
                self._wait(end - time.monotonic())
            held_since = None
            while not self.quit and not self.given_up:
                with self.cv:
                    if not any(self.queues):
                        self.working, self.total, self.done = False, 0, 0
                        idle = True
                    else:
                        idle = False
                if idle:
                    self._end_process()
                    with self.cv:
                        while not self.quit and not any(self.queues):
                            self.cv.wait()
                    continue
                if self._held():
                    now = time.monotonic()
                    held_since = held_since or now
                    if now - held_since > PAUSE_CLOSE_S:
                        self._end_process()
                    self.working = False
                    self._wait(BUSY_POLL_S)
                    continue
                held_since = None
                if self.proc is None:
                    try:
                        self._start()
                    except (OSError, ValueError, KeyError):
                        self.given_up = True
                        break
                got = self._next()
                if got is None:
                    continue
                self.working = True
                try:
                    self.proc.stdin.write(json.dumps(got[1]).encode("ascii") + b"\n")
                    self.proc.stdin.flush()
                    reply = json.loads(self.proc.stdout.readline() or b"null")
                    if reply is None:
                        raise OSError("the prewarm process ended")
                    self.failed += not reply["ok"]
                except (OSError, ValueError, KeyError, AttributeError):
                    if self.quit:
                        break
                    self.failed += 1                    # (the job it ended at is left out)
                    self._end_process(kill=True)
                    self.restarts += 1
                    self.given_up = self.restarts > MAX_RESTARTS
                with self.cv:
                    self.done += 1
        finally:
            self.working = False
            self._end_process(kill=self.quit or self.given_up)


# -- the other process ------------------------------------------------------------------------------------------
def _watch(began):
    """End the process when a compile runs away: too much memory, or no end to it. (ctypes lets go of Python's lock
    while the driver compiles, so this thread keeps running.)"""
    page = os.sysconf("SC_PAGE_SIZE") if hasattr(os, "sysconf") else 0
    while True:
        time.sleep(0.2)
        if began[0] is not None and time.monotonic() - began[0] > CHILD_MAX_JOB_S:
            os._exit(3)
        if page:
            try:
                with open("/proc/self/statm", encoding="ascii") as fh:
                    if int(fh.read().split()[1]) * page > CHILD_MAX_RSS:
                        os._exit(3)
            except (OSError, ValueError, IndexError):
                page = 0


def main():
    out = os.fdopen(os.dup(1), "wb")
    os.dup2(2, 1)                           # anything a library prints goes to stderr, not into the replies
    if hasattr(os, "nice"):
        os.nice(10)                         # (the driver's own compiling threads, made after this, take it over)
    try:
        with open("/proc/self/oom_score_adj", "w", encoding="ascii") as fh:
            fh.write("800")                 # (short of memory, the system ends this process first)
    except OSError:
        pass

    def say(what):
        out.write(json.dumps(what).encode("ascii") + b"\n")
        out.flush()
    try:
        _mgl, ctx = fx.make_context()
    except fx.FilterError as exc:
        print(exc, file=sys.stderr)
        return 1
    if not fx.precompile("#version 330\nout vec4 c;\nvoid main() { c = vec4(1.0); }"):
        print("fx.precompile does not work here", file=sys.stderr)
        return 1                            # (the GL functions cannot be reached: nothing could be compiled ahead)
    say({"renderer": ctx.info.get("GL_RENDERER", "")})
    began = [None]
    threading.Thread(target=_watch, args=(began,), daemon=True).start()
    for line in sys.stdin.buffer:
        began[0] = time.monotonic()
        try:
            ok = True
            for fragment, vertex in sources(json.loads(line)):
                ok = fx.precompile(fragment, vertex) and ok
        except Exception as exc:            # (a filter file that is broken, gone or half written)
            print(exc, file=sys.stderr)
            ok = False
        began[0] = None
        say({"ok": ok})
    ctx.release()
    return 0


if __name__ == "__main__":
    sys.exit(main())
