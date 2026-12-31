package com.meowpod.media

import android.content.Context
import android.os.Handler
import org.json.JSONObject

// One outstanding request. While it runs, keep only the latest media revision.
internal class BleSession(
  private val context: Context,
  private val handler: Handler,
  private val session: Int,
  private val publish: (JSONObject) -> Unit,
  private val fail: (String) -> Unit
) {
  private var stage = "scanning"
  private var firmware = ""
  private var revision = -1L
  private var displayRevision = 0L
  private var view = 0
  private var cat = 0
  private val cats = listOf("scuba", "banana", "happy")
  private val modes = listOf("cats", "music")
  private var pending = ""
  private var lastTrack: Triple<String,String,String>? = null
  private var trackId = 0
  private val link = BleCentral(context, handler, ::stageChanged, ::hello, ::event, fail)
  private val heartbeat = Runnable { pump(true) }
  private val consentTimeout = Runnable { fail("Pairing confirmation expired. Scan again.") }

  fun start() = link.start()
  fun close() {
    handler.removeCallbacks(heartbeat)
    handler.removeCallbacks(consentTimeout)
    link.close()
  }

  private fun stageChanged(value: String) {
    stage = value
    report()
  }

  private fun report() {
    val sharing = stage == "sharing"
    publish(JSONObject().apply {
      put("ble", stage)
      put("session", session)
      put("phase", if (sharing) "connected" else "connecting")
      put("pending", pending)
      put("revision", revision)
      if (sharing) put("device", JSONObject().apply {
        put("connected", true)
        put("generation", session)
        put("firmware", firmware)
        put("protocol", "V1")
        put("error", "")
        put("mode", modes.getOrNull(view) ?: JSONObject.NULL)
        put("canSetCat", true)
        put("cat", cats[cat])
        put("displayRevision", displayRevision)
        put("window", 1)
        put("metadataAck", revision >= 0 && lastTrack != null)
        put("artwork", "missing")
        put("displayed", false)
      })
    })
  }

  private fun hello() {
    link.request(1, byteArrayOf()) { hello ->
      require(hello in listOf("V1_RICE_W4", "V1_RICE_W1", "V1_PACK_W4", "V1_PACK_W1"))
      link.request(25, byteArrayOf()) { version ->
        require(version.matches(Regex("FW [A-Za-z0-9.+-]{1,32}")))
        firmware = version.substring(3)
        link.request(17, byteArrayOf()) { state ->
          require(state.startsWith("STATE "))
          display(state)
          stageChanged("confirm")
          handler.postDelayed(consentTimeout, 60000)
          idleTimer()
        }
      }
    }
  }

  private fun display(value: String) {
    val fields = value.split(' ')
    require(fields.size == 5 && fields[4] in listOf("0", "1"))
    displayRevision = fields[1].toLong().also { require(it in 0L..4294967295L) }
    view = fields[2].toInt().also { require(it in 0..2) }
    cat = fields[3].toInt().also { require(it in cats.indices) }
  }

  private fun event(value: String) {
    if (value.startsWith("STATE_CHANGED ")) {
      display(value)
      report()
    } else if (value == "TIMEOUT") fail("Pod timed out. Scan again.")
  }

  fun approve(id: Int) {
    if (stage != "confirm" || id != session) return
    handler.removeCallbacks(consentTimeout)
    stageChanged("sharing")
    pump()
  }

  private fun idleTimer() {
    handler.removeCallbacks(heartbeat)
    handler.postDelayed(heartbeat, 5000)
  }

  fun select(name: String) {
    if (stage != "sharing" || pending.isNotEmpty() || (name !in cats && name !in modes)) return
    pending = name
    report()
    pump()
  }

  fun pump(tick: Boolean = false) {
    if (link.busy || (stage != "sharing" && stage != "confirm")) return
    if (Phone.listener == null || !Phone.hasAccess(context)) return fail("Music access is off.")
    val frame = Phone.frame
    when {
      pending.isNotEmpty() -> {
        val isCat = pending in cats
        val index = (if (isCat) cats else modes).indexOf(pending)
        link.request(if (isCat) 18 else 16, byteArrayOf(index.toByte())) {
          require(it == "DONE")
          pending = ""
          report()
          pump()
        }
      }
      stage == "sharing" && revision != frame.revision -> {
        val track = frame.track
        val key = track?.let { Triple(it.source, it.title, it.artist) }
        if (key != lastTrack) trackId = if (trackId == Int.MAX_VALUE) 1 else trackId + 1
        lastTrack = key
        val nextRevision = frame.revision
        val payload = if (track == null) byteArrayOf() else BleMedia.track(trackId, track.source,
          track.title, track.artist, track.duration, track.json(false).getLong("position"), track.playing)
        link.request(if (track == null) 7 else 2, payload) {
          require(it == if (key == null) "DONE" else "TRACK")
          revision = nextRevision
          report()
          pump()
        }
      }
      tick -> link.request(9, byteArrayOf()) { require(it == "DONE"); pump() }
      else -> idleTimer()
    }
  }
}
