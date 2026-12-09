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
import androidx.compose.ui.focus.focusRequester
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

/** The shell's own look, one place (2026-11-08, mockup D: "same look, polished" + "cinematic"). */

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
    val SkipBack = filled("M6 5h2v14H6z M20 5v14L9 12z")
    val SkipAhead = filled("M16 5h2v14h-2z M4 5v14l11-7z")
    val Pause = filled("M7 5h3.5v14H7z M13.5 5H17v14h-3.5z")
    val Stop = filled("M7 5h10a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2z")
    val Play = filled("M8 5v14l11-7z")
    val Lyrics = stroke("M4 6h16", "M4 12h10", "M4 18h13")
    val Picture = stroke("M4 5h16v14H4z", "M4 15l5-5 4 4 3-3 4 4")
    val Motion = stroke("M3 12h3l3-7 4 14 3-7h5")
    val Device = stroke("M7 3h10v18H7z", "M11 18h2")
    val Info = stroke("M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18z", "M12 11v6", "M12 7.5v.5")
    val Licence = stroke("M6 3h9l3 3v15H6z", "M9 9h6", "M9 13h6", "M9 17h4")
    val Copy = stroke("M8 8h11v13H8z", "M5 16V3h11")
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


/** Several choices as one control: a single rounded box, the picked one filled, the rest quiet. */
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

/** One control. */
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

/** The player's own controls: previous, play or pause, next, in a pill like [ModeStepper]'s.
 *  They drive the app whose song spektr is following ([NowPlaying]). */
@Composable
fun MediaStepper(palette: Palette) {
    val fg = Color(palette.fg)
    val shape = RoundedCornerShape(12.dp)
    val inBar = LocalInBar.current
    val playing = NowPlaying.playing
    Row(
        Modifier.height(44.dp).clip(shape).background(fg.copy(alpha = if (inBar) 0.07f else 0.06f), shape)
            .then(if (inBar) Modifier else Modifier.border(1.dp, fg.copy(alpha = 0.22f), shape)),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        for ((icon, what, act) in listOf(
            Triple(ShellIcons.SkipBack, "previous song", NowPlaying::previous),
            Triple(if (playing) ShellIcons.Pause else ShellIcons.Play, if (playing) "pause" else "play", NowPlaying::playPause),
            Triple(ShellIcons.SkipAhead, "next song", NowPlaying::next),
        )) {
            Box(Modifier.size(44.dp).clickable { act() }.semantics { contentDescription = what },
                contentAlignment = Alignment.Center) {
                Icon(icon, null, tint = fg, modifier = Modifier.size(18.dp))
            }
        }
    }
}

/** The floating glass bar the controls sit in, at the bottom of the screen. */
@Composable
fun ControlBar(palette: Palette, modifier: Modifier = Modifier, content: @Composable () -> Unit) {
    val fg = Color(palette.fg)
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


/** The home screen's "spektr": the theme's own ramp across the letters, from its middle up to its accent, so the word changes with the theme like everything else; and a glow behind it, two blurred copies of the word, breathing in and out every few seconds. */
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
            "spektr" to heroLatin(context)
        } else {
            val file = named.second
            val face = if (file != null) EngineManager.typefaceFor(context, "asset:$file", android.graphics.Typeface.BOLD)
            else android.graphics.Typeface.create(android.graphics.Typeface.DEFAULT, android.graphics.Typeface.BOLD)
            named.first to FontFamily(androidx.compose.ui.text.font.Typeface(face))
        }
    }
}

private var heroLatinFamily: FontFamily? = null

