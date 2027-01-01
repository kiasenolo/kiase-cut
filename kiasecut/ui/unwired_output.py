"""輸出沒有接 (kiasecut/unwired.py), in the main window: asked before a film or a still is exported."""
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QMessageBox

from .. import project, unwired
from ..i18n import tr

SHOWN = 8                                        # clips named in the question


def ask(parent, text, names):
    """The question, naming what is concerned: "see" (the node editor is wanted), "anyway" (exported all the same) or ""."""
    box = QMessageBox(QMessageBox.Warning, tr("輸出沒有接"),
                      text + "\n\n" + "\n".join(names[:SHOWN]) + ("\n…" if len(names) > SHOWN else ""), parent=parent)
    see = box.addButton(tr("打開節點圖"), QMessageBox.AcceptRole)
    anyway = box.addButton(tr("照樣匯出"), QMessageBox.DestructiveRole)
    box.addButton(tr("取消"), QMessageBox.RejectRole)
    box.setDefaultButton(see)
    box.exec()
    return "see" if box.clickedButton() is see else "anyway" if box.clickedButton() is anyway else ""


class UnwiredOutput(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win = win

    def may_export(self, kids, t_us=None):
        """Whether to go on exporting what the compounds kids (None: the timeline) show (at time t_us: a still); the node editor opens when the user wants to see to it."""
        proj = self.win.proj
        rows = unwired.found(proj, [kid or proj["active_timeline"] for kid in kids], t_us)
        if not rows:
            return True
        names = list(dict.fromkeys(f'{proj["compounds"][kid].get("name") or ""} ▸ {project.clip_name(c)}' for kid, c, _e in rows))
        said = ask(self.win, tr("這些片段的節點圖，「預覽」有接東西，「輸出」沒有。匯出只看「輸出」，會和現在看到的不一樣。"), names)
        if said == "see":
            kid, c, e = rows[0]
            self.win.uprights.go_to(kid, c["id"])
            if self.win.timeline.selected_id == c["id"]:
                self.win.open_node_editor(e["id"])
        return said == "anyway"
