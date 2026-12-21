package com.meowpod.media

import android.content.ComponentName
import android.graphics.Bitmap
import android.media.MediaMetadata
import android.media.session.MediaController
import android.media.session.MediaSessionManager
import android.media.session.PlaybackState
import android.os.SystemClock
import android.service.notification.NotificationListenerService
import android.util.Base64
import org.json.JSONObject
import java.io.ByteArrayOutputStream

internal data class Track(
  val source: String, val title: String, val artist: String, val duration: Long,
  val position: Long, val playing: Boolean, val speed: Float, val updated: Long,
  val cover: String?
) {
  fun json(includeCover: Boolean): JSONObject {
    val elapsed = if (playing && updated > 0) (SystemClock.elapsedRealtime() - updated).coerceAtLeast(0) else 0L
    val now = (position + (elapsed * speed).toLong()).coerceIn(0L, if (duration > 0) duration else 86400000L)
    return JSONObject().apply {
      put("source", source)
      put("title", title)
      put("artist", artist)
      put("duration", duration)
      put("position", now)
      put("playing", playing)
      put("speed", speed.toDouble())
      if (includeCover) put("cover", cover ?: JSONObject.NULL)
    }
  }
}

// No notification contents, remote artwork URIs or playback controls are used.
class MediaListener : NotificationListenerService() {
  private val manager by lazy { getSystemService(MEDIA_SESSION_SERVICE) as MediaSessionManager }
  private val component by lazy { ComponentName(this, MediaListener::class.java) }
  private val handler get() = Phone.worker
  private val sessions = mutableMapOf<MediaController, MediaController.Callback>()
  private val changed = MediaSessionManager.OnActiveSessionsChangedListener { refresh() }
  private var lastBitmap: Bitmap? = null
  private var jpeg: String? = null

  override fun onListenerConnected() {
    super.onListenerConnected()
    handler.post {
      Phone.listener?.detach()
      Phone.listener = this
      try {
        manager.addOnActiveSessionsChangedListener(changed, component, handler)
        refresh()
      } catch (_: SecurityException) { detach() }
    }
  }

  override fun onListenerDisconnected() {
    handler.post { detach() }
    super.onListenerDisconnected()
  }

  override fun onDestroy() {
    handler.post { detach() }
    super.onDestroy()
  }

  private fun detach() {
    if (Phone.listener !== this) return
    Phone.listener = null
    runCatching { manager.removeOnActiveSessionsChangedListener(changed) }
    clearSessions()
    lastBitmap = null
    jpeg = null
    Phone.relay.disconnect()
    Phone.publish(null)
  }

  private fun clearSessions() {
    for ((controller, callback) in sessions) runCatching { controller.unregisterCallback(callback) }
    sessions.clear()
  }

  private fun refresh() {
    if (Phone.listener !== this) return
    try {
      clearSessions()
      for (controller in manager.getActiveSessions(component)) {
        val callback = object : MediaController.Callback() {
          override fun onPlaybackStateChanged(state: PlaybackState?) = publishCurrent()
          override fun onMetadataChanged(metadata: MediaMetadata?) = publishCurrent()
          override fun onSessionDestroyed() { handler.post { refresh() } }
        }
        controller.registerCallback(callback, handler)
        sessions[controller] = callback
      }
      publishCurrent()
    } catch (_: SecurityException) { detach() }
  }

  private fun publishCurrent() {
    if (Phone.listener !== this) return
    try {
      if (!Phone.hasAccess(this)) return detach()
      val track = sessions.keys.mapNotNull { c ->
        val state = c.playbackState ?: return@mapNotNull null
        if (state.state !in listOf(PlaybackState.STATE_PLAYING, PlaybackState.STATE_PAUSED,
            PlaybackState.STATE_BUFFERING, PlaybackState.STATE_CONNECTING)) return@mapNotNull null
        Triple(c, state, c.metadata)
      }.sortedByDescending { it.second.state == PlaybackState.STATE_PLAYING }
        .firstNotNullOfOrNull { (c, state, meta) -> meta?.let { readTrack(c, state, it) } }
      if (track == null) { lastBitmap = null; jpeg = null }
      if (Phone.frame.track != track) Phone.publish(track)
    } catch (_: SecurityException) { detach() }
      catch (_: RuntimeException) { Phone.publish(null) }
  }

  private fun readTrack(c: MediaController, state: PlaybackState, m: MediaMetadata): Track? {
    fun text(key: String): String {
      val value = m.getText(key)?.toString()?.trim().orEmpty()
      val count = value.codePointCount(0, value.length).coerceAtMost(256)
      return value.substring(0, value.offsetByCodePoints(0, count))
    }
    val title = text(MediaMetadata.METADATA_KEY_TITLE).ifEmpty { text(MediaMetadata.METADATA_KEY_DISPLAY_TITLE) }
    val artist = text(MediaMetadata.METADATA_KEY_ARTIST).ifEmpty {
      text(MediaMetadata.METADATA_KEY_ALBUM_ARTIST).ifEmpty { text(MediaMetadata.METADATA_KEY_DISPLAY_SUBTITLE) }
    }
    if (title.isBlank() && artist.isBlank()) return null
    val art = m.getBitmap(MediaMetadata.METADATA_KEY_ALBUM_ART)
      ?: m.getBitmap(MediaMetadata.METADATA_KEY_ART) ?: m.getBitmap(MediaMetadata.METADATA_KEY_DISPLAY_ICON)
    if (art !== lastBitmap) {
      lastBitmap = art
      jpeg = art?.let { runCatching { encode(it) }.getOrNull() }
    }
    return Track(c.packageName.take(256), title.ifEmpty { "Unknown track" }, artist,
      m.getLong(MediaMetadata.METADATA_KEY_DURATION).coerceIn(0L, 86400000L),
      state.position.coerceAtLeast(0L), state.state == PlaybackState.STATE_PLAYING,
      state.playbackSpeed.takeIf { it > 0 && it <= 4 } ?: 1f,
      if (state.position >= 0) state.lastPositionUpdateTime else 0L, jpeg)
  }

  private fun encode(bitmap: Bitmap): String? {
    val side = minOf(bitmap.width, bitmap.height)
    val square = Bitmap.createBitmap(bitmap, (bitmap.width-side)/2, (bitmap.height-side)/2, side, side)
    val thumb = Bitmap.createScaledBitmap(square, 160, 160, true)
    val buffer = ByteArrayOutputStream()
    if (!thumb.compress(Bitmap.CompressFormat.JPEG, 85, buffer)) return null
    return Base64.encodeToString(buffer.toByteArray(), Base64.NO_WRAP)
  }
}
