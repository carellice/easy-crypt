package com.easycrypt.keyboard

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Outline
import android.graphics.Paint
import android.graphics.Path
import android.util.AttributeSet
import android.view.Gravity
import android.view.View
import android.view.ViewOutlineProvider
import android.widget.RadioButton
import android.widget.RadioGroup
import kotlin.math.PI
import kotlin.math.sin

/** Cifra / Decifra: resta un RadioGroup per l'accessibilità, con un cursore a forma di D. */
class ModeSwitch(context: Context, attrs: AttributeSet?) : RadioGroup(context, attrs) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val path = Path()
    private val glyph = LockGlyph()
    private val track = context.getColor(R.color.raised)
    private val thumb = context.getColor(R.color.cipher)
    private val on = context.getColor(R.color.on_cipher)
    private val off = context.getColor(R.color.ink_soft)
    private var animator: ValueAnimator? = null
    private var position = 0f  // 0 Cifra, 1 Decifra

    init {
        setWillNotDraw(false)
        clipToPadding = false
        outlineProvider = object : ViewOutlineProvider() {
            override fun getOutline(view: View, outline: Outline) =
                outline.setRoundRect(0, 0, view.width, view.height, view.height / 2f)
        }
    }

    override fun onFinishInflate() {
        super.onFinishInflate()
        for (i in 0 until childCount) (getChildAt(i) as RadioButton).apply {
            buttonDrawable = null
            background = null
            gravity = Gravity.CENTER_VERTICAL
            typeface = resources.getFont(R.font.inter_semibold)
            textSize = 16f
            setPaddingRelative(context.dp(42f).toInt(), 0, context.dp(20f).toInt(), 0)
        }
        paintLabels()
    }

    fun moveTo(encrypt: Boolean, animate: Boolean) {
        val target = if (encrypt) 0f else 1f
        animator?.cancel()
        val step = { value: Float -> position = value; paintLabels(); invalidate() }
        if (animate) animator = glide(position, target, 420, step) else step(target)
    }

    private fun paintLabels() {
        for (i in 0 until childCount) (getChildAt(i) as RadioButton).setTextColor(mix(off, on, selection(i)))
    }

    private fun selection(index: Int) = if (index == 0) 1f - position else position

    override fun onDraw(canvas: Canvas) {
        if (childCount < 2) return
        drawD(canvas, 0f, 0f, width.toFloat(), height.toFloat(), track)
        val first = getChildAt(0)
        val second = getChildAt(1)
        drawD(canvas, lerp(first.left.toFloat(), second.left.toFloat(), position), first.top.toFloat(),
            lerp(first.right.toFloat(), second.right.toFloat(), position), first.bottom.toFloat(), thumb)
        for (i in 0..1) {
            val child = getChildAt(i)
            val chosen = selection(i)
            // Chiuso per Cifra, aperto per Decifra; quando cambia la scelta il lucchetto scatta e torna.
            val snap = sin(chosen * PI.toFloat())
            val open = if (i == 0) snap else 1f - snap
            val size = context.dp(22f)
            canvas.save()
            canvas.translate(child.left + context.dp(14f), height / 2f - size / 2f)
            canvas.scale(size / 172f, size / 172f)
            canvas.translate(-160f, -165f)
            glyph.draw(canvas, mix(off, on, chosen), mix(track, thumb, chosen), open)
            canvas.restore()
        }
    }

    private fun drawD(canvas: Canvas, left: Float, top: Float, right: Float, bottom: Float, color: Int) {
        val small = context.dp(10f)
        val round = (bottom - top) / 2f
        path.rewind()
        path.addRoundRect(left, top, right, bottom,
            floatArrayOf(small, small, round, round, round, round, small, small), Path.Direction.CW)
        paint.color = color
        canvas.drawPath(path, paint)
    }

    override fun onDetachedFromWindow() {
        animator?.cancel()
        super.onDetachedFromWindow()
    }
}
