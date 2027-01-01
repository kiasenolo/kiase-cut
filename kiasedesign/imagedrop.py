"""Pictures dragged onto KiaseDesign, and 取代圖片: what the Preview and the layer list say was dropped (they only say it: mediaDropped,
replaceDropped), made into layers.

- onto the canvas: new picture layers, their middle where they were let go (on the artboard there; into the group whose box lit);
- onto the layer list: new layers where its line showed, in the middle of their artboard;
- with Alt onto a picture: that layer shows the file instead (onto one of several picked: all of them), as does 取代圖片… in the
  list's menu. It keeps its middle, turn, mask and effects, and is as big as fits where the old picture was."""
import os

from PySide6.QtCore import QObject
from PySide6.QtWidgets import QFileDialog

from kiasecut import curves, edit, library, project
from kiasecut.i18n import tr

from . import document, pastein, prefs


def is_picture(clip):
    """Whether layer clip shows a picture file (a shape is drawn from a file too, but is no picture to replace)."""
    return clip.get("type") == "image" and not clip.get("asset")


def replace(lvl, cid, it):
    """Layer cid of level lvl shows picture it ({"kind", "path", "name", "width", "height"}), as big as fits where it was."""
    c = edit.find(lvl, cid)[1]
    media, W, H = c["media"], lvl["width"], lvl["height"]
    fitted = lambda w, h: min(W / w, H / h)                      # (a picture at scale 1 is fitted into its level)
    was = media.get("width"), media.get("height")
    edit.replace_media(lvl, cid, it)
    if all(was):
        k = min(was[0] / it["width"], was[1] / it["height"]) * fitted(*was) / fitted(it["width"], it["height"])
        tf = c["transform"]
        for key in ("scale", "scale_y"):
            if key in tf and not curves.is_animated(tf[key]):
                tf[key] = tf[key] * k
    return c


class ImageDrop(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        win.layers.replaces = is_picture
        win.layers.mediaDropped.connect(self.on_list)

    def watch(self, preview):
        """The canvas of a document opened."""
        preview.replace_files = is_picture
        preview.mediaDropped.connect(self.on_canvas)
        preview.replaceDropped.connect(self.on_replace)

    def _files(self, paths):
        if not paths:                                            # (a picture dragged out of a web page is no file)
            self.win.toast(tr("這裡只能放入檔案；網頁上的圖片請先複製再貼上"))
        return paths

    def on_canvas(self, _idents, paths, x, y, group):
        """x, y: transform values of the open level, as the Preview settled the point on its guides."""
        if not self._files(paths):
            return
        lvl = self.win.session.level()
        at = self.win.on_page((x + 1) / 2 * lvl["width"], (1 - y) / 2 * lvl["height"])
        self.win.place_images(paths, at, into=group or None)

    def on_list(self, _idents, paths, above, parent):
        if not self._files(paths):
            return
        from .window import AB
        w, s = self.win, self.win.session
        rows = w.layers.list.orders().get(parent, [])
        kid = parent[len(AB):] if parent.startswith(AB) else document.level_of(s.root, s.page, parent) if parent else None
        at = None
        if kid is not None and not document.is_pasteboard(s.root, kid):
            x, y, bw, bh = document.rect_of(s.root, kid)
            at = (x + bw / 2, y + bh / 2)
        key = ("image_drop", len(s.history.undo_stack), s.history.version)          # (this drop's two edits: one undo step)
        made = [c["id"] for c in w.place_images(paths, at, merge=key) or ()]
        if made:
            w.layers_dropped(made, parent, rows[:above] + made + rows[above:], merge=key)

    def on_replace(self, path, cid):
        s = self.win.session
        ids = [cid] + [i for i in s.selection.ids if i != cid and is_picture(s.clip(i) or {})] if cid in s.selection.ids else [cid]
        self.replace(path, ids)

    def choose(self):
        """取代圖片…: the picture layers picked show a file that is asked for."""
        ids = [c["id"] for c in self.win.session.selected_clips() if is_picture(c)]
        if not ids:
            return
        path, _f = QFileDialog.getOpenFileName(self.win, tr("取代圖片"), prefs.last_dir(),
                                               tr("圖片") + " (" + " ".join("*" + e for e in sorted(set(pastein.IMAGE_EXT) | {".svg"})) + ")")
        if path:
            self.replace(path, ids)

    def replace(self, path, ids):
        try:
            with open(path, "rb") as fh:
                ext = os.path.splitext(path)[1].lower()
                if ext not in pastein.IMAGE_EXT + (".svg",):
                    raise ValueError(ext)
                kept = pastein.keep(fh.read(), ext)
            info = library.probe(kept)
            if info.get("kind") != "image" or not info.get("width") or not info.get("height"):
                raise ValueError(path)
        except (OSError, ValueError, edit.EditError):
            self.win.toast(tr("「{name}」不是能放入的圖片").format(name=os.path.basename(path)))
            return None
        it = {"kind": "image", "path": kept, "name": os.path.splitext(os.path.basename(path))[0],
              "width": int(info["width"]), "height": int(info["height"])}
        return self.win.session.apply("取代圖片", lambda lvl: [replace(lvl, cid, dict(it)) for cid in ids])
