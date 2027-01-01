"""Whether an installed KiaseCut (Windows) is what was built, and its engine works (the installer's workflow, after putting it over older versions).

  python tools/check_installed.py INSTALLED_DIR BUILT_DIR

What an older version left in the folders the installer fills is an error: MLT loads whatever lies in its plug-in folder. Then the engine is
started as the editor starts it (client.py) and asked for a picture of a PNG, which MLT's Qt reads."""
import json
import os
import struct
import subprocess
import sys
import tempfile
import threading
import zlib
from multiprocessing import shared_memory

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from kiasecut import mltlib  # noqa: E402

FOLDERS = ("mlt", "engine", os.path.join("_internal", "PySide6"))
W, H = 64, 48


def files(root):
    return {os.path.relpath(os.path.join(d, f), root).lower() for sub in FOLDERS for d, _s, fs in os.walk(os.path.join(root, sub)) for f in fs}


def png(path):
    """A plain W x H picture of (200, 100, 50)."""
    part = lambda kind, data: struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))
    with open(path, "wb") as fh:
        fh.write(b"\x89PNG\r\n\x1a\n" + part(b"IHDR", struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0))
                 + part(b"IDAT", zlib.compress((b"\0" + bytes((200, 100, 50)) * W) * H)) + part(b"IEND", b""))


def main(installed, built):
    have, want = files(installed), files(built)
    bad = [f"left behind by an older version: {f}" for f in sorted(have - want)] + [f"missing: {f}" for f in sorted(want - have)]
    if not os.path.exists(os.path.join(installed, "_internal", "tools", "whisper-cli.exe")):        # (put there by the workflow)
        bad.append("a program the user had put in the tools folder is gone")
    os.environ["KIASECUT_MLT"] = os.path.join(installed, "mlt")
    path, shm = os.path.join(tempfile.mkdtemp(), "a.png"), shared_memory.SharedMemory(create=True, size=W * H * 4)
    png(path)
    proc = subprocess.Popen([os.path.join(installed, "engine", "kiasecut-engine.exe")], env=mltlib.env(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    timer = threading.Timer(90, proc.kill)                 # (a box of Windows' that nobody presses OK in)
    timer.start()
    out, err = proc.communicate("\n".join(map(json.dumps, (dict(cmd="media", path=path, us=0, fps=30, w=W, h=H, shm=shm.name), dict(cmd="quit")))) + "\n")
    timer.cancel()
    said = [json.loads(line) for line in out.splitlines() if line.startswith("{")]
    if said[:1] != [{"ready": True}] or len(said) < 2 or said[1].get("w") != W:
        bad.append(f"the engine did not give a picture: {said} {err[-2000:]}")
    elif max(abs(a - b) for a, b in zip(bytes(shm.buf[:4]), (200, 100, 50, 255))) > 2:
        bad.append(f"the engine's picture is another: {bytes(shm.buf[:4])}")
    if "failed to" in err.lower():
        bad.append("a plug-in of MLT did not load: " + err[-2000:])
    shm.close()
    print("\n".join(bad[:60]) or f"{len(have)} files as built, and the engine works")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
