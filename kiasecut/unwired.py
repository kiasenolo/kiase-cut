"""Node effects that are finished for the eye only: a 預覽 node shows something and nothing is wired to the 輸出. The editor shows what the 預覽
node takes, an export only what the 輸出 does: the film would lack what was there all along. found() lists those a film would have."""
from . import nodegraph, project


def is_unwired(graph):
    """Whether graph shows something in its 預覽 node while its 輸出 takes nothing."""
    nodes = graph.get("nodes") or {}
    outs = {i for i, n in nodes.items() if n["type"] == nodegraph.OUTPUT}
    return bool(nodegraph.viewed(graph)) and not any(l["to"] in outs and l["from"] in nodes for l in graph.get("links") or [])


def found(root, kids):
    """[(compound id, clip, effect)] of such effects in what the compounds kids of project root show, those inside other compounds too, each once."""
    out, seen = [], set()

    def go(kid):
        if kid in seen or kid not in root["compounds"]:
            return
        seen.add(kid)
        for t in root["compounds"][kid]["tracks"]:
            if t.get("hidden") or not project.present(t):
                continue
            for c in t["clips"]:
                out.extend((kid, c, e) for e in c.get("effects") or () if e.get("graph") and project.effect_on(e) and is_unwired(e["graph"]))
                go(project.ref_of(c))
    for kid in kids:
        go(kid)
    return out

