package com.meowpod.media

import android.app.NotificationManager
import android.content.ComponentName
import android.content.Context
import android.content.Intent
import android.os.Build
import android.os.Handler
import android.os.HandlerThread
import android.provider.Settings
import expo.modules.kotlin.modules.Module
import expo.modules.kotlin.modules.ModuleDefinition
import org.json.JSONObject

// Media callbacks, artwork encoding and relay state share one background looper.
internal object Phone {
  val worker = Handler(HandlerThread("MeowPod media").apply { start() }.looper)
  val relay = PhoneRelay(worker)
  @Volatile var listener: MediaListener? = null
  @Volatile var frame = Frame(0, null)
  data class Frame(val revision: Long, val track: Track?)

  fun publish(track: Track?) {
    frame = Frame(frame.revision + 1, track)
    relay.update()
  }

  fun hasAccess(context: Context): Boolean {
    val component = ComponentName(context, MediaListener::class.java)
    return if (Build.VERSION.SDK_INT >= 27) {
      context.getSystemService(NotificationManager::class.java)
        ?.isNotificationListenerAccessGranted(component) == true
    } else {
      Settings.Secure.getString(context.contentResolver, "enabled_notification_listeners")
        ?.split(':')?.any { ComponentName.unflattenFromString(it) == component } == true
    }
  }
}

class MeowMediaModule : Module() {
  private fun context() = requireNotNull(appContext.reactContext).applicationContext

  override fun definition() = ModuleDefinition {
    Name("MeowMedia")

    AsyncFunction("settings") {
      context().startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    AsyncFunction("read") { lastRevision: Double ->
      val allowed = Phone.hasAccess(context())
      val connected = allowed && Phone.listener != null
      val frame = Phone.frame
      val status = when {
        !allowed -> "denied"
        !connected -> "waiting"
        frame.track == null -> "idle"
        else -> "active"
      }
      JSONObject().apply {
        put("access", status)
        put("revision", frame.revision)
        if (connected) {
          put("media", frame.track?.json(lastRevision.toLong() != frame.revision) ?: JSONObject.NULL)
          put("relay", Phone.relay.snapshot)
        }
      }.toString()
    }

    AsyncFunction("connect") { code: String, retry: Boolean ->
      val ctx = context()
      Phone.worker.post {
        if (Phone.listener != null && Phone.hasAccess(ctx)) Phone.relay.connect(code, retry)
      }
      Unit
    }

    AsyncFunction("disconnect") {
      Phone.worker.post { Phone.relay.disconnect() }
      Unit
    }

    AsyncFunction("retry") { enabled: Boolean ->
      Phone.worker.post { Phone.relay.setRetry(enabled) }
      Unit
    }

    AsyncFunction("selectCat") { cat: String ->
      Phone.worker.post { Phone.relay.selectCat(cat) }
      Unit
    }

    AsyncFunction("selectMode") { mode: String ->
      Phone.worker.post { Phone.relay.selectMode(mode) }
      Unit
    }
  }
}
