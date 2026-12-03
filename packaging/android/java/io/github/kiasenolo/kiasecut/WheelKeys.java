package io.github.kiasenolo.kiasecut;

import android.app.Activity;
import android.util.Log;
import android.view.MotionEvent;
import android.view.Window;

import java.lang.reflect.InvocationHandler;
import java.lang.reflect.InvocationTargetException;
import java.lang.reflect.Method;
import java.lang.reflect.Proxy;

/** The keys held while the mouse wheel turns, for the Python side (kiasecut/androidkeys.py reads `meta`).
 *
 *  Qt's wheel events come without them on Android, so Ctrl / Shift + wheel did nothing. Android's own scroll events carry
 *  them (MotionEvent.getMetaState), also when Qt never saw the key go down. The window's callback (the activity) is
 *  wrapped: each scroll is looked at on its way and handed on unchanged. */
public final class WheelKeys {
    private static final String TAG = "KiaseKeys";
    public static volatile int meta = 0;

    private static boolean installed = false;

    private WheelKeys() {}

    public static void install(final Activity activity) {
        activity.runOnUiThread(new Runnable() {
            @Override public void run() {
                if (installed) return;
                installed = true;
                try {
                    hook(activity.getWindow());
                } catch (Throwable t) {
                    Log.e(TAG, "hook failed", t);
                }
            }
        });
    }

    private static void hook(Window window) {
        final Window.Callback inner = window.getCallback();
        if (inner == null) return;
        window.setCallback((Window.Callback) Proxy.newProxyInstance(
                WheelKeys.class.getClassLoader(), new Class<?>[] {Window.Callback.class}, new InvocationHandler() {
            @Override public Object invoke(Object proxy, Method method, Object[] args) throws Throwable {
                String name = method.getName();
                if (method.getDeclaringClass() == Object.class) {
                    if (name.equals("equals")) return proxy == args[0];
                    if (name.equals("hashCode")) return System.identityHashCode(proxy);
                } else if (name.equals("dispatchGenericMotionEvent")) {
                    MotionEvent event = (MotionEvent) args[0];
                    if (event.getActionMasked() == MotionEvent.ACTION_SCROLL) meta = event.getMetaState();
                }
                try {
                    return method.invoke(inner, args);
                } catch (InvocationTargetException e) {
                    throw e.getCause();
                }
            }
        }));
    }
}
