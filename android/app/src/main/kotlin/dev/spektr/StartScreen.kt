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
import androidx.compose.ui.graphics.drawscope.clipRect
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
import kotlin.math.max
import kotlin.math.min
import kotlin.math.sin

/**
 * The Android start screen: drawn while Python loads, so it cannot ask the engine for anything.
 *
 * Thirty-two bars rise and dance in the last theme's colours, then fall into the word, which wipes
 * in under a scanline with the glow on it; the tagline comes up last. It lasts at least [MIN_S] and
 * holds until the engine is up, then fades into the home screen. A tap skips it once there is a
 * home screen to skip to.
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

    val fade = if (leaving < 0f) 1f else (1f - (t - leaving) / FADE_S).coerceIn(0f, 1f)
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
            val n = 32
            val gap = w * 0.004f
            val bw = (w * 0.72f - gap * (n - 1)) / n
            val x0 = (w - (bw * n + gap * (n - 1))) / 2f
            val floor = h * 0.78f
            // Bars: rise (0..0.5 s), dance (..1.1 s), fall into the word (..1.5 s).
            val rise = ease((t / 0.5f).coerceIn(0f, 1f))
            val fall = ease(((t - 1.05f) / 0.45f).coerceIn(0f, 1f))
            for (k in 0 until n) {
                val u = k / (n - 1f)
                val beat = 0.55f + 0.45f * abs(sin((t * 2.3f + u * 1.7f) * PI.toFloat()))
                val shape = 0.35f + 0.65f * (1f - abs(u - 0.38f) * 1.3f).coerceIn(0f, 1f)
                val wobble = 0.85f + 0.15f * sin(t * 11f + k * 1.3f)
                val level = (shape * beat * wobble * rise * (1f - fall)).coerceIn(0f, 1f)
                val bh = level * h * 0.5f
                val c = colours[min(colours.size - 1, (level * (colours.size - 1)).toInt().coerceAtLeast(0))]
                drawRect(c.copy(alpha = fade), Offset(x0 + k * (bw + gap), floor - bh), Size(bw, bh))
            }
            // The word, wiped in left to right from 1.1 s, a scanline at the wipe's edge.
            val wordSize = min(w * 0.16f, h * 0.30f)
            val word = measurer.measure(
                "spektr",
                TextStyle(fontFamily = bold, fontSize = with(density) { wordSize.toSp() }, color = colours.last()),
            )
            val wx = (w - word.size.width) / 2f
            val wy = h * 0.44f - word.size.height / 2f
            val wipe = ease(((t - 1.1f) / 0.55f).coerceIn(0f, 1f))
            if (wipe > 0f) {
                val edge = wx + word.size.width * wipe
                clipRect(0f, 0f, edge, h) { drawText(word, topLeft = Offset(wx, wy), alpha = fade) }
                if (wipe < 1f) {
                    drawRect(colours.last().copy(alpha = 0.9f * fade), Offset(edge - 3f, wy),
                        Size(6f, word.size.height.toFloat()))
                }
            }
            // The tagline last.
            val line = ((t - 1.6f) / 0.4f).coerceIn(0f, 1f)
            if (line > 0f) {
                val tag = measurer.measure(
                    "system audio, drawn live",
                    TextStyle(fontFamily = plain, fontSize = with(density) { max(14f, wordSize * 0.11f).toSp() },
                        color = colours[colours.size / 2]),
                )
                drawText(tag, topLeft = Offset((w - tag.size.width) / 2f, wy + word.size.height * 1.05f),
                    alpha = line * fade * 0.85f)
            }
        }
    }
}

private const val MIN_S = 2.0f
private const val FADE_S = 0.35f

private fun ease(x: Float): Float = x * x * (3f - 2f * x)
