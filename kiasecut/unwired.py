"""Node effects that are finished for the eye only: a 預覽 node shows something and nothing is wired to the 輸出. The editor shows what the 預覽
node takes, an export only what the 輸出 does: the film would lack what was there all along. found() lists those a film would have."""
from . import nodegraph, project, textnodes


def is_unwired(graph):
    """Whether graph shows something in its 預覽 node while its 輸出 takes nothing."""
    nodes = graph.get("nodes") or {}
    outs = {i for i, n in nodes.items() if n["type"] == nodegraph.OUTPUT}
    return bool(nodegraph.viewed(graph)) and not any(l["to"] in outs and l["from"] in nodes for l in graph.get("links") or [])


def graphs_of(c, t=None):
    """[effect] of clip c that are worked out by a graph and on (at clip time t): its node effects, and a text's own nodes."""
    out = [e for e in c.get("effects") or () if e.get("graph") and project.effect_on(e, t)]
    return out + ([textnodes.of(c["text"])] if textnodes.is_on(c.get("text")) else [])


def found(root, kids, t_us=None):
    """[(compound id, clip, effect)] of such effects in what the compounds kids of project root show - at the time t_us of theirs, or at any -
    each once: those inside other compounds too, whether a clip shows them, is cut by them (a mask), reads them (a node effect) or comes in through
    them (a transition)."""
    out, seen = [], set()

    def go(kid, t_us):
        if (kid, t_us) in seen or (kid, None) in seen or kid not in root["compounds"]:
            return
        seen.add((kid, t_us))
        for t in root["compounds"][kid]["tracks"]:
            if t.get("hidden") or not project.present(t):
                continue
            for c in t["clips"]:
                at = None if t_us is None else t_us - c["start_us"]
                if at is not None and not 0 <= at < c["duration_us"]:
                    continue
                on = graphs_of(c, at)
                out.extend((kid, c, e) for e in on if is_unwired(e["graph"]))
                if project.ref_of(c):
                    go(project.ref_of(c), None if at is None or project.is_static(c) else project.source_time(c, at))
                more = [project.active_mask(c), *(s for e in on for s in (e.get("sources") or {}).values()), {"compound_id": (c.get("transition") or {}).get("id")}]
                for held in more:
                    if isinstance(held, dict) and held.get("compound_id"):
                        go(held["compound_id"], None)
    for kid in kids:
        go(kid, t_us)
    return list({(kid, c["id"], e["id"]): (kid, c, e) for kid, c, e in out}.values())
