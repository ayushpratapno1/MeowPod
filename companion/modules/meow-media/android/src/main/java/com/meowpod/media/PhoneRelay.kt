package com.meowpod.media

import android.os.Handler
import android.content.Context
import android.util.Base64
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.WebSocket
import okhttp3.WebSocketListener
import org.json.JSONObject
import java.net.Proxy
import java.security.MessageDigest
import java.security.cert.CertificateException
import java.security.cert.X509Certificate
import java.util.concurrent.TimeUnit
import javax.net.ssl.SSLContext
import javax.net.ssl.X509TrustManager

// Only the paired connection uses this trust store. OkHttp still checks the IP SAN.
private class PinnedGateway(private val fingerprint: String) : X509TrustManager {
  override fun getAcceptedIssuers() = emptyArray<X509Certificate>()
  override fun checkClientTrusted(chain: Array<X509Certificate>, authType: String) {
    throw CertificateException()
  }
  override fun checkServerTrusted(chain: Array<X509Certificate>, authType: String) {
    val cert = chain.firstOrNull() ?: throw CertificateException()
    val digest = MessageDigest.getInstance("SHA-256").digest(cert.encoded)
    if (Base64.encodeToString(digest, Base64.NO_WRAP or Base64.NO_PADDING or Base64.URL_SAFE) != fingerprint)
      throw CertificateException("Gateway certificate changed")
    cert.checkValidity()
  }
}

// All mutable state is confined to the media looper. The UI reads immutable snapshots.
internal class PhoneRelay(private val handler: Handler) {
  private var ble: BleSession? = null
  private var generation = 0

  fun scanBle(context: Context) {
    if (ble != null || phase != "disconnected" || Phone.listener == null || !Phone.hasAccess(context)) return
    disconnect()
    generation = if (generation == Int.MAX_VALUE) 1 else generation + 1
    val session = BleSession(context, handler, generation, { snapshot = it }, { lost(false, it) })
    ble = session
    session.start()
  }

  fun approveBle(id: Int) { ble?.approve(id) }

  private var socket: WebSocket? = null
  private var code: String? = null
  private var retry = false
  private var delay = 1000L
  private var phase = "disconnected"
  private var pending = ""
  private var uploading: JSONObject? = null
  @Volatile var confirmedPhoto: JSONObject? = null
    private set
  private var percent = 0
  private var result = ""
  private var device: JSONObject? = null
  private var confirmedRevision = -1L
  private var serial = 0
  @Volatile var snapshot = JSONObject()
    private set
  private val reconnect = Runnable { open() }
  private val watchdog = Runnable { lost(true) }

  private fun notifyUi(error: String = "") {
    snapshot = JSONObject().apply {
      put("phase", phase)
      put("pending", pending)
      put("percent", percent)
      put("photoId", confirmedPhoto?.optString("id"))
      put("result", result)
      put("error", error)
      put("device", device)
      put("revision", confirmedRevision)
    }
  }

  fun setRetry(value: Boolean) {
    retry = value
    if (!retry && phase == "retrying") disconnect()
  }

  fun disconnect() = lost(false, "")

  private fun lost(transient: Boolean, error: String = "Gateway unavailable. Check Wi-Fi and the laptop.") {
    ble?.close()
    ble = null
    handler.removeCallbacks(reconnect)
    handler.removeCallbacks(watchdog)
    socket?.cancel()
    socket = null
    pending = ""
    result = ""
    uploading = null
    confirmedPhoto = null
    device = null
    confirmedRevision = -1
    if (transient && retry && code != null && Phone.listener != null) {
      phase = "retrying"
      handler.postDelayed(reconnect, delay)
      delay = minOf(delay * 2, 30000L)
    } else {
      phase = "disconnected"
      code = null
    }
    notifyUi(error)
  }

  fun connect(value: String, automatic: Boolean) {
    disconnect()
    code = value.trim()
    retry = automatic
    delay = 1000
    open()
  }

  private fun open() {
    val parts = code?.split('/') ?: return
    try {
      require(parts.size == 3)
      val (ip, fingerprint, token) = parts
      val octets = ip.split('.').map { it.toInt() }
      require(octets.size == 4 && octets.all { it in 0..255 } && ip == octets.joinToString("."))
      require(octets[0] == 10 || (octets[0] == 172 && octets[1] in 16..31) ||
        (octets[0] == 192 && octets[1] == 168))
      require(fingerprint.matches(Regex("[A-Za-z0-9_-]{43}")) && token.matches(Regex("[A-Za-z0-9_-]{32}")))
      val trust = PinnedGateway(fingerprint)
      val ssl = SSLContext.getInstance("TLS").apply { init(null, arrayOf(trust), null) }
      val client = OkHttpClient.Builder().sslSocketFactory(ssl.socketFactory, trust)
        .proxy(Proxy.NO_PROXY).followRedirects(false).followSslRedirects(false)
        .connectTimeout(6, TimeUnit.SECONDS).build()
      phase = "connecting"
      notifyUi()
      handler.postDelayed(watchdog, 12000)
      socket = client.newWebSocket(Request.Builder().url("wss://$ip:8766/").build(),
        object : WebSocketListener() {
          override fun onOpen(webSocket: WebSocket, response: Response) {
            handler.post {
              if (socket === webSocket) webSocket.send(JSONObject().put("type","auth").put("token",token).toString())
            }
          }
          override fun onMessage(webSocket: WebSocket, text: String) {
            handler.post {
              if (socket === webSocket) {
                try { receive(JSONObject(text)) }
                catch (_: Exception) { lost(false, "Unexpected gateway reply.") }
              }
            }
          }
          override fun onClosing(webSocket: WebSocket, code: Int, reason: String) {
            handler.post {
              if (socket === webSocket) {
                if (code == 1008) lost(false, "Pairing rejected. Check the code and other clients.")
                else lost(true)
              }
            }
          }
          override fun onFailure(webSocket: WebSocket, t: Throwable, response: Response?) {
            handler.post {
              if (socket === webSocket) {
                if (t is javax.net.ssl.SSLException) lost(false, "Check the new gateway pairing code.")
                else lost(true)
              }
            }
          }
        })
    } catch (_: Exception) { lost(false, "Paste the full private Wi-Fi pairing code.") }
  }

