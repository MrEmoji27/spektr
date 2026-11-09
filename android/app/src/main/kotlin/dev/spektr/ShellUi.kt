package dev.spektr

import androidx.compose.ui.text.drawText
import kotlin.math.pow
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.graphics.asComposeRenderEffect
import androidx.compose.runtime.remember
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.foundation.text.BasicTextField
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.offset
import androidx.compose.animation.animateColorAsState
import androidx.compose.animation.core.animateDpAsState
import androidx.compose.ui.layout.positionInParent
import androidx.compose.ui.layout.onGloballyPositioned
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.animation.core.FastOutSlowInEasing
import androidx.compose.animation.core.RepeatMode
import androidx.compose.animation.core.animateFloat
import androidx.compose.animation.core.infiniteRepeatable
import androidx.compose.animation.core.rememberInfiniteTransition
import androidx.compose.animation.core.tween
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.BlurredEdgeTreatment
import androidx.compose.ui.draw.blur
import androidx.compose.ui.draw.clip
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.layout.layout
import androidx.compose.ui.unit.Constraints
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.runtime.getValue
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.graphics.Brush
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.SolidColor
import androidx.compose.ui.graphics.StrokeCap
import androidx.compose.ui.graphics.StrokeJoin
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.graphics.vector.PathParser
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp

/**
 * The shell's own look, one place (2026-11-08, mockup D: "same look, polished" + "cinematic").
 *
 * Chips stay text chips, in the theme's own colours, but grow a little: 44 dp tall (a thumb),
 * 12 dp corners, a faint fill, an icon beside the word. The controls live in one floating bar at
 * the bottom of the screen, not across the top: a thumb reaches the bottom, and the picture keeps
 * its head. Panels float in from the right with the same corners and the same chips inside.
 */

/** How a chip reads: plain, filled (on, chosen, the main action), or the accent (stop, start). */
enum class ChipKind { Plain, Filled, Accent }

/** Stroke icons on a 24-unit square, drawn in the chip's text colour. */
object ShellIcons {
    private fun stroke(vararg paths: String): ImageVector {
        val b = ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
        for (d in paths) {
            b.addPath(
                PathParser().parsePathString(d).toNodes(),
                fill = null, stroke = SolidColor(Color.Black), strokeLineWidth = 2f,
                strokeLineCap = StrokeCap.Round, strokeLineJoin = StrokeJoin.Round,
            )
        }
        return b.build()
    }

    private fun filled(d: String): ImageVector =
        ImageVector.Builder(defaultWidth = 24.dp, defaultHeight = 24.dp, viewportWidth = 24f, viewportHeight = 24f)
            .addPath(PathParser().parsePathString(d).toNodes(), fill = SolidColor(Color.Black))
            .build()

    val Prev = stroke("M15 18l-6-6 6-6")
    val Next = stroke("M9 6l6 6-6 6")
    val Down = stroke("M6 9l6 6 6-6")
    val Shuffle = stroke("M16 3h5v5", "M4 20L21 3", "M21 16v5h-5", "M15 15l6 6", "M4 4l5 5")
    val Smooth = stroke("M3 12c3-6 6-6 9 0s6 6 9 0")
    val Settings = stroke(
        "M4 6h3", "M11 6h9", "M4 12h9", "M17 12h3", "M4 18h2", "M10 18h10",
        "M7 6a2 2 0 1 0 4 0a2 2 0 1 0 -4 0", "M13 12a2 2 0 1 0 4 0a2 2 0 1 0 -4 0",
        "M6 18a2 2 0 1 0 4 0a2 2 0 1 0 -4 0",
    )
    val Close = stroke("M18 6L6 18", "M6 6l12 12")
    val Search = stroke("M11 4a7 7 0 1 0 0 14a7 7 0 1 0 0-14z", "M20 20l-4.2-4.2")
    val Plus = stroke("M12 5v14", "M5 12h14")
    val New = stroke("M12 3v4", "M12 17v4", "M3 12h4", "M17 12h4", "M6 6l2.5 2.5", "M15.5 15.5L18 18",
        "M6 18l2.5-2.5", "M15.5 8.5L18 6")
    val Font = stroke("M3 19l5-14 5 14", "M5 14h6", "M17.5 10a2.5 2.5 0 1 0 0 5a2.5 2.5 0 1 0 0-5", "M20 10v9")
    val Note = stroke("M9 18V5l12-2v13", "M3 18a3 3 0 1 0 6 0a3 3 0 1 0 -6 0", "M15 16a3 3 0 1 0 6 0a3 3 0 1 0 -6 0")
    val Check = stroke("M5 12l5 5L20 7")
    val Stop = filled("M7 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z")
    val Play = filled("M8 5v14l11-7z")
}

