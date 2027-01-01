"""Start the installed kiasecut-engine.exe as the editor does and ask it for something."""
import ctypes, os, sys, glob, traceback
ctypes.windll.kernel32.SetErrorMode(0x8001)        # no boxes: a missing entry point is an error of LoadLibrary
root = sys.argv[1]
os.environ["KIASECUT_MLT"] = os.path.join(root, "mlt")
from kiasecut import mltlib
b = os.path.join(root, "mlt", "bin")
os.add_dll_directory(b); ctypes.windll.kernel32.SetDllDirectoryW(b)
mltlib.preload_openssl()
os.environ["PATH"] = b + ";" + os.environ["PATH"]
k = ctypes.WinDLL("kernel32", use_last_error=True)
for p in sorted(glob.glob(os.path.join(root, "mlt", "lib", "mlt", "*.dll"))) + [os.path.join(b, f) for f in os.listdir(b) if f.startswith("Qt6")]:
    try: ctypes.CDLL(p, winmode=0x8); print("ok  ", os.path.basename(p))
    except OSError as e: print("FAIL", os.path.basename(p), e)
buf = ctypes.create_unicode_buffer(600)
for n in ("Qt6Core.dll", "Qt6Network.dll", "libstdc++-6.dll", "libcrypto-3-x64.dll"):
    h = ctypes.windll.kernel32.GetModuleHandleW; h.restype = ctypes.c_void_p; m = h(n)
    if m: ctypes.windll.kernel32.GetModuleFileNameW(ctypes.c_void_p(m), buf, 600); print(n, "from", buf.value)
