import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PIL import Image  # noqa: E402

from tools.svg_to_ico import convert  # noqa: E402


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SOURCE = os.path.join(ROOT, "icon", "app-icon", "kiase-cut", "app-Icon.svg")
EXPECTED_SIZES = {
    (16, 16), (20, 20), (24, 24), (28, 28), (32, 32), (40, 40), (48, 48),
    (56, 56), (64, 64), (72, 72), (80, 80), (96, 96), (128, 128), (256, 256),
}


class SvgToIcoTests(unittest.TestCase):
    def test_ico_contains_common_windows_icon_sizes(self):
        with tempfile.TemporaryDirectory() as directory:
            destination = os.path.join(directory, "app.ico")
            convert(SOURCE, destination)

            with Image.open(destination) as icon:
                self.assertEqual(icon.ico.sizes(), EXPECTED_SIZES)


if __name__ == "__main__":
    unittest.main()
