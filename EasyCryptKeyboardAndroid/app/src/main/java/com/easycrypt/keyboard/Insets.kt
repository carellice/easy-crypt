package com.easycrypt.keyboard

import android.app.Activity
import android.graphics.Insets
import android.os.Build
import android.view.View
import android.view.WindowInsets
import android.view.WindowInsetsAnimation
import android.view.WindowInsetsController.APPEARANCE_LIGHT_NAVIGATION_BARS
import android.view.WindowInsetsController.APPEARANCE_LIGHT_STATUS_BARS
import android.view.WindowManager.LayoutParams.LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
import androidx.annotation.RequiresApi

/** Tiene il contenuto fuori da barre e tastiera, seguendo la tastiera mentre si muove. */
fun applyInsets(view: View) {
    var animating = false
    view.setOnApplyWindowInsetsListener { v, insets ->
        if (Build.VERSION.SDK_INT >= 30) {
            if (!animating) v.pad(insets)
        } else {
            @Suppress("DEPRECATION")
            v.setPadding(insets.systemWindowInsetLeft, insets.systemWindowInsetTop,
                insets.systemWindowInsetRight, insets.systemWindowInsetBottom)
        }
        insets
    }
    if (Build.VERSION.SDK_INT >= 30) {
        view.setWindowInsetsAnimationCallback(object : WindowInsetsAnimation.Callback(DISPATCH_MODE_STOP) {
            override fun onPrepare(animation: WindowInsetsAnimation) {
                if (animation.typeMask and WindowInsets.Type.ime() != 0) animating = true
            }

            override fun onProgress(insets: WindowInsets, running: List<WindowInsetsAnimation>): WindowInsets {
                if (animating) view.pad(insets)
                return insets
            }

            override fun onEnd(animation: WindowInsetsAnimation) {
                if (animation.typeMask and WindowInsets.Type.ime() == 0) return
                animating = false
                view.rootWindowInsets?.let { view.pad(it) }
            }
        })
    }
    view.requestApplyInsets()
}

@RequiresApi(30)
private fun View.pad(insets: WindowInsets) {
    val bars: Insets = insets.getInsets(
        WindowInsets.Type.systemBars() or WindowInsets.Type.ime() or WindowInsets.Type.displayCutout())
    setPadding(bars.left, bars.top, bars.right, bars.bottom)
}

/** Disegna sotto le barre di sistema anche prima di Android 15. */
fun Activity.edgeToEdge() {
    if (Build.VERSION.SDK_INT >= 29) window.isNavigationBarContrastEnforced = false
    if (Build.VERSION.SDK_INT >= 28) window.attributes = window.attributes.apply {
        layoutInDisplayCutoutMode = LAYOUT_IN_DISPLAY_CUTOUT_MODE_SHORT_EDGES
    }
    if (Build.VERSION.SDK_INT >= 30) window.setDecorFitsSystemWindows(false)
}

/** Icone scure su carta chiara, chiare sull'indaco e nel tema scuro. */
fun Activity.barIcons(darkTop: Boolean, darkBottom: Boolean) {
    if (Build.VERSION.SDK_INT >= 30) {
        val value = (if (darkTop) APPEARANCE_LIGHT_STATUS_BARS else 0) or (if (darkBottom) APPEARANCE_LIGHT_NAVIGATION_BARS else 0)
        window.insetsController?.setSystemBarsAppearance(value, APPEARANCE_LIGHT_STATUS_BARS or APPEARANCE_LIGHT_NAVIGATION_BARS)
    } else {
        @Suppress("DEPRECATION")
        window.decorView.systemUiVisibility = View.SYSTEM_UI_FLAG_LAYOUT_STABLE or
            View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN or View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION or
            (if (darkTop) View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR else 0) or
            (if (darkBottom) View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR else 0)
    }
}

val Activity.lightTheme get() = resources.getBoolean(R.bool.light_theme)
