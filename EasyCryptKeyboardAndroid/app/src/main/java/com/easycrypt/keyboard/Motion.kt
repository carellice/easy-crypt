package com.easycrypt.keyboard

import android.animation.ArgbEvaluator
import android.animation.ValueAnimator
import android.content.Context
import android.view.animation.PathInterpolator
import android.widget.TextView
import kotlin.random.Random

/** Curva comune: parte decisa e si posa piano. */
val settle = PathInterpolator(0.2f, 0f, 0f, 1f)

private val argb = ArgbEvaluator()
fun mix(from: Int, to: Int, fraction: Float) = argb.evaluate(fraction, from, to) as Int
fun lerp(from: Float, to: Float, fraction: Float) = from + (to - from) * fraction
fun Context.dp(value: Float) = value * resources.displayMetrics.density

/** Anima da un valore a un altro; con le animazioni di sistema disattivate arriva subito alla fine. */
fun glide(from: Float, to: Float, millis: Long, step: (Float) -> Unit): ValueAnimator? {
    if (!ValueAnimator.areAnimatorsEnabled()) {
        step(to)
        return null
    }
    return ValueAnimator.ofFloat(from, to).apply {
        duration = millis
        interpolator = settle
        addUpdateListener { step(it.animatedValue as Float) }
        start()
    }
}

private const val NOISE = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"

/** Il testo emerge dal rumore, da sinistra a destra. */
fun TextView.resolve(target: String): ValueAnimator? {
    // Oltre la prima schermata l'effetto non si vede e costerebbe solo tempo di layout.
    val visible = minOf(target.length, 500)
    return glide(0f, 1f, 520) { fraction ->
        text = if (fraction >= 1f) target else buildString(visible) {
            val clear = (visible * fraction).toInt()
            for (i in 0 until visible) {
                val char = target[i]
                append(if (i < clear || char.isWhitespace()) char else NOISE[Random.nextInt(NOISE.length)])
            }
        }
    }
}
