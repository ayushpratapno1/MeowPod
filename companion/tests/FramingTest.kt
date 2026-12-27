package com.meowpod.media

import kotlin.math.abs

// Run with Framing.kt on a plain Kotlin/JVM compiler, without an Android device.
fun main() {
  fun near(a: Float, b: Float) = check(abs(a - b) < .002f) { "$a != $b" }
  val f = Framing(240, 140)
  near(f.top, 35f)
  near(f.left, 0f)
  f.move(60f,70f,60f,70f,2f)
  near(f.left, -60f)
  val saved = f.copy()
  f.move(30f, 40f, 35f, 45f, 2f)
  near((35f-f.left)/f.scale, 90f)
  near((45f-f.top)/f.scale, 40f)
  near(saved.left, -60f)
  f.reset()
  near(f.left, 0f)
  near(f.top, 35f)
  near(f.scale, .5f)
  for ((w,h) in listOf(120 to 140, 800 to 500, 500 to 800, 1 to 2048, 2048 to 1)) {
    val crop = Framing(w,h)
    val start = crop.copy()
    crop.move(60f,70f,60f,70f,100000f)
    val max = crop.scale
    crop.move(0f,0f,1e7f,1e7f,2f)
    near(crop.scale,max)
    near(crop.left,0f)
    near(crop.top,0f)
    crop.move(0f,0f,-1e7f,-1e7f,1f)
    near(crop.right,120f)
    near(crop.bottom,140f)
    crop.move(0f,0f,1e7f,1e7f,.00000001f)
    near(crop.left,start.left)
    near(crop.top,start.top)
    near(crop.scale,start.scale)
  }
  println("Framing checks passed")
}
