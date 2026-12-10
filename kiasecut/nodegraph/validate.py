"""What is wrong with a graph (design/node-rewrite.md, 4): links are never refused for their kind - a bad one is drawn red with its
reason and the node effect it is in is not rendered (the other effects and clips go on).

    problems(graph, sources=None) -> [Problem]         every one of them, of the graph as it is stored (groups and all)

A Problem names a link (from, out, to, socket) or a node, and says why in words for the user."""
import os

from ..i18n import N_, tr
from . import graph as G
from . import kinds as K
from . import nodetypes as NT
from . import zones as Z

KIND_NAMES = {K.INT: N_("整數"), K.FLOAT: N_("浮點"), K.BOOL: N_("開關"), K.MENU: N_("選單"), K.VEC2: N_("二維向量"), K.VEC3: N_("三維向量"),
              K.COLOR: N_("顏色"), K.STRING: N_("字串"), K.FONT: N_("字體"), K.SOUND: N_("聲音"), K.IMAGE: N_("圖像"), K.OUTLINE: N_("路徑輪廓"),
              K.CURVE: N_("曲線"), K.GRADIENT: N_("漸層"), K.LIST: N_("列表")}
PICTURE_LIKE = (K.INT, K.FLOAT, K.BOOL, K.MENU, K.VEC2, K.VEC3, K.COLOR)     # the kinds a picture filter draws as a picture (a number is a grey one)
# Two rules the user confirmed are held back until two questions are answered (design/node-rewrite.md, open items): each would stop
# effects that render today.
FIELD_INTO_SINGLE = False        # a value for every pixel into a socket that holds one: an error (Blender); today it is read at the picture's middle
MISSING_FILES = False            # a source node whose file is gone: an error; today the "not found" picture is drawn
# And one row of the table is not worked out yet: a sound as a number is "its level now", but which level is still to be said, and
# nothing measures such a link. Until it does the link is wrong - said so, not a silent 0.
SOUND_AS_NUMBER = False


class Problem:
    __slots__ = ("link", "node", "message")

    def __init__(self, message, link=None, node=None):
        self.message, self.link, self.node = message, link, node

    def __repr__(self):
        return f"Problem({self.message!r}, link={self.link}, node={self.node})"


def link_key(l):
    return l["from"], l.get("out") or "", l["to"], l["socket"]


def kind_name(kind):
    return tr(KIND_NAMES.get(kind, kind))


