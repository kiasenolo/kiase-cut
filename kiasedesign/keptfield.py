"""A field for words that are kept however it is left - Enter, a click elsewhere, another thing picked - and dropped only with Esc, as an
artboard's name field on the canvas does (切圖名稱, an instance's texts).

The panel's fields are used again for the next thing picked, so the field knows whose words it holds (its owner): what was typed
goes to that one, also when the panel shows another by then."""
from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtWidgets import QLineEdit


class KeptField(QLineEdit):
    def __init__(self, commit):
        """commit(owner, words): the words typed are the owner's."""
        super().__init__()
        self.commit = commit
        self.owner, self.was = None, ""
        self.editingFinished.connect(self.keep)

    def show_words(self, owner, words):
        """The words of owner, now (the same owner's while they are being typed: left alone)."""
        if owner == self.owner and self.hasFocus():
            return
        self.leave()
        self.owner, self.was = owner, words
        self.setText(words)

    def keep(self):
        words = self.text()
        if self.owner is not None and words != self.was:
            self.was = words
            self.commit(self.owner, words)

    def leave(self):
        """Its owner is not shown any more: what was typed is kept once the event loop comes round (the pick that is going on ends first)."""
        owner, words = self.owner, self.text()
        if owner is not None and words != self.was:
            self.was = words
            QTimer.singleShot(0, lambda commit=self.commit: commit(owner, words))

    def event(self, e):
        if e.type() == QEvent.ShortcutOverride and e.key() == Qt.Key_Escape:
            e.accept()                                       # (the field's own: no shortcut of the window takes it)
            return True
        return super().event(e)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Escape:
            self.setText(self.was)
            self.clearFocus()
            return
        super().keyPressEvent(e)