  fun update() {
    ble?.let { it.pump(); return }
    if (phase != "connected") return
    val frame = Phone.frame
    val data = JSONObject().put("type", "media").put("revision", frame.revision)
      .put("media", frame.track?.json(true) ?: JSONObject.NULL)
    if (socket?.send(data.toString()) != true) lost(true)
  }

  fun selectMode(mode: String) {
    ble?.let { it.select(mode); return }
    if (mode == "cats" || mode == "music") sendCommand("set_view", "mode", mode)
  }

  fun selectCat(cat: String) {
    ble?.let { it.select(cat); return }
    if (device?.optBoolean("canSetCat") == true && cat in listOf("scuba", "banana", "happy"))
      sendCommand("set_cat", "cat", cat)
  }

  fun photo(action: String, frame: JSONObject?) {
    if (action == "cancel" && pending == "upload") {
      if (socket?.send(JSONObject().put("type","cancel_photo").put("id",serial).toString()) != true)
        return lost(true)
      pending = "cancelling"
      notifyUi()
      return
    }
    if (device?.optBoolean("canPhoto") != true || pending.isNotEmpty()) return
    val pixels = frame?.optString("pixels").orEmpty()
    if (action == "upload" && pixels.length == 44800) {
      if (pixels == confirmedPhoto?.optString("pixels")) return
      uploading = frame
      percent = 0
      sendCommand("photo", "pixels", pixels, action)
    } else if (action in listOf("show", "clear") && device?.optBoolean("hasPhoto") == true) {
      sendCommand("photo", "action", action)
    }
  }

  private fun sendCommand(type: String, key: String, value: String, label: String = value) {
    if (phase != "connected" || device?.optBoolean("connected") != true || pending.isNotEmpty()) return
    pending = label
    result = ""
    serial = if (serial == Int.MAX_VALUE) 1 else serial + 1
    if (socket?.send(JSONObject().put("type",type).put(key,value).put("id",serial).toString()) != true)
      return lost(true)
    notifyUi()
  }

  private fun receive(data: JSONObject) {
    handler.removeCallbacks(watchdog)
    handler.postDelayed(watchdog, 15000)
    when (data.getString("type")) {
      "ready" -> {
        require(phase == "connecting" && data.getInt("version") == 1)
        phase = "connected"
        delay = 1000
        update()
      }
      "status" -> {
        val next = data.getJSONObject("device")
        if (device?.optInt("generation") != next.optInt("generation")) {
          pending = ""
          uploading = null
          confirmedPhoto = null
          result = ""
        }
        if (!next.optBoolean("hasPhoto") || !next.optBoolean("connected")) confirmedPhoto = null
        device = next
        confirmedRevision = data.getLong("revision")
      }
      "progress" -> if (pending == "upload" && data.getInt("id") == serial) {
        percent = data.getInt("percent").coerceIn(percent, 100)
      }
      "result" -> if (pending.isNotEmpty() && data.getInt("id") == serial) {
        val ok = data.getBoolean("ok")
        if (pending == "upload" || pending == "cancelling") {
          if (ok) {
            confirmedPhoto = uploading
            device = device?.let { JSONObject(it.toString()).put("hasPhoto", true)
              .put("imageVisible", true).put("mode", JSONObject.NULL) }
          } else if (!data.optBoolean("cancelled")) {
            // An unconfirmed commit may have changed what is visible.
            confirmedPhoto = null
          }
          uploading = null
        } else if (pending == "clear" && ok) {
          confirmedPhoto = null
          device = device?.let { JSONObject(it.toString()).put("hasPhoto", false).put("imageVisible", false) }
        }
        result = when (pending) {
          "upload", "cancelling" -> when {
            ok -> "Photo displayed."
            data.optBoolean("cancelled") -> "Upload cancelled."
            else -> "Photo unconfirmed. Check the Pod before retrying."
          }
          "show" -> if (ok) "Image selected." else "Image unavailable."
          "clear" -> if (ok) "Photo cleared." else "Clear unconfirmed."
          "music", "cats" -> if (ok) "Mode acknowledged by MeowLink." else "View change unconfirmed."
          else -> if (ok) "Cat confirmed." else "Cat selection unconfirmed. Try again."
        }
        pending = ""
      }
      else -> error("Unexpected message")
    }
    notifyUi()
  }
}
