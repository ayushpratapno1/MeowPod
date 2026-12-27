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

// Only the final reduced frame crosses the native bridge. No file paths or original metadata.
@android.annotation.TargetApi(28)
internal fun decodePhoto(resolver: ContentResolver, uri: Uri): Bitmap {
  require(uri.scheme == "content")
  resolver.openAssetFileDescriptor(uri, "r")?.use {
    require(it.length <= 32L * 1024 * 1024)
  }
  val source = ImageDecoder.createSource(resolver, uri)
  return ImageDecoder.decodeBitmap(source) { decoder, info, _ ->
    require(!info.isAnimated && info.mimeType in listOf("image/jpeg", "image/png"))
    val w = info.size.width
    val h = info.size.height
    require(w.toLong() * h <= 24_000_000)
    decoder.allocator = ImageDecoder.ALLOCATOR_SOFTWARE
    decoder.setTargetSampleSize((maxOf(w, h) + 2047) / 2048)
  }
}

// Same sampled, RGB565-quantized pixels in the editor, review PNG and serial payload.
internal class PhotoRaster {
  val frame = Bitmap.createBitmap(120, 140, Bitmap.Config.ARGB_8888)
  private val canvas = Canvas(frame)
  private val paint = Paint(Paint.FILTER_BITMAP_FLAG)
  private val destination = RectF()
  private val pixels = IntArray(120 * 140)

  fun draw(input: Bitmap, crop: Framing, raw: ByteArray? = null) {
    frame.eraseColor(Color.BLACK)
    destination.set(crop.left, crop.top, crop.right, crop.bottom)
    canvas.drawBitmap(input, null, destination, paint)
    frame.getPixels(pixels, 0, 120, 0, 0, 120, 140)
    for ((i, rgb) in pixels.withIndex()) {
      val r = Color.red(rgb) shr 3
      val g = Color.green(rgb) shr 2
      val b = Color.blue(rgb) shr 3
      val value = (r shl 11) or (g shl 5) or b
      if (raw != null) {
        raw[2*i] = value.toByte()
        raw[2*i+1] = (value shr 8).toByte()
      }
      pixels[i] = Color.rgb(r*255/31, g*255/63, b*255/31)
    }
    frame.setPixels(pixels, 0, 120, 0, 0, 120, 140)
  }
}

internal fun renderPhoto(input: Bitmap, crop: Framing): JSONObject {
  val raster = PhotoRaster()
  val frame = raster.frame
  try {
    val raw = ByteArray(120 * 140 * 2)
    raster.draw(input, crop, raw)
    val png = ByteArrayOutputStream()
    check(frame.compress(Bitmap.CompressFormat.PNG, 100, png))
    return JSONObject().put("pixels", Base64.encodeToString(raw, Base64.NO_WRAP))
      .put("preview", "data:image/png;base64," + Base64.encodeToString(png.toByteArray(), Base64.NO_WRAP))
  } finally {
    frame.recycle()
  }
}
