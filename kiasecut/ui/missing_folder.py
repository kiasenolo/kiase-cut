"""A folder the program needs is not there (a Library / root / project folder on a drive that is not plugged in, an SSH mount that
is not mounted): say so, and let the user plug it in and 重試, or 選擇其他目錄…; doing neither leaves things as they were."""
import threading

from PySide6.QtWidgets import QFileDialog, QMessageBox

from ..i18n import tr

RETRY, OTHER, IGNORE = "retry", "other", "ignore"
QUICK = 3.0                                   # seconds a folder check may take (a dead SSH mount can hang a stat for minutes)


def quick(fn, timeout=None):
    """Run fn() with a time limit: (True, its result) / (False, the exception, or None when it did not answer in time).
    A check that hangs is left behind on its own (daemon) thread."""
    box = {}

    def run():
        try:
            box["v"] = fn()
        except BaseException as exc:          # noqa: BLE001 - handed to the caller
            box["e"] = exc

    t = threading.Thread(target=run, daemon=True)
    t.start()
    t.join(QUICK if timeout is None else timeout)
    if "v" in box:
        return True, box["v"]
    return False, box.get("e")


def ask_missing_folder(parent, what, path, detail=""):
    """The message (what + path + detail, then the hint) with 重試 / 選擇其他目錄… / (the window's own close = nothing):
    (RETRY | OTHER | IGNORE, the folder chosen)."""
    text = tr("無法使用這個資料夾：\n{root}\n{exc}").format(root=path, exc=detail)
    text += "\n\n" + tr("如果它在外接硬碟、網路磁碟或 SSH 掛載上，現在把它插上／掛載起來還來得及。")
    box = QMessageBox(QMessageBox.Warning, what, text, parent=parent)
    retry = box.addButton(tr("重試"), QMessageBox.AcceptRole)
    other = box.addButton(tr("選擇其他目錄…"), QMessageBox.ActionRole)
    box.addButton(tr("略過"), QMessageBox.RejectRole)
    box.exec()
    clicked = box.clickedButton()
    if clicked is retry:
        return RETRY, ""
    if clicked is other:
        new = QFileDialog.getExistingDirectory(parent, tr("選擇其他目錄…"), "")
        return (OTHER, new) if new else (IGNORE, "")
    return IGNORE, ""


def settle(parent, what, path, attempt):
    """attempt(folder) makes the folder usable (raises OSError when it cannot be). The folder it worked for, or None when the
    user let it be: tried once; on failure the question comes (retry looks again, other tries the folder chosen, until it works
    or the user lets go)."""
    while True:
        ok, res = quick(lambda p=path: attempt(p))
        if ok:
            return path
        detail = str(res) if res is not None else tr("沒有回應")
        what_to_do, new = ask_missing_folder(parent, what, path, detail)
        if what_to_do == IGNORE:
            return None
        if what_to_do == OTHER:
            path = new.replace("\\", "/")