# -- what a link really carries: through 繞線 and group sockets -----------------------------------------------------------------
class _Reader:
    def __init__(self, graph):
        self.graph, self.nodes = graph, graph["nodes"]
        self.feed = {(l["to"], l["socket"]): (l["from"], l.get("out") or "") for l in graph["links"]}
        self.into = {}                                             # node -> [(from, output)] of every link into it
        for (to, _s), f in self.feed.items():
            self.into.setdefault(to, []).append(f)
        self.memo, self.srcs = {}, {}

    def source(self, nid, out, seen=()):
        """(node id, Socket) of the output that really gives what leaves node nid at `out`: behind the 繞線 and the group nodes.
        None when nothing does (a 繞線 nothing feeds, a group output that is gone, a loop of them)."""
        key, chain, walked = (nid, out), [], set()
        while True:                                                # (along the 繞線 without recursion: a chain of them can be long)
            if key in self.srcs:
                got = self.srcs[key]
                break
            node = self.nodes.get(key[0])
            if node is None or key in walked or key in seen:
                got = None
                break
            if node["type"] != G.REROUTE:
                got = self._source(key[0], key[1], node, seen + (key,))
                break
            walked.add(key)
            chain.append(key)
            up = self.feed.get((key[0], "src"))
            if up is None:
                got = None
                break
            key = up
        for k in chain:
            self.srcs[k] = got
        if not seen:
            self.srcs[key] = got
        return got

    def _source(self, nid, out, node, seen):
        if node["type"] == G.GROUP:
            o = next((o for o in node.get("outputs") or [] if o["name"] == out), None)
            return self.source(o["from"], o.get("out") or "", seen) if o else None
        if G.is_switch(node) and not out.startswith("sel_"):       # (a switch hands on one of its inputs: outlines when they all are;
            ins = [self.feed[(nid, s)] for s, _ in G.sockets(node) if not s.startswith(G.PARAM) and (nid, s) in self.feed]      # with none yet, anything)
            got = [g for g in (self.source(a, o, seen) for a, o in ins) if g is not None]
            if not got:
                return None
            if all(g[1].outline or g[1].kind == K.OUTLINE for g in got):
                return got[0]
        outs = NT.of(node).outputs(node, self.graph, nid)
        sock = next((s for s in outs if s.name == out), None)
        if sock is None:
            sock = outs[0] if outs and not G.gives_params(node, out) else None
        return (nid, sock) if sock is not None else None

    def sinks(self, nid, socket, seen=()):
        """[(node id, Socket)] the inputs that really take what goes into `socket` of node nid: a group's members behind its socket.
        (A 繞線 takes anything: what it feeds is checked at its own links.)"""
        node = self.nodes.get(nid)
        if node is None or (nid, socket) in seen:
            return []
        if node["type"] == G.GROUP:
            i = next((i for i in node.get("inputs") or [] if i["name"] == socket), None)
            return [s for m, sk in (i or {}).get("to") or [] for s in self.sinks(m, sk, seen + ((nid, socket),))]
        if node["type"] == G.REROUTE:
            return []
        ins = NT.of(node).inputs(node, self.graph, nid)
        sock = next((s for s in ins if s.name == socket), None)
        if sock is None and socket.startswith(G.PARAM):            # (the older spelling of a number input that stands for a parameter)
            alias = G.canonical(self.graph, nid, socket)
            sock = next((s for s in ins if s.name == alias), None) if alias != socket else None
        return [(nid, sock)] if sock is not None else []

    # -- one value or a value for every pixel (Blender's field inference) ---------------------------------------------------------
    def _needs(self, key):
        """What decides whether output key = (node, output) is one value: True / False, or the outputs it depends on (all of them
        single: single)."""
        nid, out = key
        node = self.nodes.get(nid)
        if node is None:
            return False
        t = node["type"]
        if t == G.REROUTE:
            up = self.feed.get((nid, "src"))
            return [up] if up else True
        if t == G.GROUP:
            o = next((o for o in node.get("outputs") or [] if o["name"] == out), None)
            return [(o["from"], o.get("out") or "")] if o else False
        if G.gives_params(node, out) or t in G.WORDS or t in (G.SOUND_SOURCE, G.SOUND_LEVEL, G.LFO) or G.number_output(node, out):
            return True
        if t == G.FILTER and _value_node(node):
            return self.into.get(nid) or True
        return False

    def single(self, nid, out):
        """Whether what leaves node nid at `out` is one value (worked out without a picture): a constant, a parameter of the effect,
        a number node - and any value node all of whose linked inputs are single. (No recursion: a chain of nodes can be long.)"""
        memo = self.memo
        first = (nid, out)
        if first in memo:
            return memo[first]
        stack, opened = [first], set()
        while stack:
            k = stack[-1]
            if k in memo:
                stack.pop()
                continue
            needs = self._needs(k)
            if needs is True or needs is False:
                memo[k] = needs
                stack.pop()
                continue
            todo = [d for d in needs if d not in memo and d not in opened]
            if k in opened or not todo:                            # (what a loop leaves unanswered is no single value)
                memo[k] = all(memo.get(d, False) for d in needs)
                stack.pop()
            else:
                opened.add(k)
                stack.extend(todo)
        return memo[first]


def _value_node(node):
    """Whether filter node `node` works a value out of values (values.FILTERS and the constants): its result is one value when what
    is linked into it is."""
    from . import values
    ref = node.get("ref", "")
    return ref.startswith(values.NODES) and (ref[len(values.NODES):] in values.FILTERS or ref in (Z.RANDOM, Z.INDEX))


