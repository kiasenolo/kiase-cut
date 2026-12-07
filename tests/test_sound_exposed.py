"""參數輸入: the parameters a 聲音節點效果 gives the chain (soundedit.expose_param and the rest), and what they work out."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import soundedit, soundnodes, soundnumbers  # noqa: E402
from tests.test_soundedit import make  # noqa: E402

T = ("track", "t0")


def setup():
    p = make()
    eid = soundedit.add_effect(p, T, "graph")
    gain = soundedit.add_node(p, T, eid, "gain", 300.0, 0.0)
    return p, eid, gain


def numbers_of(p, eid, t=0):
    g = soundedit.graph(p, T, eid)
    return soundnodes.numbers(g, t)


class ExposedTests(unittest.TestCase):
    def test_expose_wires_a_parameter_and_gives_it_to_the_effect(self):
        p, eid, gain = setup()
        pid, name = soundedit.expose_param(p, T, eid, gain, "gain")
        g = soundedit.graph(p, T, eid)
        self.assertEqual(g["nodes"][pid]["type"], "params")
        self.assertIn([pid, 0, gain, soundnodes.PARAM + "gain"], g["links"])
        # (the effect's panel edits it as any parameter: path "<effect>/<node>")
        soundedit.set_param(p, T, eid + "/" + pid, name, 6.0)
        self.assertAlmostEqual(numbers_of(p, eid).into(gain, soundnodes.wire_specs(g["nodes"][gain]))["gain"], 6.0)

    def test_a_second_one_goes_on_the_same_node(self):
        p, eid, gain = setup()
        pid, a = soundedit.expose_param(p, T, eid, gain, "gain")
        pid2, b = soundedit.add_exposed(p, T, eid, "音量", 0.0, 1.0, 0.5)
        self.assertEqual(pid, pid2)
        self.assertNotEqual(a, b)
        g = soundedit.graph(p, T, eid)
        self.assertEqual(len(soundnodes.outputs(g["nodes"][pid])), 2)
        self.assertAlmostEqual(numbers_of(p, eid).of(pid, 1), 0.5)

    def test_remove_moves_the_later_outputs_up(self):
        p, eid, gain = setup()
        pid, a = soundedit.expose_param(p, T, eid, gain, "gain")
        _pid, b = soundedit.add_exposed(p, T, eid, "x", 0.0, 1.0, 0.25)
        g = soundedit.graph(p, T, eid)
        soundedit.connect_nodes(p, T, eid, pid, 1, gain, soundnodes.PARAM + "gain")      # (the second one feeds it instead)
        soundedit.remove_exposed(p, T, eid, pid, a)
        self.assertEqual([x["name"] for x in soundnumbers.exposed(g["nodes"][pid])], [b])
        self.assertEqual(g["links"].count([pid, 0, gain, soundnodes.PARAM + "gain"]), 1)
        self.assertAlmostEqual(numbers_of(p, eid).of(pid, 0), 0.25)

    def test_edit_limits_and_only_one_node(self):
        p, eid, gain = setup()
        pid, a = soundedit.expose_param(p, T, eid, gain, "gain")
        soundedit.edit_exposed(p, T, eid, pid, a, {"label": "大小", "lo": -6.0, "hi": 6.0})
        item = soundnumbers.exposed(soundedit.graph(p, T, eid)["nodes"][pid])[0]
        self.assertEqual((item["label"], item["lo"], item["hi"]), ("大小", -6.0, 6.0))
        with self.assertRaises(Exception):
            soundedit.edit_exposed(p, T, eid, pid, a, {"lo": 3.0, "hi": 1.0})
        with self.assertRaises(Exception):
            soundedit.add_node(p, T, eid, "params", 0.0, 0.0)


if __name__ == "__main__":
    unittest.main()
