"""gpuselect: adapter lists, the environment and the registry value the 顯卡 choice becomes (nothing touches the system)."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import gpuselect  # noqa: E402

LSPCI = """00:02.0 VGA compatible controller [0300]: Intel Corporation Alder Lake-P GT2 [Iris Xe Graphics] [8086:46a6] (rev 0c)
00:1f.3 Audio device [0403]: Intel Corporation Alder Lake PCH-P High Definition Audio [8086:51c8] (rev 01)
01:00.0 3D controller [0302]: NVIDIA Corporation GA107M [GeForce RTX 3050 Mobile] [10de:25a2] (rev a1)
01:00.1 Audio device [0403]: NVIDIA Corporation GA107 High Definition Audio Controller [10de:2291] (rev a1)
"""
POWERSHELL = '[{"Name": "Intel(R) UHD Graphics", "AdapterCompatibility": "Intel Corporation"},' \
             ' {"Name": "NVIDIA GeForce RTX 3060 Laptop GPU", "AdapterCompatibility": "NVIDIA"}]'


class Select(unittest.TestCase):
    def setUp(self):
        self.pcs = gpuselect.parse_lspci(LSPCI)

    def test_lspci_lists_only_graphics_cards(self):
        self.assertEqual([(a["vendor"], a["slot"]) for a in self.pcs], [("intel", "0000:00:02.0"), ("nvidia", "0000:01:00.0")])
        self.assertIn("RTX 3050", self.pcs[1]["name"])

    def test_powershell(self):
        a = gpuselect.parse_powershell(POWERSHELL)
        self.assertEqual([x["vendor"] for x in a], ["intel", "nvidia"])
        self.assertEqual(gpuselect.parse_powershell("not json"), [])
        self.assertEqual(len(gpuselect.parse_powershell('{"Name": "AMD Radeon RX 6600", "AdapterCompatibility": "AMD"}')), 1)

    def test_drm_fallback(self):
        a = gpuselect.parse_drm([("0000:01:00.0", "0x10de", "0x25a2"), ("0000:00:02.0", "0x8086", "0x46a6")])
        self.assertEqual([x["vendor"] for x in a], ["nvidia", "intel"])

    def test_env(self):
        nv, intel = self.pcs[1]["id"], self.pcs[0]["id"]
        self.assertEqual(gpuselect.linux_env("", self.pcs), {})                         # 自動: nothing at all
        self.assertEqual(gpuselect.linux_env("nvidia:0000:09:00.0", self.pcs), {})       # (a card that is gone)
        e = gpuselect.linux_env(nv, self.pcs, exists=lambda p: False)
        self.assertEqual(e, {"__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia"})
        self.assertIn("__EGL_VENDOR_LIBRARY_FILENAMES", gpuselect.linux_env(nv, self.pcs, exists=lambda p: True))
        self.assertEqual(gpuselect.linux_env(intel, self.pcs, exists=lambda p: False)["DRI_PRIME"], "pci-0000_00_02_0")

    def test_auto_changes_nothing(self):
        env = {"PATH": "/bin"}
        with mock.patch.object(gpuselect, "list_adapters", side_effect=AssertionError("asked for the cards")):
            self.assertEqual(gpuselect.apply_saved("", env), {})
        self.assertEqual(env, {"PATH": "/bin"})

    def test_own_variables_win(self):
        env = {"DRI_PRIME": "1"}
        with mock.patch.object(gpuselect, "list_adapters", return_value=self.pcs), \
                mock.patch.object(sys, "platform", "linux"):
            done = gpuselect.apply_saved(self.pcs[0]["id"], env)
        self.assertNotIn("DRI_PRIME", done)
        self.assertEqual(env["DRI_PRIME"], "1")

    def test_windows_value(self):
        a = gpuselect.parse_powershell(POWERSHELL)
        self.assertEqual(gpuselect.windows_level("", a), 0)
        self.assertEqual(gpuselect.windows_level(a[0]["id"], a), 1)
        self.assertEqual(gpuselect.windows_level(a[1]["id"], a), 2)
        self.assertEqual(gpuselect.windows_preference(r"C:\Py\python.exe", 2),
                         (gpuselect.WIN_KEY, r"C:\Py\python.exe", "GpuPreference=2;"))
        self.assertIsNone(gpuselect.windows_preference("x.exe", 0))

    def test_unsupported_reason(self):
        with mock.patch.object(sys, "platform", "linux"):
            self.assertEqual(gpuselect.unsupported_reason(), "")
            self.assertTrue(gpuselect.unsupported_reason(self.pcs[:1]))
            self.assertEqual(gpuselect.unsupported_reason(self.pcs), "")
        with mock.patch.object(sys, "platform", "darwin"):
            self.assertTrue(gpuselect.unsupported_reason())


if __name__ == "__main__":
    unittest.main()