def reader(graph):
    """What reads graph for the editor: .single(node, output) says whether an output gives one value (a circle) or a value for
    every pixel (a diamond), kept as it is asked."""
    return _Reader(graph)


def output_shape(graph, nid, out=""):
    """"single" or "field": what output `out` of node nid gives in this graph, by what is linked into it."""
    return NT.SINGLE if _Reader(graph).single(nid, out or "") else NT.FIELD


# -- one link ----------------------------------------------------------------------------------------------------------------
def mismatch(src, dst, single=True):
    """The reason a value from output socket src cannot go into input socket dst, None when it can. single: whether the value is
    one value (worked out without a picture)."""
    a, b = src.kind, dst.kind
    if NT.ANY in (a, b):
        return None
    words = lambda: tr("{a}不能接到{b}").format(a=kind_name(src.kind), b=kind_name(b))
    if b == K.OUTLINE:                                             # (outlines: from what has an outline)
        return None if a == K.OUTLINE or src.outline else tr("矢量節點只能接形狀、文字、圖片、影片、複合片段、軌道或別的矢量節點")
    if a == K.OUTLINE:                                             # (a path node's outlines drawn: a picture where pictures are read)
        a = K.IMAGE
    if a == K.IMAGE and single:                                    # (a value node with no kind of its own - 混合, 切換 - given values: a number)
        a = K.FLOAT
    if b == K.SOUND and a != K.SOUND:
        return tr("聲音線只能從「聲音來源」接到分析節點的「聲音」（可以經過繞線點）")
    if a == K.SOUND and b not in (K.SOUND, K.IMAGE) and K.can_convert(a, b) and not SOUND_AS_NUMBER:
        return tr("聲音還不能直接當成數字或文字：先接到「電平 → 數值」節點")
    if a in K.OWN_KINDS or b in K.OWN_KINDS:
        if a == b:
            return None
        if b == K.IMAGE:                                           # (into a picture socket: what a filter draws as a picture)
            return None if a in PICTURE_LIKE else words()
        if a == K.IMAGE:                                           # (a picture into a value: read where a filter reads pictures)
            if b not in PICTURE_LIKE:
                return words()
            if FIELD_INTO_SINGLE and dst.shape == NT.SINGLE:
                return tr("每個像素都不一樣的值不能接到只收一個值的插槽")
            return None
        return words()
    if not K.can_convert(a, b):
        return words()
    if FIELD_INTO_SINGLE and not single and dst.shape == NT.SINGLE and dst.name.startswith(G.PARAM):
        return tr("每個像素都不一樣的值不能接到只收一個值的插槽")
    return None


# -- the whole graph -----------------------------------------------------------------------------------------------------------
def _cycle_links(graph):
    """The links that are part of a loop of links (both ends in one strongly connected set of nodes: Tarjan's, without recursion)."""
    nxt = {}
    for l in graph["links"]:
        nxt.setdefault(l["from"], []).append(l["to"])
    index, low, comp, stack, on = {}, {}, {}, [], set()
    count = 0
    for root in list(nxt):
        if root in index:
            continue
        work = [(root, iter(nxt.get(root, ())))]
        index[root] = low[root] = count
        count += 1
        stack.append(root)
        on.add(root)
        while work:
            n, it = work[-1]
            for m in it:
                if m not in index:
                    index[m] = low[m] = count
                    count += 1
                    stack.append(m)
                    on.add(m)
                    work.append((m, iter(nxt.get(m, ()))))
                    break
                if m in on:
                    low[n] = min(low[n], index[m])
            else:
                work.pop()
                if work:
                    low[work[-1][0]] = min(low[work[-1][0]], low[n])
                if low[n] == index[n]:
                    group = []
                    while True:
                        m = stack.pop()
                        on.discard(m)
                        group.append(m)
                        if m == n:
                            break
                    if len(group) > 1 or n in nxt.get(n, ()):
                        for m in group:
                            comp[m] = n
    return [l for l in graph["links"] if l["from"] in comp and comp.get(l["to"]) == comp[l["from"]]] if comp else []


