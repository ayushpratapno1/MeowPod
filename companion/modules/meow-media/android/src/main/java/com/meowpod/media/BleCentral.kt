package com.meowpod.media

import android.Manifest
import android.bluetooth.*
import android.bluetooth.le.*
import android.content.Context
import android.content.pm.PackageManager
import android.os.Build
import android.os.Handler
import android.os.ParcelUuid
import java.util.UUID

// Single-use central. All state, including GATT callback processing, lives on Phone.worker.
internal class BleCentral(
  private val context: Context,
  private val handler: Handler,
  private val status: (String) -> Unit,
  private val opened: () -> Unit,
  private val event: (String) -> Unit,
  private val failed: (String) -> Unit
) {
  private val service = UUID.fromString("3d31ca00-14ba-4c65-93ef-a8b045eda109")
  private val rx = UUID.fromString("3d31ca01-14ba-4c65-93ef-a8b045eda109")
  private val tx = UUID.fromString("3d31ca02-14ba-4c65-93ef-a8b045eda109")
  private val cccd = UUID.fromString("00002902-0000-1000-8000-00805f9b34fb")
  private var scanner: BluetoothLeScanner? = null
  private var found: BluetoothDevice? = null
  private var gatt: BluetoothGatt? = null
  private var writes: BluetoothGattCharacteristic? = null
  private var closed = false
  private var mtu = 23
  private var discovering = false
  private val wire = BleWire(::write, event)
  val busy get() = wire.busy
  private val timeout = Runnable { if (!closed) failed("Bluetooth timed out. Check the Pod and pairing PIN.") }

  private fun guard(action: () -> Unit) {
    if (closed) return
    try {
      action()
    } catch (_: SecurityException) {
      failed("Bluetooth permission is required. Check Android settings.")
    } catch (_: RuntimeException) {
      failed("Bluetooth operation failed. Check pairing and the MeowLink firmware.")
    }
  }

  private fun arm(ms: Long) {
    handler.removeCallbacks(timeout)
    handler.postDelayed(timeout, ms)
  }

  private val scan = object : ScanCallback() {
    override fun onScanFailed(errorCode: Int) {
      handler.post { if (!closed && scanner != null) failed("Bluetooth scan failed. Wait before retrying.") }
    }
    override fun onScanResult(callbackType: Int, result: ScanResult) {
      handler.post {
        if (closed || scanner == null) return@post
        if (found != null && found != result.device) {
          failed("Several Pods found. Leave only your Pod advertising and retry.")
        } else found = result.device
      }
    }
  }

  private val finishScan = Runnable {
    guard {
      scanner?.stopScan(scan)
      scanner = null
      val device = found ?: return@guard failed("No Pod found. Check color_ble firmware and Bluetooth.")
      status("connecting")
      arm(25000)
      gatt = checkNotNull(device.connectGatt(context, false, callbacks, BluetoothDevice.TRANSPORT_LE))
    }
  }

  fun start() = guard {
    val required = if (Build.VERSION.SDK_INT >= 31)
      listOf(Manifest.permission.BLUETOOTH_SCAN, Manifest.permission.BLUETOOTH_CONNECT)
    else listOf(Manifest.permission.ACCESS_FINE_LOCATION)
    if (required.any { context.checkSelfPermission(it) != PackageManager.PERMISSION_GRANTED })
      return@guard failed("Allow Bluetooth scanning before trying again.")
    val adapter = context.getSystemService(BluetoothManager::class.java)?.adapter
    val active = adapter?.bluetoothLeScanner ?: return@guard failed("Turn on Bluetooth to find your Pod.")
    scanner = active
    status("scanning")
    active.startScan(listOf(ScanFilter.Builder().setServiceUuid(ParcelUuid(service)).build()),
      ScanSettings.Builder().setScanMode(ScanSettings.SCAN_MODE_LOW_LATENCY).build(), scan)
    handler.postDelayed(finishScan, 6000)
  }

  fun close() {
    closed = true
    handler.removeCallbacks(timeout)
    handler.removeCallbacks(finishScan)
    runCatching { scanner?.stopScan(scan) }
    scanner = null
    runCatching { gatt?.disconnect() }
    runCatching { gatt?.close() }
    gatt = null
    writes = null
    found = null
  }

  fun request(command: Int, data: ByteArray, done: (String) -> Unit) = guard {
    arm(if (command == 1) 60000 else 10000)
    wire.request(command, data, mtu) {
      handler.removeCallbacks(timeout)
      done(it)
    }
  }

  @Suppress("DEPRECATION")
  private fun write(bytes: ByteArray) {
    val connection = checkNotNull(gatt)
    val characteristic = checkNotNull(writes)
    val type = BluetoothGattCharacteristic.WRITE_TYPE_DEFAULT
    if (Build.VERSION.SDK_INT >= 33) {
      check(connection.writeCharacteristic(characteristic, bytes, type) == BluetoothStatusCodes.SUCCESS)
    } else {
      characteristic.writeType = type
      characteristic.value = bytes
      check(connection.writeCharacteristic(characteristic))
    }
  }

  private fun onWorker(connection: BluetoothGatt, action: () -> Unit) {
    handler.post { if (gatt === connection) guard(action) }
  }

  private fun discover(connection: BluetoothGatt) {
    if (discovering) return
    discovering = true
    check(connection.discoverServices())
  }

  private val callbacks = object : BluetoothGattCallback() {
    override fun onConnectionStateChange(g: BluetoothGatt, code: Int, state: Int) = onWorker(g) {
      if (code != BluetoothGatt.GATT_SUCCESS || state != BluetoothProfile.STATE_CONNECTED)
        return@onWorker failed("Bluetooth disconnected. Reconnect to resume sharing.")
      if (!g.requestMtu(247)) discover(g)
    }

    override fun onMtuChanged(g: BluetoothGatt, size: Int, code: Int) = onWorker(g) {
      if (code == BluetoothGatt.GATT_SUCCESS) mtu = size.coerceIn(23, 517)
      discover(g)
    }

    @Suppress("DEPRECATION")
    override fun onServicesDiscovered(g: BluetoothGatt, code: Int) = onWorker(g) {
      check(code == BluetoothGatt.GATT_SUCCESS)
      val link = checkNotNull(g.getService(service))
      val input = checkNotNull(link.getCharacteristic(rx))
      val output = checkNotNull(link.getCharacteristic(tx))
      check(input.properties and BluetoothGattCharacteristic.PROPERTY_WRITE != 0)
      check(output.properties and BluetoothGattCharacteristic.PROPERTY_INDICATE != 0)
      writes = input
      check(g.setCharacteristicNotification(output, true))
      val descriptor = checkNotNull(output.getDescriptor(cccd))
      val enable = BluetoothGattDescriptor.ENABLE_INDICATION_VALUE
      if (Build.VERSION.SDK_INT >= 33) {
        check(g.writeDescriptor(descriptor, enable) == BluetoothStatusCodes.SUCCESS)
      } else {
        descriptor.value = enable
        check(g.writeDescriptor(descriptor))
      }
    }

    override fun onDescriptorWrite(g: BluetoothGatt, d: BluetoothGattDescriptor, code: Int) = onWorker(g) {
      check(code == BluetoothGatt.GATT_SUCCESS && d.uuid == cccd && d.characteristic.uuid == tx)
      status("pairing")
      opened()
    }

    override fun onCharacteristicWrite(g: BluetoothGatt, c: BluetoothGattCharacteristic, code: Int) = onWorker(g) {
      check(code == BluetoothGatt.GATT_SUCCESS && c.uuid == rx)
      wire.written()
    }

    override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic, value: ByteArray) {
      if (c.uuid == tx) onWorker(g) { wire.receive(value) }
    }

    @Deprecated("Used on Android 12 and earlier")
    @Suppress("DEPRECATION")
    override fun onCharacteristicChanged(g: BluetoothGatt, c: BluetoothGattCharacteristic) {
      if (Build.VERSION.SDK_INT < 33 && c.uuid == tx) {
        val data = c.value?.clone() ?: return
        onWorker(g) { wire.receive(data) }
      }
    }
  }
}