/** The theme's accent: the top of its ramp. */
fun Palette.accent(): Color = Color(ramp.lastOrNull() ?: fg)

/** An on/off switch: a pill with a knob that slides across, filled when on. */
@Composable
fun Toggle(on: Boolean, palette: Palette, description: String, onChange: (Boolean) -> Unit) {
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val x by animateDpAsState(if (on) 24.dp else 3.dp, tween(180), label = "knob")
    val track by animateColorAsState(if (on) fg else fg.copy(alpha = 0.12f), tween(180), label = "track")
    val knob by animateColorAsState(if (on) bg else fg.copy(alpha = 0.75f), tween(180), label = "knob colour")
    Box(
        Modifier.size(width = 52.dp, height = 31.dp).clip(RoundedCornerShape(16.dp)).background(track)
            .border(1.dp, fg.copy(alpha = if (on) 1f else 0.22f), RoundedCornerShape(16.dp))
            .clickable { onChange(!on) }
            .semantics { contentDescription = "$description: " + if (on) "on" else "off" },
    ) {
        Box(Modifier.offset(x = x, y = 3.dp).size(25.dp).clip(RoundedCornerShape(13.dp)).background(knob))
    }
}

/** Inside a [ChoiceRow]: chips drop their own box and sit as segments of the row's. */
val LocalChoiceGroup = staticCompositionLocalOf { false }

/** Inside the [ControlBar]: plain chips drop their box too, so the bar is one surface, not boxes in a box. */
val LocalInBar = staticCompositionLocalOf { false }

/** Where each panel heading sits in its scrolling list, by title: the settings tabs jump there. */
val LocalAnchors = staticCompositionLocalOf<MutableMap<String, Int>?> { null }

/**
 * Several choices as one control: a single rounded box, the picked one filled, the rest quiet. The
 * chips inside are ordinary [Chip]s; they read [LocalChoiceGroup] and drop their own borders.
 */
@Composable
fun ChoiceRow(palette: Palette, content: @Composable () -> Unit) {
    val fg = Color(palette.fg)
    val shape = RoundedCornerShape(14.dp)
    Row(
        Modifier.clip(shape).background(fg.copy(alpha = 0.05f), shape)
            .border(1.dp, fg.copy(alpha = 0.16f), shape).padding(3.dp),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        CompositionLocalProvider(LocalChoiceGroup provides true) { content() }
    }
}

/**
 * One control. [label] may be empty for an icon alone (then [description] names it for TalkBack).
 * [emphasis] is the old two-state call and maps to [ChipKind.Filled].
 */
