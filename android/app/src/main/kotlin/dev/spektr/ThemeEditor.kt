package dev.spektr

import androidx.compose.ui.draw.clip
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.Canvas
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.ExperimentalLayoutApi
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import kotlinx.coroutines.delay

/**
 * The theme editor, made for a touch screen: the desktop's editor (settings, theme editor) nudges
 * HSL a key press at a time; here each colour is a chip and three sliders, and the picture behind
 * follows as you drag.
 *
 * A theme is six colours: the ramp's low, mid and high, the accent, and the background and text,
 * which follow from the ramp (palette.derive_bg / derive_fg) until "set background and text"
 * unlocks them. The engine holds the colours ([EngineManager.previewTheme]), so the picture is
 * drawn by the same code as a saved theme; while you edit, it also says which theme yours looks
 * like ([EngineManager.lookAlike]), true black taken into account, because two themes that look
 * the same on the screen are one theme with two names.
 */
@OptIn(ExperimentalLayoutApi::class)
@Composable
fun ThemeEditor(palette: Palette, onClose: () -> Unit) {
    val fg = Color(palette.fg)
    // [low, mid, high, accent, bg, fg] as HSL; bg and fg used only when unlocked.
    val hsl = remember { mutableStateListOf<FloatArray>() }
    var slot by remember { mutableStateOf(1) }
    var unlocked by remember { mutableStateOf(false) }
    var name by remember { mutableStateOf("") }
    var like by remember { mutableStateOf("") }
    var saving by remember { mutableStateOf(false) }
    var version by remember { mutableStateOf(0) }

    LaunchedEffect(Unit) {
        val spec = EngineManager.themeSpec()
        hsl.clear()
        spec.forEach { hsl.add(hexToHsl(it)) }
        name = EngineManager.theme + "-mine"
        version++                            // preview and look-alike at once, not on the first drag
    }
    // Leaving any way but save (cancel, the sheet's ✕, back) puts the theme on screen back.
    var saved by remember { mutableStateOf(false) }
    DisposableEffect(Unit) {
        onDispose { if (!saved) EngineManager.cancelThemeEdit() }
    }
    // Every change previews, a frame or two later so a drag does not queue up previews.
    LaunchedEffect(version) {
        if (hsl.size < 6) return@LaunchedEffect
        delay(40)
        val colours = colours(hsl, unlocked)
        EngineManager.previewTheme(colours)
        like = EngineManager.lookAlike(colours)
    }

    Column(
        Modifier.fillMaxWidth().verticalScroll(rememberScrollState()).padding(horizontal = 20.dp),
        verticalArrangement = Arrangement.spacedBy(14.dp),
    ) {
        if (hsl.size < 6) {
            Text("reading the theme...", color = fg)
            return@Column
        }
        Text(
            "Starts from the theme on screen. Pick a colour, drag its sliders; the picture follows.",
            color = fg.copy(alpha = 0.65f), fontSize = 13.sp,
        )
        // The theme as it stands: low to high, the way the picture climbs it.
        Box(
            Modifier.fillMaxWidth().height(28.dp).clip(RoundedCornerShape(10.dp))
                .background(Brush.horizontalGradient((0..2).map { Color(hslToArgb(hsl[it])) }))
                .border(1.dp, fg.copy(alpha = 0.18f), RoundedCornerShape(10.dp)),
        )
        val labels = if (unlocked) SLOTS else SLOTS.take(4)
        // Which colour the sliders move: one joined control, each choice with its swatch.
        Row(Modifier.horizontalScroll(rememberScrollState())) {
            ChoiceRow(palette) {
                labels.forEachIndexed { i, label ->
                    val c = Color(hslToArgb(hsl[i]))
                    Chip(label, palette, emphasis = i == slot,
                        leading = { Box(Modifier.size(14.dp).background(c, RoundedCornerShape(4.dp))
                            .border(1.dp, fg.copy(alpha = 0.3f), RoundedCornerShape(4.dp))) }) { slot = i }
                }
            }
        }
        val s = slot.coerceIn(0, labels.size - 1)
        val cur = hsl[s]
        GradientSlider("hue", cur[0], hueBrush(), fg) { v -> hsl[s] = floatArrayOf(v, cur[1], cur[2]); version++ }
        GradientSlider("saturation", cur[1], Brush.horizontalGradient(listOf(
            Color(hslToArgb(floatArrayOf(cur[0], 0f, cur[2]))), Color(hslToArgb(floatArrayOf(cur[0], 1f, cur[2]))),
        )), fg) { v -> hsl[s] = floatArrayOf(cur[0], v, cur[2]); version++ }
        GradientSlider("lightness", cur[2], Brush.horizontalGradient(listOf(
            Color.Black, Color(hslToArgb(floatArrayOf(cur[0], cur[1], 0.5f))), Color.White,
        )), fg) { v -> hsl[s] = floatArrayOf(cur[0], cur[1], v); version++ }

        // A switch, not a chip: the background and text either follow the colours or are picked here.
        Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
            Column(Modifier.weight(1f)) {
                Text("own background and text", color = fg, fontSize = 15.sp, fontWeight = FontWeight.Bold)
                Text(if (unlocked) "picked here, as two more colours above" else "they follow the colours",
                    color = fg.copy(alpha = 0.6f), fontSize = 13.sp)
            }
            Toggle(unlocked, palette, "own background and text") {
                unlocked = it
                if (!unlocked && slot > 3) slot = 1
                version++
            }
        }
        if (like.isNotEmpty()) {
            // A note, not a heading: it is advice about the colours, quiet beside them.
            Row(
                Modifier.fillMaxWidth().clip(RoundedCornerShape(12.dp)).background(fg.copy(alpha = 0.06f))
                    .padding(horizontal = 14.dp, vertical = 10.dp),
            ) {
                Text("looks like $like: change a colour to make it its own", color = fg.copy(alpha = 0.8f), fontSize = 13.sp)
            }
        }
        Text("name", color = fg.copy(alpha = 0.7f), fontSize = 13.sp)
        BasicTextField(
            value = name,
            onValueChange = { name = it.take(32) },
            singleLine = true,
            textStyle = TextStyle(color = fg, fontSize = 16.sp),
            cursorBrush = androidx.compose.ui.graphics.SolidColor(fg),
            modifier = Modifier.fillMaxWidth().clip(RoundedCornerShape(14.dp)).background(fg.copy(alpha = 0.05f))
                .border(1.dp, fg.copy(alpha = 0.16f), RoundedCornerShape(14.dp)).padding(horizontal = 14.dp, vertical = 12.dp),
        )
        // Save is the theme's accent, the one strong button; the rest quiet, delete last.
        Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.spacedBy(10.dp, Alignment.End)) {
            if (EngineManager.theme in EngineManager.userThemes) {
                EditorChip("delete ${EngineManager.theme}", false, palette) {
                    saved = true                 // deleting switches theme itself
                    EngineManager.deleteTheme(EngineManager.theme)
                    onClose()
                }
                Box(Modifier.weight(1f))
            }
            EditorChip("cancel", false, palette) { onClose() }
            Chip(if (saving) "saving..." else "save", palette, kind = ChipKind.Accent) {
                if (saving) return@Chip
                saving = true
                saved = true
                EngineManager.saveTheme(name, colours(hsl, unlocked)) { onClose() }
            }
        }
        Box(Modifier.height(24.dp))
    }
}