def problems(graph, sources=None, files=None):
    """Every Problem of graph (as stored: with its groups). sources: the effect's e["sources"] (a source node's file is looked for when
    files is true; None: as MISSING_FILES says)."""
    nodes = graph.get("nodes") or {}
    out = []
    files = MISSING_FILES if files is None else files
    outs = [i for i, n in nodes.items() if n["type"] == G.OUTPUT]
    if len(outs) != 1:
        return [Problem(tr("節點圖要有一個輸出節點"))]
    loop = _cycle_links(graph)
    for l in loop:
        out.append(Problem(tr("節點連成了迴圈"), link=link_key(l)))
    for nid in sorted({n for l in loop for n in (l["from"], l["to"])}):
        out.append(Problem(tr("節點連成了迴圈"), node=nid))
    rd = _Reader(graph)
    for l in graph["links"]:
        if l["from"] not in nodes or l["to"] not in nodes:
            continue
        got = rd.source(l["from"], l.get("out") or "")
        if got is None:
            continue
        snid, src = got
        single = rd.single(l["from"], l.get("out") or "")
        for dnid, dst in rd.sinks(l["to"], l["socket"]):
            why = mismatch(src, dst, single)
            if why:
                out.append(Problem(why, link=link_key(l)))
                break
    for nid, n in nodes.items():                                   # (a zone's two ends go together)
        if Z.zone_role(n) and Z.partner(graph, nid) is None:
            out.append(Problem(tr("迴圈區域的起點和終點要成對"), node=nid))
        if n["type"] == G.FILTER:
            from .. import fx
            d = fx.for_node(n)
            if d.error:
                out.append(Problem(tr("{name}：{error}").format(name=d.name, error=d.error), node=nid))
        if files and n["type"] == G.SOURCE and n.get("kind") in ("image", "video"):
            src = (sources or {}).get(nid) or {}
            f = src.get(n["kind"]) or src.get("path")
            if isinstance(f, str) and f and not os.path.exists(f):
                out.append(Problem(tr("找不到檔案：{path}").format(path=f), node=nid))
    if not loop and not any(l["to"] == outs[0] for l in graph["links"]):
        out.append(Problem(tr("輸出節點沒有接任何東西"), node=outs[0]))
    return out


def bad_links(graph, sources=None):
    """{(from, output, to, socket): message} of the links of graph that are wrong, {node id: message} of its nodes that are."""
    links, nodes = {}, {}
    for p in errors(graph, sources):
        if p.link is not None:
            links.setdefault(p.link, p.message)
        elif p.node is not None:
            nodes.setdefault(p.node, p.message)
    return links, nodes


_kept = {}


def _signature(graph, sources):
    nodes, links = graph.get("nodes") or {}, graph.get("links") or []
    return (len(nodes), len(links), hash(tuple((l["from"], l.get("out"), l["to"], l["socket"]) for l in links)),
            hash(tuple((i, n.get("type"), n.get("ref"), n.get("kind"), n.get("op"), n.get("pair"), n.get("vfx")) for i, n in nodes.items())),
            hash(tuple((x["name"], x["type"]) for x in graph.get("exposed") or ())),
            hash(tuple((i, (s or {}).get("image"), (s or {}).get("video")) for i, s in (sources or {}).items())) if sources else 0)


def errors(graph, sources=None):
    """problems(...) kept while the graph stays the same (asked at every frame drawn)."""
    sig = _signature(graph, sources)
    hit = _kept.get(id(graph))
    if hit is not None and hit[0] == sig:
        return hit[1]
    if len(_kept) > 512:
        _kept.clear()
    got = problems(graph, sources)
    _kept[id(graph)] = (sig, got)
    return got


def why(graph, src, dst, socket, out="", sources=None):
    """The reason the link from output `out` of node src into `socket` of node dst is wrong; None when it is fine (or not there)."""
    return bad_links(graph, sources)[0].get((src, out or "", dst, G.canonical(graph, dst, socket)))
