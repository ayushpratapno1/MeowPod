package com.meowpod.media

// Standalone JVM checks, just like FramingTest.kt.
fun main() {
  fun helloMatchesV1AndWaitsForBothCallbacks() {
    val writes = mutableListOf<ByteArray>()
    val events = mutableListOf<String>()
    val wire = BleWire({ writes.add(it) }, { events.add(it) })
    var ack = ""
    wire.request(1, byteArrayOf(), 23) { ack = it }
    check(writes.single().contentEquals(byteArrayOf(77,80,1,1,1,0,0,0,-45,60,66,-1)))
    wire.receive("MP ACK 12 OK STALE\r\nMP EVENT TEST\r\nMP ACK 1 OK V1_".toByteArray())
    wire.receive("RICE_W1\r\n".toByteArray())
    check("" == ack)
    wire.written()
    check("V1_RICE_W1" == ack)
    check(listOf("TEST") == events)
    check(!wire.busy)
  }

  fun singleOutstandingWriteAtEachMtu() {
    for (mtu in listOf(23,64,247,517)) {
      val writes = mutableListOf<ByteArray>()
      val wire = BleWire({ writes.add(it) }, {})
      wire.request(20, ByteArray(520), mtu) {}
      check(runCatching { wire.request(9, byteArrayOf(), mtu) {} }.exceptionOrNull() is IllegalStateException)
      val limit = minOf(mtu-3,512)
      repeat((532+limit-1)/limit) {
        check(it+1 == writes.size)
        check(writes.last().size <= limit)
        wire.written()
      }
      check(532 == writes.sumOf { it.size })
      check(wire.busy)
      wire.receive("MP ACK 1 OK DONE\r\n".toByteArray())
      check(!wire.busy)
    }
  }

  fun rejectOverlongAndFailedReplies() {
    val wire = BleWire({}, {})
    wire.request(9, byteArrayOf(), 23) { error("unexpected completion") }
    wire.written()
    check(runCatching { wire.receive("MP ACK 1 ERR CRC\n".toByteArray()) }.exceptionOrNull() is IllegalArgumentException)
    check(runCatching { wire.receive(ByteArray(288) { 65 }) }.exceptionOrNull() is IllegalArgumentException)
  }

  fun metadataIsBoundedAndPrintable() {
    val data = BleMedia.track(1,"com.spotify.music","é".repeat(300),"A".repeat(100),90000000,0,true)
    check(222 == data.size)
    check(0 == data[18].toInt())
    check(1 == data[19].toInt())
    check(120 == data[20].toInt())
    check(80 == data[21].toInt())
    check(data.drop(22).all { it.toInt() in 32..126 })
  }
  helloMatchesV1AndWaitsForBothCallbacks()
  singleOutstandingWriteAtEachMtu()
  rejectOverlongAndFailedReplies()
  metadataIsBoundedAndPrintable()
}
