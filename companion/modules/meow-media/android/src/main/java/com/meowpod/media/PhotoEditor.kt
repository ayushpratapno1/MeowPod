package com.meowpod.media

import android.app.Activity
import android.app.Dialog
import android.graphics.*
import android.view.Gravity
import android.view.View
import android.view.MotionEvent
import android.widget.*
import kotlin.math.hypot

private const val LAVENDER = 0xffc7baff.toInt()
private const val INK = 0xff181827.toInt()

private class CropView(activity: Activity, val source: Bitmap, val crop: Framing) : View(activity) {
  private val brush = Paint(Paint.FILTER_BITMAP_FLAG)
  private val border = Paint().apply {
    style = Paint.Style.STROKE
    strokeWidth = resources.displayMetrics.density * 2
    color = LAVENDER
  }
  private val frame = RectF()
  private val photo = RectF()
  private var unit = 1f
  private var lastX = 0f
  private var lastY = 0f
  private var span = 0f
  var onScale: () -> Unit = {}

  override fun onSizeChanged(w: Int, h: Int, oldw: Int, oldh: Int) {
    unit = minOf((w - 6) / 120f, (h - 6) / 140f).coerceAtLeast(.01f)
    frame.set(w/2f - 60*unit, h/2f - 70*unit, w/2f + 60*unit, h/2f + 70*unit)
  }

  override fun onDraw(canvas: Canvas) {
    canvas.save()
    canvas.clipRect(frame)
    canvas.drawColor(Color.BLACK)
    canvas.translate(frame.left, frame.top)
    canvas.scale(unit, unit)
    photo.set(crop.left, crop.top, crop.right, crop.bottom)
    canvas.drawBitmap(source, null, photo, brush)
    canvas.restore()
    canvas.drawRect(frame, border)
  }

  override fun onTouchEvent(e: MotionEvent): Boolean {
    if (e.actionMasked == MotionEvent.ACTION_DOWN && !frame.contains(e.x, e.y)) return false
    if (e.actionMasked == MotionEvent.ACTION_CANCEL || e.actionMasked == MotionEvent.ACTION_UP) return true
    // Re-anchor on every pointer transition to avoid jumps after lifting either finger.
    val skip = if (e.actionMasked == MotionEvent.ACTION_POINTER_UP) e.actionIndex else -1
    val a = if (skip == 0) 1 else 0
    val b = if (skip == a + 1) a + 2 else a + 1
    val dx = if (b < e.pointerCount) e.getX(b) - e.getX(a) else 0f
    val dy = if (b < e.pointerCount) e.getY(b) - e.getY(a) else 0f
    val x = (e.getX(a) + dx/2 - frame.left) / unit
    val y = (e.getY(a) + dy/2 - frame.top) / unit
    val distance = hypot(dx, dy)
    if (e.actionMasked == MotionEvent.ACTION_MOVE) {
      crop.move(lastX, lastY, x, y, if (span > 2 && distance > 2) distance/span else 1f)
      invalidate()
      onScale()
    }
    lastX = x
    lastY = y
    span = distance
    return true
  }
}

internal fun editPhoto(activity: Activity, source: Bitmap, crop: Framing, done: (Boolean) -> Unit) {
  val dialog = Dialog(activity, android.R.style.Theme_Material_NoActionBar)
  val pad = (16 * activity.resources.displayMetrics.density).toInt()
  val panel = LinearLayout(activity).apply {
    orientation = LinearLayout.VERTICAL
    setPadding(pad, pad, pad, pad)
    setBackgroundColor(INK)
  }
  fun label(size: Float, color: Int) = TextView(activity).apply {
    textSize = size
    gravity = Gravity.CENTER
    setTextColor(color)
    panel.addView(this, -1, -2)
  }
  val heading = label(20f, Color.WHITE)
  label(14f, LAVENDER).text = "Pinch to zoom · Drag to position"
  val view = CropView(activity, source, crop)
  panel.addView(view, LinearLayout.LayoutParams(-1, 0, 1f))
  fun row() = LinearLayout(activity).also { panel.addView(it, -1, -2) }
  fun LinearLayout.action(title: String, click: () -> Unit): Button {
    val button = Button(activity).apply {
      text = title
      isAllCaps = false
      setOnClickListener { click() }
    }
    addView(button, LinearLayout.LayoutParams(0, -2, 1f))
    return button
  }
  val presets = row()
  fun refresh() {
    heading.text = "Frame photo · ${crop.percent}%"
    view.invalidate()
    for (i in 0..1) {
      val selected = (i == 1) == crop.presetFill
      (presets.getChildAt(i) as Button).apply {
        isSelected = selected
        setTextColor(if (selected) LAVENDER else Color.WHITE)
      }
    }
  }
  presets.action("Fit") { crop.reset(false); refresh() }
  presets.action("Fill") { crop.reset(true); refresh() }
  presets.action("Reset") { crop.reset(); refresh() }
  var accepted = false
  val actions = row()
  actions.action("Cancel") { dialog.cancel() }
  actions.action("Use frame") { accepted = true; dialog.dismiss() }.apply {
    setBackgroundColor(LAVENDER)
    setTextColor(INK)
  }
  view.onScale = { heading.text = "Frame photo · ${crop.percent}%" }
  refresh()
  panel.setOnApplyWindowInsetsListener { v, insets ->
    v.setPadding(pad, pad + insets.systemWindowInsetTop, pad, pad + insets.systemWindowInsetBottom)
    insets
  }
  dialog.setContentView(panel)
  dialog.setOnDismissListener { done(accepted) }
  dialog.show()
}
