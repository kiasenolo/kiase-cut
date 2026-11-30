"""When the values being changed (liveedit.Holds) start and end.

Every source of a live change goes through here:
  change(items, source)  a value still being changed (a drag's tick, a number queued by a panel)
  release / cancel       the edit is made by the caller, or given up"""
from PySide6.QtCore import QObject

from .. import liveedit


class LiveSync(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.holds = liveedit.Holds()

    def change(self, items, source):
        """items: [(clip id, group, key, value)], as they will be stored."""
        for cid, group, key, value in items:
            self.holds.set((cid, group, key), value, source)

    def hold_whole(self, items, source):
        """Whole parameters being changed (the curve editor's keys)."""
        for cid, group, key, value in items:
            self.holds.set((cid, group, key), value, source, whole=True)

    def commit(self, items, source):
        """A source is about to make its edit of `items`. True: it is taken care of, nothing for the caller to do."""
        return False

    def release(self, names):
        self.holds.release(names)

    def cancel(self, source):
        """A source gave its change up: its values are the project's again."""
        self.holds.release_source(source)

    def clear(self):
        """Another project: nothing held belongs to it."""
        self.holds.clear()
