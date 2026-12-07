"""gpuinfo: what graphics the run uses, for the 系統 page (pure functions; no GL context is made)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import gpuinfo  # noqa: E402


class Info(unittest.TestCase):
    def test_software_names(self):
        for n in ("llvmpipe (LLVM 17.0.6, 256 bits)", "Microsoft Basic Render Driver", "GDI Generic", "Mesa softpipe"):
            self.assertTrue(gpuinfo.is_software(n), n)
        for n in ("NVIDIA GeForce RTX 3060/PCIe/SSE2", "Mesa Intel(R) Iris(R) Xe Graphics (RPL-P)", "AMD Radeon RX 6600", ""):
            self.assertFalse(gpuinfo.is_software(n), n)

    def test_hardware_encoders(self):
        names = {"libx264", "h264_nvenc", "hevc_nvenc", "h264_qsv", "h264_vaapi", "av1_amf", "aac", "mjpeg_qsv", "h264_mf"}
        self.assertEqual(gpuinfo.hardware_encoders(names), ["av1_amf", "h264_mf", "h264_nvenc", "h264_qsv", "h264_vaapi", "hevc_nvenc"])
        self.assertEqual(gpuinfo.hardware_encoders(None), [])

    def test_report_real_card(self):
        seen = {"preview": {"renderer": "NVIDIA GeForce RTX 3060", "vendor": "NVIDIA Corporation", "version": "4.6.0 NVIDIA 550"}}
        rows, warning = gpuinfo.report(seen, {"libx264", "h264_nvenc"}, True)
        self.assertIn("NVIDIA GeForce RTX 3060", rows[0][1])
        self.assertIn("h264_nvenc", rows[-1][1])
        self.assertEqual(warning, "")

    def test_report_software_warns(self):
        seen = {"filters": {"renderer": "Microsoft Basic Render Driver", "vendor": "Microsoft", "version": "4.1"}}
        rows, warning = gpuinfo.report(seen, None, True)
        self.assertIn("Microsoft Basic Render Driver", warning)

    def test_report_cpu_and_switch_off(self):
        self.assertTrue(gpuinfo.report({"preview": {"cpu": True}}, set(), True)[1])
        self.assertTrue(gpuinfo.report({}, set(), False)[1])

    def test_note_keeps_what_was_said(self):
        was = dict(gpuinfo._seen)
        try:
            gpuinfo.note("preview", {"GL_RENDERER": "X", "GL_VENDOR": "V", "GL_VERSION": "4.5"})
            self.assertEqual(gpuinfo.seen()["preview"]["renderer"], "X")
            gpuinfo.note("preview", None)
            self.assertTrue(gpuinfo.seen()["preview"]["cpu"])
        finally:
            gpuinfo._seen.clear()
            gpuinfo._seen.update(was)


if __name__ == "__main__":
    unittest.main()
