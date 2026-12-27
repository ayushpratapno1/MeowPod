package com.meowpod.media

// Coordinates are in output pixels. Both canvases use this same rectangle.
internal class Framing(private val width: Int, private val height: Int) {
  private val fit = minOf(120f / width, 140f / height)
  private val fill = maxOf(120f / width, 140f / height)
  var presetFill = false
    private set
  var scale = fit
    private set
  var left = (120f - width * fit) / 2
    private set
  var top = (140f - height * fit) / 2
    private set
  val right get() = left + width * scale
  val bottom get() = top + height * scale
  val percent get() = (scale / fit * 100 + .5f).toInt()

  fun copy() = Framing(width, height).also {
    it.presetFill = presetFill
    it.scale = scale
    it.left = left
    it.top = top
  }

  fun reset(useFill: Boolean = presetFill) {
    presetFill = useFill
    scale = if (useFill) fill else fit
    left = (120f - width * scale) / 2
    top = (140f - height * scale) / 2
  }

  private fun bound(position: Float, space: Float) =
    if (space >= 0f) space / 2 else position.coerceIn(space, 0f)

  fun move(oldX: Float, oldY: Float, x: Float, y: Float, zoom: Float) {
    if (!zoom.isFinite() || zoom <= 0f) return
    val next = (scale * zoom).coerceIn(fit, fill * 8)
    val ratio = next / scale
    scale = next
    left = bound(x - (oldX - left) * ratio, 120f - width * scale)
    top = bound(y - (oldY - top) * ratio, 140f - height * scale)
  }
}
