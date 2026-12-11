package io.github.kiasenolo.kiasecut;

import android.app.Activity;
import android.util.Log;

/** How the window makes room for the on-screen keyboard (kiasecut/softkeyboard.py): WindowManager.LayoutParams'
 *  SOFT_INPUT_ADJUST_RESIZE / _PAN / _NOTHING. The Qt bootstrap's manifest has no windowSoftInputMode, so it is set here,
 *  on the UI thread, when the program starts. */
public final class SoftInput {
    private static final String TAG = "KiaseSoftInput";

    private SoftInput() {}

    public static void setMode(final Activity activity, final int mode) {
        activity.runOnUiThread(new Runnable() {
            @Override public void run() {
                try {
                    activity.getWindow().setSoftInputMode(mode);
                } catch (Throwable t) {
                    Log.e(TAG, "setSoftInputMode failed", t);
                }
            }
        });
    }
}
