"""Which graphics card KiaseCut asks for (設定 > 系統 > 顯卡).

The choice is stored as "vendor:slot" (QSettings gpu_adapter; "" = 自動, which changes nothing at all). On Linux it
becomes environment variables (PRIME offload / DRI_PRIME), set by apply_saved() before Qt or any GL context starts; the
user's own variables are never overwritten. On Windows an exe's card is Windows' own per-app preference, which the
program cannot change for itself: windows_preference() says what to write under HKCU\\...\\UserGpuPreferences and
set_windows_preference() writes it, only when the user presses the button; it takes hold as the program starts again.
Nothing here makes a GL context.
"""
import json
import os
import re
import subprocess
import sys

from .i18n import N_

SETTING = "gpu_adapter"
WIN_KEY = r"Software\Microsoft\DirectX\UserGpuPreferences"
NVIDIA_EGL = "/usr/share/glvnd/egl_vendor.d/10_nvidia.json"
MESA_EGL = "/usr/share/glvnd/egl_vendor.d/50_mesa.json"
CLASSES = ("VGA compatible controller", "3D controller", "Display controller")


def vendor_of(text, pci_vendor=""):
    t = (text or "").lower()
    if pci_vendor.lower() == "10de" or "nvidia" in t:
        return "nvidia"
    if pci_vendor.lower() in ("1002", "1022") or "amd" in t or "radeon" in t or "advanced micro" in t:
        return "amd"
    if pci_vendor.lower() == "8086" or "intel" in t:
        return "intel"
    if "microsoft" in t:
        return "software"
    return "other"


def parse_lspci(text):
    """Adapters from `lspci -nn` output: [{"id": "vendor:slot", "name", "vendor", "slot"}]."""
    out = []
    for line in (text or "").splitlines():
        m = re.match(r"^((?:[0-9a-f]{4}:)?[0-9a-f]{2}:[0-9a-f]{2}\.\d)\s+(.*?)\s*\[[0-9a-f]{4}\]:\s*(.*?)(?:\s+\(rev [0-9a-f]+\))?$", line.strip(), re.I)
        if not m or not any(m.group(2).startswith(c) for c in CLASSES):
            continue
        slot, name = m.group(1), m.group(3)
        if slot.count(":") == 1:
            slot = "0000:" + slot
        ids = re.search(r"\[([0-9a-f]{4}):[0-9a-f]{4}\]\s*$", name, re.I)
        pci_vendor = ids.group(1) if ids else ""
        name = re.sub(r"\s*\[[0-9a-f]{4}:[0-9a-f]{4}\]\s*$", "", name)
        v = vendor_of(name, pci_vendor)
        out.append({"id": f"{v}:{slot}", "name": name, "vendor": v, "slot": slot})
    return out


def parse_drm(entries):
    """Adapters from /sys/class/drm readings, when lspci is missing: entries = [(slot, vendor id, device id)]."""
    out = []
    for slot, vid, did in entries:
        v = vendor_of("", vid.replace("0x", ""))
        out.append({"id": f"{v}:{slot}", "name": f"{vid}:{did}".replace("0x", ""), "vendor": v, "slot": slot})
    return out


def parse_powershell(text):
    """Adapters from `Get-CimInstance Win32_VideoController | Select Name,AdapterCompatibility | ConvertTo-Json`."""
    try:
        data = json.loads(text or "[]")
    except ValueError:
        return []
    if isinstance(data, dict):
        data = [data]
    out = []
    for i, d in enumerate(data):
        name = str(d.get("Name") or "").strip()
        if not name:
            continue
        v = vendor_of(name + " " + str(d.get("AdapterCompatibility") or ""))
        out.append({"id": f"{v}:{i}", "name": name, "vendor": v, "slot": str(i)})
    return out


def _run(cmd, timeout=6):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def list_adapters():
    """The graphics cards of this computer (may take a second: ask it off the UI thread); [] when they cannot be told."""
    if sys.platform.startswith("linux"):
        found = parse_lspci(_run(["lspci", "-nn"]))
        if found:
            return found
        entries = []
        base = "/sys/class/drm"
        try:
            for card in sorted(os.listdir(base)):
                if re.fullmatch(r"card\d+", card):
                    dev = os.path.join(base, card, "device")
                    rd = lambda f: open(os.path.join(dev, f)).read().strip()
                    entries.append((os.path.basename(os.path.realpath(dev)), rd("vendor"), rd("device")))
        except OSError:
            pass
        return parse_drm(entries)
    if sys.platform == "win32":
        return parse_powershell(_run(["powershell", "-NoProfile", "-Command",
                                      "Get-CimInstance Win32_VideoController | Select-Object Name,AdapterCompatibility | ConvertTo-Json"], 10))
    return []


