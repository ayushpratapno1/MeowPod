package com.meowpod.media

import org.junit.Assert.*
import org.junit.Test

class BleWireTest {
  @Test fun helloMatchesV1AndWaitsForBothCallbacks() {
    val writes = mutableListOf<ByteArray>()
    val events = mutableListOf<String>()
    val wire = BleWire({ writes.add(it) }, { events.add(it) })
    var ack = ""
    wire.request(1, byteArrayOf(), 23) { ack = it }
    assertArrayEquals(byteArrayOf(77,80,1,1,1,0,0,0,-45,60,66,-1), writes.single())
    wire.receive("MP ACK 12 OK STALE\r\nMP EVENT TEST\r\nMP ACK 1 OK V1_".toByteArray())
    wire.receive("RICE_W1\r\n".toByteArray())
    assertEquals("", ack)
    wire.written()
    assertEquals("V1_RICE_W1", ack)
    assertEquals(listOf("TEST"), events)
    assertFalse(wire.busy)
  }

  @Test fun singleOutstandingWriteAtEachMtu() {
    for (mtu in listOf(23,64,247,517)) {
      val writes = mutableListOf<ByteArray>()
      val wire = BleWire({ writes.add(it) }, {})
      wire.request(20, ByteArray(520), mtu) {}
      assertThrows(IllegalStateException::class.java) { wire.request(9, byteArrayOf(), mtu) {} }
      val limit = minOf(mtu-3,512)
      repeat((532+limit-1)/limit) {
        assertEquals(it+1,writes.size)
        assertTrue(writes.last().size <= limit)
        wire.written()
      }
      assertEquals(532,writes.sumOf { it.size })
      assertTrue(wire.busy)
      wire.receive("MP ACK 1 OK DONE\r\n".toByteArray())
      assertFalse(wire.busy)
    }
  }

  @Test fun rejectOverlongAndFailedReplies() {
    val wire = BleWire({}, {})
    wire.request(9, byteArrayOf(), 23) { fail("unexpected completion") }
    wire.written()
    assertThrows(IllegalArgumentException::class.java) { wire.receive("MP ACK 1 ERR CRC\n".toByteArray()) }
    assertThrows(IllegalArgumentException::class.java) { wire.receive(ByteArray(288) { 65 }) }
  }

  @Test fun metadataIsBoundedAndPrintable() {
    val data = BleMedia.track(1,"com.spotify.music","é".repeat(300),"A".repeat(100),90000000,0,true)
    assertEquals(222,data.size)
    assertEquals(0,data[18].toInt())
    assertEquals(1,data[19].toInt())
    assertEquals(120,data[20].toInt())
    assertEquals(80,data[21].toInt())
    assertTrue(data.drop(22).all { it.toInt() in 32..126 })
  }
}