private val SLOTS = listOf("low", "mid", "high", "accent", "background", "text")

/** The six colours for the engine; background and text empty while they follow the ramp. */
private fun colours(hsl: List<FloatArray>, unlocked: Boolean): List<String> =
    hsl.mapIndexed { i, c -> if (i >= 4 && !unlocked) "" else argbToHex(hslToArgb(c)) }

@Composable
private fun EditorChip(label: String, emphasis: Boolean, palette: Palette, onClick: () -> Unit) {
    Chip(label, palette, emphasis = emphasis, onClick = onClick)
}

/** A slider over a strip of the colours it reaches, so the choice is seen, not read. */
@Composable
private fun GradientSlider(label: String, value: Float, brush: Brush, fg: Color, onChange: (Float) -> Unit) {
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text(label, color = fg.copy(alpha = 0.8f), fontSize = 13.sp)
        Box(contentAlignment = Alignment.Center) {
            Canvas(Modifier.fillMaxWidth().height(14.dp).padding(horizontal = 10.dp)) {
                drawRoundRect(brush, cornerRadius = androidx.compose.ui.geometry.CornerRadius(7.dp.toPx()))
            }
            Slider(
                value = value,
                onValueChange = onChange,
                colors = SliderDefaults.colors(
                    thumbColor = fg,
                    activeTrackColor = Color.Transparent,
                    inactiveTrackColor = Color.Transparent,
                ),
            )
        }
    }
}

private fun hueBrush(): Brush = Brush.horizontalGradient(
    (0..12).map { Color(hslToArgb(floatArrayOf(it / 12f, 1f, 0.5f))) },
)

/** "#rrggbb" to HSL, each 0..1. */
fun hexToHsl(hex: String): FloatArray {
    val c = PyEngine.hexToArgb(hex)
    val out = FloatArray(3)
    androidx.core.graphics.ColorUtils.colorToHSL(c, out)
    return floatArrayOf(out[0] / 360f, out[1], out[2])
}

/** HSL, each 0..1, to an opaque ARGB int. */
fun hslToArgb(c: FloatArray): Int =
    androidx.core.graphics.ColorUtils.HSLToColor(floatArrayOf(c[0].coerceIn(0f, 1f) * 360f, c[1].coerceIn(0f, 1f), c[2].coerceIn(0f, 1f)))

fun argbToHex(c: Int): String = "#%06x".format(c and 0xFFFFFF)