/** "spektr" in Orbitron at weight 800 (a variable font, 400 to 900; OFL, bundled with the script fonts). */
internal fun heroLatin(context: android.content.Context): FontFamily = heroLatinFamily ?: run {
    val face = runCatching {
        android.graphics.Typeface.Builder(context.assets, "fonts/script/Orbitron-Regular.ttf")
            .setFontVariationSettings("'wght' 800").build()
    }.getOrNull()
    (if (face != null) FontFamily(androidx.compose.ui.text.font.Typeface(face)) else FontFamily(Font(R.font.dejavu_sans_bold)))
        .also { heroLatinFamily = it }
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
    val tap = Modifier.clickable(
        interactionSource = androidx.compose.runtime.remember { androidx.compose.foundation.interaction.MutableInteractionSource() },
        indication = null,
    ) { if (EngineManager.songLanguage in HERO_NAMES) EngineManager.heroLocal = !EngineManager.heroLocal }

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
        t.animateTo(1f, tween(HERO_MORPH_MS, easing = FastOutSlowInEasing))
        leaving = null
    }
    var time by remember { androidx.compose.runtime.mutableFloatStateOf(0f) }
    LaunchedEffect(Unit) {
        var last = androidx.compose.runtime.withFrameNanos { it }
        while (true) androidx.compose.runtime.withFrameNanos {
            time += (it - last) / 1e9f
            last = it
        }
    }
    // Launch only: the name strikes like a neon sign once the intro hands over, character by
    // character, then never again while the app lives. Characters are the script's own (heroBands),
    // so every language the name speaks flickers alike.
    val armed = heroIntroDone
    // Milliseconds into the flicker: -1 waiting for the intro (dark), past its end steady.
    var flickMs by remember { androidx.compose.runtime.mutableFloatStateOf(if (heroFlickered) 1e9f else -1f) }
    LaunchedEffect(armed) {
        if (heroFlickered) {
            flickMs = 1e9f
            return@LaunchedEffect
        }
        if (!armed) return@LaunchedEffect
        heroFlickered = true
        val start = androidx.compose.runtime.withFrameNanos { it }
        while (flickMs < HERO_FLICKER_MAX_MS) {
            flickMs = (androidx.compose.runtime.withFrameNanos { it } - start) / 1e6f
        }
        flickMs = 1e9f
    }
    val measurer = androidx.compose.ui.text.rememberTextMeasurer(cacheSize = 8)
    fun style(f: FontFamily) = TextStyle(fontFamily = f, fontSize = size.sp)
    val now = remember(shown.first, shown.second, size) { measurer.measure(shown.first, style(shown.second)) }
    val was = remember(leaving, size) { leaving?.let { measurer.measure(it.first, style(it.second)) } }
    val lava = remember(palette) { lavaColours(palette) }
    // The name's characters as the script counts them, left to right on screen: each a band of the
    // word that flickers on its own.
    val bands = remember(now) { heroBands(shown.first, now) }
    val density = androidx.compose.ui.platform.LocalDensity.current
    val padPx = with(density) { HERO_PAD.toPx() }
    val wPx = maxOf(now.size.width, was?.size?.width ?: 0) + 2 * padPx
    val hPx = maxOf(now.size.height, was?.size?.height ?: 0) + 2 * padPx
    val wDp = with(density) { wPx.toDp() }
    val hDp = with(density) { hPx.toDp() }

    val ink: androidx.compose.ui.graphics.drawscope.DrawScope.() -> Unit = {
        val w = drawContext.size.width
        val h = drawContext.size.height
        val all = androidx.compose.ui.geometry.Rect(0f, 0f, w, h)
        val canvas = drawContext.canvas
        fun at(l: androidx.compose.ui.text.TextLayoutResult) =
            androidx.compose.ui.geometry.Offset((w - l.size.width) / 2f, (h - l.size.height) / 2f)
        canvas.saveLayer(all, androidx.compose.ui.graphics.Paint())
        val p = t.value
        val old = was
        if (old == null || p >= 1f) {
            drawText(now, brush = brush, topLeft = at(now))
        } else {
            val feather = w * 0.22f
            val edge = -feather + (w + 2 * feather) * p
            canvas.saveLayer(all, androidx.compose.ui.graphics.Paint())
            drawText(now, brush = brush, topLeft = at(now))
            drawRect(Brush.horizontalGradient(listOf(Color.Black, Color.Transparent), edge - feather, edge),
                blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
            canvas.restore()
            canvas.saveLayer(all, androidx.compose.ui.graphics.Paint())
            drawText(old, brush = brush, topLeft = at(old))
            drawRect(Brush.horizontalGradient(listOf(Color.Transparent, Color.Black), edge - feather, edge),
                blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
            canvas.restore()
        }
        val ms = flickMs
        if (ms < HERO_FLICKER_MAX_MS) {
            val x0 = at(now).x
            val n = bands.size + 1
            for (i in 0 until n) {
                val level = if (ms < 0f) 0f else heroFlickerLevel(i, n, ms)
                if (level >= 1f) continue
                val left = if (i == 0) 0f else x0 + bands[i - 1]
                val right = if (i == n - 1) w else x0 + bands[i]
                drawRect(Color.Black.copy(alpha = level), androidx.compose.ui.geometry.Offset(left, 0f),
                    androidx.compose.ui.geometry.Size(right - left, h), blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
            }
        }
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

    val slot = Modifier.layout { measurable, _ ->
        val placeable = measurable.measure(Constraints())
        val p = t.value
        val from = was?.size
        val to = now.size
        val sw = if (from != null && p < 1f) (from.width + (to.width - from.width) * p).toInt() else to.width
        val sh = if (from != null && p < 1f) (from.height + (to.height - from.height) * p).toInt() else to.height
        layout(sw, sh) { placeable.place((sw - placeable.width) / 2, (sh - placeable.height) / 2) }
    }
    Box(slot.then(tap), contentAlignment = Alignment.Center) {
        val glow = 0.18f + 0.3f * breath
        androidx.compose.foundation.Canvas(
            Modifier.size(wDp, hDp)
                .graphicsLayer { alpha = glow }
                .blur(6.dp, BlurredEdgeTreatment.Unbounded),
            onDraw = ink,
        )
        androidx.compose.foundation.Canvas(Modifier.size(wDp, hDp), onDraw = ink)
    }
}

/** Set when the intro hands over to home: the name's launch flicker waits for it, so it is seen. */
internal var heroIntroDone by mutableStateOf(false)

/** The launch flicker has played: once a process, never on the way back from a capture. */
private var heroFlickered = false

/** Where one character of the name ends and the next begins, in x from the text's left: n - 1
 *  edges for n characters. Characters as the script counts them (grapheme clusters, so a Hindi
 *  conjunct's pieces or a Japanese kana each count once), placed by where they really are on
 *  screen, so Arabic, written right to left and joined, splits the same way. */
private fun heroBands(text: String, layout: androidx.compose.ui.text.TextLayoutResult): FloatArray {
    val it = android.icu.text.BreakIterator.getCharacterInstance()
    it.setText(text)
    val spans = mutableListOf<FloatArray>()
    var s = it.first()
    var e = it.next()
    while (e != android.icu.text.BreakIterator.DONE) {
        var lo = Float.MAX_VALUE
        var hi = -Float.MAX_VALUE
        for (k in s until e) {
            val box = layout.getBoundingBox(k)
            if (box.width > 0f) {
                lo = minOf(lo, box.left)
                hi = maxOf(hi, box.right)
            }
        }
        if (hi > lo) spans += floatArrayOf(lo, hi)
        s = e
        e = it.next()
    }
    spans.sortBy { (it[0] + it[1]) / 2 }
    return FloatArray(maxOf(0, spans.size - 1)) { j ->
        val a = spans[j]
        val b = spans[j + 1]
        ((a[1] + b[0]) / 2).coerceIn((a[0] + a[1]) / 2, (b[0] + b[1]) / 2)
    }
}

/** The launch flicker is over by now, however many characters. */
private const val HERO_FLICKER_MAX_MS = 3800f

/** One character's brightness, 0 to 1, [ms] into the flicker. Each strikes like a tube on its
 *  own turn (an order that jumps about the word): a blip, dark, a dim try, dark, on, each step
 *  held long enough to see. When all are lit, one weak character buzzes on a while, then the whole
 *  word dips once and holds. */
internal fun heroFlickerLevel(i: Int, n: Int, ms: Float): Float {
    val turnOf = heroTurns(n)[i]
    val step = minOf(230f, 1300f / maxOf(1, n - 1))
    val start = 300f + turnOf * step
    val all = 300f + (n - 1) * step + HERO_STRIKE.last()[0]
    var level = 0f
    val t = ms - start
    for (k in HERO_STRIKE) if (t >= k[0]) level = k[1] else break
    val weak = n / 2
    if (i == weak && t >= HERO_STRIKE.last()[0]) {
        val u = ms - all
        for (k in HERO_BUZZ) if (u >= k[0]) level = k[1] else break
    }
    val dip = ms - all - 1250f
    if (dip in 0f..170f) level *= 0.35f
    return if (ms >= all + 1500f) 1f else level
}

/** Each character's turn to strike: a fixed shuffle, so the word never lights left to right. */
private fun heroTurns(n: Int): IntArray {
    val byHash = (0 until n).sortedBy { kotlin.math.sin(it * 12.9898 + 4.1) * 43758.5453 % 1.0 }
    return IntArray(n).also { turns -> byHash.forEachIndexed { turn, i -> turns[i] = turn } }
}

/** One character striking: (ms from its turn, brightness), held to the next step. */
private val HERO_STRIKE = arrayOf(
    floatArrayOf(0f, 0.9f), floatArrayOf(150f, 0.04f), floatArrayOf(330f, 0.55f),
    floatArrayOf(480f, 0.08f), floatArrayOf(640f, 1f),
)

/** The weak one after all are lit: (ms, brightness). */
private val HERO_BUZZ = arrayOf(
    floatArrayOf(0f, 1f), floatArrayOf(250f, 0.12f), floatArrayOf(420f, 0.8f), floatArrayOf(520f, 0.1f),
    floatArrayOf(700f, 1f), floatArrayOf(900f, 0.3f), floatArrayOf(980f, 1f),
)

/** How long the sweep takes to cross the name. */
private const val HERO_MORPH_MS = 900

/** Room around the name for its bloom. */
private val HERO_PAD = 28.dp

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

/** Measured as big as it likes, laid out as taking no room, drawn centred on its slot: a glow spreads past the word without pushing what is under it. */
private fun Modifier.overflowCentred(): Modifier = layout { measurable, _ ->
    val p = measurable.measure(Constraints())
    layout(0, 0) { p.place(-p.width / 2, -p.height / 2) }
}


/** A panel's section tabs: one joined row that scrolls sideways when it does not fit, the tab in view filled. */
@Composable
fun PanelTabs(labels: List<String>, selected: Int, palette: Palette, extra: (@Composable () -> Unit)? = null,
              rule: Boolean = true,
              onPick: (Int) -> Unit) {
    val scroll = rememberScrollState()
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
        if (rule) Box(Modifier.fillMaxWidth().height(1.dp).background(Color(palette.fg).copy(alpha = 0.08f)))
    }
}

/** A search box for a panel's list: a magnifier, the words, a clear button once there are words. */
@Composable
fun SearchField(query: String, palette: Palette, hint: String, edge: Color? = null,
                focus: androidx.compose.ui.focus.FocusRequester? = null, clearable: Boolean = true,
                onChange: (String) -> Unit) {
    val fg = Color(palette.fg)
    val shape = RoundedCornerShape(14.dp)
    Row(
        Modifier.padding(horizontal = 20.dp, vertical = 4.dp).fillMaxWidth().height(44.dp)
            .clip(shape).background(fg.copy(alpha = 0.05f), shape)
            .border(if (edge != null) 1.5.dp else 1.dp, edge ?: fg.copy(alpha = 0.16f), shape)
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
                modifier = Modifier.fillMaxWidth()
                    .then(if (focus != null) Modifier.focusRequester(focus) else Modifier),
            )
        }
        if (clearable && query.isNotEmpty()) {
            Box(Modifier.size(28.dp).clip(RoundedCornerShape(14.dp)).clickable { onChange("") }
                .semantics { contentDescription = "clear" }, contentAlignment = Alignment.Center) {
                Icon(ShellIcons.Close, null, tint = fg.copy(alpha = 0.7f), modifier = Modifier.size(16.dp))
            }
        }
    }
}
