package dev.spektr

import androidx.compose.ui.layout.positionInRoot
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.PointerEventType
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.composed
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.selection.toggleable
import androidx.compose.foundation.selection.selectableGroup
import androidx.compose.foundation.selection.selectable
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
import androidx.compose.ui.graphics.asComposePath
import androidx.compose.ui.graphics.drawscope.clipPath
import androidx.compose.ui.graphics.drawscope.translate
import androidx.compose.ui.graphics.drawscope.withTransform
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

/** Quieter text: [want] of the foreground, or as much more as this theme needs to stay readable. */
fun Palette.soft(want: Float): Color = Color(fg).copy(alpha = maxOf(want, softFloor))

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
            .toggleable(value = on, role = Role.Switch, onValueChange = onChange)
            .semantics { contentDescription = description },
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
            .border(1.dp, fg.copy(alpha = 0.16f), shape).padding(3.dp).selectableGroup(),
        horizontalArrangement = Arrangement.spacedBy(2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        CompositionLocalProvider(LocalChoiceGroup provides true) { content() }
    }
}

/** One control. A screen reader hears what it is: in a [ChoiceRow] one of several, picked or not (unless
 *  [step]: a button that only moves a value); with [on] a switch; else a button. */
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
    on: Boolean? = null,
    step: Boolean = false,
    onClick: () -> Unit,
) {
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val grouped = LocalChoiceGroup.current
    val inBar = LocalInBar.current
    val shape = RoundedCornerShape(if (grouped) 11.dp else if (inBar) 14.dp else 12.dp)
    val (fill, edge, ink) = when {
        grouped && kind == ChipKind.Plain -> Triple(Color.Transparent, Color.Transparent, palette.soft(0.8f))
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
            .then(when {
                on != null -> Modifier.toggleable(value = on, role = Role.Switch, onValueChange = { onClick() })
                grouped && !step -> Modifier.selectable(selected = emphasis, role = Role.RadioButton, onClick = onClick)
                else -> Modifier.clickable(role = Role.Button, onClick = onClick)
            })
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
        Box(Modifier.size(44.dp).clickable { StepRepeat.step(onPrev) }.semantics { contentDescription = "previous mode" },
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
                Text(family, color = palette.soft(0.6f), fontSize = 11.sp, maxLines = 1)
            }
        }
        Box(Modifier.size(44.dp).clickable { StepRepeat.step(onNext) }.semantics { contentDescription = "next mode" },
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

/** The last step of the mode, and where the finger was. The deck is centred, so a chip that comes or goes with the
 *  mode (font, the player's keys) moves every button under a finger that taps on. */
private object StepRepeat {
    var pressed = Offset.Unspecified
    private var where = Offset.Unspecified
    private var at = 0L
    private var act: (() -> Unit)? = null

    fun step(act: () -> Unit) {
        where = pressed
        at = System.nanoTime()
        this.act = act
        act()
    }

    /** The step to make again, if this press is the last one's next: same spot, right after it. */
    fun again(press: Offset, reach: Float): (() -> Unit)? =
        act?.takeIf { where != Offset.Unspecified && System.nanoTime() - at < REPEAT_NS && (press - where).getDistance() < reach }

    private const val REPEAT_NS = 900_000_000L
}

/** A tap where "next mode" just was means next mode, whatever chip the deck has moved there since. */
private fun Modifier.repeatSteps(): Modifier = composed {
    val origin = remember { arrayOf(Offset.Zero) }
    onGloballyPositioned { origin[0] = it.positionInRoot() }.pointerInput(Unit) {
        awaitPointerEventScope {
            var taken = false
            while (true) {
                val e = awaitPointerEvent(PointerEventPass.Initial)
                if (e.type == PointerEventType.Press && !taken) {
                    val press = origin[0] + e.changes.first().position
                    val act = StepRepeat.again(press, 24.dp.toPx())
                    StepRepeat.pressed = press
                    if (act != null) {
                        taken = true
                        StepRepeat.step(act)
                    }
                }
                if (taken) {
                    e.changes.forEach { it.consume() }
                    if (e.changes.none { it.pressed }) taken = false
                }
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
        modifier.repeatSteps()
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
            heroLocalFaces[named.first] = face
            named.first to FontFamily(androidx.compose.ui.text.font.Typeface(face))
        }
    }
}

private var heroLatinFamily: FontFamily? = null

/** The faces of the names in other scripts, by name: the streak traces their outlines. */
private val heroLocalFaces = HashMap<String, android.graphics.Typeface>()

/** The Orbitron face itself, for the streak intro's glyph outlines (null when it failed to load). */
private var heroLatinFace: android.graphics.Typeface? = null

/** "spektr" in Orbitron at weight 800 (a variable font, 400 to 900; OFL, bundled with the script fonts). */
internal fun heroLatin(context: android.content.Context): FontFamily = heroLatinFamily ?: run {
    val face = runCatching {
        android.graphics.Typeface.Builder(context.assets, "fonts/script/Orbitron-Regular.ttf")
            .setFontVariationSettings("'wght' 800").build()
    }.getOrNull()
    heroLatinFace = face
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
        enabled = EngineManager.songLanguage in HERO_NAMES,
        onClickLabel = "show the name in the song's language, or back",
    ) { EngineManager.heroLocal = !EngineManager.heroLocal }
        .semantics { contentDescription = "spektr" }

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
        // Timed by frames, each step at most HERO_STEP_MAX_MS: a stall just after the hand-over
        // (the engine's first frames) pauses the reveal instead of playing it unseen.
        var last = androidx.compose.runtime.withFrameNanos { it }
        var ms = 0f
        while (ms < HERO_FLICKER_MAX_MS) {
            val now = androidx.compose.runtime.withFrameNanos { it }
            ms += ((now - last) / 1e6f).coerceAtMost(HERO_STEP_MAX_MS)
            last = now
            flickMs = ms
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
    val fontPx = with(density) { size.sp.toPx() }
    // The streak intro traces the strokes of a name it has a table for ("spektr" in Orbitron), and
    // the outlines of any other (heroOutlineLetters), so every script gets the same pen.
    val traced = remember(now) {
        heroStrokeLetters(shown.first, now, fontPx) ?: heroOutlineLetters(shown.first, now, fontPx, bands, heroRtl(shown.first))
    }
    val lanes = remember(palette) { heroLaneColours(palette) }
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
        val tracing = heroIntroKind == "streak" && traced != null && flickMs < HERO_FLICKER_MAX_MS
        if (old == null || p >= 1f) {
            if (tracing) translate(at(now).x, at(now).y) { traceInk(flickMs, traced!!, brush) }
            else drawText(now, brush = brush, topLeft = at(now))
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
        val kind = heroIntroKind
        val box = androidx.compose.ui.geometry.Rect(at(now), androidx.compose.ui.geometry.Size(now.size.width.toFloat(), now.size.height.toFloat()))
        // Read from the name's own letters: the layout said left to right for Arabic, so its
        // streak ran from the last letter (seen on the tablet, 2026-12-10).
        val rtl = heroRtl(shown.first)
        // The light is the theme's own brightest colour, never white (2026-12-09).
        val hot = colors.last()
        if (ms < HERO_FLICKER_MAX_MS && kind == "streak" && !tracing) streakMask(ms, box, bands, rtl)
        if (ms < HERO_FLICKER_MAX_MS && kind == "bars") barsMask(ms, box, rtl)
        if (ms < HERO_FLICKER_MAX_MS && kind == "flicker") {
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
        // Each intro has its own idle once it is over: the flicker the lava, the streak a pen that
        // runs one letter again now and then, the equaliser a calm spectrum (2026-12-09).
        if (kind == "flicker") for ((i, b) in LAVA.withIndex()) {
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
        val idle = ms >= HERO_FLICKER_MAX_MS && old == null
        if (idle && kind == "streak") {
            if (traced != null) translate(at(now).x, at(now).y) { traceIdle(time, traced, hot, fontPx) }
            else streakIdle(time, box, bands, rtl, hot)
        }
        if (idle && kind == "bars") barsIdle(time, box)
        if (tracing) translate(at(now).x, at(now).y) { traceLight(ms, traced!!, lanes, hot, fontPx) }
        else if (ms < HERO_FLICKER_MAX_MS && kind == "streak") streakLight(ms, box, bands, rtl, hot)
        if (ms < HERO_FLICKER_MAX_MS && kind == "bars") barsLight(ms, box, colors.first(), hot, rtl)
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

/** The launch flicker has played: once a launch, never on the way back from a capture. */
private var heroFlickered = false

/** A new launch (the activity made again, the process still alive): the start screen plays, so
 *  the name waits for it and strikes again, with a fresh pick of intro. Both flags lived for the
 *  process, so a second launch armed the name under the start screen and found it already played:
 *  it went straight to its idle (2026-12-09). */
internal fun heroIntroArm() {
    heroIntroDone = false
    heroFlickered = false
    heroIntroKind = HERO_INTROS.random()
}

/** Which launch intro plays, picked at random each launch ([heroIntroArm]): "flicker" (a neon sign striking),
 *  "streak" (a beam of light runs the word letter by letter and lights each one top to bottom) or
 *  "bars" (the word is a spectrum that bounces, then locks into the letters in reading order).
 *  Debug builds can pin one (`--es herointro streak`). */
internal val HERO_INTROS = listOf("flicker", "streak", "bars")
internal var heroIntroKind: String = HERO_INTROS.random()

/** Letter edges on screen, left to right: the text's left, the [bands], the text's right. */
private fun heroEdges(box: androidx.compose.ui.geometry.Rect, bands: FloatArray): FloatArray =
    FloatArray(bands.size + 2) { j -> when (j) { 0 -> box.left; bands.size + 1 -> box.right; else -> box.left + bands[j - 1] } }

/** Time for the streak to cross one of [n] letters, and when it has crossed them all. */
private fun streakStep(n: Int): Float = minOf(240f, 1500f / maxOf(1, n))
private fun streakEnd(n: Int): Float = HERO_STREAK_START + n * streakStep(n)

/** Where the streak is, in x: letter by letter in the script's own direction, easing in and out of
 *  each, so it stops on every letter for a breath. */
private fun streakAt(ms: Float, box: androidx.compose.ui.geometry.Rect, bands: FloatArray, rtl: Boolean): Float {
    val e = heroEdges(box, bands)
    val n = e.size - 1
    val u = (ms - HERO_STREAK_START) / streakStep(n)
    if (u <= 0f) return if (rtl) box.right else box.left
    if (u >= n) return if (rtl) box.left else box.right
    val k = u.toInt()
    val f = u - k
    val ease = if (f < 0.5f) 4f * f * f * f else 1f - (-2f * f + 2f).let { it * it * it } / 2f
    return if (rtl) e[n - k] + (e[n - k - 1] - e[n - k]) * ease else e[k] + (e[k + 1] - e[k]) * ease
}

/** The streak's reveal: what it has passed is there, the rest dark, a thin soft edge between. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.streakMask(
    ms: Float, box: androidx.compose.ui.geometry.Rect, bands: FloatArray, rtl: Boolean,
) {
    val x = streakAt(ms, box, bands, rtl)
    val soft = 1.5.dp.toPx()
    val keep = if (rtl) listOf(Color.Transparent, Color.Black) else listOf(Color.Black, Color.Transparent)
    drawRect(Brush.horizontalGradient(keep, x - soft, x + soft), blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
}

/** The streak itself: the letter it is on burns white-hot from top to bottom, the whole stem at
 *  once, cooling behind it; a thin beam of light stands over the word where it is. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.streakLight(
    ms: Float, box: androidx.compose.ui.geometry.Rect, bands: FloatArray, rtl: Boolean, hot: Color,
) {
    val n = bands.size + 1
    val end = streakEnd(n)
    val on = ((ms - HERO_STREAK_START + 120f) / 120f).coerceIn(0f, 1f) * (1f - (ms - end) / 450f).coerceIn(0f, 1f)
    if (on <= 0f) return
    val x = streakAt(ms, box, bands, rtl)
    val trail = box.width / n * 1.4f
    val burn = if (rtl) listOf(hot.copy(alpha = on), Color.Transparent) else listOf(Color.Transparent, hot.copy(alpha = on))
    val (a, b) = if (rtl) x to x + trail else x - trail to x
    drawRect(Brush.horizontalGradient(burn, a, b), androidx.compose.ui.geometry.Offset(a, 0f),
        androidx.compose.ui.geometry.Size(b - a, size.height), blendMode = androidx.compose.ui.graphics.BlendMode.SrcAtop)
    // The beam stands a little past the word's top and bottom, never over the line under it.
    val top = maxOf(0f, box.top - box.height * 0.15f)
    val tall = minOf(size.height, box.bottom + box.height * 0.15f) - top
    val beam = Brush.verticalGradient(listOf(Color.Transparent, hot, hot, Color.Transparent), top, top + tall)
    val wide = 16.dp.toPx()
    drawRect(Brush.horizontalGradient(listOf(Color.Transparent, hot.copy(alpha = 0.22f * on), Color.Transparent), x - wide, x + wide),
        androidx.compose.ui.geometry.Offset(x - wide, top), androidx.compose.ui.geometry.Size(2 * wide, tall))
    val core = 1.5.dp.toPx()
    drawRect(beam, androidx.compose.ui.geometry.Offset(x - core, top), androidx.compose.ui.geometry.Size(2 * core, tall), alpha = on)
}

/** The spectrum's columns: how wide, how many over [box]. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.barColumns(box: androidx.compose.ui.geometry.Rect): Pair<Float, Int> {
    val w = maxOf(3.dp.toPx(), box.height / 9f)
    return w to maxOf(1, kotlin.math.ceil(box.width / w).toInt())
}

/** When column [c] of [cols] locks into the letters: in reading order, from the right for [rtl]. */
private fun barLock(c: Int, cols: Int, rtl: Boolean = false): Float =
    HERO_BARS_START + HERO_BARS_SPAN * (if (rtl) cols - 1 - c else c) / maxOf(1, cols - 1)

/** Whether [name] reads right to left (Arabic): any letter of a right-to-left script. */
internal fun heroRtl(name: String): Boolean = name.any {
    val d = Character.getDirectionality(it)
    d == Character.DIRECTIONALITY_RIGHT_TO_LEFT || d == Character.DIRECTIONALITY_RIGHT_TO_LEFT_ARABIC
}

/** Column [c]'s height, 0 to 1 of the word, [ms] in: a bouncing spectrum, then locked full. */
private fun barLevel(c: Int, cols: Int, ms: Float, rtl: Boolean = false): Float {
    val h1 = (kotlin.math.sin(c * 12.9898f) * 43758.547f).let { it - kotlin.math.floor(it) }
    val h2 = (kotlin.math.sin(c * 78.233f + 1.3f) * 12345.679f).let { it - kotlin.math.floor(it) }
    val rise = ((ms - 120f) / 260f).coerceIn(0f, 1f)
    val bounce = kotlin.math.abs(kotlin.math.sin(ms * 0.0105f * (1f + 0.45f * h1) + h2 * 6.283f)) *
        (0.65f + 0.35f * kotlin.math.sin(ms * 0.0042f + c * 0.55f))
    val live = rise * (0.14f + 0.66f * bounce)
    val lock = ((ms - barLock(c, cols, rtl)) / HERO_BARS_LOCK_MS).coerceIn(0f, 1f)
    val s = lock * lock * (3f - 2f * lock)
    return live + (1f - live) * s
}

/** The spectrum's reveal: each column shows the word from the bottom up to its bar's head. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.barsMask(ms: Float, box: androidx.compose.ui.geometry.Rect, rtl: Boolean) {
    val (cw, cols) = barColumns(box)
    for (c in 0 until cols) {
        val lvl = barLevel(c, cols, ms, rtl)
        if (lvl >= 1f) continue
        val head = box.bottom - box.height * lvl
        val l = if (c == 0) 0f else box.left + c * cw
        val r = if (c == cols - 1) size.width else box.left + (c + 1) * cw
        drawRect(Brush.verticalGradient(listOf(Color.Transparent, Color.Black), head - 1f, head + 1f),
            androidx.compose.ui.geometry.Offset(l, 0f), androidx.compose.ui.geometry.Size(r - l, size.height),
            blendMode = androidx.compose.ui.graphics.BlendMode.DstIn)
    }
}

/** The spectrum itself: a faint bar under each head and a bright cap on it, gone once it locks. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.barsLight(
    ms: Float, box: androidx.compose.ui.geometry.Rect, deep: Color, hot: Color, rtl: Boolean,
) {
    val (cw, cols) = barColumns(box)
    val gap = 1.5.dp.toPx()
    val cap = maxOf(2.dp.toPx(), box.height / 26f)
    for (c in 0 until cols) {
        val fade = 1f - ((ms - barLock(c, cols, rtl) - HERO_BARS_LOCK_MS) / 380f).coerceIn(0f, 1f)
        val on = fade * ((ms - 120f) / 200f).coerceIn(0f, 1f)
        if (on <= 0f) continue
        val head = box.bottom - box.height * minOf(1f, barLevel(c, cols, ms, rtl))
        val l = box.left + c * cw + gap / 2f
        val bw = minOf(cw - gap, box.right - l)
        if (bw <= 0f) continue
        drawRect(deep.copy(alpha = 0.16f * on), androidx.compose.ui.geometry.Offset(l, head), androidx.compose.ui.geometry.Size(bw, box.bottom - head))
        drawRect(hot.copy(alpha = on), androidx.compose.ui.geometry.Offset(l, head - cap - gap), androidx.compose.ui.geometry.Size(bw, cap))
    }
}

/* ---------- The traced streak, after the N of a splash the maker drew for another project: a bundle of coloured ribbons races
   along each stroke of a letter in writing order, solid ink closes in behind them, a spark rides
   the head, and the plain glyph fades in as the letter ends, so a stroke the table misses never
   leaves a hole. Letters go one after another, each starting before the last has landed. ---------- */

/** One stroke of a letter: points as shares of the glyph's ink box (0,0 top left; a point a little
 *  outside lets the pen enter and leave cleanly), and when it runs, in seconds from the letter's start. */
private class StrokeDef(val pts: FloatArray, val from: Float, val to: Float)

/** "spektr" in Orbitron 800, in writing order. Fitted by drawing them over the glyphs: every pixel
 *  of ink lies under a mask HERO_STEM_MASK stems wide. A new hero font needs a new table. */
private val HERO_STROKES: Map<Char, List<StrokeDef>> = mapOf(
    's' to listOf(StrokeDef(floatArrayOf(1.06f, .125f, .12f, .125f, .12f, .495f, .88f, .495f, .88f, .875f, -.06f, .875f), 0f, .62f)),
    'p' to listOf(StrokeDef(floatArrayOf(.12f, -.04f, .12f, 1.04f), 0f, .34f),
        StrokeDef(floatArrayOf(.05f, .09f, .88f, .09f, .88f, .63f, .05f, .63f), .20f, .66f)),
    'e' to listOf(StrokeDef(floatArrayOf(-.04f, .52f, .88f, .52f, .88f, .125f, .12f, .125f, .12f, .875f, 1.06f, .875f), 0f, .62f)),
    'k' to listOf(StrokeDef(floatArrayOf(.125f, -.04f, .125f, 1.04f), 0f, .34f),
        StrokeDef(floatArrayOf(1.02f, .16f, .28f, .76f), .20f, .52f),
        StrokeDef(floatArrayOf(.28f, .48f, 1.0f, 1.08f), .36f, .68f)),
    't' to listOf(StrokeDef(floatArrayOf(.195f, -.04f, .195f, .905f, 1.06f, .905f), 0f, .44f),
        StrokeDef(floatArrayOf(.25f, .325f, 1.06f, .325f), .30f, .62f)),
    'r' to listOf(StrokeDef(floatArrayOf(.155f, -.04f, .155f, 1.04f), 0f, .34f),
        StrokeDef(floatArrayOf(.155f, .125f, 1.06f, .125f), .24f, .56f)),
)

/** Orbitron 800's stem, as a share of the font size; the mask is this many stems wide. */
private const val HERO_STEM = 0.143f
private const val HERO_STEM_MASK = 1.35f
/** When the first letter starts, how far apart letters start, how long one takes (seconds). */
private const val HERO_TRACE_START = 0.25f
private const val HERO_LETTER_STEP = 0.30f
private const val HERO_LETTER_DUR = 0.90f

/** A stroke in layout pixels, with the running length at each point. */
private class HeroStroke(val xs: FloatArray, val ys: FloatArray, val run: FloatArray, val width: Float, val from: Float, val to: Float) {
    val len: Float get() = run.last()
}

private class HeroLetter(val glyph: androidx.compose.ui.graphics.Path, val strokes: List<HeroStroke>)

/** The name's letters with their strokes placed on the real glyphs, or null when a letter has no table. */
private fun heroStrokeLetters(text: String, layout: androidx.compose.ui.text.TextLayoutResult, fontPx: Float): List<HeroLetter>? {
    if (text.isEmpty() || text.any { it !in HERO_STROKES }) return null
    val face = heroLatinFace ?: return null
    val width = fontPx * HERO_STEM * HERO_STEM_MASK
    // The real outlines, from the face at the size Compose laid out, each at its pen position.
    // (Compose's getPathForRange is the selection box, not the letter.)
    val paint = android.graphics.Paint().apply { typeface = face; textSize = fontPx }
    val baseline = layout.getLineBaseline(0)
    return text.indices.map { k ->
        val outline = android.graphics.Path()
        paint.getTextPath(text, k, k + 1, layout.getHorizontalPosition(k, true), baseline, outline)
        val glyph = outline.asComposePath()
        val b = glyph.getBounds()
        if (b.width <= 0f) return null
        HeroLetter(glyph, HERO_STROKES.getValue(text[k]).map { d ->
            val n = d.pts.size / 2
            val xs = FloatArray(n) { b.left + d.pts[2 * it] * b.width }
            val ys = FloatArray(n) { b.top + d.pts[2 * it + 1] * b.height }
            val run = FloatArray(n)
            for (i in 1 until n) run[i] = run[i - 1] + kotlin.math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1])
            HeroStroke(xs, ys, run, width, d.from, d.to)
        })
    }
}

/** Any name with no stroke table (the other scripts): the pen runs round each letter's outline.
 *  The whole name's outline is taken in one go, so joined scripts keep their shapes (Arabic, the
 *  Indian conjuncts); its contours go to the letter band ([bands]) they sit over, letters in
 *  reading order. Each contour is a stroke: the ribbons run round it inside the glyph, the ink
 *  closes in behind, the glyph seals at the end as for "spektr". Null when the face is unknown. */
private fun heroOutlineLetters(
    text: String, layout: androidx.compose.ui.text.TextLayoutResult, fontPx: Float, bands: FloatArray, rtl: Boolean,
): List<HeroLetter>? {
    val face = heroLocalFaces[text] ?: return null
    val paint = android.graphics.Paint().apply { typeface = face; textSize = fontPx }
    val whole = android.graphics.Path()
    paint.getTextPath(text, 0, text.length, layout.getLineLeft(0), layout.getLineBaseline(0), whole)
    // The bands are layout x already; the outer edges reach past the text either side.
    val edges = floatArrayOf(-Float.MAX_VALUE, *bands, Float.MAX_VALUE)
    val groups = List(edges.size - 1) { mutableListOf<android.graphics.Path>() }
    val pm = android.graphics.PathMeasure(whole, true)
    val r = android.graphics.RectF()
    do {
        val len = pm.length
        if (len <= 0f) continue
        val c = android.graphics.Path()
        pm.getSegment(0f, len, c, true)
        c.close()
        c.computeBounds(r, true)
        val k = (1 until edges.size).firstOrNull { r.centerX() < edges[it] } ?: (edges.size - 2)
        groups[k - 1].add(c)
    } while (pm.nextContour())
    val order = if (rtl) groups.reversed() else groups
    val step = fontPx * 0.03f
    val letters = order.filter { it.isNotEmpty() }.map { contours ->
        val glyph = android.graphics.Path().apply { contours.forEach { addPath(it) } }
        val samples = contours.map { c ->
            val m = android.graphics.PathMeasure(c, true)
            val n = maxOf(8, (m.length / step).toInt())
            val xs = FloatArray(n + 1)
            val ys = FloatArray(n + 1)
            val pos = FloatArray(2)
            for (i in 0..n) {
                m.getPosTan(m.length * i / n, pos, null)
                xs[i] = pos[0]; ys[i] = pos[1]
            }
            xs to ys
        }
        // The ink runs along the outline, so it must reach right across the stroke from one side
        // or the letter shows hollow until it seals. A stroke's thickness is 2 x area / perimeter
        // (area by the shoelace, holes wound the other way); the ink is centred on the edge, so
        // its width is twice that, with a margin.
        var area = 0f
        var perimeter = 0f
        for ((xs, ys) in samples) for (i in 1 until xs.size) {
            area += xs[i - 1] * ys[i] - xs[i] * ys[i - 1]
            perimeter += kotlin.math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1])
        }
        val thick = if (perimeter > 0f) kotlin.math.abs(area) / perimeter else fontPx * 0.1f
        val width = (2.4f * thick).coerceIn(fontPx * 0.12f, fontPx * 0.6f)
        val lens = samples.map { (xs, ys) -> (1 until xs.size).sumOf { kotlin.math.hypot(xs[it] - xs[it - 1], ys[it] - ys[it - 1]).toDouble() }.toFloat() }
        val most = lens.max().coerceAtLeast(1f)
        val strokes = samples.mapIndexed { j, (xs, ys) ->
            val run = FloatArray(xs.size)
            for (i in 1 until xs.size) run[i] = run[i - 1] + kotlin.math.hypot(xs[i] - xs[i - 1], ys[i] - ys[i - 1])
            val from = 0.3f * j / contours.size
            HeroStroke(xs, ys, run, width, from, from + 0.26f + 0.14f * lens[j] / most)
        }
        HeroLetter(glyph.asComposePath(), strokes)
    }
    return letters.takeIf { it.isNotEmpty() }
}

/** Point and direction (x, y, ux, uy) at distance [d] along [s]; past either end it carries straight on. */
private fun strokePoint(s: HeroStroke, d: Float): FloatArray {
    var i = 1
    while (i < s.xs.size - 1 && s.run[i] < d) i++
    val seg = (s.run[i] - s.run[i - 1]).takeIf { it > 0f } ?: 1f
    val ux = (s.xs[i] - s.xs[i - 1]) / seg
    val uy = (s.ys[i] - s.ys[i - 1]) / seg
    val along = d - s.run[i - 1]
    return floatArrayOf(s.xs[i - 1] + ux * along, s.ys[i - 1] + uy * along, ux, uy)
}

/** The part of the centreline between two distances. */
private fun strokePortion(s: HeroStroke, d0: Float, d1: Float): androidx.compose.ui.graphics.Path {
    val path = androidx.compose.ui.graphics.Path()
    val a0 = maxOf(0f, d0)
    val a1 = minOf(s.len, d1)
    if (a1 <= a0) return path
    val first = strokePoint(s, a0)
    path.moveTo(first[0], first[1])
    for (i in s.xs.indices) if (s.run[i] > a0 && s.run[i] < a1) path.lineTo(s.xs[i], s.ys[i])
    val last = strokePoint(s, a1)
    path.lineTo(last[0], last[1])
    return path
}

/** THE pen easing: a short gather, a fast middle, a long soft landing. Every stroke uses it. */
private val PEN = androidx.compose.animation.core.CubicBezierEasing(0.55f, 0.05f, 0.15f, 1f)
private fun prog(t: Float, a: Float, b: Float) = ((t - a) / (b - a)).coerceIn(0f, 1f)
private fun inOutCubic(k: Float) = if (k < 0.5f) 4f * k * k * k else 1f - (-2f * k + 2f).let { it * it * it } / 2f
/** On while a stroke moves, gone just after it lands. */
private fun alive(l: Float, from: Float, to: Float) = prog(l, from, from + 0.04f) * (1f - prog(l, to - 0.12f, to + 0.08f))

/** One ribbon of nine across a stroke: its colour (an index into the lane colours), its place
 *  across the stroke, how late it starts and how long its glint is. Fixed, so every launch is alike. */
private class Lane(val colour: Int, val off: Float, val delay: Float, val glint: Float)
private val HERO_LANES: List<Lane> = run {
    var seed = 1234L
    fun rnd(): Float { seed = seed * 16807L % 2147483647L; return seed / 2147483647f }
    val order = intArrayOf(1, 2, 0, 4, 3, 1, 2, 0, 3)
    List(order.size) { j -> Lane(order[j], (j + 0.5f) / order.size - 0.5f, rnd() * 0.07f, 0.3f + rnd() * 0.7f) }
}

/** The ribbons' five colours: the theme's ramp from its middle to its brightest. */
private fun heroLaneColours(palette: Palette): List<Color> {
    val r = palette.ramp
    if (r.size < 3) return List(5) { Color(palette.fg) }
    return listOf(0.45f, 0.6f, 0.75f, 0.9f, 1f).map { Color(r[((r.size - 1) * it).toInt()]) }
}

/** Seconds into letter [i]'s own run. */
private fun letterClock(ms: Float, i: Int) = ms / 1000f - (HERO_TRACE_START + i * HERO_LETTER_STEP)

/** The traced ink: what each letter's strokes have laid down so far, in the name's colours. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.traceInk(ms: Float, letters: List<HeroLetter>, brush: Brush) {
    for ((i, letter) in letters.withIndex()) {
        val l = letterClock(ms, i)
        if (l <= 0f) continue
        if (l >= HERO_LETTER_DUR) { drawPath(letter.glyph, brush); continue }
        clipPath(letter.glyph) {
            for (s in letter.strokes) {
                val inked = s.len * PEN.transform(prog(l, s.from + 0.10f, s.to + 0.14f))
                if (inked > 0f) drawPath(strokePortion(s, 0f, inked), brush,
                    style = androidx.compose.ui.graphics.drawscope.Stroke(s.width, cap = androidx.compose.ui.graphics.StrokeCap.Butt,
                        join = androidx.compose.ui.graphics.StrokeJoin.Round))
            }
        }
        val seal = inOutCubic(prog(l, HERO_LETTER_DUR - 0.18f, HERO_LETTER_DUR))
        if (seal > 0f) drawPath(letter.glyph, brush, alpha = seal)
    }
}

/** The light: ribbons racing ahead of the ink inside the glyph, a glint ahead of each, a spark on
 *  the head of every stroke, all in the theme's colours. Drawn over the lava, so they stay their own. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.traceLight(
    ms: Float, letters: List<HeroLetter>, colours: List<Color>, hot: Color, fontPx: Float,
) {
    val plus = androidx.compose.ui.graphics.BlendMode.Plus
    for ((i, letter) in letters.withIndex()) {
        val l = letterClock(ms, i)
        if (l <= 0f || l >= HERO_LETTER_DUR) continue
        for (s in letter.strokes) {
            val start = strokePoint(s, 0f)
            val laneW = s.width / HERO_LANES.size
            val inked = s.len * PEN.transform(prog(l, s.from + 0.10f, s.to + 0.14f))
            for (lane in HERO_LANES) {
                val h = s.len * PEN.transform(prog(l, s.from + lane.delay, s.to - 0.06f + lane.delay))
                if (h <= inked) continue
                val dx = -start[3] * lane.off * s.width
                val dy = start[2] * lane.off * s.width
                val c = colours[lane.colour % colours.size]
                clipPath(letter.glyph) {
                    translate(dx, dy) {
                        drawPath(strokePortion(s, inked, h), c, style = androidx.compose.ui.graphics.drawscope.Stroke(laneW * 1.15f))
                    }
                }
                val glow = alive(l, s.from + lane.delay, s.to + lane.delay)
                if (glow > 0f) {
                    val reach = lane.glint * fontPx * 0.35f
                    val tip = strokePoint(s, h + reach * glow)
                    drawLine(c.copy(alpha = 0.75f * glow),
                        androidx.compose.ui.geometry.Offset(tip[0] + dx, tip[1] + dy),
                        androidx.compose.ui.geometry.Offset(tip[0] + dx - tip[2] * reach, tip[1] + dy - tip[3] * reach),
                        strokeWidth = 1.2.dp.toPx(), blendMode = plus)
                }
            }
            val on = 0.8f * alive(l, s.from, s.to)
            if (on <= 0f) continue
            val head = strokePoint(s, s.len * PEN.transform(prog(l, s.from, s.to)))
            val at = androidx.compose.ui.geometry.Offset(head[0], head[1])
            val angle = Math.toDegrees(kotlin.math.atan2(head[3], head[2]).toDouble()).toFloat()
            val reach = fontPx * 0.5f
            withTransform({ rotate(angle, at); scale(1f, 0.20f, at) }) {
                drawCircle(Brush.radialGradient(listOf(hot.copy(alpha = on), Color.Transparent), at, reach), reach, at, blendMode = plus)
            }
            withTransform({ rotate(angle, at); scale(1f, 0.07f, at) }) {
                drawCircle(Brush.radialGradient(listOf(hot.copy(alpha = on), Color.Transparent), at, reach * 0.75f), reach * 0.75f, at, blendMode = plus)
            }
            val core = fontPx * 0.11f
            drawCircle(Brush.radialGradient(listOf(hot.copy(alpha = 0.8f * on), Color.Transparent), at, core), core, at, blendMode = plus)
        }
    }
}

/** The streak's idle: every HERO_IDLE_EVERY seconds the pen runs one letter's strokes again, as a
 *  soft light inside the ink and a dim spark on its head, a different letter each time. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.traceIdle(time: Float, letters: List<HeroLetter>, hot: Color, fontPx: Float) {
    val turn = (time / HERO_IDLE_EVERY).toInt()
    val l = time - turn * HERO_IDLE_EVERY - 1f
    if (l <= 0f || l >= HERO_LETTER_DUR) return
    val letter = letters[(turn * 5 + 2) % letters.size]
    val plus = androidx.compose.ui.graphics.BlendMode.Plus
    for (s in letter.strokes) {
        val on = 0.45f * alive(l, s.from, s.to)
        if (on <= 0f) continue
        val h = s.len * PEN.transform(prog(l, s.from, s.to))
        val reach = fontPx * 0.6f
        clipPath(letter.glyph) {
            drawPath(strokePortion(s, h - reach, h), Brush.linearGradient(listOf(Color.Transparent, hot.copy(alpha = on)),
                strokePoint(s, h - reach).let { androidx.compose.ui.geometry.Offset(it[0], it[1]) },
                strokePoint(s, h).let { androidx.compose.ui.geometry.Offset(it[0], it[1]) }),
                style = androidx.compose.ui.graphics.drawscope.Stroke(s.width), blendMode = plus)
        }
        val head = strokePoint(s, h)
        val at = androidx.compose.ui.geometry.Offset(head[0], head[1])
        val angle = Math.toDegrees(kotlin.math.atan2(head[3], head[2]).toDouble()).toFloat()
        withTransform({ rotate(angle, at); scale(1f, 0.2f, at) }) {
            drawCircle(Brush.radialGradient(listOf(hot.copy(alpha = on), Color.Transparent), at, fontPx * 0.4f), fontPx * 0.4f, at, blendMode = plus)
        }
    }
}

/** The streak's idle for a name with no stroke table: the beam crosses the word once, faint, now and then. */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.streakIdle(
    time: Float, box: androidx.compose.ui.geometry.Rect, bands: FloatArray, rtl: Boolean, hot: Color,
) {
    val n = bands.size + 1
    val t = (time % HERO_IDLE_EVERY - 1f) * 1000f + HERO_STREAK_START
    if (t < HERO_STREAK_START - 120f || t > streakEnd(n) + 450f) return
    val x = streakAt(t, box, bands, rtl)
    val on = 0.4f * (((t - HERO_STREAK_START + 120f) / 120f).coerceIn(0f, 1f)) * (1f - (t - streakEnd(n)) / 450f).coerceIn(0f, 1f)
    val top = box.top - box.height * 0.15f
    val tall = box.height * 1.3f
    val wide = 16.dp.toPx()
    drawRect(Brush.horizontalGradient(listOf(Color.Transparent, hot.copy(alpha = on), Color.Transparent), x - wide, x + wide),
        androidx.compose.ui.geometry.Offset(x - wide, top), androidx.compose.ui.geometry.Size(2 * wide, tall),
        blendMode = androidx.compose.ui.graphics.BlendMode.SrcAtop)
}

/** The equaliser's idle: its intro, now and then. Every HERO_IDLE_EVERY seconds a wave crosses the
 *  word left to right inside the letters, like an LED meter: each column drops by whole square
 *  cells to its own depth, new every pass, and climbs back cell by cell. The cells it leaves are
 *  black (2026-12-09: black cubes, not a lit edge; nothing drawn outside the word). */
private fun androidx.compose.ui.graphics.drawscope.DrawScope.barsIdle(time: Float, box: androidx.compose.ui.geometry.Rect) {
    val (cw, cols) = barColumns(box)
    val turn = (time / HERO_IDLE_EVERY).toInt()
    val t = time - turn * HERO_IDLE_EVERY - 1f
    if (t < 0f || t > 2.6f) return
    val cells = maxOf(1, (box.height / cw).toInt())
    for (c in 0 until cols) {
        val u = (t - 1.3f * c / maxOf(1, cols - 1)) / 1.1f
        if (u <= 0f || u >= 1f) continue
        // Down fast, back up slower, like a bar after a hit; how deep is the column's own, new each pass.
        val shape = if (u < 0.25f) kotlin.math.sin(Math.PI.toFloat() / 2f * u / 0.25f) else 1f - inOutCubic((u - 0.25f) / 0.75f)
        val r = (kotlin.math.sin(c * 12.9898f + turn * 78.233f) * 43758.547f).let { it - kotlin.math.floor(it) }
        val depth = 0.35f + 0.55f * r
        val drop = kotlin.math.round(shape * depth * cells).toInt()
        if (drop <= 0) continue
        val l = box.left + c * cw
        val w = minOf(cw, box.right - l)
        drawRect(Color.Black, androidx.compose.ui.geometry.Offset(l, box.top - box.height),
            androidx.compose.ui.geometry.Size(w, box.height + drop * cw),
            blendMode = androidx.compose.ui.graphics.BlendMode.SrcAtop)
    }
}

/** How often the streak's idle runs a letter again, in seconds. */
private const val HERO_IDLE_EVERY = 7f

private const val HERO_STREAK_START = 300f
private const val HERO_BARS_START = 900f
private const val HERO_BARS_SPAN = 1100f
private const val HERO_BARS_LOCK_MS = 170f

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
private const val HERO_STEP_MAX_MS = 50f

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
            if (query.isEmpty()) Text(hint, color = palette.soft(0.4f), fontSize = 15.sp)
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
