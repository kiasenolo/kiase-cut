"""Windows: end every program this one started when it ends (a Job Object that kills what is in it as its last
handle closes). The engine, the thumbnail and warm-up helpers and ffmpeg are all started by this program;
if it is killed, crashes or is closed from the task manager they would stay, and Windows does not end them
the way it ends the children of a closed terminal."""
import ctypes
import ctypes.wintypes as wt
import os
import sys
import threading

_job = None          # (kept: the job ends with its last handle, which is closed when this process ends)


def kill_children_on_exit():
    global _job
    if sys.platform != "win32" or _job is not None:
        return
    try:
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateJobObjectW.restype = wt.HANDLE
        k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wt.LPCWSTR]
        k.SetInformationJobObject.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD]
        k.AssignProcessToJobObject.argtypes = [wt.HANDLE, wt.HANDLE]
        k.GetCurrentProcess.restype = wt.HANDLE

        class Basic(ctypes.Structure):
            _fields_ = [("PerProcessUserTimeLimit", ctypes.c_int64), ("PerJobUserTimeLimit", ctypes.c_int64),
                        ("LimitFlags", wt.DWORD), ("MinimumWorkingSetSize", ctypes.c_size_t),
                        ("MaximumWorkingSetSize", ctypes.c_size_t), ("ActiveProcessLimit", wt.DWORD),
                        ("Affinity", ctypes.c_size_t), ("PriorityClass", wt.DWORD), ("SchedulingClass", wt.DWORD)]

        class IoCounters(ctypes.Structure):
            _fields_ = [(n, ctypes.c_uint64) for n in ("r", "w", "o", "rb", "wb", "ob")]

        class Extended(ctypes.Structure):
            _fields_ = [("Basic", Basic), ("Io", IoCounters), ("ProcessMemoryLimit", ctypes.c_size_t),
                        ("JobMemoryLimit", ctypes.c_size_t), ("PeakProcessMemoryUsed", ctypes.c_size_t),
                        ("PeakJobMemoryUsed", ctypes.c_size_t)]

        job = k.CreateJobObjectW(None, None)
        if not job:
            return
        info = Extended()
        info.Basic.LimitFlags = 0x2000 | 0x800          # KILL_ON_JOB_CLOSE, and BREAKAWAY_OK (the restart starts outside the job)
        if not k.SetInformationJobObject(job, 9, ctypes.byref(info), ctypes.sizeof(info)):   # (9: extended limits)
            return
        if k.AssignProcessToJobObject(job, k.GetCurrentProcess()):
            _job = job
    except Exception:
        pass


def exit_watchdog(seconds=8):
    """The program is leaving: if Python is still stuck at its end (a thread that never ends) after this
    long, leave anyway so no process stays behind."""
    if sys.platform != "win32":
        return
    t = threading.Timer(seconds, lambda: os._exit(0))
    t.daemon = True
    t.start()


def start_detached(program, args):
    """Start a program that outlives this one (the restart after a 界面縮放 change): outside the job on Windows."""
    from PySide6.QtCore import QProcess
    p = QProcess()
    p.setProgram(program)
    p.setArguments(args)
    if sys.platform == "win32":
        def modify(a):
            a.flags |= 0x01000000                       # CREATE_BREAKAWAY_FROM_JOB
        p.setCreateProcessArgumentsModifier(modify)
    return p.startDetached()
