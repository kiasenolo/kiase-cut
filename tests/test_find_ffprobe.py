"""ffprobe (used to read a file on import) is found beside the bundled ffmpeg, not only on PATH: the Windows installer's
copy is in its mlt\\bin, which is never on PATH (importing a video used to need a reboot first)."""
import os

from kiasecut import build


def test_ffprobe_beside_bundled_ffmpeg(tmp_path, monkeypatch):
    bin_ = tmp_path / "mlt" / "bin"
    bin_.mkdir(parents=True)
    for name in ("ffmpeg.exe", "ffprobe.exe"):
        (bin_ / name).write_text("")
    monkeypatch.setenv("KIASECUT_MLT", str(tmp_path / "mlt"))
    monkeypatch.setenv("PATH", str(tmp_path / "empty"))
    monkeypatch.setattr(os.path, "expandvars", lambda s: str(tmp_path / "nowhere"))
    monkeypatch.setattr(build, "_ffmpeg", [])
    monkeypatch.setattr(build, "_ffprobe", [])
    real_exists = os.path.exists
    monkeypatch.setattr(os.path, "exists", lambda p: real_exists(p) and not str(p).startswith(("/usr/bin", "C:")))
    assert build.find_ffmpeg() == str(bin_ / "ffmpeg.exe")
    assert build.find_ffprobe() == str(bin_ / "ffprobe.exe")