@Composable
fun Chip(
    label: String,
    palette: Palette,
    emphasis: Boolean = false,
    icon: ImageVector? = null,
    leading: (@Composable () -> Unit)? = null,
    kind: ChipKind = if (emphasis) ChipKind.Filled else ChipKind.Plain,
    description: String? = null,
    modifier: Modifier = Modifier,
    onClick: () -> Unit,
) {
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val grouped = LocalChoiceGroup.current
    val inBar = LocalInBar.current
    val shape = RoundedCornerShape(if (grouped) 11.dp else if (inBar) 14.dp else 12.dp)
    val (fill, edge, ink) = when {
        grouped && kind == ChipKind.Plain -> Triple(Color.Transparent, Color.Transparent, fg.copy(alpha = 0.8f))
        inBar && kind == ChipKind.Plain -> Triple(Color.Transparent, Color.Transparent, fg)
        kind == ChipKind.Plain -> Triple(fg.copy(alpha = 0.06f), fg.copy(alpha = 0.22f), fg)
        kind == ChipKind.Filled -> Triple(fg, fg, bg)
        else -> Triple(palette.accent(), palette.accent(), bg)
    }
    Row(
        modifier
            .defaultMinSize(minWidth = 44.dp, minHeight = if (grouped) 40.dp else 44.dp)
            .clip(shape)
            .background(fill, shape)
            .border(1.dp, edge, shape)
            .clickable(onClick = onClick)
            .then(if (description != null) Modifier.semantics { contentDescription = description } else Modifier)
            .padding(horizontal = if (label.isEmpty()) 11.dp else 14.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(8.dp, Alignment.CenterHorizontally),
    ) {
        if (icon != null) Icon(icon, contentDescription = null, tint = ink, modifier = Modifier.size(18.dp))
        leading?.invoke()
        if (label.isNotEmpty()) {
            Text(
                label, color = ink, fontSize = 15.sp, maxLines = 1, overflow = TextOverflow.Ellipsis,
                fontWeight = if (kind == ChipKind.Plain) FontWeight.Medium else FontWeight.Bold,
            )
        }
    }
}

/** A small swatch of the theme's ramp, for the theme chip. */
@Composable
fun ThemeDot(palette: Palette) {
    val r = palette.ramp
    val colors = if (r.size >= 2) listOf(Color(r[r.size / 4]), Color(r[r.size / 2]), Color(r.last())) else listOf(Color(palette.fg), Color(palette.fg))
    Box(Modifier.size(14.dp).clip(RoundedCornerShape(7.dp)).background(Brush.horizontalGradient(colors)))
}

/** ‹ mode › with the family under the name: one chip, arrows inside it. */
@Composable
fun ModeStepper(palette: Palette, mode: String, family: String, compact: Boolean, onPrev: () -> Unit,
                onOpen: () -> Unit, onNext: () -> Unit) {
    val fg = Color(palette.fg)
    val shape = RoundedCornerShape(12.dp)
    val inBar = LocalInBar.current
    Row(
        Modifier.height(44.dp).clip(shape).background(fg.copy(alpha = if (inBar) 0.07f else 0.06f), shape)
            .then(if (inBar) Modifier else Modifier.border(1.dp, fg.copy(alpha = 0.22f), shape)),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Box(Modifier.size(44.dp).clickable(onClick = onPrev).semantics { contentDescription = "previous mode" },
            contentAlignment = Alignment.Center) {
            Icon(ShellIcons.Prev, null, tint = fg, modifier = Modifier.size(18.dp))
        }
        Column(
            Modifier.width(if (compact) 104.dp else 136.dp).clickable(onClick = onOpen)
                .semantics { contentDescription = "modes: $mode" },
            horizontalAlignment = Alignment.CenterHorizontally,
        ) {
            Text(mode, color = fg, fontSize = 15.sp, fontWeight = FontWeight.Bold, maxLines = 1,
                overflow = TextOverflow.Ellipsis)
            if (family.isNotEmpty() && !family.equals(mode, ignoreCase = true)) {
                Text(family, color = fg.copy(alpha = 0.6f), fontSize = 11.sp, maxLines = 1)
            }
        }
        Box(Modifier.size(44.dp).clickable(onClick = onNext).semantics { contentDescription = "next mode" },
            contentAlignment = Alignment.Center) {
            Icon(ShellIcons.Next, null, tint = fg, modifier = Modifier.size(18.dp))
        }
    }
}

/** The floating glass bar the controls sit in, at the bottom of the screen. */
@Composable
fun ControlBar(palette: Palette, modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val fg = Color(palette.fg)
    // The deck: "flat" is one surface with bare controls on it; "boxed" gives each control its own box.
    val boxed = EngineManager.deck == "boxed"
    val shape = RoundedCornerShape(if (boxed) 20.dp else 26.dp)
    Row(
        modifier
            .shadow(18.dp, shape, clip = false)
            .clip(shape)
            .background(Color(palette.bg).copy(alpha = if (boxed) 0.78f else 0.82f), shape)
            .border(1.dp, fg.copy(alpha = if (boxed) 0.18f else 0.14f), shape)
            .then(if (boxed) Modifier.padding(10.dp) else Modifier.padding(horizontal = 8.dp, vertical = 7.dp)),
        horizontalArrangement = Arrangement.spacedBy(if (boxed) 8.dp else 2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) { CompositionLocalProvider(LocalInBar provides !boxed) { content() } }
}

/** The thin rule between groups in the bar. */
@Composable
fun BarDivider(palette: Palette) {
    Box(Modifier.padding(horizontal = 6.dp).width(1.dp).height(24.dp).background(Color(palette.fg).copy(alpha = 0.14f)))
}

/** A group heading in a panel: small, spaced, quiet. */
@Composable
fun PanelHeading(title: String, palette: Palette, count: Int? = null) {
    val fg = Color(palette.fg)
    val anchors = LocalAnchors.current
    Row(Modifier.fillMaxWidth()
        .then(if (anchors != null) Modifier.onGloballyPositioned { anchors[title] = it.positionInParent().y.toInt() } else Modifier)
        .padding(start = 20.dp, end = 20.dp, top = 22.dp, bottom = 6.dp),
        verticalAlignment = Alignment.CenterVertically) {
        Text(title.uppercase(), color = fg.copy(alpha = 0.7f), fontSize = 12.sp, fontWeight = FontWeight.Bold,
            letterSpacing = 1.2.sp)
        if (count != null) Text("  $count", color = fg.copy(alpha = 0.4f), fontSize = 12.sp)
    }
}

/**
 * The home screen's "spektr": the theme's own ramp across the letters, from its middle up to its
 * accent, so the word changes with the theme like everything else; and a glow behind it, two
 * blurred copies of the word, breathing in and out every few seconds. Blur needs Android 12;
 * older phones get the word without the glow.
 */
/** "spektr" in the song's language, and the font for it (a file in the script fonts, or the system's). */
val HERO_NAMES: Map<String, Pair<String, String?>> = mapOf(
    "ja" to ("スペクトル" to "DelaGothicOne-Regular.ttf"),
    "zh" to ("光谱" to "MaShanZheng-Regular.ttf"),
    "ko" to ("스펙트르" to "BlackHanSans-Regular.ttf"),
    "hi" to ("स्पेक्ट्र" to "RozhaOne-Regular.ttf"),
    "bn" to ("স্পেক্ট্র" to "BalooDa2-Regular.ttf"),
    "pa" to ("ਸਪੈਕਟਰ" to "BalooPaaji2-Regular.ttf"),
    "gu" to ("સ્પેક્ટ્ર" to "BalooBhai2-Regular.ttf"),
    "ta" to ("ஸ்பெக்ட்ர்" to "MuktaMalar-Bold.ttf"),
    "te" to ("స్పెక్ట్ర్" to "Ramabhadra-Regular.ttf"),
    "kn" to ("ಸ್ಪೆಕ್ಟ್ರ್" to "BalooTamma2-Regular.ttf"),
    "ml" to ("സ്പെക്ട്ര്" to "Manjari-Bold.ttf"),
    "th" to ("สเปกตร์" to "Prompt-Bold.ttf"),
    "ar" to ("سبكتر" to "Cairo-Regular.ttf"),
    "ru" to ("спектр" to "RussoOne-Regular.ttf"),
    "el" to ("σπέκτρ" to "Comfortaa-Regular.ttf"),
)

/** The name now, and its font family: the song's language when [EngineManager.heroLocal] says so. */
@Composable
fun heroName(): Pair<String, FontFamily> {
    val context = androidx.compose.ui.platform.LocalContext.current
    val lang = EngineManager.songLanguage
    val local = EngineManager.heroLocal && lang in HERO_NAMES
    return androidx.compose.runtime.remember(local, lang) {
        val named = if (local) HERO_NAMES[lang] else null
        if (named == null) {
            "spektr" to FontFamily(Font(R.font.dejavu_sans_bold))
        } else {
            val file = named.second
            val face = if (file != null) EngineManager.typefaceFor(context, "asset:$file", android.graphics.Typeface.BOLD)
            else android.graphics.Typeface.create(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD)
            named.first to FontFamily(androidx.compose.ui.text.font.Typeface(face))
        }
    }
}

@Composable
fun HeroWordmark(palette: Palette, size: Float = 56f) {
    val r = palette.ramp
    val colors = if (r.size >= 3) listOf(Color(r[r.size * 3 / 5]), Color(r[r.size * 17 / 20]), Color(r.last()))
    else listOf(Color(palette.fg), Color(palette.fg))
    val brush = Brush.linearGradient(colors)
    val breath by rememberInfiniteTransition(label = "hero").animateFloat(
        initialValue = 0.35f, targetValue = 0.9f,
        animationSpec = infiniteRepeatable(tween(2600, easing = FastOutSlowInEasing), RepeatMode.Reverse),
        label = "glow",
    )
    // A tap swaps the name between spektr and the song's language, when the song has one.
    val tap = Modifier.clickable(
        interactionSource = androidx.compose.runtime.remember { androidx.compose.foundation.interaction.MutableInteractionSource() },
        indication = null,
    ) { if (EngineManager.songLanguage in HERO_NAMES) EngineManager.heroLocal = !EngineManager.heroLocal }

    // The morph: the old name comes apart into its letters, and each flies on an arc, over or under
    // the others, to a slot of the new name, turning into that slot's letter on the way. The letters
    // leave one after another; a liquid blur (blur, then a hard alpha cut) peaks mid-flight.
    val target = heroName()
    var shown by remember { mutableStateOf(target) }
    var leaving by remember { mutableStateOf<Pair<String, FontFamily>?>(null) }
    val t = remember { androidx.compose.animation.core.Animatable(1f) }
    LaunchedEffect(target.first) {
        if (target.first == shown.first) {
            shown = target
            return@LaunchedEffect
        }
        leaving = shown
        shown = target
        t.snapTo(0f)
        t.animateTo(1f, tween(HERO_MORPH_MS, easing = androidx.compose.animation.core.LinearEasing))
        leaving = null
    }
    // The lava's clock, read only while drawing: the letters redraw, nothing recomposes.
    var time by remember { androidx.compose.runtime.mutableFloatStateOf(0f) }
    LaunchedEffect(Unit) {
        val start = androidx.compose.runtime.withFrameNanos { it }
        while (true) androidx.compose.runtime.withFrameNanos { time = (it - start) / 1e9f }
    }
    val measurer = androidx.compose.ui.text.rememberTextMeasurer(cacheSize = 48)
    fun style(f: FontFamily) = TextStyle(fontFamily = f, fontSize = size.sp)
    val now = remember(shown.first, shown.second, size) { HeroWord.of(measurer, shown.first, style(shown.second)) }
    val was = remember(leaving, size) { leaving?.let { HeroWord.of(measurer, it.first, style(it.second)) } }
    val pieces = remember(was, now) {
        if (was == null) IntArray(0) else heroShuffle(maxOf(was.glyphs.size, now.glyphs.size), (leaving?.first + shown.first).hashCode())
    }
    val lava = remember(palette) { lavaColours(palette) }
    val density = androidx.compose.ui.platform.LocalDensity.current
    val padPx = with(density) { HERO_PAD.toPx() }
    val meltPx = with(density) { 4.dp.toPx() }
    val wPx = maxOf(now.full.size.width, was?.full?.size?.width ?: 0) + 2 * padPx
    val hPx = maxOf(now.full.size.height, was?.full?.size?.height ?: 0) + 2 * padPx
    val wDp = with(density) { wPx.toDp() }
    val hDp = with(density) { hPx.toDp() }

    val ink: androidx.compose.ui.graphics.drawscope.DrawScope.() -> Unit = {
        val w = drawContext.size.width
        val h = drawContext.size.height
        val canvas = drawContext.canvas
        canvas.saveLayer(androidx.compose.ui.geometry.Rect(0f, 0f, w, h), androidx.compose.ui.graphics.Paint())
        val p = t.value
        val old = was
        if (old == null || p >= 1f || pieces.isEmpty()) {
            drawText(now.full, brush = brush,
                topLeft = androidx.compose.ui.geometry.Offset((w - now.full.size.width) / 2f, (h - now.full.size.height) / 2f))
        } else {
            val oLeft = (w - old.full.size.width) / 2f
            val oBase = (h - old.full.size.height) / 2f + old.full.firstBaseline
            val nLeft = (w - now.full.size.width) / 2f
            val nBase = (h - now.full.size.height) / 2f + now.full.firstBaseline
            val k = pieces.size
            for (i in 0 until k) {
                val oi = i % old.glyphs.size
                val ni = pieces[i] % now.glyphs.size
                val delay = HERO_STAGGER * i / maxOf(1, k - 1)
                val q = ((p - delay) / (1f - HERO_STAGGER)).coerceIn(0f, 1f)
                val e = q * q * (3f - 2f * q)
                val x = oLeft + old.xs[oi] + (nLeft + now.xs[ni] - oLeft - old.xs[oi]) * e
                // Every other letter over the top, the rest a shallow dip under: room above the
                // name, the line "made by zemo" just below it.
                val lift = kotlin.math.sin(Math.PI.toFloat() * e) * (h - 2 * padPx) * (if (i % 2 == 0) -0.5f else 0.12f)
                val base = oBase + (nBase - oBase) * e + lift
                val turn = ((q - 0.3f) / 0.4f).coerceIn(0f, 1f)
                val fade = turn * turn * (3f - 2f * turn)
                val og = old.glyphs[oi]
                val ng = now.glyphs[ni]
                if (fade < 1f) drawText(og, brush = brush, alpha = 1f - fade,
                    topLeft = androidx.compose.ui.geometry.Offset(x, base - og.firstBaseline))
                if (fade > 0f) drawText(ng, brush = brush, alpha = fade,
                    topLeft = androidx.compose.ui.geometry.Offset(x, base - ng.firstBaseline))
            }
        }
        // The lava, on the letters only: soft blobs of the theme's colours drift through the strokes.
        val ww = w - 2 * padPx
        val wh = h - 2 * padPx
        for ((i, b) in LAVA.withIndex()) {
            val c = lava[i % lava.size]
            val o = androidx.compose.ui.geometry.Offset(
                w / 2f + ww * 0.5f * kotlin.math.sin(time * b[0] + b[3]),
                h / 2f + wh * 0.45f * kotlin.math.sin(time * b[1] + b[3] * 1.7f),
            )
            val rad = wh * (0.55f + 0.2f * kotlin.math.sin(time * b[2] + b[3] * 0.6f))
            drawCircle(
                Brush.radialGradient(listOf(c.copy(alpha = 0.9f), c.copy(alpha = 0f)), o, rad),
                rad, o, blendMode = androidx.compose.ui.graphics.BlendMode.SrcAtop,
            )
        }
        canvas.restore()
    }

    // The name's slot eases from the old name's size to the new one's: snapped, the line below
    // jumped when a taller script left. The drawing itself is bigger and spills out centred.
    val slot = Modifier.layout { measurable, _ ->
        val placeable = measurable.measure(Constraints())
        val p = t.value
        val e = p * p * (3f - 2f * p)
        val from = was?.full?.size
        val to = now.full.size
        val sw = if (from != null && p < 1f) (from.width + (to.width - from.width) * e).toInt() else to.width
        val sh = if (from != null && p < 1f) (from.height + (to.height - from.height) * e).toInt() else to.height
        layout(sw, sh) { placeable.place((sw - placeable.width) / 2, (sh - placeable.height) / 2) }
    }
    Box(slot.then(tap), contentAlignment = Alignment.Center) {
        // The bloom: the same lit letters, blurred a little and breathing; the glow is the letters'.
        androidx.compose.foundation.Canvas(
            Modifier.size(wDp, hDp)
                .graphicsLayer { alpha = 0.25f + 0.6f * breath }
                .blur(7.dp, BlurredEdgeTreatment.Unbounded),
            onDraw = ink,
        )
        androidx.compose.foundation.Canvas(
            Modifier.size(wDp, hDp).graphicsLayer {
                val p = t.value
                renderEffect = if (was != null && p < 1f) heroGoo(kotlin.math.sin(Math.PI.toFloat() * p) * meltPx) else null
            },
            onDraw = ink,
        )
    }
}

/** How long the name takes to turn into the other, and how much of it the letters' start times spread. */
private const val HERO_MORPH_MS = 1500
private const val HERO_STAGGER = 0.35f

/** Room around the name for its bloom and its letters' arcs. */
private val HERO_PAD = 28.dp

/**
 * A name cut into its letters (grapheme clusters, so a kana with its mark stays whole), each laid
 * out alone, and where each sits in the whole name's layout. Drawn whole when still.
 */
private class HeroWord(
    val full: androidx.compose.ui.text.TextLayoutResult,
    val glyphs: List<androidx.compose.ui.text.TextLayoutResult>,
    val xs: FloatArray,
) {
    companion object {
        fun of(m: androidx.compose.ui.text.TextMeasurer, text: String, style: TextStyle): HeroWord {
            val full = m.measure(text, style)
            val cut = java.text.BreakIterator.getCharacterInstance()
            cut.setText(text)
            val glyphs = mutableListOf<androidx.compose.ui.text.TextLayoutResult>()
            val xs = mutableListOf<Float>()
            var s = cut.first()
            var e = cut.next()
            while (e != java.text.BreakIterator.DONE) {
                val g = text.substring(s, e)
                if (g.isNotBlank()) {
                    glyphs.add(m.measure(g, style))
                    xs.add(full.getBoundingBox(s).left)
                }
                s = e
                e = cut.next()
            }
            if (glyphs.isEmpty()) {
                glyphs.add(full)
                xs.add(0f)
            }
            return HeroWord(full, glyphs, xs.toFloatArray())
        }
    }
}

/** Where each of [n] letters goes: a shuffle, never all staying put, the same for the same pair. */
private fun heroShuffle(n: Int, seed: Int): IntArray {
    val order = IntArray(n) { it }
    if (n < 2) return order
    val rnd = java.util.Random(seed.toLong())
    for (i in n - 1 downTo 1) {
        val j = rnd.nextInt(i + 1)
        val tmp = order[i]; order[i] = order[j]; order[j] = tmp
    }
    if (order.withIndex().all { (i, v) -> i == v }) return IntArray(n) { (it + 1) % n }
    return order
}

/** Alpha cut hard about 40%: blur under it becomes liquid edges (the "gooey" trick). */
@androidx.annotation.RequiresApi(31)
private fun gooRenderEffect(): android.graphics.RenderEffect =
    android.graphics.RenderEffect.createColorFilterEffect(android.graphics.ColorMatrixColorFilter(floatArrayOf(
        1f, 0f, 0f, 0f, 0f,
        0f, 1f, 0f, 0f, 0f,
        0f, 0f, 1f, 0f, 0f,
        0f, 0f, 0f, 18f, -7f * 255f,
    )))

/** The liquid blur at [radius] px, or nothing where the system cannot (before Android 12). */
private fun heroGoo(radius: Float): androidx.compose.ui.graphics.RenderEffect? {
    if (android.os.Build.VERSION.SDK_INT < 31) return null
    val r = radius.coerceAtLeast(0.5f)
    return android.graphics.RenderEffect.createChainEffect(
        gooRenderEffect(),
        android.graphics.RenderEffect.createBlurEffect(r, r, android.graphics.Shader.TileMode.DECAL),
    ).asComposeRenderEffect()
}

/** The theme's colours for the lava: a deep one, two middles and the brightest, for contrast. */
private fun lavaColours(palette: Palette): List<Color> {
    val r = palette.ramp
    if (r.size < 4) return listOf(Color(palette.fg), Color(palette.fg))
    return listOf(Color(r.last()), Color(r[r.size / 4]), Color(r[r.size * 3 / 5]), Color(r[r.size * 2 / 5]))
}

/** Blobs that drift, meet, merge and part, each on its own slow path: x, y and size speeds, phase. */
private val LAVA = arrayOf(
    floatArrayOf(0.21f, 0.33f, 0.17f, 0.0f), floatArrayOf(0.17f, 0.27f, 0.23f, 1.3f),
    floatArrayOf(0.13f, 0.39f, 0.19f, 2.1f), floatArrayOf(0.29f, 0.23f, 0.13f, 3.7f),
    floatArrayOf(0.11f, 0.31f, 0.29f, 4.4f), floatArrayOf(0.25f, 0.19f, 0.21f, 5.9f),
    floatArrayOf(0.15f, 0.35f, 0.11f, 0.7f),
)

/** Measured [pad] bigger all round than the slot it reports, and drawn centred on it: room for a
 *  layer's blur to spread without the layer cutting it, and without pushing anything. */
private fun Modifier.bleed(pad: androidx.compose.ui.unit.Dp): Modifier = layout { measurable, constraints ->
    val p = pad.roundToPx()
    val placeable = measurable.measure(Constraints(
        maxWidth = if (constraints.hasBoundedWidth) constraints.maxWidth + 2 * p else Constraints.Infinity,
        maxHeight = if (constraints.hasBoundedHeight) constraints.maxHeight + 2 * p else Constraints.Infinity,
    ))
    val w = (placeable.width - 2 * p).coerceAtLeast(0)
    val h = (placeable.height - 2 * p).coerceAtLeast(0)
    layout(w, h) { placeable.place(-p, -p) }
}

/** Measured as big as it likes, laid out as taking no room, drawn centred on its slot: a glow
 *  spreads past the word without pushing what is under it. */
private fun Modifier.overflowCentred(): Modifier = layout { measurable, _ ->
    val p = measurable.measure(Constraints())
    layout(0, 0) { p.place(-p.width / 2, -p.height / 2) }
}


/**
 * A panel's section tabs: one joined row that scrolls sideways when it does not fit, the tab in view
 * filled. [extra] goes after the row (a "+ new" chip, say).
 */
@Composable
fun PanelTabs(labels: List<String>, selected: Int, palette: Palette, extra: (@Composable () -> Unit)? = null,
              onPick: (Int) -> Unit) {
    val scroll = rememberScrollState()
    // Where each tab sits along the row, so the lit one can be scrolled into view.
    val at = remember(labels) { IntArray(labels.size) }
    LaunchedEffect(selected) {
        val x = at.getOrElse(selected) { 0 }
        scroll.animateScrollTo((x - 120).coerceAtLeast(0))
    }
    Column(Modifier.fillMaxWidth()) {
        Row(
            Modifier.fillMaxWidth().horizontalScroll(scroll)
                .padding(horizontal = 20.dp, vertical = 6.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            ChoiceRow(palette) {
                labels.forEachIndexed { i, label ->
                    Chip(label, palette, emphasis = i == selected,
                        modifier = Modifier.onGloballyPositioned { at[i] = it.positionInParent().x.toInt() }) { onPick(i) }
                }
            }
            extra?.invoke()
        }
        Box(Modifier.fillMaxWidth().height(1.dp).background(Color(palette.fg).copy(alpha = 0.08f)))
    }
}

/** A search box for a panel's list: a magnifier, the words, a clear button once there are words. */
@Composable
fun SearchField(query: String, palette: Palette, hint: String, onChange: (String) -> Unit) {
    val fg = Color(palette.fg)
    val shape = RoundedCornerShape(14.dp)
    Row(
        Modifier.padding(horizontal = 20.dp, vertical = 4.dp).fillMaxWidth().height(44.dp)
            .clip(shape).background(fg.copy(alpha = 0.05f), shape).border(1.dp, fg.copy(alpha = 0.16f), shape)
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(10.dp),
    ) {
        Icon(ShellIcons.Search, null, tint = fg.copy(alpha = 0.6f), modifier = Modifier.size(18.dp))
        Box(Modifier.weight(1f)) {
            if (query.isEmpty()) Text(hint, color = fg.copy(alpha = 0.4f), fontSize = 15.sp)
            BasicTextField(
                query, onChange, singleLine = true,
                textStyle = TextStyle(color = fg, fontSize = 15.sp),
                cursorBrush = SolidColor(fg),
                modifier = Modifier.fillMaxWidth(),
            )
        }
        if (query.isNotEmpty()) {
            Box(Modifier.size(28.dp).clip(RoundedCornerShape(14.dp)).clickable { onChange("") }
                .semantics { contentDescription = "clear" }, contentAlignment = Alignment.Center) {
                Icon(ShellIcons.Close, null, tint = fg.copy(alpha = 0.7f), modifier = Modifier.size(16.dp))
            }
        }
    }
}
