"""The UI QA pass: every panel, card, flyout, popup and tab in turn, a screenshot of each, and a check for overlapping cards,
popups over the right panel or outside the window, and cards outside the stage.

    QT_QPA_PLATFORM=offscreen python -m kiasedesign.qa FOLDER [WIDTH HEIGHT]

Writes FOLDER/<state>.png and FOLDER/sheet.png (every state, small, in a grid) and prints the problems found."""
import os
import sys


def run(out, W=1600, H=960):
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect
    from PySide6.QtWidgets import QWidget
    from .app import make_app
    make_app([])
    from .window import DesignWindow
    from . import shots, prefs
    from kiasecut import fx, project
    OUT = out

    os.makedirs(OUT, exist_ok=True)
    from . import document
    w = DesignWindow(*document.demo()); w.resize(W, H); w.show()
    for fw in w.panels.windows.values(): fw.hide()
    shots.settle(10); w.fit_all(); shots.settle()
    problems = []

    def named(n):
        return next(c for c in project.walk_clips(w.session.level()["tracks"]) if c.get("name") == n)

    def check(tag):
        """overlaps between cards / popups, widgets outside the window, cards not inside the stage"""
        st = w.stage
        cards = [c for c in (w.rail, w.side, w.tools, w.context, w.design) if c.isVisible()]
        rects = {type(c).__name__: QRect(c.mapTo(w, QPoint()), c.size()) for c in cards}
        pops = [c for c in w.findChildren(QWidget) if c.parentWidget() is w and c.isVisible() and c.objectName() in ("colorpicker", "flyout")]
        for p in pops:
            r = QRect(p.mapTo(w, QPoint()), p.size())
            if not w.rect().contains(r):
                problems.append(f"{tag}: {p.objectName()} outside the window {r}")
            for name, cr in rects.items():
                if name == "DesignPanel" and r.intersects(cr):
                    problems.append(f"{tag}: {p.objectName()} over {name}")
        names = list(rects)
        for i, a in enumerate(names):
            for b in names[i + 1:]:
                if rects[a].intersects(rects[b]):
                    problems.append(f"{tag}: {a} overlaps {b}")
        for n, r in rects.items():
            if not QRect(st.mapTo(w, QPoint()), st.size()).contains(r):
                problems.append(f"{tag}: {n} not inside the stage {r}")

    def snap(tag, extra=()):
        shots.settle(6)
        w.canvas.draw_all()                             # (every artboard in view: not left to the event loop)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)     # (rows a list has replaced: processEvents() alone
        shots.settle(2)                                 #  never deletes them, the program's own event loop does)
        check(tag)
        (shots.desktop(w, extra) if extra else shots.grab(w)).save(os.path.join(OUT, tag + ".png"))

    snap("01-default")
    for page in ("layers", "components", "styles"):
        w.toggle_rail(page); snap("02-rail-" + page)
    w.toggle_rail("styles"); w.fit_all()
    w.session.select(set()); snap("03-nothing")
    w.session.select_artboard(); snap("04-artboard")
    for n in ("Rectangle", "Title", "Group", "Boolean"):
        w.pick(n); snap("05-" + n.lower())
    r, e = named("Rectangle"), named("Ellipse")
    w.session.select({r["id"], e["id"]}, r["id"]); snap("06-two")
    w.pick("Rectangle"); w.design.tabs.setCurrentIndex(1); snap("07-export-shape")
    w.session.select(set()); snap("07-export-nothing")
    w.design.tabs.setCurrentIndex(0)
    ell = w.pick("Ellipse")
    w.design.effects.addRequested.emit([ell["id"]], fx.builtin_refs()[1]); snap("08-effect-added")
    sb = w.design.scroll.verticalScrollBar(); sb.setValue(sb.maximum()); snap("08-effect-added-bottom")
    w.pick("Rectangle"); shots.settle()
    p = w.design.pick("color", w.design.fields["color"]); snap("09-picker-fill"); p.close()
    p = w.design.pick("stroke_color", w.design.fields["stroke_color"]); snap("09-picker-stroke"); p.close()
    w.session.select(set()); shots.settle()
    p = w.design.pick("workspace", w.design.fields["workspace"]); snap("09-picker-workspace"); p.close()
    w.session.select_artboard(); shots.settle()
    p = w.design.pick("color", w.design.fields["color"]); snap("09-picker-artboard"); p.close()
    w.session.select(set())
    for g in ("select", "shape", "pen", "artboard"):
        f = w.tools.open_flyout(g); snap("10-flyout-" + g); f.close()
    w.toggle_rail("layers"); w.fit_all(); w.pick("Star")
    for fw in w.panels.windows.values(): fw.show()
    shots.settle(8); w.nodes.view.fit(); snap("11-nodes-floating", [])
    shots.desktop(w).save(os.path.join(OUT, "11-nodes-floating.png"))
    w.dock_nodes(); shots.settle(8); w.fit_all(); snap("12-nodes-docked")
    # a page of three artboards and something on the pasteboard (still with the node editor docked: hidden again)
    w.panels.set_usable("nodes", False)
    from PySide6.QtCore import QRectF
    s = w.session
    first = s.kid
    phone = s.add_artboard((393, 852)); poster = s.add_artboard((1080, 1080))
    s.root["compounds"][phone].update(design_fill="#1f2a44")
    s.root["compounds"][poster].update(design_fill_on=False)
    s.set_level(poster); w.add_shape("shape.star", QRectF(240, 240, 600, 600))
    s.set_level(phone); w.add_shape("shape.roundrect", QRectF(40, 60, 313, 180)); w.add_text((196, 420))
    s.set_level(first); w.pick("Ellipse"); s.move_selection_to(None)
    s.apply("移動", lambda lvl: project.walk_clips(lvl["tracks"]).__next__()["transform"].update(x=-0.3, y=-1.5))
    s.select(set()); s.set_level(first); w.fit_all(); snap("14-artboards")
    s.select_artboard(phone); snap("14-artboard-picked")
    w.canvas.rename(phone); snap("14-artboard-rename"); w.canvas.end_rename(False)
    w.set_tool("artboard"); snap("14-artboard-tool"); w.set_tool("select")
    s.select_artboard(poster); w.design.tabs.setCurrentIndex(1); snap("14-artboards-export"); w.design.tabs.setCurrentIndex(0)
    w.pick("Ellipse"); snap("14-pasteboard-layer")
    w.toggle_rail("layers"); s.select(set()); w.zoom_percent(150); snap("14-zoomed-in"); w.toggle_rail("layers")
    dlg = prefs.dialog(w); dlg.resize(900, 600); dlg.show(); shots.settle(8)
    for i in range(dlg.categories.count()):
        it = dlg.categories.item(i)
        if not it.isHidden():
            dlg.categories.setCurrentRow(i); shots.settle(4); dlg.grab().save(os.path.join(OUT, f"13-prefs-{i}.png"))
    dlg.close()
    w.shutdown()
    sheet(OUT)
    return problems


