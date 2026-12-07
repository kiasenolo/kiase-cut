# Which graphics card KiaseCut uses (findings, 2026-12-07)

## Where GL is used

The "engine" subprocess (`engine.py`, `client.py`) is **MLT only**: it decodes/composites nothing on a GL context.
Every OpenGL context is in the **UI process**:

| What | How the context is made | Device choice |
|---|---|---|
| Filters / node effects / thumbnails / export compositing (`fx.make_context`, `glrender.GLRenderer`) | moderngl standalone context. Linux: EGL first (`KIASECUT_GL_BACKEND=glx` flips), then default; Windows: WGL (hidden window); Android / `KIASECUT_GLES=1`: our own EGL+GLES (`gles.py`, `eglGetDisplay(NULL)`) | whatever the OS / driver loader gives the process by default |
| Qt's `QOpenGLWidget`s (node editor, preview) | Qt platform plugin: xcb → GLX, wayland → EGL, Windows → WGL (desktop GL) | same: default device of the process |
| Player's context in Qt's share group (`sharedgl.py`, zero-copy preview) | `QOpenGLContext` sharing Qt's global context, moderngl attached | same device as Qt's |
| ffmpeg NVENC / CUDA (`gpu.py`) | ffmpeg subprocess, NVIDIA only (no VAAPI/QSV/AMF used at all) | CUDA's own ordering |

`glrender.make(shared=True)` already compares a standalone context's `GL_RENDERER` with Qt's and falls back to the
standalone one when it is the stronger card (`gpu_rank`: NVIDIA 3, AMD 2, other 1, software 0). That is why on this
Linux laptop (Intel + NVIDIA) the compositor ends on the NVIDIA card although Qt is on the Intel one.
Nothing in the code sets PRIME / `DRI_PRIME` / EGL-device variables: on Linux the user's own environment decides.

## Per platform

* **Linux (Mesa / NVIDIA proprietary)**: default is the card the display is on (usually the iGPU). Offload: Mesa
  `DRI_PRIME=1` (or `DRI_PRIME=<vendor:device>`); NVIDIA proprietary `__NV_PRIME_RENDER_OFFLOAD=1` plus
  `__GLX_VENDOR_LIBRARY_NAME=nvidia` (GLX) and `__EGL_VENDOR_LIBRARY_FILENAMES=.../10_nvidia.json` (EGL). They must be
  in the environment **before** the first GL / Qt platform start, so they are set at the top of `run()`
  (and are inherited by subprocesses; the engine has no GL, but ffmpeg is harmless).
  Adapters can be read from `/sys/class/drm/card*/device/{vendor,device}` (+ `lspci -nn` for names).
* **Windows**: WGL gives the process the adapter Windows prefers *for that exe*. On hybrid laptops an app that
  exports neither `NvOptimusEnablement` nor `AmdPowerXpressRequestHighPerformance` and has no entry in
  Settings ▸ System ▸ Display ▸ Graphics gets the **integrated GPU**. KiaseCut runs as `python.exe` (source start,
  `start_kiasecut.bat`) or as the built `kiasecut.exe`; neither exports those symbols (python.exe cannot be changed),
  so *the likely cause of the friend's report* is the iGPU being used (still a "GPU", but not the one they expect), or
  — if there is no usable GL 3.3 at all — the CPU path (see below). The OS-level fix is the per-exe preference in
  `HKCU\Software\Microsoft\DirectX\UserGpuPreferences` (value name = full exe path, data `GpuPreference=2;` high
  performance / `1;` power saving), read when the app starts.
* **Android**: system EGL/GLES through `gles.py`; no choice.
* **macOS**: not a target.

## CPU / software paths (look exactly like "KiaseCut doesn't use my card")

1. `設定 ▸ GPU 加速` off (`gpu.enabled`) → `Player._renderer` uses the QPainter `render.Renderer`; export encodes with x264.
2. No moderngl / no OpenGL 3.3 → `glrender.make` falls back to the CPU renderer silently.
3. A GL context that is **software**: Mesa `llvmpipe` / `softpipe` / `swrast` (Linux without a working driver, VMs,
   remote desktops), Windows `Microsoft Basic Render Driver` / `GDI Generic` (RDP session, missing driver). Context
   creation works, so nothing fails; it is only slow.
4. `nvenc()` / `cuda()` are NVIDIA-only: on AMD / Intel the export is x264 and `gpu.describe()` says "沒有可用的 NVIDIA GPU".

## What the user can currently see
`gpu.describe()` (encode/decode jobs) and the 濾鏡引擎 test (`fx.check`, pass/fail only). The renderer string is known only
internally (`Player.card`).

## Plan (steps)
2. `kiasecut/gpuinfo.py`: renderer strings of the contexts in use (preview's `Player.card`, the fx context asked on
   demand — in-process, one hidden context the 測試 button already makes), `is_software(name)`, ffmpeg hardware
   encoders (`nvenc`/`qsv`/`vaapi`/`amf` from `ffmpeg -encoders`); a read-only block + warning line on the 系統 page.
3. `kiasecut/gpuselect.py`: adapter listing (Linux sysfs/lspci, Windows PowerShell `Win32_VideoController`, in a thread
   with a timeout), env building for Linux, registry key/value for Windows; QSettings `gpu_adapter` read at the top of `run()`.
   Windows registry is written only on an explicit button press.
4. Wiki + translations + tests.
