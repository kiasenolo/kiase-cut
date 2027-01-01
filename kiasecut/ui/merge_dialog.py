"""合併成節點效果: which of a clip's effects become one node effect, asked in KiaseCut's window and KiaseDesign's."""
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QLabel, QLineEdit, QVBoxLayout

from .. import edit, fx
from ..i18n import tr


def ask(parent, effects, share_as=None, clip=None):
    """The ids of those of effects of clip (all 路徑效果, or none) that are to be merged, and the name to share the result under (None: it is not):
    share_as, what that would be called, is offered when it is given. ([], None): nothing is to be done."""
    path = effects[0]["filter"] == fx.PATHFX
    dlg = QDialog(parent)
    dlg.setWindowTitle(tr("合併成節點效果"))
    lay = QVBoxLayout(dlg)
    lay.addWidget(QLabel(tr("選要合併的效果：照它們現在的順序接成一個節點效果（輸入 → … → 輸出），放在第一個被選的效果的位置。")))
    boxes = []
    for e in effects:
        why = edit.merge_problem(e, clip)
        said = tr(e["name"]) if path and e.get("name") else fx.words(fx.get(e["filter"]), fx.label(e["filter"]))
        box = QCheckBox(said + (tr("　（不能合併：{why}）").format(why=why) if why else ""))
        box.setEnabled(why is None)
        box.setChecked(why is None)
        lay.addWidget(box)
        boxes.append((box, e["id"]))
    share = None
    if share_as is not None:
        share = QCheckBox(tr("同時存成 Path Node（專案裡共用，之後可以直接拖到別的片段上）") if path else
                          tr("同時存成 VFX Node（專案裡共用，之後可以直接拖到別的片段上）"))
        name = QLineEdit(share_as)
        name.setEnabled(False)
        share.toggled.connect(name.setEnabled)
        lay.addWidget(share)
        lay.addWidget(name)
    bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
    bb.accepted.connect(dlg.accept)
    bb.rejected.connect(dlg.reject)
    lay.addWidget(bb)
    if dlg.exec() != QDialog.Accepted:
        return [], None
    return [eid for box, eid in boxes if box.isChecked()], name.text() if share is not None and share.isChecked() else None
