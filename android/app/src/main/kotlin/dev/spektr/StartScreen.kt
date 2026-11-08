package dev.spektr

import android.os.Build
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.runtime.withFrameNanos
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.BlurEffect
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.graphics.drawscope.withTransform
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.drawText
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.rememberTextMeasurer
import kotlin.math.PI
import kotlin.math.abs
import kotlin.math.cos
import kotlin.math.exp
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/**
 * The Android start screen: drawn while Python loads, so it cannot ask the engine for anything.
 *
 * A show in about two seconds, every step timed in seconds, so it plays the same at 60 and 120 Hz:
 *
 * - **Power on** (0 to 0.3 s): a beam opens across the middle from the centre out, CRT style.
 * - **The bars** (0.15 to 1.1 s): thirty-two bars rise off the beam, with a dim reflection under it,
 *   and dance. Three kicks ([KICKS]) jump them, throw sparks off their tops and punch the whole
 *   picture in a little.
 * - **The word** (from 1.05 s): the bars rush to the middle and go, and "spektr" lands a letter at a
 *   time with an overshoot, its colour split in two and coming together as it lands; a ring runs out
 *   from it.
 * - **The tagline** types itself in with a cursor.
 *
 * It lasts at least [MIN_S] and holds until the engine is up; while it waits, a small equaliser under
 * the tagline keeps dancing so it never looks stuck. Then the word zooms through and the screen fades
 * into home. A tap skips it once there is a home screen to skip to.
 */
