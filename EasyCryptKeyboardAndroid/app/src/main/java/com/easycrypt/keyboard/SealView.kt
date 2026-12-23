package com.easycrypt.keyboard

import android.animation.ValueAnimator
import android.content.Context
import android.graphics.Canvas
import android.graphics.Paint
import android.graphics.Path
import android.graphics.RectF
import android.util.AttributeSet
import android.view.View

/** Lucchetto dell'icona, disegnato nelle coordinate originali (512 × 512). [open]: 0 chiuso, 1 aperto. */
class LockGlyph {
    private val fill = Paint(Paint.ANTI_ALIAS_FLAG)
    private val stroke = Paint(Paint.ANTI_ALIAS_FLAG).apply { style = Paint.Style.STROKE; strokeWidth = 25f }
    private val shackle = Path().apply {
        moveTo(206f, 250f)
        lineTo(206f, 222f)
        arcTo(206f, 182f, 287f, 263f, 180f, 180f, false)
        lineTo(287f, 250f)
    }

    fun draw(canvas: Canvas, color: Int, hole: Int, open: Float) {
        stroke.color = color
        canvas.save()
        canvas.translate(0f, -14f * open)
        canvas.rotate(26f * open, 287f, 240f)
        canvas.drawPath(shackle, stroke)
        canvas.restore()
        fill.color = color
        canvas.drawRoundRect(175f, 232f, 318f, 333f, 18f, 18f, fill)
        fill.color = hole
        canvas.drawCircle(246.5f, 275f, 17f, fill)
        canvas.drawRoundRect(237f, 280f, 256f, 314f, 5f, 5f, fill)
    }
}

/** La D dell'icona con il lucchetto che si apre e si chiude. */
class SealView(context: Context, attrs: AttributeSet?) : View(context, attrs) {
    private val paint = Paint(Paint.ANTI_ALIAS_FLAG)
    private val lock = LockGlyph()
    private val shape = Path().apply {
        addRoundRect(RectF(117f, 98f, 405f, 414f), floatArrayOf(28f, 28f, 158f, 158f, 158f, 158f, 28f, 28f), Path.Direction.CW)
    }
    private var animator: ValueAnimator? = null
    private var sealColor = 0
    private var lockColor = 0
    var open = 0f
        private set(value) { field = value; invalidate() }

    init {
        val values = context.obtainStyledAttributes(attrs, R.styleable.SealView)
        colors(values.getColor(R.styleable.SealView_sealColor, 0), values.getColor(R.styleable.SealView_lockColor, 0))
        values.recycle()
        importantForAccessibility = IMPORTANT_FOR_ACCESSIBILITY_NO
    }

    fun colors(seal: Int, lock: Int) {
        sealColor = seal
        lockColor = lock
        invalidate()
    }

    fun setOpen(value: Boolean, animate: Boolean = true) {
        animator?.cancel()
        val target = if (value) 1f else 0f
        if (animate) animator = glide(open, target, 360) { open = it } else open = target
    }

    override fun onDraw(canvas: Canvas) {
        val scale = minOf(width / 288f, height / 316f)
        canvas.scale(scale, scale)
        canvas.translate(-117f, -98f)
        paint.color = sealColor
        canvas.drawPath(shape, paint)
        lock.draw(canvas, lockColor, sealColor, open)
    }

    override fun onDetachedFromWindow() {
        animator?.cancel()
        super.onDetachedFromWindow()
    }
}