def unsupported_reason(adapters=None):
    """Why the choice is not offered here (a line), or "" when it is. adapters: list_adapters()'s result, once known."""
    if sys.platform == "android":
        return N_("Android 由系統選擇顯卡")
    if not (sys.platform.startswith("linux") or sys.platform == "win32"):
        return N_("這個系統不能選顯卡")
    if adapters is not None and len(adapters) < 2 and sys.platform.startswith("linux"):
        return N_("只找到一張顯卡")
    return ""


def linux_env(choice, adapters, exists=os.path.exists):
    """The environment variables that ask for the card `choice` ("vendor:slot"); {} for 自動 or a card not found."""
    pick = next((a for a in adapters if a["id"] == choice), None) if choice else None
    if pick is None:
        return {}
    if pick["vendor"] == "nvidia":
        env = {"__NV_PRIME_RENDER_OFFLOAD": "1", "__GLX_VENDOR_LIBRARY_NAME": "nvidia"}
        if exists(NVIDIA_EGL):
            env["__EGL_VENDOR_LIBRARY_FILENAMES"] = NVIDIA_EGL
        return env
    env = {"DRI_PRIME": "pci-" + pick["slot"].replace(":", "_").replace(".", "_")}
    if any(a["vendor"] == "nvidia" for a in adapters):            # (the card NVIDIA's driver would otherwise answer for)
        env["__GLX_VENDOR_LIBRARY_NAME"] = "mesa"
        if exists(MESA_EGL):
            env["__EGL_VENDOR_LIBRARY_FILENAMES"] = MESA_EGL
    return env


def apply_saved(choice, environ=None):
    """Before Qt starts: put the saved choice into the environment (variables the user already set stay). Returns what was set."""
    environ = os.environ if environ is None else environ
    if not choice or not sys.platform.startswith("linux"):
        return {}
    env = linux_env(choice, list_adapters())
    done = {}
    for k, v in env.items():
        if k not in environ:
            environ[k] = v
            done[k] = v
    return done


def windows_level(choice, adapters):
    """The Windows GpuPreference for a choice: 0 自動 (nothing is kept), 1 power saving (an Intel / integrated card), 2 high performance."""
    pick = next((a for a in adapters if a["id"] == choice), None) if choice else None
    if pick is None:
        return 0
    return 1 if pick["vendor"] == "intel" else 2


def windows_exes(executable=None):
    """The programs Windows keeps the preference of: this Python (and its windowless twin), or the built KiaseCut."""
    exe = os.path.abspath(executable or sys.executable)
    out = [exe]
    d, name = os.path.split(exe)
    if name.lower() == "python.exe":
        out.append(os.path.join(d, "pythonw.exe"))
    return out


def windows_preference(exe, level):
    """(registry key under HKCU, value name, data) for exe, or None for level 0 (the value is removed)."""
    if level not in (1, 2):
        return None
    return WIN_KEY, exe, f"GpuPreference={level};"


def set_windows_preference(level, executable=None):
    """Write (or, at level 0, remove) the preference of this program's exes. Windows only; True when done."""
    if sys.platform != "win32":
        return False
    import winreg
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, WIN_KEY) as key:
        for exe in windows_exes(executable):
            want = windows_preference(exe, level)
            if want:
                winreg.SetValueEx(key, exe, 0, winreg.REG_SZ, want[2])
            else:
                try:
                    winreg.DeleteValue(key, exe)
                except FileNotFoundError:
                    pass
    return True


def read_windows_level(executable=None):
    """The level Windows has for this program now (0 when none)."""
    if sys.platform != "win32":
        return 0
    import winreg
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, WIN_KEY) as key:
            data = winreg.QueryValueEx(key, windows_exes(executable)[0])[0]
    except OSError:
        return 0
    m = re.search(r"GpuPreference=(\d)", data)
    return int(m.group(1)) if m else 0
