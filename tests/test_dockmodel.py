"""The panel layout tree (dockmodel.py): where a dropped panel goes, what is left when panels go, the stored form."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut.ui.dockmodel import H, ROOT, V, Group, Layout, Split, dumps, loads  # noqa: E402


def edit():
    return Layout(Split(V, [Split(H, [Group(["lib", "assets"]), Group(["preview"]), Group(["ins", "fx", "mask"])], [.25, .5, .25]),
                            Group(["tl", "nodes"])], [.6, .4]))


class PutTests(unittest.TestCase):
    def test_into_the_tabs(self):
        lay = edit()
        lay.put(["preview"], lay.group_of("ins"), "center")
        self.assertEqual(lay.group_of("ins").panels, ["ins", "fx", "mask", "preview"])
        self.assertEqual(lay.group_of("ins").current, "preview")
        self.assertEqual(len(lay.root.children[0].children), 2)             # (its own group went)
        self.assertAlmostEqual(sum(lay.root.children[0].sizes), 1)

    def test_beside_in_the_way_of_the_row_shares_the_targets_room(self):
        lay = edit()
        lay.put(["mask"], lay.group_of("preview"), "left")
        row = lay.root.children[0]
        self.assertEqual([g.panels for g in row.children], [["lib", "assets"], ["mask"], ["preview"], ["ins", "fx"]])
        self.assertAlmostEqual(row.sizes[1], .25)
        self.assertAlmostEqual(row.sizes[2], .25)

    def test_beside_across_the_row_makes_a_column(self):
        lay = edit()
        lay.put(["fx"], lay.group_of("preview"), "bottom")
        col = lay.root.children[0].children[1]
        self.assertIsInstance(col, Split)
        self.assertEqual((col.orient, [g.panels for g in col.children]), (V, [["preview"], ["fx"]]))

    def test_at_the_edge_of_the_window(self):
        lay = edit()
        lay.put(["lib"], ROOT, "bottom")
        self.assertEqual([c.panels if isinstance(c, Group) else "row" for c in lay.root.children], ["row", ["tl", "nodes"], ["lib", "assets"][:1]])
        self.assertAlmostEqual(sum(lay.root.sizes), 1)
        lay = edit()
        lay.put(["lib"], ROOT, "left")
        self.assertEqual(lay.root.orient, H)
        self.assertEqual(lay.root.children[0].panels, ["lib"])

    def test_dropping_on_its_own_group_changes_nothing_else(self):
        lay = edit()
        lay.put(["ins", "fx", "mask"], lay.group_of("ins"), "center")
        self.assertEqual(lay.group_of("ins").panels, ["ins", "fx", "mask"])

    def test_the_last_panel_of_a_group_takes_the_group_with_it(self):
        lay = edit()
        lay.remove(["preview"])
        self.assertEqual(len(lay.root.children[0].children), 2)
        lay.remove(["lib", "assets", "ins", "fx", "mask"])
        self.assertEqual(lay.root.panels, ["tl", "nodes"])                   # (a Split of one is the child)
        lay.remove(["tl", "nodes"])
        self.assertIsNone(lay.root)


class PutNeverLosesTests(unittest.TestCase):
    def test_beside_a_floating_group_is_into_its_tabs(self):
        from kiasecut.ui.dockmodel import Float
        lay = Layout(Split(H, [Group(["a"]), Group(["b"])]), [Float(Group(["f"]))])
        lay.put(["x"], lay.floats[0].group, "left")                     # (was nowhere: the split beside a float was never hung up)
        self.assertEqual(lay.floats[0].group.panels, ["f", "x"])

    def test_a_target_no_longer_in_the_tree_sends_them_to_the_edge(self):
        lay = Layout(Split(H, [Group(["a"]), Group(["b"])]))
        gone = Group(["z"])
        lay.put(["a"], gone, "top")
        self.assertEqual(sorted(lay.keys()), ["a", "b"])


class FloatTests(unittest.TestCase):
    def test_float_and_back(self):
        lay = edit()
        lay.float_out(["fx", "mask"], [10, 20, 300, 200])
        self.assertEqual(lay.group_of("ins").panels, ["ins"])
        self.assertEqual(lay.floats[0].group.panels, ["fx", "mask"])
        lay.dock_back(lay.floats[0].group, ["ins", "fx"])
        self.assertEqual(lay.floats, [])
        self.assertEqual(lay.group_of("ins").panels, ["ins", "fx", "mask"])

    def test_back_with_nobody_of_its_kind_goes_to_the_edge(self):
        lay = edit()
        lay.float_out(["preview"], None)
        lay.dock_back(lay.floats[0].group, ["nobody"])
        self.assertEqual(lay.group_of("preview") in lay.groups(), True)
        self.assertEqual(lay.root.orient, H)

    def test_a_float_dropped_wholly_into_a_group(self):
        lay = edit()
        lay.float_out(["fx", "mask"], None)
        lay.put(["fx", "mask"], lay.group_of("preview"), "center")
        self.assertEqual(lay.floats, [])
        self.assertEqual(lay.group_of("preview").panels, ["preview", "fx", "mask"])


class StoreTests(unittest.TestCase):
    def test_round_trip(self):
        lay = edit()
        lay.float_out(["nodes"], [1, 2, 300, 200])
        back = loads(dumps(lay))
        self.assertEqual(back.to_json(), lay.to_json())

    def test_unknown_panels_and_doubles_are_dropped_and_bad_data_refused(self):
        lay = edit()
        data = lay.to_json()
        data["floats"] = [{"group": {"panels": ["tl", "ghost"], "current": "ghost"}, "geom": None}]
        back = loads(__import__("json").dumps(data).encode(), {"lib", "assets", "preview", "ins", "fx", "mask", "tl", "nodes"})
        self.assertEqual([f.group.panels for f in back.floats], [[]][:0])      # ("tl" is in the window already)
        self.assertEqual(back.group_of("tl").panels, ["tl", "nodes"])
        for bad in (b"nonsense", b"[]", b'{"v": 1}', b'\x00\x01'):
            with self.assertRaises(ValueError):
                loads(bad)


if __name__ == "__main__":
    unittest.main()
