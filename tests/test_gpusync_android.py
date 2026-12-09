"""gpusync._load on "android": `import ctypes.util` inside the function made `ctypes` a local name, unbound where that
import is skipped (every preview frame failed with UnboundLocalError on the tablet)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import gpusync  # noqa: E402


class AndroidLoad(unittest.TestCase):
    def test_load_on_android_does_not_raise(self):
        saved = (gpusync._finish, gpusync._tried, sys.platform)
        try:
            gpusync._finish, gpusync._tried = None, False
            sys.platform = "android"
            gpusync._load()                       # (the libraries may be missing here: then there is simply no finish)
            self.assertTrue(gpusync._tried)
        finally:
            gpusync._finish, gpusync._tried, sys.platform = saved


if __name__ == "__main__":
    unittest.main()
