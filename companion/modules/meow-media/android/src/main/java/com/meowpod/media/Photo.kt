package com.meowpod.media

import android.content.ContentResolver
import android.graphics.Bitmap
import android.graphics.Canvas
import android.graphics.Color
import android.graphics.ImageDecoder
import android.graphics.Paint
import android.graphics.RectF
import android.net.Uri
import android.util.Base64
import org.json.JSONObject
import java.io.ByteArrayOutputStream

// Only the reduced frames cross the native bridge. No file paths or original metadata.
@android.annotation.TargetApi(28)
internal fun preparePhoto(resolver: ContentResolver, uri: Uri): String {
  require(uri.scheme == "content")
  resolver.openAssetFileDescriptor(uri, "r")?.use {
    require(it.length <= 32L * 1024 * 1024)
  }
  val source = ImageDecoder.createSource(resolver, uri)
  val input = ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
    require(!info.isAnimated && info.mimeType in listOf("image/jpeg", "image/png"))
    val w = info.size.width
    val h = info.size.height
    require(w.toLong() * h <= 24_000_000)
    decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
    decoder.setTargetSampleSize(maxOf(1, minOf(w / 240, h / 280), maxOf(w, h) / 2048))
  }
  return try {
    JSONObject().put("fit", renderPhoto(input, false)).put("fill", renderPhoto(input, true)).toString()
  } finally {
    input.recycle()
  }
}

private fun renderPhoto(input: Bitmap, fill: Boolean): JSONObject {
  val x = 120f / input.width
  val y = 140f / input.height
  val scale = if (fill) maxOf(x, y) else minOf(x, y)
  val left = (120 - scale * input.width) / 2
  val top = (140 - scale * input.height) / 2
  val frame = Bitmap.createBitmap(120, 140, Bitmap.Config.ARGB_8888)
  try {
    frame.eraseColor(Color.BLACK)
    Canvas(frame).drawBitmap(input, null, RectF(left, top, 120-left, 140-top), Paint(Paint.FILTER_BITMAP_FLAG))
    val pixels = IntArray(120 * 140)
    frame.getPixels(pixels, 0, 120, 0, 0, 120, 140)
    val raw = ByteArray(pixels.size * 2)
    for ((i, rgb) in pixels.withIndex()) {
      val r = Color.red(rgb) shr 3
      val g = Color.green(rgb) shr 2
      val b = Color.blue(rgb) shr 3
      val value = (r shl 11) or (g shl 5) or b
      raw[2*i] = value.toByte()
      raw[2*i+1] = (value shr 8).toByte()
      pixels[i] = Color.rgb(r*255/31, g*255/63, b*255/31)
    }
    frame.setPixels(pixels, 0, 120, 0, 0, 120, 140)
    val png = ByteArrayOutputStream()
    check(frame.compress(Bitmap.CompressFormat.PNG, 100, png))
    return JSONObject().put("pixels", Base64.encodeToString(raw, Base64.NO_WRAP))
      .put("preview", "data:image/png;base64," + Base64.encodeToString(png.toByteArray(), Base64.NO_WRAP))
  } finally {
    frame.recycle()
  }
}