def sheet(folder, cols=4, scale=0.3):
    """Every screenshot of folder in a grid, small: sheet.png."""
    from PySide6.QtGui import QColor, QImage, QPainter
    from PySide6.QtCore import Qt
    names = sorted(n for n in os.listdir(folder) if n.endswith(".png") and n != "sheet.png" and not n.startswith("13-"))
    imgs = [QImage(os.path.join(folder, n)).scaledToWidth(int(QImage(os.path.join(folder, n)).width() * scale), Qt.SmoothTransformation)
            for n in names]
    if not imgs:
        return
    cw, ch = max(i.width() for i in imgs), max(i.height() for i in imgs) + 16
    rows = (len(imgs) + cols - 1) // cols
    out = QImage(cw * cols, ch * rows, QImage.Format_RGB32)
    out.fill(QColor("#ffffff"))
    p = QPainter(out)
    for k, (n, img) in enumerate(zip(names, imgs)):
        x, y = (k % cols) * cw, (k // cols) * ch
        p.drawText(x + 4, y + 12, n[:-4])
        p.drawImage(x, y + 16, img)
    p.end()
    out.save(os.path.join(folder, "sheet.png"))


if __name__ == "__main__":
    args = sys.argv[1:]
    found = run(args[0], *(int(a) for a in args[1:3]))
    print("\n".join(found) or "no geometry problems")
