"""Android's shared storage: where the user's videos and projects are, and whether this app may read them.

The system's own file chooser gives content:// addresses, which neither ffmpeg nor the project files can use, so the app
uses Qt's own file dialog (ui/androidfiles.py) on real paths - which needs "all files access" (MANAGE_EXTERNAL_STORAGE),
a switch the user turns on in the app's settings page - which request_all_files() opens by itself at start-up whenever
can_read() finds it off (after a reinstall too: nothing about it is saved)."""
import os
from .i18n import N_

SHARED = "/storage/emulated/0"
FOLDERS = ("DCIM", "Movies", "Download", "Pictures", "Music", "Documents")


_granted = False            # once the system said yes (Android stops the app when a permission is taken back)


def can_read():
    """Whether the app may read the shared storage. Asked of the system each time (Environment.isExternalStorageManager,
    Android 11+), never kept anywhere: Android takes the permission away on an uninstall, and a reinstall must ask again.
    Listing DCIM is no test there - scoped storage lets any app list it (its folders, without the videos), so a reinstalled
    app took that for the permission and never opened the settings page. Only before Android 11 (or without JNI) is the
    listing what decides, where it does fail without the permission."""
    global _granted
    if _granted:
        return True
    manager = _storage_manager()
    if manager is None:
        try:
            os.listdir(os.path.join(SHARED, "DCIM"))
            manager = True
        except OSError:
            manager = False
    _granted = manager
    return manager


CALL_STATIC_BOOLEAN_A = 119    # slot of the JNI function table (jni.h)


def _storage_manager():
    """Environment.isExternalStorageManager(): True / False from the system, None when it cannot be asked (not Android,
    Android 10 or older, or no JNI)."""
    import sys
    if sys.platform != "android":
        return None
    try:
        import ctypes
        from .haptic import _Jni
        j = _Jni()
        env = j.cls("android/os/Environment")
        mid = j.static_method(env, "isExternalStorageManager", "()Z")     # (NoSuchMethodError before Android 11)
        return bool(j.call_a(CALL_STATIC_BOOLEAN_A, ctypes.c_ubyte, env, mid))
    except Exception as exc:
        print("isExternalStorageManager not asked:", exc, flush=True)
        return None


def documents():
    """The Documents folder of the shared storage (where projects go by default), or None without access to it."""
    path = os.path.join(SHARED, "Documents")
    return path if can_read() and (os.path.isdir(path) or _make(path)) else None


def _make(path):
    try:
        os.makedirs(path, exist_ok=True)
        return True
    except OSError:
        return False


def sidebar():
    """The folders the file dialog offers on its left."""
    return [os.path.join(SHARED, f) for f in ("",) + FOLDERS if os.path.isdir(os.path.join(SHARED, f))]


HOW_TO_ALLOW = N_("KiaseCut 需要「管理所有檔案」的權限才能讀你的影片和存專案。\n\n"
                "到 設定 > 應用程式 > KiaseCut > 權限（或「特殊應用程式存取權」）> 檔案和媒體 / 所有檔案存取權，"
                "把 KiaseCut 打開，再回來。")


APP_ID = "io.github.kiasenolo.kiasecut"
NEW_OBJECT_A = 30          # slot of the JNI function table (jni.h), see haptic.py
NEW_TASK = 0x10000000      # Intent.FLAG_ACTIVITY_NEW_TASK (the Context is the application, not an activity)


def request_all_files():
    """Opens Android's "all files access" page of this app (Settings.ACTION_MANAGE_APP_ALL_FILES_ACCESS_PERMISSION), where
    one switch is all that is left to do. True when the page was opened, False when it could not be (then the user is
    told the way by hand: HOW_TO_ALLOW). Does nothing and gives False anywhere but Android."""
    import sys
    if sys.platform != "android":
        return False
    try:
        from .haptic import _Jni
        j = _Jni()
        thread = j.cls("android/app/ActivityThread")
        app = j.static_object(thread, j.static_method(thread, "currentApplication", "()Landroid/app/Application;"))
        if not app:
            return False
        uri_cls = j.cls("android/net/Uri")
        uri = j.static_object(uri_cls, j.static_method(uri_cls, "parse", "(Ljava/lang/String;)Landroid/net/Uri;"),
                              ("l", j.string("package:" + APP_ID)))
        intent_cls = j.cls("android/content/Intent")
        init = j.method(intent_cls, "<init>", "(Ljava/lang/String;Landroid/net/Uri;)V")
        args = j.values(("l", j.string("android.settings.MANAGE_APP_ALL_FILES_ACCESS_PERMISSION")), ("l", uri))
        import ctypes
        intent = j.call(NEW_OBJECT_A, ctypes.c_void_p, (ctypes.c_void_p, intent_cls), (ctypes.c_void_p, init),
                        (ctypes.c_void_p, ctypes.addressof(args)))
        j.check()
        j.object(intent, j.method(intent_cls, "addFlags", "(I)Landroid/content/Intent;"), ("i", NEW_TASK))
        j.void(app, j.method(j.cls("android/content/Context"), "startActivity", "(Landroid/content/Intent;)V"), ("l", intent))
        return True
    except Exception as exc:
        print("all-files page not opened:", exc, flush=True)
        return False
