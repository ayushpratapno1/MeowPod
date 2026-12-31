package com.meowpod.media

import java.nio.ByteBuffer
import java.nio.ByteOrder
import java.text.Normalizer
import java.util.zip.CRC32

// Pure JVM MeowLink V1. A write callback and an application ACK can arrive in either order.
internal class BleWire(
  private val write: (ByteArray) -> Unit,
  private val event: (String) -> Unit
) {
  private var seq = 0
  private var packet = ByteArray(0)
  private var offset = 0
  private var limit = 20
  private var writing = false
  private var reply: String? = null
  private var complete: ((String) -> Unit)? = null
  private val line = StringBuilder(288)
  val busy get() = complete != null

  fun request(cmd: Int, payload: ByteArray, mtu: Int, done: (String) -> Unit) {
    check(!busy)
    require(payload.size <= 520 && cmd in 1..25)
    seq = (seq + 1) and 65535
    val buffer = ByteBuffer.allocate(12 + payload.size).order(ByteOrder.LITTLE_ENDIAN)
    buffer.put(77).put(80).put(1).put(cmd.toByte()).putShort(seq.toShort())
      .putShort(payload.size.toShort()).put(payload)
    val crc = CRC32().apply { update(buffer.array(), 2, payload.size + 6) }
    packet = buffer.putInt(crc.value.toInt()).array()
    limit = (mtu - 3).coerceIn(20, 512)
    offset = 0
    complete = done
    pump()
  }

  fun written() {
    check(writing)
    writing = false
    pump()
  }

  private fun pump() {
    if (writing) return
    if (offset < packet.size) {
      val start = offset
      offset = minOf(start + limit, packet.size)
      writing = true
      write(packet.copyOfRange(start, offset))
      return
    }
    val result = reply ?: return
    val callback = checkNotNull(complete)
    reply = null
    complete = null
    packet = ByteArray(0)
    callback(result)
  }

  fun receive(bytes: ByteArray) {
    for (b in bytes) {
      val char = b.toInt().toChar()
      if (char != '\n') {
        require(line.length < 287 && (char == '\r' || char in ' '..'~'))
        line.append(char)
        continue
      }
      val value = line.toString().removeSuffix("\r")
      line.setLength(0)
      if (value.startsWith("MP EVENT ")) {
        event(value.substring(9))
        continue
      }
      val parts = value.split(' ', limit = 5)
      require(parts.size == 5 && parts[0] == "MP" && parts[1] == "ACK")
      if (!busy || parts[2] != seq.toString()) continue
      require(offset == packet.size && reply == null && parts[3] == "OK")
      reply = parts[4]
      pump()
    }
  }
}

internal object BleMedia {
  private fun ascii(value: String, limit: Int) = Normalizer.normalize(value, Normalizer.Form.NFKD)
    .filter { it in ' '..'~' }.trim().take(limit).toByteArray(Charsets.US_ASCII)

  fun track(id: Int, source: String, title: String, artist: String, duration: Long,
            position: Long, playing: Boolean): ByteArray {
    val name = ascii(title, 120).ifEmptyBytes()
    val by = ascii(artist, 80)
    val player = when (source) {
      "com.spotify.music", "com.spotify.lite" -> 0
      "com.google.android.youtube", "com.google.android.apps.youtube.music" -> 1
      "com.apple.android.music" -> 2
      else -> 3
    }
    return ByteBuffer.allocate(22 + name.size + by.size).order(ByteOrder.LITTLE_ENDIAN)
      .putInt(id).putInt(0).putInt(duration.coerceIn(0L, 86400000L).toInt())
      .putInt(position.coerceIn(0L, 86400000L).toInt()).putShort(0x39e7)
      .put(player.toByte()).put(if (playing) 1.toByte() else 0.toByte())
      .put(name.size.toByte()).put(by.size.toByte()).put(name).put(by).array()
  }

  private fun ByteArray.ifEmptyBytes() = if (isEmpty()) "Unknown".toByteArray() else this
}
