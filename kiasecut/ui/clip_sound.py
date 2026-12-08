"""The 剪輯 page's 聲音效果 panel: the effects of the selected clip's own sound (the 聲音 page's chain and 效果庫, put beside
the editor's other panels), so a sound clip has its effects without leaving the page. It is the 聲音 page's ChainPanel and
SoundLibrary with this object as their page: what they ask of one (edit, live, level, time ...) is borrowed from AudioPage as it is."""
from PySide6.QtCore import QObject, Qt
from PySide6.QtWidgets import QSplitter

from .. import soundedit
from . import audio_page as ap
from .sound_library import SoundLibrary

_BORROWED = ("level", "level_time", "time", "target_name", "acting_on", "visible_params", "pick_band", "fold", "edit_target",
             "edit_many", "live_many", "edit", "live_target", "live", "add_effect", "ask_merge", "chain_to_nodes", "preset_menu",
             "library_root", "apply_preset", "apply_entries", "save_preset_here", "save_preset", "delete_preset")


class ClipSound(QObject):
    def __init__(self, win):
        super().__init__(win)
        self.win = win
        self.target = None                      # ("clip", id) of the one clip shown
        self.picked = []
        self.folded = set()
        self.bands = {}
        self.chain = ap.ChainPanel(self)
        self.library = SoundLibrary(self)
        self.widget = QSplitter(Qt.Vertical)
        self.widget.addWidget(self.chain)
        self.widget.addWidget(self.library)
        self.widget.setSizes([420, 260])
        self.widget.setChildrenCollapsible(False)

    def usable(self, clips):
        return len(clips) == 1 and soundedit.sounding(clips[0])

    def show_clips(self, clips):
        """The selection changed, or an edit did: the chain of its one clip with sound (none: the panel is empty)."""
        self.target = ("clip", clips[0]["id"]) if self.usable(clips) and self.win.proj else None
        self.chain.refresh()
        self.library.apply.setEnabled(self.target is not None)

    def open_graph(self, effect_id):
        """A node effect is edited on the 聲音 page."""
        target = self.target
        self.win.set_audio_page(True)
        self.win.audio_page.select(target, effect_id)

    def refresh(self):
        self.chain.refresh()


for _name in _BORROWED:
    setattr(ClipSound, _name, getattr(ap.AudioPage, _name))