@Composable
fun StartScreen(ramp: IntArray, bg: Int, ready: Boolean, onDone: () -> Unit) {
    var t by remember { mutableFloatStateOf(0f) }
    var leaving by remember { mutableStateOf(-1f) }
    // The loop below starts once and runs for the whole intro; read through this, or it keeps the
    // `ready` of the first composition (always false: Python takes seconds) and never leaves.
    val isReady by rememberUpdatedState(ready)
    val density = LocalDensity.current
    val measurer = rememberTextMeasurer()
    val bold = remember { FontFamily(Font(R.font.dejavu_sans_bold)) }
    val plain = remember { FontFamily(Font(R.font.dejavu_sans)) }
    val sharp = rememberGraphicsLayer()
    val halo = rememberGraphicsLayer()
    val colours = remember(ramp) {
        if (ramp.isEmpty()) listOf(Color(0xFFFF2E63), Color(0xFFFF9A3C)) else ramp.map { Color(it) }
    }
    // The sparks each kick throws: which bar, which way, how fast. Seeded: the same show every time.
    val sparks = remember {
        val rnd = java.util.Random(65)
        Array(KICKS.size * SPARKS) {
            floatArrayOf(rnd.nextFloat(), (rnd.nextFloat() - 0.5f) * 0.9f, 0.55f + rnd.nextFloat() * 0.75f,
                0.5f + rnd.nextFloat() * 0.5f)
        }
    }

    LaunchedEffect(Unit) {
        val t0 = withFrameNanos { it }
        while (true) {
            val now = withFrameNanos { it }
            t = (now - t0) / 1e9f
            if (leaving < 0f && isReady && t >= MIN_S) leaving = t
            if (leaving >= 0f && t - leaving >= FADE_S) {
                onDone()
                return@LaunchedEffect
            }
        }
    }

    val out = if (leaving < 0f) 0f else ((t - leaving) / FADE_S).coerceIn(0f, 1f)
    val fade = 1f - ease(out)
    val quiet = remember { MutableInteractionSource() }
    Box(
        Modifier.fillMaxSize().clickable(interactionSource = quiet, indication = null) {
            if (ready && leaving < 0f) leaving = t
        }
    ) {
        Canvas(
            Modifier.fillMaxSize().drawWithContent {
                if (Build.VERSION.SDK_INT < 31) {
                    drawContent()
                    return@drawWithContent
                }
                sharp.record { this@drawWithContent.drawContent() }
                drawLayer(sharp)
                val r = with(density) { 10f * this.density }
                halo.renderEffect = BlurEffect(r, r, TileMode.Decal)
                halo.blendMode = BlendMode.Screen
                halo.alpha = 0.75f
                halo.record { drawLayer(sharp) }
                drawLayer(halo)
            }
        ) {
            drawRect(Color(bg))
            val w = size.width
            val h = size.height
            val cx = w / 2f
            val mid = h * 0.5f
            // The theme's colours along its bright part: the bottom third of a ramp is near the
            // background (black on most themes) and would draw nothing.
            fun tone(x: Float): Color {
                val lo = (colours.size - 1) * 0.3f
                val i = (lo + x.coerceIn(0f, 1f) * (colours.size - 1 - lo)).toInt()
                return colours[i.coerceIn(0, colours.size - 1)]
            }
            val hot = tone(1f)

            // The kicks: each one an envelope that jumps to 1 and falls off in a tenth of a second.
            var kick = 0f
            for (k in KICKS) if (t >= k) kick += exp(-(t - k) / 0.11f)
            kick = kick.coerceAtMost(1.2f)
            val punch = 1f + 0.03f * kick + 0.12f * ease(out)

            withTransform({ scale(punch, punch, Offset(cx, h * 0.46f)) }) {
                // Power on: a beam opens from the centre, bright, then settles to a thin line under the bars.
                val open = ease((t / 0.28f).coerceIn(0f, 1f))
                val settle = ((t - 0.28f) / 0.5f).coerceIn(0f, 1f)
                val gone = ease(((t - 1.05f) / 0.35f).coerceIn(0f, 1f))
                if (open > 0f && gone < 1f) {
                    val half = w * 0.40f * open
                    val thick = (h * 0.012f) * (1f - 0.7f * settle) + 2f
                    val a = (0.95f - 0.55f * settle + 0.3f * kick).coerceIn(0f, 1f) * (1f - gone) * fade
                    drawRect(hot.copy(alpha = a), Offset(cx - half, mid - thick / 2f), Size(half * 2f, thick))
                }

                // The bars, off the beam, with a dim reflection under it.
                val n = 32
                val gap = w * 0.004f
                val bw = (w * 0.72f - gap * (n - 1)) / n
                val x0 = (w - (bw * n + gap * (n - 1))) / 2f
                val rise = ease(((t - 0.12f) / 0.4f).coerceIn(0f, 1f))
                val rush = ((t - 1.05f) / 0.32f).coerceIn(0f, 1f)
                val pull = rush * rush * rush
                if (rise > 0f && rush < 1f) {
                    for (k in 0 until n) {
                        val u = k / (n - 1f)
                        val beat = 0.5f + 0.5f * abs(sin((t * 2.6f + u * 1.9f) * PI.toFloat()))
                        val shape = 0.35f + 0.65f * (1f - abs(u - 0.4f) * 1.3f).coerceIn(0f, 1f)
                        val wobble = 0.85f + 0.15f * sin(t * 13f + k * 1.3f)
                        val jump = 1f + 0.55f * kick * (0.6f + 0.4f * sin(k * 2.1f))
                        val level = (shape * beat * wobble * rise * jump * (1f - pull)).coerceIn(0f, 1f)
                        val bh = level * h * 0.36f
                        val x = x0 + k * (bw + gap)
                        val xs = x + (cx - bw / 2f - x) * pull
                        // Up the ramp with height, and across it from left to right, drifting.
                        val c = tone(0.2f + 0.55f * level + 0.25f * (0.5f + 0.5f * sin(u * 5f - t * 3f)))
                        drawRect(c.copy(alpha = fade), Offset(xs, mid - bh), Size(bw, bh))
                        drawRect(c.copy(alpha = 0.22f * fade), Offset(xs, mid + 3f), Size(bw, bh * 0.45f))
                    }
                }

                // Sparks: each kick throws some off the bar tops; they arc and fade in about 0.7 s.
                for ((ki, k) in KICKS.withIndex()) {
                    val age = t - k
                    if (age < 0f || age > 0.75f) continue
                    val life = 1f - age / 0.75f
                    for (s in 0 until SPARKS) {
                        val p = sparks[ki * SPARKS + s]
                        val sx = x0 + p[0] * (w * 0.72f)
                        val sy = mid - h * 0.18f * p[3]
                        val vx = p[1] * w * 0.35f
                        val vy = -p[2] * h * 0.55f
                        val px = sx + vx * age
                        val py = sy + vy * age + 0.5f * h * 1.6f * age * age
                        val r = (2.2f + 2.5f * p[3]) * life * density.density
                        drawCircle(tone(0.45f + 0.55f * p[3]).copy(alpha = life * fade), r, Offset(px, py))
                    }
                }

                // The word: a letter at a time, each dropping in with an overshoot, its colour split
                // in two (cool to one side, hot to the other) closing as it lands.
                val word = "spektr"
                val wordSize = min(w * 0.16f, h * 0.30f)
                val style = TextStyle(fontFamily = bold, fontSize = with(density) { wordSize.toSp() })
                val whole = measurer.measure(word, style)
                val wx = (w - whole.size.width) / 2f
                val wy = h * 0.44f - whole.size.height / 2f
                val breathe = if (leaving < 0f && t > MIN_S) 0.06f * sin((t - MIN_S) * 2.4f) else 0f
                for (i in word.indices) {
                    val start = 1.2f + i * 0.065f
                    val p = ((t - start) / 0.42f).coerceIn(0f, 1f)
                    if (p <= 0f) continue
                    val land = back(p)
                    val ch = measurer.measure(word.substring(i, i + 1), style)
                    val lx = wx + (if (i == 0) 0f else measurer.measure(word.substring(0, i), style).size.width.toFloat())
                    val drop = (1f - land) * wordSize * 0.55f
                    val split = (1f - ease(p)) * wordSize * 0.09f
                    val a = min(1f, p * 3f) * fade
                    val sc = 0.6f + 0.4f * land + breathe
                    withTransform({
                        scale(sc, sc, Offset(lx + ch.size.width / 2f, wy + ch.size.height * 0.6f))
                    }) {
                        if (split > 0.5f) {
                            drawText(ch, color = tone(0.15f), topLeft = Offset(lx - split, wy - drop), alpha = 0.7f * a)
                            drawText(ch, color = tone(0.6f), topLeft = Offset(lx + split, wy - drop), alpha = 0.7f * a)
                        }
                        // A light runs along the word through the theme's colours, round and round.
                        val glint = 0.5f + 0.5f * sin(t * 3.2f - i * 0.9f)
                        drawText(ch, color = tone(0.62f + 0.38f * glint), topLeft = Offset(lx, wy - drop), alpha = a)
                    }
                }

                // A ring runs out from the word as the last letter lands.
                val ring = ((t - 1.62f) / 0.7f).coerceIn(0f, 1f)
                if (ring > 0f && ring < 1f) {
                    val rr = whole.size.width * (0.35f + 0.9f * ease(ring))
                    drawCircle(tone(0.8f).copy(alpha = 0.55f * (1f - ring) * fade), rr, Offset(cx, h * 0.44f),
                        style = Stroke(width = (1f - ring) * 6f * density.density + 1f))
                }

                // The tagline types itself in, a cursor at its end.
                val tagText = "system audio, drawn live"
                val typed = (((t - 1.75f) / 0.6f).coerceIn(0f, 1f) * tagText.length).toInt()
                val tagStyle = TextStyle(fontFamily = plain, fontSize = with(density) { max(14f, wordSize * 0.11f).toSp() })
                val full = measurer.measure(tagText, tagStyle)
                val tx = (w - full.size.width) / 2f
                val ty = wy + whole.size.height * 1.05f
                if (typed > 0) {
                    val tag = measurer.measure(tagText.substring(0, typed), tagStyle)
                    drawText(tag, color = tone(0.55f), topLeft = Offset(tx, ty), alpha = 0.85f * fade)
                    val blink = typed < tagText.length || ((t * 2.2f).toInt() % 2 == 0)
                    if (blink && leaving < 0f) {
                        drawRect(hot.copy(alpha = 0.85f * fade), Offset(tx + tag.size.width + 4f, ty + full.size.height * 0.15f),
                            Size(full.size.height * 0.45f, full.size.height * 0.75f))
                    }
                }

                // Still loading after the show: a small equaliser keeps dancing under the tagline.
                if (t > MIN_S) {
                    val on = ease(((t - MIN_S) / 0.4f).coerceIn(0f, 1f)) * fade
                    val m = 12
                    val ew = full.size.height * 0.32f
                    val eg = ew * 0.6f
                    val ex = cx - (m * ew + (m - 1) * eg) / 2f
                    val ey = ty + full.size.height * 2.4f
                    for (k in 0 until m) {
                        val lv = 0.25f + 0.75f * abs(sin(t * 3.1f + k * 0.7f) * cos(t * 1.7f + k * 0.31f))
                        val eh = lv * full.size.height * 1.2f
                        drawRect(tone(lv).copy(alpha = 0.7f * on),
                            Offset(ex + k * (ew + eg), ey - eh), Size(ew, eh))
                    }
                }
            }
        }
    }
}

private const val MIN_S = 2.2f
private const val FADE_S = 0.45f

/** When the bars jump and throw sparks, in seconds from the start. */
private val KICKS = floatArrayOf(0.42f, 0.74f, 0.98f)
private const val SPARKS = 18

private fun ease(x: Float): Float = x * x * (3f - 2f * x)

/** Ease out with an overshoot: goes a touch past 1 and settles back. */
private fun back(x: Float): Float {
    val c = 1.9f
    val y = x - 1f
    return 1f + (c + 1f) * y * y * y + c * y * y
}
