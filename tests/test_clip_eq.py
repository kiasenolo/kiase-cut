"""A sound clip's own 聲道 and 內建 EQ: the model, the edits (undo), the mixed sound, the properties page."""
import copy
import json
import os
import sys
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from kiasecut import edit, soundfx  # noqa: E402
from test_soundgraph import Base, SR, rms, write_wav  # noqa: E402


class Sides(Base):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        t = np.arange(SR) / SR
        cls.lr = os.path.join(cls.tmp.name, "lr.wav")            # left 100 Hz at 0.4, right 100 Hz at 0.1
        write_wav(cls.lr, np.stack([0.4 * np.sin(2 * np.pi * 100 * t), 0.1 * np.sin(2 * np.pi * 100 * t)], axis=1))

    def mix(self, **kw):
        v = self.view([{"clips": [self.clip("a", self.lr, **kw)]}])
        return self.sound(v)

    def test_modes(self):
        base = self.mix()
        self.assertAlmostEqual(rms(base[:, :1]), 0.4 / np.sqrt(2), delta=0.01)
        cases = {"l2r": (0.4, 0.4), "r2l": (0.1, 0.1), "swap": (0.1, 0.4), "mono": (0.25, 0.25),
                 "left": (0.4, 0.0), "right": (0.0, 0.1)}
        for mode, (l, r) in cases.items():
            x = self.mix(channels=mode)
            self.assertAlmostEqual(rms(x[:, :1]), l / np.sqrt(2), delta=0.01, msg=mode)
            self.assertAlmostEqual(rms(x[:, 1:]), r / np.sqrt(2), delta=0.01, msg=mode)

    def test_unknown_mode_is_normal(self):
        self.assertEqual(soundfx.channels_of({"channels": "bogus"}), "normal")
        self.assertFalse(soundfx.used(self.view([{"clips": [self.clip("a", self.lr)]}])))
        self.assertTrue(soundfx.used(self.view([{"clips": [self.clip("a", self.lr, channels="swap")]}])))

    def test_eq_cuts_a_band(self):
        flat = rms(self.mix())
        params = {"o3": 1, "t3": 0, "f3": 100.0, "g3": -18.0, "q3": 1.0}
        cut = rms(self.mix(eq={"params": params}))
        self.assertLess(cut, flat * 0.3)
        off = rms(self.mix(eq={"enabled": False, "params": params}))
        self.assertAlmostEqual(off, flat, delta=0.005)

    def test_eq_after_channels(self):
        x = self.mix(channels="left", eq={"params": {"o3": 1, "f3": 100.0, "g3": -18.0}})
        self.assertLess(rms(x[:, :1]), 0.4 / np.sqrt(2) * 0.3)
        self.assertEqual(float(np.abs(x[:, 1]).max()), 0.0)


class Edits(unittest.TestCase):
    def proj(self):
        c = {"id": "s", "type": "audio", "name": "x", "start_us": 0, "duration_us": 1_000_000, "source_start_us": 0,
             "media": {"path": "x.wav", "duration_us": 1_000_000}, "volume": 1.0}
        return {"tracks": [{"id": "a", "kind": "audio", "name": "a", "clips": [c]}]}, c

    def test_set_and_clear(self):
        p, c = self.proj()
        before = copy.deepcopy(p)
        edit.set_channels(p, "s", "swap")
        self.assertEqual(c["channels"], "swap")
        edit.set_channels(p, "s", "normal")
        self.assertEqual(p, before)
        edit.set_eq(p, "s", {"g3": 99, "f3": 500})
        self.assertEqual(c["eq"]["params"], {"g3": 24.0, "f3": 500.0})
        edit.set_eq(p, "s", enabled=False)
        self.assertIsNone(soundfx.eq_of(c))
        edit.set_eq(p, "s", reset=True)
        self.assertEqual(p, before)
        with self.assertRaises(edit.EditError):
            edit.set_eq(p, "s", {"nope": 1})
        with self.assertRaises(edit.EditError):
            edit.set_channels(p, "s", "nope")

    def test_saves_as_json(self):
        p, c = self.proj()
        edit.set_channels(p, "s", "mono")
        edit.set_eq(p, "s", {"g3": 3})
        self.assertEqual(json.loads(json.dumps(p)), p)


class Panel(unittest.TestCase):
    def test_properties_show_and_emit(self):
        from PySide6.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        from kiasecut.ui import clip_eq
        w = clip_eq.ClipEq()
        got = []
        w.changed.connect(got.append)
        w.toggled.connect(got.append)
        w.set_state(True, {"g3": 6.0, "f3": 2000.0})
        self.assertEqual(w.spins["g"].value(), 0.0 if w.n() != 3 else 6.0)
        w.view.pick(3)
        self.assertEqual(w.spins["f"].value(), 2000.0)
        w.spins["g"].edited.emit(4.0)
        w.type.activated.emit(1)
        w.on.click()
        self.assertEqual(got, [{"g3": 4.0}, {"t3": 1}, False])
        app.processEvents()

    def test_inspector_shows_clip_eq_and_channels(self):
        from PySide6.QtWidgets import QApplication
        QApplication.instance() or QApplication([])
        from test_edit import proj
        from kiasecut.ui.inspector import Inspector
        c = edit.find(proj(), "c3")[1]
        c.update(channels="swap", eq={"params": {"g3": 5.0}})
        ins = Inspector()
        got = []
        ins.channelsChosen.connect(lambda ids, m: got.append(m))
        ins.eqChosen.connect(lambda ids, d: got.append(d))
        ins.show_clips([c], 0, 30)
        self.assertEqual(ins.widgets["channels"].currentData(), "swap")
        self.assertTrue(ins.widgets["clip_eq"].on.isChecked())
        ins.widgets["clip_eq"].reset.emit()
        self.assertEqual(got, [{"reset": True}])


if __name__ == "__main__":
    unittest.main()
