package com.easycrypt.keyboard

import android.animation.ValueAnimator
import android.content.Context
import android.content.res.Configuration
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.util.AttributeSet
import android.view.View
import android.view.ViewGroup

/**
 * Due facce dello stesso messaggio: scrittura e risultato. Il blocco indaco a forma di D sta sempre dalla
 * parte del testo cifrato e scorre dall'altra quando si cambia modalità.
 */
class CipherLayout(context: Context, attrs: AttributeSet?) : ViewGroup(context, attrs) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG).apply { color = context.getColor(R.color.cipher) }
    private val path = Path()
    private val landscape = resources.configuration.orientation == Configuration.ORIENTATION_LANDSCAPE
    private val radius = context.dp(if (landscape) 80f else 104f)
    private val margin = context.dp(24f).toInt()
    private var animator: ValueAnimator? = null
    private var position = 0f  // 0 il risultato è cifrato, 1 è cifrato il testo di partenza
    private var entrance = 1f
    private lateinit var input: View
    private lateinit var output: View
    private lateinit var modes: View

    /** Chiamato a ogni passo con la posizione, per colorare i testi insieme al blocco. */
    var onMove: (Float) -> Unit = {}

    init { setWillNotDraw(false) }

    fun repaint() = onMove(position)

    override fun onFinishInflate() {
        super.onFinishInflate()
        input = findViewById(R.id.input_pane)
        output = findViewById(R.id.output_pane)
        modes = findViewById(R.id.modes)
    }

    fun moveTo(encrypt: Boolean, animate: Boolean) {
        val target = if (encrypt) 0f else 1f
        animator?.cancel()
        val step = { value: Float -> position = value; onMove(value); invalidate() }
        if (animate) animator = glide(position, target, 520, step) else step(target)
    }

    /** Prima apertura: il blocco entra dal bordo e il selettore si posa sulla giunzione. */
    fun enter() {
        glide(0f, 1f, 640) { value ->
            entrance = value
            output.alpha = value
            modes.alpha = value
            modes.translationY = (1f - value) * context.dp(48f)
            invalidate()
        }
    }

    private fun seam() = if (landscape) paddingLeft + (width - paddingLeft - paddingRight) / 2
        else paddingTop + ((height - paddingTop - paddingBottom) * 0.48f).toInt()

    override fun onMeasure(widthSpec: Int, heightSpec: Int) {
        setMeasuredDimension(MeasureSpec.getSize(widthSpec), MeasureSpec.getSize(heightSpec))
        measureChildren(MeasureSpec.makeMeasureSpec(measuredWidth, MeasureSpec.AT_MOST),
            MeasureSpec.makeMeasureSpec(measuredHeight, MeasureSpec.AT_MOST))
    }

    override fun onLayout(changed: Boolean, l: Int, t: Int, r: Int, b: Int) {
        val seam = seam()
        val right = width - paddingRight
        val bottom = height - paddingBottom
        if (landscape) {
            place(input, paddingLeft, paddingTop, seam, bottom - modes.measuredHeight - margin)
            place(output, seam, paddingTop + margin, right, bottom)
            val top = bottom - modes.measuredHeight - margin / 2
            modes.layout(paddingLeft + margin, top, paddingLeft + margin + modes.measuredWidth, top + modes.measuredHeight)
        } else {
            val half = modes.measuredHeight / 2
            place(input, paddingLeft, paddingTop, right, seam - half)
            place(output, paddingLeft, seam + half + margin * 2 / 3, right, bottom)
            modes.layout(paddingLeft + margin, seam - half, paddingLeft + margin + modes.measuredWidth, seam - half + modes.measuredHeight)
        }
    }

    private fun place(view: View, left: Int, top: Int, right: Int, bottom: Int) {
        val end = maxOf(top, bottom)
        view.measure(MeasureSpec.makeMeasureSpec(right - left, MeasureSpec.EXACTLY),
            MeasureSpec.makeMeasureSpec(end - top, MeasureSpec.EXACTLY))
        view.layout(left, top, right, end)
    }

    override fun onDraw(canvas: Canvas) {
        val seam = seam().toFloat()
        val w = width.toFloat()
        val h = height.toFloat()
        path.rewind()
        if (landscape) {
            // Il raggio in più resta fuori schermo: la curva compare solo quando il blocco si sposta.
            val start = lerp(lerp(w, seam, entrance), 0f, position)
            addD(start, 0f, lerp(w + radius, seam, position), h)
        } else {
            val start = lerp(lerp(h, seam, entrance), -radius, position)
            addD(0f, start, w, lerp(h + radius, seam, position))
        }
        canvas.drawPath(path, paint)
    }

    private fun addD(left: Float, top: Float, right: Float, bottom: Float) = path.addRoundRect(left, top, right, bottom,
        floatArrayOf(0f, 0f, radius, radius, radius, radius, 0f, 0f), Path.Direction.CW)

    override fun onDetachedFromWindow() {
        animator?.cancel()
        super.onDetachedFromWindow()
    }
}
