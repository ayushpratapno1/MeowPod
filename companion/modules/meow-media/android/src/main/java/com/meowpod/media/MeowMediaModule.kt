package com.meowpod.media

import android.app.Activity
import com.google.mlkit.vision.barcode.common.Barcode
import com.google.mlkit.vision.codescanner.GmsBarcodeScannerOptions
import com.google.mlkit.vision.codescanner.GmsBarcodeScanning
import android.graphics.Bitmap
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
  private data class Selection(val source: Bitmap, val crop: Framing, val id: String, val output: JSONObject)
  @Volatile private var selection: Selection? = null

  private fun framePhoto(activity: Activity, source: Bitmap, crop: Framing, promise: Promise) {
    activity.runOnUiThread {
      if (activity.isFinishing || activity.isDestroyed) {
        promise.resolve()
      } else try {
        editPhoto(activity, source, crop) { accepted ->
          if (!accepted) {
            promise.resolve()
          } else {
            kotlin.concurrent.thread(name = "MeowPod frame") {
              try {
                val id = java.util.UUID.randomUUID().toString()
                val result = renderPhoto(source, crop).put("id", id)
                selection = Selection(source, crop, id, result)
                promise.resolve(result.toString())
              } catch (_: Exception) {
                promise.reject("PHOTO", "Cannot render photo", null)
              }
            }
          }
        }
      } catch (_: Exception) {
        promise.reject("PHOTO", "Cannot open photo editor", null)
      }
    }
  }

  private var picker: Promise? = null
  private val pickerCode = 5281
  private fun context() = requireNotNull(appContext.reactContext).applicationContext

  private val versionLabel by lazy {
    val ctx = context()
    val pkg = ctx.packageManager.getPackageInfo(ctx.packageName, 0)
    val build = if (Build.VERSION.SDK_INT >= 28) pkg.longVersionCode else pkg.versionCode.toLong()
    "${pkg.versionName} · $build"
  }

  override fun definition() = ModuleDefinition {
    Name("MeowMedia")

    AsyncFunction("scanBle") {
      val ctx = context()
      Phone.worker.post { Phone.relay.scanBle(ctx) }
      Unit
    }

    AsyncFunction("approveBle") { session: Int ->
      Phone.worker.post { Phone.relay.approveBle(session) }
      Unit
    }

    AsyncFunction("scanPairing") { promise: Promise ->
      val activity = requireNotNull(appContext.currentActivity)
      activity.runOnUiThread {
        try {
          val options = GmsBarcodeScannerOptions.Builder().setBarcodeFormats(Barcode.FORMAT_QR_CODE).build()
          GmsBarcodeScanning.getClient(activity, options).startScan()
            .addOnSuccessListener { code -> promise.resolve(code.rawValue.orEmpty()) }
            .addOnCanceledListener { promise.resolve() }
            .addOnFailureListener { promise.reject("SCAN", "Scanner unavailable", null) }
        } catch (_: Exception) {
          promise.reject("SCAN", "Scanner unavailable", null)
        }
      }
    }

    AsyncFunction("adjustPhoto") { id: String, promise: Promise ->
      val current = requireNotNull(selection)
      require(current.id == id)
      framePhoto(requireNotNull(appContext.currentActivity), current.source, current.crop.copy(), promise)
    }

    Function("discardPhoto") { id: String ->
      if (selection?.id == id) selection = null
      Unit
    }

    OnDestroy { selection = null }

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
              val source = decodePhoto(resolver, uri)
              framePhoto(activity, source, Framing(source.width, source.height), promise)
            } catch (_: Exception) {
              promise.reject("PHOTO", "Cannot read image", null)
            } catch (_: OutOfMemoryError) {
              promise.reject("PHOTO", "Image too large", null)
            }
          }
        }
      }
    }

    AsyncFunction("photo") { action: String, id: String ->
      val output = if (action == "upload") requireNotNull(selection?.takeIf { it.id == id }).output else null
      Phone.worker.post { Phone.relay.photo(action, output) }
      Unit
    }

    AsyncFunction("settings") {
      context().startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS)
        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK))
    }

    AsyncFunction("read") { lastRevision: Double, lastPhoto: String ->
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
        put("appVersion", versionLabel)
        put("access", status)
        put("revision", frame.revision)
        if (connected) {
          put("media", frame.track?.json(lastRevision.toLong() != frame.revision) ?: JSONObject.NULL)
          val state = Phone.relay.snapshot
          put("relay", state)
          val photo = Phone.relay.confirmedPhoto
          if (photo != null && photo.optString("id") != lastPhoto &&
              photo.optString("id") == state.optString("photoId")) put("photo", photo)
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
