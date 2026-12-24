package com.meowpod.media

import android.app.Activity
import expo.modules.kotlin.Promise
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
  private var picker: Promise? = null
  private val pickerCode = 5281
  private fun context() = requireNotNull(appContext.reactContext).applicationContext

  override fun definition() = ModuleDefinition {
    Name("MeowMedia")

    AsyncFunction("pickPhoto") { promise: Promise ->
      val activity = requireNotNull(appContext.currentActivity)
      activity.runOnUiThread {
        if (picker != null || Build.VERSION.SDK_INT < 28) {
          promise.reject("PICKER", "Photo picker unavailable", null)
        } else {
          picker = promise
          try {
            val intent = Intent(Intent.ACTION_GET_CONTENT).apply {
              type = "image/*"
              addCategory(Intent.CATEGORY_OPENABLE)
              putExtra(Intent.EXTRA_MIME_TYPES, arrayOf("image/jpeg", "image/png"))
            }
            activity.startActivityForResult(intent, pickerCode)
          } catch (_: Exception) {
            picker = null
            promise.reject("PICKER", "Cannot open gallery", null)
          }
        }
      }
    }

    OnActivityResult { activity, result ->
      if (result.requestCode == pickerCode) {
        val promise = picker
        picker = null
        val uri = result.data?.data
        if (result.resultCode != Activity.RESULT_OK || uri == null || Build.VERSION.SDK_INT < 28) {
          promise?.resolve()
        } else if (promise != null) {
          val resolver = activity.applicationContext.contentResolver
          kotlin.concurrent.thread(name = "MeowPod photo") {
            try {
              promise.resolve(preparePhoto(resolver, uri))
            } catch (_: Exception) {
              promise.reject("PHOTO", "Cannot read image", null)
            } catch (_: OutOfMemoryError) {
              promise.reject("PHOTO", "Image too large", null)
            }
          }
        }
      }
    }

    AsyncFunction("photo") { action: String, pixels: String ->
      Phone.worker.post { Phone.relay.photo(action, pixels) }
      Unit
    }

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
