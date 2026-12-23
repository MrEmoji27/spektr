@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package dev.spektr

import androidx.compose.ui.graphics.toArgb
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.semantics.Role
import androidx.compose.foundation.selection.selectable
import kotlinx.coroutines.launch
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.foundation.horizontalScroll
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.mutableStateMapOf
import androidx.activity.compose.BackHandler
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.core.Animatable
import androidx.compose.animation.core.LinearEasing
import androidx.compose.animation.core.MutableTransitionState
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.slideInHorizontally
import androidx.compose.animation.slideInVertically
import androidx.compose.animation.slideOutVertically
import androidx.compose.material3.Icon
import androidx.compose.ui.draw.clip
import androidx.compose.ui.draw.shadow
import androidx.compose.ui.input.pointer.PointerEventPass
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.animation.Crossfade
import androidx.compose.animation.core.tween
import androidx.compose.foundation.Canvas
import androidx.compose.ui.draw.drawWithContent
import androidx.compose.ui.graphics.BlendMode
import androidx.compose.ui.graphics.BlurEffect
import androidx.compose.ui.graphics.TileMode
import androidx.compose.ui.graphics.layer.drawLayer
import androidx.compose.ui.graphics.rememberGraphicsLayer
import androidx.compose.foundation.layout.BoxWithConstraints
import androidx.compose.foundation.layout.FlowRow
import androidx.compose.foundation.layout.fillMaxHeight
import androidx.compose.foundation.lazy.grid.GridCells
import androidx.compose.foundation.lazy.grid.GridItemSpan
import androidx.compose.foundation.lazy.grid.LazyVerticalGrid
import androidx.compose.foundation.lazy.grid.rememberLazyGridState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.background
import androidx.compose.foundation.border
import androidx.compose.foundation.clickable
import androidx.compose.foundation.interaction.MutableInteractionSource
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.layout.defaultMinSize
import androidx.compose.foundation.layout.widthIn
import androidx.compose.ui.window.Dialog
import androidx.compose.foundation.layout.PaddingValues
import androidx.compose.ui.graphics.vector.ImageVector
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Slider
import androidx.compose.material3.SliderDefaults
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateListOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.SideEffect
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.draw.alpha
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.geometry.Size
import androidx.compose.ui.graphics.Color
import androidx.compose.animation.togetherWith
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.ui.focus.FocusRequester
import androidx.compose.ui.graphics.compositeOver
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
import androidx.compose.foundation.layout.offset
import androidx.compose.ui.platform.LocalView
import androidx.compose.ui.text.AnnotatedString
import androidx.compose.ui.text.SpanStyle
import androidx.compose.ui.text.TextStyle
import androidx.compose.ui.text.buildAnnotatedString
import androidx.compose.ui.text.withStyle
import androidx.compose.ui.text.font.Font
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.rememberTextMeasurer
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.compose.ui.viewinterop.AndroidView
import androidx.core.content.res.ResourcesCompat
import android.opengl.GLSurfaceView
import kotlin.math.ln
import kotlin.math.pow

/** Which sheet, if any, is open. */
private enum class Sheet { None, Mode, Theme, ThemeEditor, Font, Settings, Changelog, Licences }

/** The changelog, as shipped in the APK's assets. */
@Composable
private fun rememberChangelog(): List<String> {
    val context = LocalContext.current
    return remember {
        runCatching {
            reflow(context.assets.open("CHANGELOG.md").bufferedReader().readLines())
        }.getOrElse { listOf("The changelog did not ship with this build.") }
    }
}

/** The changelog is wrapped at 100 columns in the file; on screen each of those breaks showed as a line ending mid-sentence. */
private fun reflow(lines: List<String>): List<String> {
    val out = mutableListOf<String>()
    for (raw in lines) {
        val line = raw.trimEnd()
        val starts = line.isBlank() || line.startsWith("#") || line.startsWith("- ") || line.startsWith("|")
        val prev = out.lastOrNull()
        if (!starts && prev != null && prev.isNotBlank() && !prev.startsWith("#") && !prev.startsWith("|")) {
            out[out.size - 1] = prev + " " + line.trim()
        } else {
            out += line
        }
    }
    return out
}

/** Just enough Markdown to read a changelog, and no more. */
private fun markdownLine(raw: String): AnnotatedString = buildAnnotatedString {
    var text = raw.trimEnd()
    var indent = ""
    if (text.startsWith("- ")) {
        indent = "  •  "
        text = text.removePrefix("- ")
    }
    append(indent)
    val parts = text.replace("`", "").split("**")
    parts.forEachIndexed { i, part ->
        if (i % 2 == 1) {
            withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(part) }
        } else {
            append(part)
        }
    }
}

/** The v2 screen: loading, idle (pick and start), or the grid with chrome. */
@Composable
fun SpektrScreen(onStartCapture: () -> Unit, onStopCapture: () -> Unit) {
    val engine = EngineManager.engine
    val error = EngineManager.error
    val palette = EngineManager.palette
    val capturing = CaptureController.live

    val view = LocalView.current
    // Capturing, or the home screen as a screensaver: the screen stays awake.
    val awake = capturing || EngineManager.screensaver
    LaunchedEffect(awake) {
        view.keepScreenOn = awake
    }

    // OLED protection: a slow orbit of a few pixels, stepped every two seconds. The renderers read
    // OledShift themselves; here the controls and the word overlays follow it (GL's y runs up).
    val shiftDensity = LocalDensity.current
    val ampPx = remember(shiftDensity) { with(shiftDensity) { OLED_SHIFT_DP.dp.roundToPx() } }
    var shift by remember { mutableStateOf(androidx.compose.ui.unit.IntOffset.Zero) }
    val shiftOn = EngineManager.oledShift
    LaunchedEffect(shiftOn, ampPx) {
        while (true) {
            OledShift.step(System.currentTimeMillis(), ampPx, shiftOn)
            shift = androidx.compose.ui.unit.IntOffset(OledShift.dx, -OledShift.dy)
            if (!shiftOn) break
            kotlinx.coroutines.delay(2000)
        }
    }
    val shifted = Modifier.offset { shift }

    // Once per process: the app's own start screen, while Python loads and a moment after.
    var introDone by remember { mutableStateOf(false) }
    Surface(color = Color(palette?.bg ?: 0xFF000000.toInt()), modifier = Modifier.fillMaxSize()) {
        if (error == null && engine != null && palette != null) {
            GridView(palette)
            if (EngineManager.lyricScript == "native") {
                AndroidView(
                    factory = { LyricOverlay(it) },
                    update = { it.ramp = palette.ramp; it.invalidate() },
                    modifier = Modifier.fillMaxSize().then(shifted),
                )
            }
            // Lyrics and Lyric Line as real text (LyricStage); the grid under them keeps only the backdrop.
            if (EngineManager.lyricText == "real" && EngineManager.mode in EngineManager.STAGE_MODES) {
                AndroidView(
                    factory = { LyricStage(it) },
                    update = { it.ramp = palette.ramp; it.quiet = palette.quietAccent; it.invalidate() },
                    modifier = Modifier.fillMaxSize().then(shifted),
                )
            }
        }
        when {
            error != null -> ErrorView(error)
            engine == null || palette == null -> if (introDone) LoadingView() else Unit
            EngineManager.debugClean -> Unit                 // a clean clip: the picture alone
            else -> Crossfade(targetState = capturing && !CaptureController.gliding, modifier = shifted,
                animationSpec = tween(if (CaptureController.gliding) 900 else 300), label = "controls") { live ->
                if (live) CaptureView(engine, palette, onStopCapture) else IdleView(engine, palette, onStartCapture)
            }
        }
        if (introDone && palette != null && !EngineManager.debugClean) {
            if (EngineManager.flashNote) FlashNote(palette) else AccessNote(palette)
        }
        if (!introDone && error == null) {
            StartScreen(
                ramp = EngineManager.introRamp,
                bg = EngineManager.introBg,
                ready = engine != null && palette != null,
                onDone = { introDone = true; heroIntroDone = true },
            )
        }
    }
}

@Composable
private fun LoadingView() {
    Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(16.dp)) {
            CircularProgressIndicator(color = Color(0xFFb8bb26))
            Text("starting python engine…", color = Color(0xFFebdbb2), fontSize = 14.sp)
        }
    }
}

@Composable
private fun ErrorView(message: String) {
    Box(Modifier.fillMaxSize().padding(24.dp), contentAlignment = Alignment.Center) {
        Column(horizontalAlignment = Alignment.CenterHorizontally) {
            Text("engine failed to start", color = Color(0xFFfb4934), fontSize = 16.sp)
            Text(message, color = Color(0xFFebdbb2), fontSize = 13.sp)
        }
    }
}

/** Narrower than this, the bar's chips drop their words and keep their icons. */
private val COMPACT_BAR = 820.dp

/** The capture controls hide themselves this long after the last touch. */
private const val HIDE_MS = 4000

private const val WATERMARK = 0.45f

/** How far OLED protection moves everything, each way. */
private const val OLED_SHIFT_DP = 3

/** Untouched this long on the home screen, it rests as a screensaver. */
private const val REST_AFTER_MS = 20_000L

/** The family a mode belongs to, as the pickers title it. */
private fun familyOf(engine: PyEngine, mode: String): String =
    engine.groups[mode]?.let { GROUP_TITLES[it] ?: it }.orEmpty()

/** Mode, theme, shuffle, font: the same chips at home and while capturing. */
@Composable
private fun ModeControls(engine: PyEngine, palette: Palette, compact: Boolean, onSheet: (Sheet) -> Unit) {
    ModeStepper(
        palette, EngineManager.mode, familyOf(engine, EngineManager.mode), compact,
        onPrev = { EngineManager.cycleMode(-1) },
        onOpen = { onSheet(Sheet.Mode) },
        onNext = { EngineManager.cycleMode(1) },
    )
    if (NowPlaying.canControl) MediaStepper(palette)
    Chip(if (compact) "" else EngineManager.shownTheme, palette, leading = { ThemeDot(palette) },
        description = "theme: ${EngineManager.shownTheme}") { onSheet(Sheet.Theme) }
    val on = EngineManager.shuffle
    Chip(if (compact) "" else "shuffle", palette, icon = ShellIcons.Shuffle, emphasis = on,
        description = "shuffle", on = on) { EngineManager.useShuffle(!on) }
    if (EngineManager.hasFontChoice) {
        Chip(if (compact) "" else "font", palette, icon = ShellIcons.Font, description = "font") { onSheet(Sheet.Font) }
    }
}

/** "made by zemo"; seven taps unlock the classic, grid-drawn lyric modes (a "classic lyrics" row in settings). */
@Composable
private fun MadeBy(palette: Palette) {
    val context = LocalContext.current
    var taps by remember { mutableStateOf(0) }
    Text(
        "made by zemo",
        color = palette.soft(0.55f),
        fontSize = 13.sp,
        modifier = Modifier.clickable(
            interactionSource = remember { MutableInteractionSource() },
            indication = null,
        ) {
            if (EngineManager.classicLyrics) return@clickable
            taps += 1
            val left = EngineManager.CLASSIC_TAPS - taps
            when {
                left <= 0 -> {
                    EngineManager.unlockClassicLyrics()
                    android.widget.Toast.makeText(context, "classic lyrics unlocked: see settings",
                        android.widget.Toast.LENGTH_SHORT).show()
                }
                left <= 3 -> android.widget.Toast.makeText(context, "$left more",
                    android.widget.Toast.LENGTH_SHORT).show()
            }
        },
    )
}

@Composable
private fun IdleView(engine: PyEngine, palette: Palette, onStart: () -> Unit) {
    var sheet by remember { mutableStateOf(Sheet.None) }

    // The screensaver: left untouched on home with no panel open, the name, the deck and the hint
    // fade away (nothing still on an OLED for hours) and the mode rises to fill the screen. Any
    // touch brings home back; the first touch only wakes it, it presses nothing.
    var resting by remember { mutableStateOf(false) }
    var poke by remember { mutableStateOf(0) }
    val saver = EngineManager.screensaver
    LaunchedEffect(poke, sheet, saver) {
        if (resting) {
            resting = false
            CaptureController.homeRest(false)
        }
        if (!saver || sheet != Sheet.None) return@LaunchedEffect
        kotlinx.coroutines.delay(REST_AFTER_MS)
        resting = true
        CaptureController.homeRest(true)
    }
    androidx.compose.runtime.DisposableEffect(Unit) {
        onDispose { CaptureController.homeRest(false) }
    }
    val shown by androidx.compose.animation.core.animateFloatAsState(
        if (resting) 0f else 1f, tween(if (resting) 1200 else 300), label = "rest")

    BoxWithConstraints(Modifier.fillMaxSize().pointerInput(Unit) {
        awaitPointerEventScope {
            while (true) {
                val e = awaitPointerEvent(PointerEventPass.Initial)
                if (e.type == androidx.compose.ui.input.pointer.PointerEventType.Press) {
                    if (resting) e.changes.forEach { it.consume() }
                    poke++
                }
            }
        }
    }) {
        val compact = maxWidth < COMPACT_BAR
        Column(
            Modifier.align(Alignment.TopCenter).padding(top = maxHeight * 0.2f)
                .graphicsLayer { alpha = shown },
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(4.dp),
        ) {
            HeroWordmark(palette)
            MadeBy(palette)
        }
        Column(
            Modifier.align(Alignment.BottomCenter).padding(bottom = 28.dp, start = 12.dp, end = 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            CaptureTrouble(palette)
            Box(Modifier.graphicsLayer { alpha = shown }) { LyricAccessHint(palette) }
            AnimatedVisibility(
                visible = sheet == Sheet.None && !resting,
                enter = fadeIn(tween(220)) + slideInVertically(tween(260)) { it / 2 },
                exit = if (resting) fadeOut(tween(1200)) else fadeOut(tween(180)) + slideOutVertically(tween(220)) { it / 2 },
            ) {
                ControlBar(palette) {
                    ModeControls(engine, palette, compact) { sheet = it }
                    Chip(if (EngineManager.deck == "boxed" && !compact) "settings" else "", palette,
                        icon = ShellIcons.Settings, description = "settings") { sheet = Sheet.Settings }
                    BarDivider(palette)
                    Chip(if (compact) "start" else "start capture", palette, icon = ShellIcons.Play,
                        kind = ChipKind.Accent, onClick = onStart)
                }
            }
        }
    }
    Pickers(engine, palette, sheet) { sheet = it }
}

@Composable
private fun CaptureView(engine: PyEngine, palette: Palette, onStop: () -> Unit) {
    val stopping = CaptureController.state == CaptureController.State.Stopping
    var sheet by remember { mutableStateOf(Sheet.None) }
    var chrome by remember { mutableStateOf(true) }
    var poke by remember { mutableStateOf(0) }
    val left = remember { Animatable(1f) }
    LaunchedEffect(chrome, poke, sheet, stopping) {
        left.snapTo(1f)
        if (chrome && sheet == Sheet.None && !stopping) {
            left.animateTo(0f, tween(HIDE_MS, easing = LinearEasing))
            chrome = false
        }
    }
    val fg = Color(palette.fg)

    BoxWithConstraints(Modifier.fillMaxSize()) {
        val compact = maxWidth < COMPACT_BAR
        Box(
            Modifier.fillMaxSize().clickable(
                interactionSource = remember { MutableInteractionSource() },
                indication = null,
            ) { chrome = !chrome; poke++ }
                .semantics { contentDescription = "show or hide the controls" }
        )
        AnimatedVisibility(
            visible = chrome,
            enter = fadeIn(tween(220)),
            exit = fadeOut(tween(320)),
            modifier = Modifier.align(Alignment.TopStart),
        ) {
            val (name, family) = heroName()
            // The name over the picture: a watermark, faint on purpose.
            Text(name, color = fg.copy(alpha = WATERMARK), fontSize = 18.sp, fontWeight = FontWeight.Bold,
                fontFamily = family, letterSpacing = 0.7.sp,
                modifier = Modifier.padding(start = 16.dp, top = 10.dp)
                    .clickable(
                        interactionSource = remember { MutableInteractionSource() },
                        indication = null,
                    ) {
                        poke++
                        if (EngineManager.songLanguage in HERO_NAMES) EngineManager.heroLocal = !EngineManager.heroLocal
                    }
                    .padding(12.dp))
        }
        Column(
            Modifier.align(Alignment.BottomCenter).padding(bottom = 20.dp, start = 12.dp, end = 12.dp),
            horizontalAlignment = Alignment.CenterHorizontally,
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            // Always shown, bar or not: without access a lyric mode can only say "no song".
            LyricAccessHint(palette)
            AnimatedVisibility(
                visible = chrome && sheet == Sheet.None,
                enter = fadeIn(tween(220)) + slideInVertically(tween(260)) { it / 2 },
                exit = fadeOut(tween(320)) + slideOutVertically(tween(320)) { it / 2 },
            ) {
                Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    ControlBar(palette, Modifier.pointerInput(Unit) {
                        awaitPointerEventScope {
                            while (true) {
                                awaitPointerEvent(PointerEventPass.Initial)
                                poke++
                            }
                        }
                    }) {
                        ModeControls(engine, palette, compact) { sheet = it }
                        if (EngineManager.mode !in EngineManager.scenes && !EngineManager.onStage) {
                            Chip(if (compact) "" else "smooth", palette, icon = ShellIcons.Smooth,
                                emphasis = EngineManager.smooth, description = "smooth", on = EngineManager.smooth) {
                                EngineManager.useSmooth(!EngineManager.smooth)
                            }
                        }
                        Chip(if (EngineManager.deck == "boxed" && !compact) "settings" else "", palette,
                            icon = ShellIcons.Settings, description = "settings") { sheet = Sheet.Settings }
                        BarDivider(palette)
                        Chip(if (stopping) "stop now" else "stop", palette, icon = ShellIcons.Stop,
                            kind = ChipKind.Accent, onClick = onStop)
                    }
                    Box(Modifier.width(120.dp).height(3.dp).background(fg.copy(alpha = 0.15f), RoundedCornerShape(2.dp))) {
                        Box(Modifier.fillMaxHeight().fillMaxWidth(left.value).background(fg.copy(alpha = 0.5f), RoundedCornerShape(2.dp)))
                    }
                }
            }
        }
    }
    Pickers(engine, palette, sheet) { sheet = it }
}

/** Once, the first time notification access is on: what spektr reads, what it sends to find lyrics, and where to turn it off. */
@Composable
private fun AccessNote(palette: Palette) {
    if (!NowPlaying.firstNote) return
    val fg = Color(palette.fg)
    val close = { NowPlaying.noteSeen() }
    Dialog(onDismissRequest = close) {
        Column(
            Modifier.widthIn(max = 380.dp)
                .background(Color(palette.bg), RoundedCornerShape(20.dp))
                .border(1.dp, fg.copy(alpha = 0.18f), RoundedCornerShape(20.dp))
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text("lyrics are on", color = fg, fontSize = 17.sp, fontWeight = FontWeight.Medium)
            Text(
                "spektr can now see the song that is playing: its title, artist and position. " +
                    "It reads nothing else from your notifications.",
                color = palette.soft(0.72f), fontSize = 13.sp, lineHeight = 18.sp,
            )
            Text(
                "To find the words it sends the title, artist and length to lyric sites: " +
                    "lrclib.net, NetEase, QQ Music, Kugou, Kuwo and JioSaavn. No account, no id.",
                color = palette.soft(0.72f), fontSize = 13.sp, lineHeight = 18.sp,
            )
            Text(
                "Turn it off any time: settings, lyrics, song titles.",
                color = palette.soft(0.72f), fontSize = 13.sp, lineHeight = 18.sp,
            )
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                Chip("ok", palette, kind = ChipKind.Accent, onClick = close)
            }
        }
    }
}

/** Once, on the first home screen: some modes flash, and which. The names are modes/__init__.py's FLASHES. */
@Composable
private fun FlashNote(palette: Palette) {
    val fg = Color(palette.fg)
    val close = { EngineManager.flashNoteSeen() }
    Dialog(onDismissRequest = close) {
        Column(
            Modifier.widthIn(max = 380.dp)
                .background(Color(palette.bg), RoundedCornerShape(20.dp))
                .border(1.dp, fg.copy(alpha = 0.18f), RoundedCornerShape(20.dp))
                .padding(20.dp),
            verticalArrangement = Arrangement.spacedBy(10.dp),
        ) {
            Text("some modes flash", color = fg, fontSize = 17.sp, fontWeight = FontWeight.Medium)
            for (line in listOf(
                "With fast music some modes flash more than three times a second. If flashing light can " +
                    "start a seizure for you, leave these alone:",
                FLASHING_MODES,
                "Others can flash too: this was measured, not certified. Shuffle picks from all of them. " +
                    "This note stays in settings, about.",
            )) Text(line, color = palette.soft(0.72f), fontSize = 13.sp, lineHeight = 18.sp)
            Row(Modifier.fillMaxWidth(), horizontalArrangement = Arrangement.End) {
                Chip("ok", palette, kind = ChipKind.Accent, onClick = close)
            }
        }
    }
}

private const val FLASHING_MODES = "Arcs, Bars, Bricks, Chladni Extreme, Chladni Flow, Columns, Dither Storm, " +
    "Dither Storm Extreme, Flame, Ladder, Mirror, Pulse, Radial, Scatter, VU."

/** Capture did not start, or broke off: why, over the deck, read out once. A tap acts on it and clears it. */
@Composable
private fun CaptureTrouble(palette: Palette) {
    val note = EngineManager.captureNote ?: return
    val context = LocalContext.current
    Box(Modifier.semantics { liveRegion = LiveRegionMode.Polite }) {
        Chip(note.says, palette, icon = ShellIcons.Info, kind = ChipKind.Accent) {
            EngineManager.captureNote = null
            if (note == CaptureNote.NoMicrophone) runCatching {
                context.startActivity(
                    android.content.Intent(android.provider.Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                        android.net.Uri.fromParts("package", context.packageName, null)))
            }
        }
    }
}

/** For a lyric mode without notification access: why there is no song, and the button that fixes it. */
@Composable
private fun LyricAccessHint(palette: Palette) {
    if (EngineManager.mode !in EngineManager.LYRIC_MODES || NowPlaying.granted) return
    val context = LocalContext.current
    Chip("lyrics need the song title: allow notification access", palette, icon = ShellIcons.Note,
        kind = ChipKind.Accent) {
        NowPlaying.openSettings(context)
    }
}

/** A panel on the right, not a bottom sheet. */
@Composable
private fun Pickers(engine: PyEngine, palette: Palette, sheet: Sheet, onSheet: (Sheet) -> Unit) {
    if (sheet == Sheet.None) return
    LaunchedEffect(sheet) {
        if (sheet == Sheet.Theme) EngineManager.loadSwatches()
        if (sheet == Sheet.Font && !EngineManager.onStage) EngineManager.loadFontsFor()
        if (sheet != Sheet.Font) EngineManager.pruneFaces()
    }
    BackHandler { onSheet(Sheet.None) }
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val quiet = remember { MutableInteractionSource() }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val wide = maxWidth > 700.dp
        val panelWidth = when {
            !wide -> maxWidth - 16.dp
            sheet == Sheet.Settings -> (maxWidth * 0.64f).coerceIn(560.dp, 900.dp)
            else -> (maxWidth * 0.42f).coerceIn(420.dp, 680.dp)
        }
        val ownHeader = sheet == Sheet.Settings
        // The font sheet is a card (2026-12-09): narrower, 90 % tall, centred on the
        // right edge, an accent border; the lyrics it changes stay in sight beside it.
        val card = sheet == Sheet.Font
        val accent = palette.accent()
        val shape = RoundedCornerShape(if (card) 22.dp else 20.dp)
        val shown = remember { MutableTransitionState(false).apply { targetState = true } }
        Box(
            Modifier.fillMaxSize()
                .background(Color.Black.copy(alpha = if (wide) 0.2f else 0.55f))
                .clickable(interactionSource = quiet, indication = null) { onSheet(Sheet.None) }
                .semantics { contentDescription = "close" }
        )
        AnimatedVisibility(
            visibleState = shown,
            enter = fadeIn(tween(180)) + slideInHorizontally(tween(260)) { it / 4 },
            modifier = Modifier.align(Alignment.CenterEnd),
        ) {
        Column(
            Modifier
                .padding(if (card) 16.dp else 8.dp)
                .width(if (card && wide) (maxWidth * 0.46f).coerceIn(440.dp, 620.dp) else panelWidth)
                .then(if (card) Modifier.height(maxHeight * 0.9f) else Modifier.fillMaxHeight())
                .shadow(24.dp, shape, clip = false)
                .clip(shape)
                .background(if (card) accent.copy(alpha = 0.05f).compositeOver(bg) else bg, shape)
                .border(if (card) 1.5.dp else 1.dp, if (card) accent else fg.copy(alpha = 0.18f), shape)
                // Taps on the panel itself must not fall through to the scrim and close it.
                // Not a clickable: that made the whole panel one button to a screen reader.
                .pointerInput(Unit) { detectTapGestures { } }
                .padding(top = if (ownHeader) 0.dp else 14.dp),
        ) {
            if (!ownHeader) Row(
                Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 8.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                val title = when (sheet) {
                    Sheet.Mode -> "modes"
                    Sheet.Theme -> "themes"
                    Sheet.ThemeEditor -> "new theme"
                    Sheet.Font -> "font  ${EngineManager.mode}"
                    Sheet.Settings -> "settings"
                    Sheet.Changelog -> "what's new"
                    Sheet.Licences -> "licences"
                    Sheet.None -> ""
                }
                if (card) Text(
                    buildAnnotatedString {
                        withStyle(SpanStyle(color = accent, fontWeight = FontWeight.Bold)) { append("font") }
                        withStyle(SpanStyle(color = palette.soft(0.7f))) { append("  " + EngineManager.mode) }
                    },
                    fontSize = 20.sp, textAlign = TextAlign.Center,
                    modifier = Modifier.weight(1f).padding(start = 44.dp),
                ) else Text(
                    title, color = fg, fontSize = 24.sp, fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f),
                )
                Chip("", palette, icon = ShellIcons.Close, description = "close") { onSheet(Sheet.None) }
            }
            Box(Modifier.weight(1f).fillMaxWidth()) {
                when (sheet) {
                    Sheet.Mode -> ModeGrid(engine, palette) { EngineManager.selectMode(it) }
                    Sheet.Theme -> ThemeGrid(EngineManager.pickerThemes, EngineManager.swatches, palette,
                        onNew = { onSheet(Sheet.ThemeEditor) }) {
                        EngineManager.selectTheme(it)
                    }
                    Sheet.ThemeEditor -> ThemeEditor(palette) { onSheet(Sheet.Theme) }
                    Sheet.Font -> FontGrid(palette)
                    Sheet.Settings -> SettingsPages(palette, onSheet)
                    Sheet.Changelog -> ChangelogList(palette)
                    Sheet.Licences -> LicenceList(palette)
                    Sheet.None -> Unit
                }
            }
        }
        }
    }
}

/** One page of the settings: its key, its name in the menu, the line under its title, its icon. */
private data class SettingPage(val key: String, val name: String, val blurb: String, val icon: ImageVector)

private val SETTING_PAGES = listOf(
    SettingPage("lyrics", "lyrics", "Where the words come from and how they are drawn.", ShellIcons.Lyrics),
    SettingPage("picture", "picture", "What the screen shows and how it moves between things.", ShellIcons.Picture),
    SettingPage("motion", "motion", "How the bars move and how hard they answer the music.", ShellIcons.Motion),
    SettingPage("device", "device", "How spektr runs on this device.", ShellIcons.Device),
    SettingPage("about", "about", "This build of spektr.", ShellIcons.Info),
)

/** The settings, one page at a time: a menu down the left on a wide panel, tabs along the top on a narrow one. */
@Composable
private fun SettingsPages(palette: Palette, onSheet: (Sheet) -> Unit) {
    var page by androidx.compose.runtime.saveable.rememberSaveable { mutableStateOf(SETTING_PAGES.first().key) }
    val fg = Color(palette.fg)
    val context = LocalContext.current
    val app = remember { appVersion(context) }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        if (maxWidth >= SETTING_MENU_WIDE) {
            Row(Modifier.fillMaxSize()) {
                Column(
                    Modifier.width(196.dp).fillMaxHeight().padding(horizontal = 12.dp, vertical = 20.dp),
                    verticalArrangement = Arrangement.spacedBy(4.dp),
                ) {
                    Text("settings", color = fg, fontSize = 22.sp, fontWeight = FontWeight.Bold,
                        modifier = Modifier.padding(start = 12.dp, top = 4.dp, bottom = 16.dp))
                    for (p in SETTING_PAGES) MenuItem(p, p.key == page, palette) { page = p.key }
                    Spacer(Modifier.weight(1f))
                    Text("spektr ${app.release}", color = palette.soft(0.45f), fontSize = 12.sp,
                        modifier = Modifier.padding(start = 12.dp))
                }
                Box(Modifier.width(1.dp).fillMaxHeight().background(fg.copy(alpha = 0.08f)))
                SettingsPage(page, palette, onSheet, Modifier.weight(1f))
            }
        } else {
            Column(Modifier.fillMaxSize()) {
                Row(
                    Modifier.fillMaxWidth().padding(start = 20.dp, end = 20.dp, top = 14.dp, bottom = 4.dp),
                    verticalAlignment = Alignment.CenterVertically,
                ) {
                    Text("settings", color = fg, fontSize = 24.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                    Chip("", palette, icon = ShellIcons.Close, description = "close") { onSheet(Sheet.None) }
                }
                Row(Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 6.dp)) {
                    ChoiceRow(palette) {
                        for (p in SETTING_PAGES) Chip(p.name, palette, emphasis = p.key == page) { page = p.key }
                    }
                }
                SettingsPage(page, palette, onSheet, Modifier.weight(1f), header = false)
            }
        }
    }
}

/** A page of the settings menu: its icon and name, lit while that page is open. */
@Composable
private fun MenuItem(p: SettingPage, on: Boolean, palette: Palette, onClick: () -> Unit) {
    val fg = Color(palette.fg)
    val shape = RoundedCornerShape(12.dp)
    Row(
        Modifier.fillMaxWidth().height(44.dp).clip(shape)
            .background(if (on) fg.copy(alpha = 0.10f) else Color.Transparent, shape)
            .selectable(selected = on, role = Role.Tab, onClick = onClick)
            .semantics { contentDescription = p.name }
            .padding(horizontal = 12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        Icon(p.icon, contentDescription = null, tint = if (on) palette.accent() else fg.copy(alpha = 0.7f),
            modifier = Modifier.size(18.dp))
        Text(p.name, color = if (on) fg else palette.soft(0.72f), fontSize = 15.sp, fontWeight = FontWeight.Medium)
    }
}

/** One settings page: its title and the line under it, the close button, and its rows, scrolled from the top each time it opens. */
@Composable
private fun SettingsPage(page: String, palette: Palette, onSheet: (Sheet) -> Unit, modifier: Modifier, header: Boolean = true) {
    val fg = Color(palette.fg)
    val p = SETTING_PAGES.first { it.key == page }
    Column(modifier.fillMaxHeight()) {
        if (header) {
            Row(
                Modifier.fillMaxWidth().padding(start = 20.dp, end = 16.dp, top = 18.dp, bottom = 10.dp),
                verticalAlignment = Alignment.CenterVertically,
            ) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                    Text(p.name.replaceFirstChar { it.uppercase() }, color = fg, fontSize = 20.sp, fontWeight = FontWeight.Bold)
                    Text(p.blurb, color = palette.soft(0.6f), fontSize = 13.sp)
                }
                Chip("", palette, icon = ShellIcons.Close, description = "close") { onSheet(Sheet.None) }
            }
        }
        androidx.compose.runtime.key(page) {
            Column(Modifier.weight(1f).fillMaxWidth().verticalScroll(rememberScrollState())) {
                SettingsList(palette, onSheet, page)
            }
        }
    }
}

/** Wider than this, the settings panel shows its pages as a menu down the left. */
private val SETTING_MENU_WIDE = 640.dp

/** What this build is: the spektr release it belongs to, the Android app's own version, debug or not, when it was installed, and the device. */
private data class AppVersion(val release: String, val app: String, val debug: Boolean, val updated: String, val device: String) {
    fun text() = "spektr $release\nAndroid app $app\nupdated $updated\n$device"
}

private fun appVersion(context: android.content.Context): AppVersion {
    val info = runCatching { context.packageManager.getPackageInfo(context.packageName, 0) }.getOrNull()
    val release = runCatching {
        com.chaquo.python.Python.getInstance().getModule("spektr_audio").get("__version__").toString()
    }.getOrDefault("?")
    val debug = (context.applicationInfo.flags and android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0
    val updated = info?.lastUpdateTime?.let {
        java.text.SimpleDateFormat("d MMM yyyy", java.util.Locale.ENGLISH).format(java.util.Date(it))
    } ?: "?"
    val maker = android.os.Build.MANUFACTURER.lowercase().replaceFirstChar { it.uppercase() }
    val model = android.os.Build.MODEL.removePrefix(android.os.Build.MANUFACTURER).removePrefix(maker).trim()
    val device = "$maker $model · Android ${android.os.Build.VERSION.RELEASE}"
    return AppVersion(release, info?.versionName ?: "?", debug, updated, device)
}

/** The about page: the name, the release and whether this is a debug build; the build's facts; what's new, the licences, a copy of the facts; and what spektr keeps. */
@Composable
private fun AboutPage(palette: Palette, onSheet: (Sheet) -> Unit) {
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val accent = palette.accent()
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current
    val v = remember { appVersion(context) }
    val card = RoundedCornerShape(16.dp)
    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 6.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        Row(
            Modifier.fillMaxWidth().clip(card).background(fg.copy(alpha = 0.05f), card).padding(horizontal = 20.dp, vertical = 20.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("spektr", color = accent, fontSize = 26.sp, fontFamily = heroLatin(context))
                Text("made by zemo", color = palette.soft(0.62f), fontSize = 13.5.sp)
            }
            Column(horizontalAlignment = Alignment.End, verticalArrangement = Arrangement.spacedBy(6.dp)) {
                Text(v.release, color = fg, fontSize = 22.sp, fontWeight = FontWeight.Bold)
                if (v.debug) {
                    Text("DEBUG", color = bg, fontSize = 11.sp, fontWeight = FontWeight.Bold, letterSpacing = 1.sp,
                        modifier = Modifier.clip(RoundedCornerShape(6.dp)).background(fg).padding(horizontal = 8.dp, vertical = 2.dp))
                }
            }
        }
        Column(Modifier.fillMaxWidth().clip(card).background(fg.copy(alpha = 0.05f), card)) {
            val facts = listOf("spektr" to v.release, "Android app" to v.app, "updated" to v.updated, "device" to v.device)
            for ((i, f) in facts.withIndex()) {
                if (i > 0) Box(Modifier.fillMaxWidth().height(1.dp).background(fg.copy(alpha = 0.07f)))
                Row(Modifier.fillMaxWidth().padding(horizontal = 16.dp, vertical = 13.dp), verticalAlignment = Alignment.CenterVertically) {
                    Text(f.first, color = palette.soft(0.72f), fontSize = 14.5.sp, modifier = Modifier.weight(1f))
                    Text(f.second, color = fg, fontSize = 14.5.sp, fontWeight = FontWeight.Medium)
                }
            }
        }
        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Chip("what's new", palette, icon = ShellIcons.New, modifier = Modifier.weight(1f)) { onSheet(Sheet.Changelog) }
            Chip("licences", palette, icon = ShellIcons.Licence, modifier = Modifier.weight(1f)) { onSheet(Sheet.Licences) }
            Chip("copy info", palette, icon = ShellIcons.Copy, modifier = Modifier.weight(1f)) {
                clipboard.setText(AnnotatedString(v.text()))
            }
        }
        Text(
            "spektr listens only while capture runs. No audio is saved and nothing leaves the device, " +
                "except song names sent to look up lyrics.",
            color = palette.soft(0.5f), fontSize = 12.5.sp, lineHeight = 18.sp,
            modifier = Modifier.padding(horizontal = 6.dp),
        )
        Text(
            "Some modes flash more than three times a second with fast music. If flashing light can start a " +
                "seizure for you, leave these alone: " + FLASHING_MODES,
            color = palette.soft(0.5f), fontSize = 12.5.sp, lineHeight = 18.sp,
            modifier = Modifier.padding(horizontal = 6.dp),
        )
    }
}

/** The font licences, as shipped beside the fonts in the APK's assets. */
@Composable
private fun LicenceList(palette: Palette) {
    val fg = Color(palette.fg)
    val context = LocalContext.current
    val lines = remember {
        runCatching { context.assets.open("fonts/script/LICENSES-OFL.txt").bufferedReader().readLines() }
            .getOrElse { listOf("The licences did not ship with this build.") }
    }
    LazyColumn(Modifier.fillMaxSize(), contentPadding = PaddingValues(horizontal = 20.dp, vertical = 8.dp)) {
        items(lines) { line ->
            val head = line.startsWith("=====")
            Text(
                if (head) line.trim('=', ' ') else line,
                color = if (head) fg else palette.soft(0.7f),
                fontSize = if (head) 15.sp else 12.sp,
                fontWeight = if (head) FontWeight.Bold else FontWeight.Normal,
                fontFamily = if (head) FontFamily.Default else FontFamily.Monospace,
                modifier = if (head) Modifier.padding(top = 18.dp, bottom = 4.dp) else Modifier,
            )
        }
    }
}

private val GROUP_TITLES = mapOf(
    "scenes" to "scenes", "spectrum" to "spectrum", "stereo" to "stereo",
    "scope" to "scope & wave", "particles" to "particles", "wild" to "wild",
    "fields" to "fields", "lofi" to "lo-fi", "cosmos" to "cosmos",
    "jp" to "japan", "lyric" to "lyrics", "off" to "off",
)

/** Every mode in tiles, one section per family, opened at the family of the mode in use. */
@Composable
private fun ModeGrid(engine: PyEngine, palette: Palette, onPick: (String) -> Unit) {
    val current = EngineManager.mode
    val sections = remember(engine) {
        engine.modes.groupBy { engine.groups[it] ?: "other" }.toList()
    }
    val starts = remember(sections) {
        var at = 0
        sections.map { (_, names) -> at.also { at += 1 + names.size } }
    }
    val home = remember(engine) { sections.indexOfFirst { current in it.second }.coerceAtLeast(0) }
    LazyVerticalGrid(
        columns = GridCells.Adaptive(150.dp),
        state = rememberLazyGridState(initialFirstVisibleItemIndex = starts.getOrElse(home) { 0 }),
        modifier = Modifier.fillMaxSize().padding(horizontal = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        for ((group, names) in sections) {
            item(key = "group:$group", span = { GridItemSpan(maxLineSpan) }) {
                SectionTitle(GROUP_TITLES[group] ?: group, names.size, palette)
            }
            items(names.size, key = { names[it] }) { k ->
                val name = names[k]
                Tile(name, name == current, palette, fixed = true) { onPick(name) }
            }
        }
        item(span = { GridItemSpan(maxLineSpan) }) { Spacer(Modifier.height(24.dp)) }
    }
}

@Composable
private fun ThemeGrid(
    themes: List<String>,
    swatches: List<ThemeSwatch>,
    palette: Palette,
    onNew: () -> Unit = {},
    onPick: (String) -> Unit,
) {
    val current = EngineManager.shownTheme
    val byName = remember(swatches) { (swatches + EngineManager.treeSwatch).associateBy { it.name } }
    var filter by remember { mutableStateOf(0) }
    val mine = EngineManager.userThemes
    val filters = if (mine.isEmpty()) listOf("all", "dark", "light") else listOf("all", "dark", "light", "yours")
    fun light(name: String): Boolean = byName[name]?.let { luminance(it.bg) > 0.45f } ?: false
    val shown = themes.filter { name ->
        when (filters.getOrNull(filter)) {
            "dark" -> !light(name)
            "light" -> light(name)
            "yours" -> name in mine
            else -> true
        }
    }
    Column(Modifier.fillMaxSize()) {
        PanelTabs(filters, filter, palette, extra = {
            Chip("new", palette, icon = ShellIcons.New, description = "new theme") { onNew() }
        }) { filter = it }
        LazyVerticalGrid(
            columns = GridCells.Adaptive(190.dp),
            state = rememberLazyGridState(
                initialFirstVisibleItemIndex = shown.indexOf(current).coerceAtLeast(0),
            ),
            modifier = Modifier.weight(1f).fillMaxWidth().padding(horizontal = 12.dp).padding(top = 8.dp),
            horizontalArrangement = Arrangement.spacedBy(8.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            items(shown.size, key = { shown[it] }) { k ->
                val name = shown[k]
                val label = when {
                    name in mine -> "$name (yours)"
                    name == EngineManager.TREE_THEME -> "$name (this mode)"
                    else -> name
                }
                Tile(label, name == current, palette, swatch = byName[name]) { onPick(name) }
            }
            if (shown.isEmpty()) item(span = { GridItemSpan(maxLineSpan) }) {
                Text("none here yet", color = Color(palette.fg).copy(alpha = 0.5f), fontSize = 14.sp,
                    modifier = Modifier.padding(12.dp))
            }
            item(span = { GridItemSpan(maxLineSpan) }) { Spacer(Modifier.height(24.dp)) }
        }
    }
}

/** Relative luminance of a colour, 0 (black) to 1 (white). */
private fun luminance(argb: Int): Float {
    fun ch(v: Int): Float {
        val c = v / 255f
        return if (c <= 0.03928f) c / 12.92f else Math.pow(((c + 0.055f) / 1.055f).toDouble(), 2.4).toFloat()
    }
    return 0.2126f * ch((argb shr 16) and 0xFF) + 0.7152f * ch((argb shr 8) and 0xFF) + 0.0722f * ch(argb and 0xFF)
}

/** The grid font each grid lyric mode draws in by default: its "default" tile shows that one. */
private val MODE_GRID_FONT = mapOf("Bootleg" to "alphabet", "TTY" to "standard")

/** The one font sheet: it asks [EngineManager.fontKind] who draws the mode on screen, says so in a
 *  line at the top, and offers that kind of font only. */
@Composable
private fun FontGrid(palette: Palette) {
    val kind = EngineManager.fontKind ?: return
    if (kind == EngineManager.FontKind.REAL) {
        StageFontList(palette)
        return
    }
    Column(Modifier.fillMaxSize()) {
        FontKindNote(kind, palette)
        Box(Modifier.weight(1f).fillMaxWidth()) { GridFontGrid(palette) }
    }
}

/** "AbrilFatface-Regular.ttf" -> "Abril Fatface". */
private fun faceName(file: String): String =
    file.substringBefore('-').substringBefore('.').replace(Regex("(?<=[a-z])(?=[A-Z0-9])"), " ")

/** One row of the font list: its name ([sample]) in the font itself, what it is under it, then a tick on
 *  the one in use and whatever [right] adds (remove, get). */
@Composable
private fun FontRow(sample: String, face: FontFamily?, sub: String, on: Boolean, palette: Palette,
                    size: Int = 24, right: (@Composable () -> Unit)? = null, onClick: () -> Unit) {
    val fg = Color(palette.fg)
    val acc = palette.accent()
    Row(
        Modifier.fillMaxWidth().padding(horizontal = 10.dp).clip(RoundedCornerShape(14.dp))
            .background(if (on) acc.copy(alpha = 0.16f) else Color.Transparent)
            .selectable(selected = on, role = Role.RadioButton, onClick = onClick)
            .padding(horizontal = 16.dp, vertical = 9.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Column(Modifier.weight(1f)) {
            Text(sample, color = fg, fontSize = size.sp, fontFamily = face, maxLines = 1,
                overflow = TextOverflow.Ellipsis)
            Text(sub, color = palette.soft(0.45f), fontSize = 12.sp, maxLines = 1,
                overflow = TextOverflow.Ellipsis, modifier = Modifier.padding(top = 2.dp))
        }
        if (on) Text("\u2713", color = acc, fontSize = 20.sp, fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(start = 8.dp))
        right?.invoke()
    }
}

/** A small word at a row's right that is its own button (remove, get), 44 dp tall to tap. */
@Composable
private fun RowAction(label: String, color: Color, description: String, bold: Boolean = false, onClick: () -> Unit) {
    Box(
        Modifier.padding(start = 8.dp).defaultMinSize(minHeight = 44.dp).clip(RoundedCornerShape(10.dp))
            .clickable(onClick = onClick).semantics { contentDescription = description }
            .padding(horizontal = 8.dp),
        contentAlignment = Alignment.Center,
    ) { Text(label, color = color, fontSize = 13.sp, fontWeight = if (bold) FontWeight.Bold else FontWeight.Normal) }
}

/** A section's title in the font list, and a line under it if [note]. */
@Composable
private fun ListHead(title: String, palette: Palette, note: String? = null) {
    val fg = Color(palette.fg)
    Column(Modifier.fillMaxWidth().padding(start = 26.dp, end = 20.dp, top = 12.dp, bottom = 2.dp)) {
        Text(title.uppercase(), color = palette.soft(0.4f), fontSize = 11.5.sp, fontWeight = FontWeight.Bold,
            letterSpacing = 1.4.sp)
        if (note != null) Text(note, color = palette.soft(0.4f), fontSize = 11.5.sp, lineHeight = 15.sp,
            modifier = Modifier.padding(top = 2.dp))
    }
}

/** Every real-text font in one list under one search (the desktop's card, each font named in its
 *  own face): the styles, the fonts you downloaded, the system's faces, the
 *  script fonts, then Google Fonts' free ones. A free font not yet here shows its name in the
 *  app's font (it has no face until it is fetched); one tap gets it and uses it, one tap on
 *  "remove" takes it off again. TTY lists the monospaced free fonts only. The faces load while the
 *  list is open and are let go when it closes ([EngineManager.pruneFaces]). */
@Composable
private fun StageFontList(palette: Palette) {
    val context = LocalContext.current
    val fg = Color(palette.fg)
    val acc = palette.accent()
    val mode = EngineManager.mode
    val tty = mode == "TTY"
    val current = EngineManager.stageFonts[mode].orEmpty()
    val tick = GoogleFonts.tick
    val styles = remember(mode) { EngineManager.styleChoices(mode) }
    // TTY is a terminal: one width a letter, so only the system's monospaced faces (2026-12-09).
    val faces = remember(styles) {
        EngineManager.STAGE_FONT_CHOICES.filter { k -> styles.none { it.second == k } && (!tty || "monospace" in k) }
    }
    val free = remember(mode) { GoogleFonts.list(context).filter { !tty || it.mono } }
    val freeNames = remember(free) { free.map { it.name }.toSet() }
    val fetched = remember(mode, tick) { GoogleFonts.fetched(context).filter { it in freeNames } }
    val byName = remember(free) { free.associateBy { it.name } }
    val scripts = remember { EngineManager.SCRIPT_FONTS.groupBy { it.script }.toList() }
    var query by remember { mutableStateOf("") }
    val q = query.trim()
    fun hit(vararg words: String) = q.isEmpty() || words.any { it.contains(q, ignoreCase = true) }
    val state = remember { mutableStateMapOf<String, String>() }   // name -> "" fetching, else why it failed
    val scope = rememberCoroutineScope()
    val loaded = remember { HashMap<String, FontFamily>() }
    fun family(key: String): FontFamily = loaded.getOrPut(key) {
        FontFamily(androidx.compose.ui.text.font.Typeface(
            EngineManager.typefaceFor(context, key, android.graphics.Typeface.NORMAL)))
    }
    DisposableEffect(Unit) { onDispose { EngineManager.pruneFaces() } }
    fun get(name: String) {
        if (state[name] == "") return
        scope.launch {
            state[name] = ""
            val err = GoogleFonts.fetch(context, name)
            if (err == null) {
                state.remove(name)
                GoogleFonts.tick++
                EngineManager.useStageFont(GoogleFonts.PREFIX + name)
            } else state[name] = err
        }
    }
    val shownStyles = styles.filter { (name, key) ->
        hit(name, EngineManager.STYLE_FACES[key.removePrefix(EngineManager.STYLE_PREFIX)]?.firstOrNull()?.let(::faceName) ?: "")
    }
    val shownMine = fetched.filter { hit(it, byName[it]?.category ?: "") }
    val shownFaces = faces.filter { hit(it.removePrefix("sans-serif-").replace("-", " "), "faces") }
    val shownScripts = scripts.map { (script, fonts) -> script to fonts.filter { hit(script, it.name) } }
        .filter { it.second.isNotEmpty() }
    val shownFree = free.filter { it.name !in fetched && hit(it.name, it.category) }
    // The tabs (2026-12-09): one a section, each jumps to its title; the
    // one lit follows the scroll. Start = the index of the section's title in the list.
    val sections = buildList {
        if (shownStyles.isNotEmpty()) add("styles" to 1 + shownStyles.size)
        if (shownMine.isNotEmpty()) add("yours" to 1 + shownMine.size)
        if (shownFaces.isNotEmpty()) add("faces" to 1 + shownFaces.size)
        for ((script, fonts) in shownScripts) add(script.lowercase() to 1 + fonts.size)
        if (shownFree.isNotEmpty()) add("free" to 1 + shownFree.size)
    }
    val starts = sections.runningFold(0) { at, (_, n) -> at + n }
    val list = rememberLazyListState()
    val here = starts.dropLast(1).indexOfLast { it <= list.firstVisibleItemIndex }.coerceAtLeast(0)
    // The search is a button until tapped (2026-12-09); open, it filters as you type and
    // takes the tabs' place. Back or its close button shuts it and clears it.
    var searching by remember { mutableStateOf(false) }
    val focus = remember { FocusRequester() }
    fun closeSearch() { query = ""; searching = false }
    BackHandler(enabled = searching) { closeSearch() }
    LaunchedEffect(searching) {
        if (searching) {
            kotlinx.coroutines.delay(60)
            runCatching { focus.requestFocus() }
        }
    }
    LaunchedEffect(q) { if (list.firstVisibleItemIndex > 0) list.scrollToItem(0) }
    Column(Modifier.fillMaxSize()) {
        Row(Modifier.fillMaxWidth().height(56.dp), verticalAlignment = Alignment.CenterVertically) {
            androidx.compose.animation.AnimatedContent(
                searching, label = "font search",
                transitionSpec = {
                    (fadeIn(tween(160)) + androidx.compose.animation.expandHorizontally(tween(220), expandFrom = Alignment.Start))
                        .togetherWith(androidx.compose.animation.fadeOut(tween(120)))
                },
            ) { open ->
                if (open) Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.weight(1f)) {
                        SearchField(query, palette,
                            if (tty) "${"%,d".format(free.size)} free monospaced fonts, styles, faces"
                            else "styles, faces, ${"%,d".format(free.size)} free fonts",
                            edge = acc, focus = focus, clearable = false) { query = it }
                    }
                    Box(Modifier.padding(end = 16.dp)) {
                        Chip("", palette, icon = ShellIcons.Close, description = "close search") { closeSearch() }
                    }
                } else Row(Modifier.fillMaxWidth(), verticalAlignment = Alignment.CenterVertically) {
                    Box(Modifier.padding(start = 16.dp)) {
                        Chip("", palette, icon = ShellIcons.Search, description = "search fonts") { searching = true }
                    }
                    Box(Modifier.weight(1f)) {
                        PanelTabs(sections.map { it.first }, here, palette, rule = false) { i ->
                            scope.launch { list.animateScrollToItem(starts[i]) }
                        }
                    }
                }
            }
        }
        Box(Modifier.fillMaxWidth().height(1.dp).background(fg.copy(alpha = 0.08f)))
        LazyColumn(Modifier.weight(1f).fillMaxWidth(), state = list) {
            if (shownStyles.isNotEmpty()) item(key = "h-styles") { ListHead("styles", palette) }
            items(shownStyles, key = { "style:" + it.first }) { (name, key) ->
                val faceKey = if (key.isEmpty() && tty) EngineManager.STYLE_PREFIX + "pixel" else key
                val file = EngineManager.STYLE_FACES[faceKey.removePrefix(EngineManager.STYLE_PREFIX)]?.firstOrNull()
                val what = when {
                    file != null -> faceName(file)
                    faceKey == "monospace" -> "the system's monospace"
                    else -> "the system's own"
                }
                FontRow(name, family(faceKey), what, key == current, palette,
                    size = if (file?.startsWith("PressStart") == true) 17 else 24) { EngineManager.useStageFont(key) }
            }
            if (shownMine.isNotEmpty()) item(key = "h-mine") { ListHead("yours", palette) }
            items(shownMine, key = { "gf:$it" }) { name ->
                val key = GoogleFonts.PREFIX + name
                // Removing is one tap, as getting is (2026-12-09).
                FontRow(name, family(key), byName[name]?.category ?: "downloaded",
                    key == current, palette,
                    right = { RowAction("remove \u2715", fg.copy(alpha = 0.55f), "remove $name") { GoogleFonts.remove(context, name) } },
                ) { EngineManager.useStageFont(key) }
            }
            if (shownFaces.isNotEmpty()) item(key = "h-faces") { ListHead("faces", palette) }
            items(shownFaces, key = { "stage:$it" }) { key ->
                FontRow(key.removePrefix("sans-serif-").replace("-", " "), family(key), "system face", key == current,
                    palette) { EngineManager.useStageFont(key) }
            }
            for ((script, fonts) in shownScripts) {
                item(key = "h-$script") { ListHead(script, palette) }
                items(fonts, key = { it.key }) { f ->
                    FontRow(f.sample, family(f.key), f.name, f.key == current, palette) { EngineManager.useStageFont(f.key) }
                }
            }
            if (shownFree.isNotEmpty()) item(key = "h-free") {
                ListHead("free \u00b7 Google Fonts", palette,
                    "Tap one to get it and use it. Google is asked for that font by name and sees this device's " +
                        "address, as when a web page loads a font; nothing else is sent. Each is free (OFL, Apache or Ubuntu licence).")
            }
            items(shownFree, key = { "free:" + it.name }) { f ->
                val why = state[f.name]
                FontRow(f.name, null, f.category + " \u00b7 " + f.scripts.take(4).joinToString(", "), false, palette,
                    size = 18,
                    right = {
                        when {
                            why == "" -> Text("getting\u2026", color = palette.soft(0.6f), fontSize = 13.sp,
                                modifier = Modifier.padding(start = 8.dp))
                            why != null -> RowAction(why, fg.copy(alpha = 0.6f), "try again: ${f.name}") { get(f.name) }
                            else -> RowAction("get \u2193", acc, "get ${f.name}", bold = true) { get(f.name) }
                        }
                    },
                ) { get(f.name) }
            }
            if (shownStyles.isEmpty() && shownMine.isEmpty() && shownFaces.isEmpty() && shownScripts.isEmpty() && shownFree.isEmpty())
                item { Text("nothing called \u201c$q\u201d", color = palette.soft(0.5f), fontSize = 14.sp,
                    modifier = Modifier.padding(horizontal = 26.dp, vertical = 16.dp)) }
            item { Spacer(Modifier.height(12.dp)) }
        }
        Box(Modifier.padding(horizontal = 20.dp).fillMaxWidth().height(1.dp).background(acc.copy(alpha = 0.35f)))
        Text("Tap one; the lyrics take it at once. Other scripts fall back to a font that has them.",
            color = palette.soft(0.55f), fontSize = 12.5.sp, lineHeight = 17.sp,
            modifier = Modifier.padding(start = 24.dp, end = 24.dp, top = 10.dp, bottom = 14.dp))
    }
}

/** Which kind of font this mode takes, and why, in one line. */
@Composable
private fun FontKindNote(kind: EngineManager.FontKind, palette: Palette) {
    val fg = Color(palette.fg)
    val (head, body) = when (kind) {
        EngineManager.FontKind.REAL -> "real text" to
            "drawn by the app: any script, any size. Your font is used where it has the letters; the song's own script falls back to a font that does."
        EngineManager.FontKind.GRID -> "grid letters" to
            "drawn by the engine in the grid's cells, built from block letters. Latin only; other scripts go to Latin letters or real text."
        EngineManager.FontKind.BOTH -> "grid letters + real type" to
            "Latin lines in big grid letters, drawn by the engine; a line in another script in real type, drawn by the app."
    }
    Row(Modifier.fillMaxWidth().padding(horizontal = 18.dp, vertical = 6.dp), verticalAlignment = Alignment.Top) {
        Text(head.uppercase(), color = palette.soft(0.85f), fontSize = 12.sp, fontWeight = FontWeight.Bold,
            letterSpacing = 1.2.sp)
        Text("   $body", color = palette.soft(0.55f), fontSize = 12.5.sp, lineHeight = 17.sp)
    }
}

/** The grid fonts the mode on screen can draw its words in; "default" is the mode's own. Bootleg
 *  adds its real-type fonts for other scripts under them. */
@Composable
private fun GridFontGrid(palette: Palette) {
    val context = LocalContext.current
    val mode = EngineManager.mode
    val current = EngineManager.modeFonts[mode].orEmpty()
    val fitting = EngineManager.lyricFonts
    val choices = listOf("") + fitting + (if (current.isNotEmpty() && current !in fitting) listOf(current) else emptyList())
    val own = MODE_GRID_FONT[mode]
    LaunchedEffect(choices, own) {
        EngineManager.loadFontPreviews(choices.map { if (it.isEmpty()) own.orEmpty() else it })
    }
    val mono = remember { FontFamily(Font(R.font.dejavu_sans_mono)) }
    LazyVerticalGrid(
        columns = GridCells.Adaptive(220.dp),
        modifier = Modifier.fillMaxSize().padding(horizontal = 12.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        item(key = "grid-title", span = { GridItemSpan(maxLineSpan) }) {
            SectionTitle(if (mode == "Bootleg") "latin lines, in grid letters" else "grid letters", choices.size, palette)
        }
        items(choices.size, key = { "font:" + choices[it] }) { k ->
            val key = choices[k]
            val label = when (key) { "" -> "default" + (own?.let { " ($it)" } ?: ""); "plain" -> "terminal text"; else -> key }
            val shown = if (key.isEmpty()) own.orEmpty() else key
            GridFontTile(label, EngineManager.fontPreviews[shown], key == current, palette, mono) {
                EngineManager.useFont(key)
            }
        }
        if (mode == "Bootleg") {
            val nativeNow = EngineManager.stageFonts["Bootleg"].orEmpty()
            item(key = "native-title", span = { GridItemSpan(maxLineSpan) }) {
                SectionTitle("lines in another script, in real type", EngineManager.SCRIPT_FONTS.size + 1, palette)
            }
            item(key = "native:default") {
                Tile("by the song's language", nativeNow.isEmpty(), palette) { EngineManager.useStageFont("") }
            }
            items(EngineManager.SCRIPT_FONTS.size, key = { "native:" + EngineManager.SCRIPT_FONTS[it].key }) { k ->
                val f = EngineManager.SCRIPT_FONTS[k]
                val face = remember(f.key) {
                    FontFamily(androidx.compose.ui.text.font.Typeface(
                        EngineManager.typefaceFor(context, f.key, android.graphics.Typeface.NORMAL)))
                }
                Tile("${f.name}   ${f.sample}", f.key == nativeNow, palette, fontFamily = face) {
                    EngineManager.useStageFont(f.key)
                }
            }
        }
        item(span = { GridItemSpan(maxLineSpan) }) { Spacer(Modifier.height(24.dp)) }
    }
}

/** One grid font: its name, then a small screen of cells with the font's rendering of a word, sized so the widest row fits. */
@Composable
private fun GridFontTile(
    label: String,
    preview: String?,
    selected: Boolean,
    palette: Palette,
    mono: FontFamily,
    onClick: () -> Unit,
) {
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val shape = RoundedCornerShape(12.dp)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(if (selected) fg else fg.copy(alpha = 0.06f), shape)
            .border(1.dp, fg.copy(alpha = if (selected) 1f else 0.18f), shape)
            .selectable(selected = selected, role = Role.RadioButton, onClick = onClick)
            .padding(10.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(label, color = if (selected) bg else fg, fontSize = 13.sp,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium, maxLines = 1,
                modifier = Modifier.weight(1f).padding(start = 4.dp))
            if (selected) Icon(ShellIcons.Check, null, tint = bg, modifier = Modifier.size(16.dp))
        }
        // The cells: always the theme's background, as on the stage, whatever the tile's state.
        BoxWithConstraints(
            Modifier.fillMaxWidth().height(76.dp).clip(RoundedCornerShape(8.dp)).background(bg)
                .padding(horizontal = 8.dp, vertical = 6.dp),
            contentAlignment = Alignment.Center,
        ) {
            val rows = preview?.split('\n').orEmpty()
            val cols = rows.maxOfOrNull { it.length } ?: 0
            if (preview == null) {
                Text("...", color = palette.soft(0.3f), fontSize = 12.sp)
            } else if (rows.isEmpty() || cols == 0) {
                Text("cannot draw this word", color = palette.soft(0.4f), fontSize = 11.sp)
            } else {
                val byW = maxWidth.value / (cols * 0.602f)
                val byH = maxHeight.value / (rows.size * 1.0f)
                // In dp, then to sp: a big system font scale must not push the art out of its box.
                val size = with(LocalDensity.current) { minOf(byW, byH, 22f).dp.toSp() }
                Text(
                    rows.joinToString("\n"),
                    color = fg,
                    fontFamily = mono,
                    fontSize = size,
                    lineHeight = size,
                    softWrap = false,
                    maxLines = rows.size,
                )
            }
        }
    }
}

@Composable
private fun SectionTitle(title: String, count: Int, palette: Palette) {
    val fg = Color(palette.fg)
    Row(
        Modifier.fillMaxWidth().padding(start = 6.dp, top = 18.dp, bottom = 2.dp),
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(title.uppercase(), color = palette.soft(0.7f), fontSize = 12.sp, fontWeight = FontWeight.Bold,
            letterSpacing = 1.2.sp)
        Text("  $count", color = palette.soft(0.4f), fontSize = 12.sp)
    }
}

/** One choice: a big target, filled when it is the one in use. */
@Composable
private fun Tile(
    label: String,
    selected: Boolean,
    palette: Palette,
    swatch: ThemeSwatch? = null,
    fontFamily: FontFamily? = null,
    fixed: Boolean = false,
    onClick: () -> Unit,
) {
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val shape = RoundedCornerShape(12.dp)
    Column(
        Modifier
            .fillMaxWidth()
            .clip(shape)
            .background(if (selected) fg else fg.copy(alpha = 0.06f), shape)
            .border(1.dp, fg.copy(alpha = if (selected) 1f else 0.18f), shape)
            .selectable(selected = selected, role = Role.RadioButton, onClick = onClick)
            .then(if (fixed) Modifier.height(52.dp) else Modifier)
            .padding(horizontal = 14.dp, vertical = if (fixed) 0.dp else 14.dp),
        verticalArrangement = if (fixed) Arrangement.Center else Arrangement.spacedBy(8.dp),
    ) {
        Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(8.dp)) {
            Text(
                label,
                color = if (selected) bg else fg,
                fontSize = 15.sp,
                fontWeight = if (selected) FontWeight.Bold else FontWeight.Medium,
                fontFamily = fontFamily,
                maxLines = 2,
                lineHeight = 17.sp,
                modifier = Modifier.weight(1f),
            )
            if (selected) Icon(ShellIcons.Check, null, tint = bg, modifier = Modifier.size(18.dp))
        }
        if (swatch != null) {
            Row(
                Modifier
                    .fillMaxWidth()
                    .clip(RoundedCornerShape(6.dp))
                    .background(Color(swatch.bg), RoundedCornerShape(6.dp))
                    .padding(3.dp)
            ) {
                for (c in swatch.colors) {
                    Box(Modifier.weight(1f).height(18.dp).background(Color(c)))
                }
            }
        }
    }
}

/** A changelog paragraph that opens with a bold headline: the headline, then the rest. */
private val HEADLINE = Regex("""^\*\*(.+?)\*\*\s*(.*)$""")

/** One `##` section of the changelog: a version, and everything said about it. */
private class Release(val title: String, val body: List<String>)

/** Splits the changelog into its versions. */
private fun releases(lines: List<String>): Pair<List<String>, List<Release>> {
    val preamble = lines.takeWhile { !it.startsWith("## ") }
    val out = mutableListOf<Release>()
    var title: String? = null
    var body = mutableListOf<String>()
    for (line in lines.drop(preamble.size)) {
        if (line.startsWith("## ")) {
            title?.let { out += Release(it, body) }
            title = line.removePrefix("## ")
            body = mutableListOf()
        } else {
            body += line
        }
    }
    title?.let { out += Release(it, body) }
    return preamble to out
}

@Composable
private fun ChangelogList(palette: Palette) {
    val lines = rememberChangelog()
    val fg = Color(palette.fg)
    val (_, versions) = remember(lines) { releases(lines) }
    var pick by remember { mutableStateOf(0) }
    val open = remember(versions) { mutableStateListOf(*Array(versions.size) { it == 0 }) }
    val unfolded = remember(versions) { mutableStateListOf<String>() }

    Column(Modifier.fillMaxSize()) {
    if (versions.size > 1) {
        PanelTabs(versions.map {
            it.title.substringBefore(" —").removePrefix("spektr ").replace("Android v", "android ")
        }, pick, palette) { pick = it; open[it] = true }
    }
    LazyColumn(
        Modifier.weight(1f).fillMaxWidth().padding(horizontal = 24.dp),
    ) {
        versions.forEachIndexed { v, release ->
            if (v != pick) return@forEachIndexed
            item {
                Row(
                    Modifier
                        .fillMaxWidth()
                        .clickable { open[v] = !open[v] }
                        .semantics { stateDescription = if (open[v]) "open" else "folded" }
                        .padding(top = 18.dp, bottom = 8.dp),
                    verticalAlignment = Alignment.CenterVertically,
                    horizontalArrangement = Arrangement.spacedBy(10.dp),
                ) {
                    Icon(if (open[v]) ShellIcons.Down else ShellIcons.Next, null, tint = fg,
                        modifier = Modifier.size(20.dp))
                    Text(
                        release.title,
                        color = fg,
                        fontSize = 22.sp,
                        fontWeight = FontWeight.Bold,
                        modifier = Modifier.weight(1f),
                    )
                    val sections = release.body.count { it.startsWith("### ") }
                    if (!open[v] && sections > 0) {
                        Text(
                            "$sections sections",
                            color = palette.soft(0.5f),
                            fontSize = 12.sp,
                        )
                    }
                }
            }
            if (open[v]) {
                items(release.body.size) { i ->
                    val raw = release.body[i]
                    val m = HEADLINE.matchEntire(raw.trim())
                    if (m == null) {
                        ChangelogLine(raw, palette)
                    } else {
                        val key = "$v:$i"
                        val shown = key in unfolded
                        Column(Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
                            Row(
                                Modifier.fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .clickable { if (shown) unfolded.remove(key) else unfolded.add(key) }
                                    .semantics { stateDescription = if (shown) "open" else "folded" }
                                    .padding(vertical = 8.dp, horizontal = 4.dp),
                                verticalAlignment = Alignment.CenterVertically,
                                horizontalArrangement = Arrangement.spacedBy(8.dp),
                            ) {
                                Icon(if (shown) ShellIcons.Down else ShellIcons.Next, null, tint = fg.copy(alpha = 0.7f),
                                    modifier = Modifier.size(16.dp))
                                Text(m.groupValues[1].trimEnd('.'), color = fg, fontSize = 15.sp,
                                    fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                            }
                            if (shown && m.groupValues[2].isNotBlank()) {
                                Text(markdownLine(m.groupValues[2].trim()), color = palette.soft(0.85f), fontSize = 14.sp,
                                    lineHeight = 20.sp, modifier = Modifier.padding(start = 28.dp, bottom = 6.dp))
                            }
                        }
                    }
                }
            }
        }

        item { Spacer(Modifier.height(24.dp)) }
    }
    }
}

@Composable
private fun ChangelogLine(raw: String, palette: Palette) {
    val fg = Color(palette.fg)
    when {
        raw.isBlank() -> Spacer(Modifier.height(10.dp))

        raw.startsWith("### ") -> Text(
            raw.removePrefix("### "),
            color = fg,
            fontSize = 17.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(top = 14.dp, bottom = 4.dp),
        )

        raw.startsWith("# ") -> Text(
            raw.removePrefix("# "),
            color = fg,
            fontSize = 26.sp,
            fontWeight = FontWeight.Bold,
            modifier = Modifier.padding(bottom = 8.dp),
        )

        raw.startsWith("|") ->
            if (raw.replace("-", "").replace("|", "").isBlank()) {
                Spacer(Modifier.height(2.dp))
            } else {
                Text(
                    raw.trim('|', ' ').replace("|", "   ·   "),
                    color = palette.soft(0.85f),
                    fontSize = 13.sp,
                )
            }

        else -> Text(
            markdownLine(raw),
            color = palette.soft(0.85f),
            fontSize = 14.sp,
            lineHeight = 20.sp,
        )
    }
}

@Composable
private fun SettingsList(palette: Palette, onSheet: (Sheet) -> Unit = {}, page: String) {
    val fg = Color(palette.fg)
    Column(Modifier.fillMaxWidth().padding(bottom = 24.dp)) {
        val context = LocalContext.current
        if (page == "lyrics") {
        SettingRow(
            "song titles",
            "The lyric modes need to know what is playing. Android only tells apps with " +
                "notification access; spektr uses it to read the song's title, artist and position " +
                "from the player, and reads no notifications. " +
                (NowPlaying.label?.let { "Playing: $it." } ?: "Nothing playing right now."),
            palette,
        ) {
            if (NowPlaying.granted) {
                Chip("allowed", palette, emphasis = true) { NowPlaying.openSettings(context) }
            } else {
                Chip("allow", palette) { NowPlaying.openSettings(context) }
            }
        }

        SettingRow(
            "lyrics script",
            "Which letters the words are drawn in. \"native\" shows every song's words in its own script, as they are written: " +
                "Arabic, Persian, Urdu, Thai, Khmer, Burmese, Sinhala, Georgian, Armenian, " +
                "Amharic, Hindi, Tamil, Malayalam and the rest, joined letters and right to left " +
                "where the language is. \"latin\" draws only what a terminal can: Indian " +
                "scripts in Latin letters, the others not at all. Latin, Cyrillic, Greek, Chinese, " +
                "Japanese and Korean look the same either way. Lyrics and Lyric Line draw native " +
                "script in real text; in classic grid lyrics only the Lyrics mode does.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (name in EngineManager.LYRIC_SCRIPTS) {
                    Chip(if (name == "original") "latin" else name, palette,
                        emphasis = name == EngineManager.lyricScript) { EngineManager.useLyricScript(name) }
                }
            }
        }

        SettingRow(
            "native letters",
            "Writes romanised Indian lyrics in their own script. Only with \"native\" above: many songs in every Indian language are only in Latin " +
                "letters online, so even in native the words come back in Latin. " +
                "\"convert\" writes romanised words in their own script instead, from a word list " +
                "and letter rules. English words in the line stay in Latin, and a song that " +
                "is already in its own script is left alone. Off by default.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (name in EngineManager.NATIVE_LETTERS) {
                    Chip(name, palette, emphasis = name == EngineManager.nativeLetters) {
                        EngineManager.useNativeLetters(name)
                    }
                }
            }
        }

        if (EngineManager.classicLyrics) SettingRow(
            "classic lyrics",
            "Hidden, and you found it. \"grid\" draws Lyrics and Lyric Line in the grid's cells, " +
                "the terminal look, in the font you picked for Lyric Line. \"real\" (the default) " +
                "draws them as real text: any script, any size, gliding at the screen's own rate.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (name in listOf("real", "grid")) {
                    Chip(name, palette, emphasis = name == EngineManager.lyricText) { EngineManager.useLyricText(name) }
                }
            }
        }

        SettingRow(
            "second line",
            "A reading in Latin letters under each line in another script. An experiment: " +
                "romaji under Japanese, Latin under Hindi or Malayalam, and so on, for the real-text " +
                "lyrics. Kanji are read from a word list, so a rare reading can be wrong; Chinese has " +
                "no reading here and its lines go without.",
            palette,
        ) {
            ChoiceRow(palette) {
                Chip("off", palette, emphasis = !EngineManager.secondLine) { EngineManager.useSecondLine(false) }
                Chip("reading", palette, emphasis = EngineManager.secondLine) { EngineManager.useSecondLine(true) }
            }
        }

        SettingRow(
            "lyric size",
            "How big the words are in Lyrics. Bigger words wrap onto more lines and fewer lines " +
                "fit on the screen; the line being sung stays where it is.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (w in EngineManager.LYRIC_SIZES.keys) {
                    Chip(w, palette, emphasis = w == EngineManager.lyricSize) { EngineManager.useLyricSize(w) }
                }
            }
        }

        SettingRow(
            "lyric sweep",
            "How the words light as they are sung. \"smooth\" lights them letter by letter; " +
                "\"word\" lights each word whole the moment it is reached; \"line\" lights the whole " +
                "line as soon as it starts. Japanese and Chinese, which have no spaces, light a " +
                "character at a time under \"word\".",
            palette,
        ) {
            ChoiceRow(palette) {
                for (w in EngineManager.SWEEPS) {
                    Chip(w, palette, emphasis = w == EngineManager.lyricSweep) { EngineManager.useLyricSweep(w) }
                }
            }
        }

        SettingRow(
            "word pop",
            "What the word the sweep reaches does. In the real-text lyrics \"jump\" hops it up and lights it, " +
                "\"glow\" lights it in place, \"off\" leaves the sweep alone. Only \"jump\" moves the words: " +
                "the line being sung also swells a little on each kick.",
            palette,
        ) {
            var pick by remember { mutableStateOf(EngineManager.wordPop) }
            ChoiceRow(palette) {
                for (name in EngineManager.WORD_POPS) {
                    Chip(name, palette, emphasis = name == pick) { EngineManager.useWordPop(name); pick = name }
                }
            }
        }

        SettingRow(
            "lyrics align",
            "Where the Lyrics mode puts its lines: left, as it always has, centre or right.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (name in EngineManager.LYRIC_ALIGNS) {
                    Chip(name, palette, emphasis = name == EngineManager.lyricAlign) {
                        EngineManager.useLyricAlign(name)
                    }
                }
            }
        }

        val delay = EngineManager.lyricDelayMs
        SettingRow(
            "lyrics timing  " + (if (delay == 0) "0 ms" else "%+d ms".format(delay)),
            "Moves the words against the music. 0 ms is right for most songs. Some were timed a " +
                "little early or late: move it until each line lights as it is sung. It stays for " +
                "the next song, so put it back to 0 after. A Bluetooth headset plays late, about " +
                "150 to 250 ms: set \"later\" and leave it.",
            palette,
        ) {
            ChoiceRow(palette) {
                Chip("earlier", palette, step = true) { EngineManager.useLyricDelay(delay - EngineManager.LYRIC_DELAY_STEP_MS) }
                Chip("0", palette, emphasis = delay == 0) { EngineManager.useLyricDelay(0) }
                Chip("later", palette, step = true) { EngineManager.useLyricDelay(delay + EngineManager.LYRIC_DELAY_STEP_MS) }
            }
        }

        }
        if (page == "picture") {
        SettingRow(
            "shuffle",
            "Changes the mode, the theme or both on its own, every few seconds. Off, or pick what " +
                "it changes, then how often. Picking " +
                "something yourself starts the clock again.",
            palette,
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                ChoiceRow(palette) {
                    Chip("off", palette, emphasis = !EngineManager.shuffle) { EngineManager.useShuffle(false) }
                    for (sc in EngineManager.SHUFFLE_SCOPES) {
                        Chip(sc, palette, emphasis = EngineManager.shuffle && sc == EngineManager.shuffleScope) {
                            EngineManager.useShuffleScope(sc)
                            if (!EngineManager.shuffle) EngineManager.useShuffle(true)
                        }
                    }
                }
                // How often: only while it is on.
                if (EngineManager.shuffle) ChoiceRow(palette) {
                    for (sec in EngineManager.SHUFFLE_SECONDS) {
                        Chip("${sec}s", palette, emphasis = sec == EngineManager.shuffleSeconds) {
                            EngineManager.useShuffleSeconds(sec)
                        }
                    }
                }
            }
        }

        SettingRow(
            "scene detail",
            "How fine the scenes the GPU draws are (the lo-fi scenes and the night skies). \"auto\" " +
                "times each one on this device and draws it as fine as it can while keeping the frame rate. " +
                "\"sharp\" is one screen pixel a dot, the finest there is; on a slow device it can cost frames. " +
                "\"balanced\" and \"light\" are coarser and easier on the battery.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (s in EngineManager.SCENE_DETAILS) {
                    Chip(s, palette, emphasis = s == EngineManager.sceneDetail) { EngineManager.useSceneDetail(s) }
                }
            }
        }

        SettingRow(
            "stop",
            "How the picture leaves when you tap stop. \"glide\" fades the music out and lets the " +
                "picture settle into the home screen in one motion. \"morph\" dissolves it out the way a mode " +
                "change does, then the home screen morphs it back in. \"fade\" lets the mode play " +
                "on while it slowly fades to black, like the end of a film. Tap stop twice to end at once.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (s in EngineManager.STOP_STYLES) {
                    Chip(s, palette, emphasis = s == EngineManager.stopStyle) { EngineManager.useStopStyle(s) }
                }
            }
        }

        SettingRow(
            "deck",
            "How the controls at the bottom look. \"flat\": one surface, the controls bare on it. " +
                "\"boxed\": each control in its own box, as before.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (d in EngineManager.DECKS) {
                    Chip(d, palette, emphasis = d == EngineManager.deck) { EngineManager.useDeck(d) }
                }
            }
        }

        SettingRow(
            "oled protection",
            "Moves the whole picture, the controls and the words a few pixels in a slow circle, a pixel " +
                "every several seconds, so nothing stays on the same pixels for hours. Too slow to see. " +
                "With the screensaver it keeps an OLED from burning in.",
            palette,
            trailing = { Toggle(EngineManager.oledShift, palette, "oled protection") { EngineManager.useOledShift(it) } },
        )

        SettingRow(
            "screensaver",
            "The home screen keeps the tablet awake, and left untouched for 20 seconds the deck and the " +
                "name fade away and the mode rises to fill the screen: nothing still on screen for hours. " +
                "Any touch brings home back. Off: the tablet sleeps on its own timeout.",
            palette,
            trailing = { Toggle(EngineManager.screensaver, palette, "screensaver") { EngineManager.useScreensaver(it) } },
        )

        SettingRow(
            "true black",
            "Paints the background #000000 and fades the ramp's floor into it. " +
                "An OLED pixel showing black is switched off, so on this panel that is " +
                "not a darker theme — it is less screen.",
            palette,
            trailing = { Toggle(EngineManager.oled, palette, "true black") { EngineManager.useOled(it) } },
        )

        SettingRow(
            "detail  " + (if (EngineManager.targetRows == EngineManager.AUTO_ROWS)
                "auto · ${EngineManager.autoRows} rows" else "${EngineManager.targetRows} rows"),
            "How many rows of cells fit on the screen: the app's resolution. \"auto\" follows the " +
                "screen and the way it is held (on this device 40 rows across, 72 upright). Modes " +
                "that draw at cell resolution (Needle's dial, VU) look coarse at low counts. The " +
                "real-text lyrics size themselves to the screen; rows do not change them.",
            palette,
        ) {
            ChoiceRow(palette) {
                Chip("auto", palette, emphasis = EngineManager.targetRows == EngineManager.AUTO_ROWS) {
                    EngineManager.useRows(EngineManager.AUTO_ROWS)
                }
                for (r in EngineManager.ROW_CHOICES) {
                    Chip("$r", palette, emphasis = r == EngineManager.targetRows) {
                        EngineManager.useRows(r)
                    }
                }
            }
        }

        SettingRow(
            "smooth  ${EngineManager.mode}",
            "Draws the picture the mode computes instead of its glyphs, for this mode only. It draws the picture the mode " +
                "computes instead of glyphs: right for Chladni, Plasma and the Dither family, " +
                "wrong for modes that lay out digits or meters, like VFD. The field modes start " +
                "smooth, the rest as cells.",
            palette,
            trailing = { Toggle(EngineManager.smooth, palette, "smooth") { EngineManager.useSmooth(it) } },
        )

        SettingRow(
            "full screen",
            "Hides the status bar and the gesture bar. Swipe in from an edge to see them for a moment.",
            palette,
            trailing = { Toggle(EngineManager.fullScreen, palette, "full screen") { EngineManager.useFullScreen(it) } },
        )

        SettingRow(
            "frame rate  ${EngineManager.fps} fps",
            "How often the picture is drawn. This screen can show 120; higher costs battery.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (f in EngineManager.FPS_CHOICES) {
                    Chip("$f", palette, emphasis = f == EngineManager.fps) { EngineManager.useFps(f) }
                }
            }
        }

        SettingRow(
            "glow",
            "A soft light around everything lit, drawn by the graphics chip, not the engine.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (g in EngineManager.GLOW_CHOICES) {
                    Chip(g, palette, emphasis = g == EngineManager.glow) { EngineManager.useGlow(g) }
                }
            }
        }

        }
        if (page == "motion") {
        SettingRow(
            "bars  " + (if (EngineManager.bands == 0) "auto" else EngineManager.bands),
            "How many spectrum bars the meter modes draw (Bars, Bricks, Ladder, VU). \"auto\" " +
                "fits the screen; a fixed number past the analyser's native resolution asks it " +
                "for real extra bands rather than stretched copies of its neighbours.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (b in EngineManager.BAND_CHOICES) {
                    Chip(
                        if (b == 0) "auto" else "$b",
                        palette,
                        emphasis = b == EngineManager.bands,
                    ) { EngineManager.useBands(b) }
                }
            }
        }

        SettingRow(
            "motion",
            "How the bars move. \"snappy\" chases every hit; \"glide\" pops on a big hit, " +
                "swells on a small one, floats down and lets a hot bar lean into its neighbours.",
            palette,
        ) {
            ChoiceRow(palette) {
                for (m in EngineManager.MOTION_CHOICES) {
                    Chip(m, palette, emphasis = m == EngineManager.motion) {
                        EngineManager.useMotion(m)
                    }
                }
            }
        }

        val t = remember(EngineManager.sensitivity) {
            (ln(EngineManager.sensitivity / 0.15f) / ln(8f / 0.15f)).coerceIn(0f, 1f)
        }
        SettingRow(
            "sensitivity  ×%.2f".format(EngineManager.sensitivity),
            "Trim on top of the analyser's own auto-gain. Modes that trigger on level " +
                "rather than draw it — Fireworks launches at a rate set by energy — get " +
                "busier or calmer with this.",
            palette,
        ) {
            Slider(
                value = t,
                onValueChange = { EngineManager.useSensitivity(0.15f * (8f / 0.15f).pow(it)) },
                modifier = Modifier.width(280.dp),
                colors = SliderDefaults.colors(
                    thumbColor = fg,
                    activeTrackColor = fg,
                    inactiveTrackColor = fg.copy(alpha = 0.25f),
                ),
            )
        }

        }
        if (page == "device") DoctorSection(palette)
        if (page == "about") AboutPage(palette, onSheet)
    }
}

/** The doctor: what this device can do, measured, and what to fix. Same checks as spektr --doctor. */
@Composable
private fun DoctorSection(palette: Palette) {
    val fg = Color(palette.fg)
    val context = LocalContext.current
    val clipboard = LocalClipboardManager.current
    SettingRow(
        "doctor",
        "Measures how spektr runs on this device. It checks the way spektr --doctor checks a computer: how long your mode takes a " +
            "frame here, what the music analysis costs, whether sound is arriving, the screen and the " +
            "graphics chip. The picture stutters for two seconds while it measures.",
        palette,
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp)) {
            Chip(if (EngineManager.doctorBusy) "checking" else "check", palette,
                emphasis = EngineManager.doctorBusy) { EngineManager.runDoctor(context) }
            if (EngineManager.doctorRows != null) {
                Chip("copy", palette) { clipboard.setText(AnnotatedString(EngineManager.doctorText())) }
            }
        }
    }
    val crashed = remember { CrashReports.latest() }
    if (crashed != null) {
        SettingRow(
            "crash report",
            "spektr crashed at some point and kept a report: what it was doing and why it stopped. " +
                "Copy it and send it to the developer. It holds no audio and no notifications.",
            palette,
        ) {
            Chip("copy report", palette) { clipboard.setText(AnnotatedString(crashed)) }
        }
    }
    SettingRow(
        "gpu test",
        "Plays every mode the graphics chip draws, a few seconds each at your frame rate, and measures " +
            "what each holds and costs it: which keep the rate at full detail, which only coarser, which " +
            "drop frames, and the scene detail that suits this device. About two minutes; your mode " +
            "comes back after. Tap again to stop.",
        palette,
    ) {
        Row(horizontalArrangement = Arrangement.spacedBy(6.dp), verticalAlignment = Alignment.CenterVertically) {
            val at = EngineManager.gpuTestAt
            Chip(if (at.isEmpty()) "run" else "stop", palette, emphasis = at.isNotEmpty()) { EngineManager.runGpuTest() }
            if (at.isNotEmpty()) Text(at, color = palette.soft(0.7f), fontSize = 13.sp)
            else if (EngineManager.gpuTestRows != null) {
                Chip("copy", palette) {
                    clipboard.setText(AnnotatedString(EngineManager.gpuTestRows.orEmpty()
                        .joinToString("\n") { "[${it.status}] ${it.name}: ${it.value}" }))
                }
            }
        }
    }
    EngineManager.gpuTestRows?.let { DoctorRows(it, palette) }
    val rows = EngineManager.doctorRows ?: return
    DoctorRows(rows, palette)
}

/** The doctor's and the GPU test's rows: grouped by area, a mark, the value, the advice under it. */
@Composable
private fun DoctorRows(rows: List<EngineManager.DoctorRow>, palette: Palette) {
    val fg = Color(palette.fg)
    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
        var area = ""
        for (r in rows) {
            if (r.area != area) {
                area = r.area
                Text(area, color = palette.soft(0.65f), fontSize = 12.sp, fontWeight = FontWeight.Bold,
                    modifier = Modifier.padding(top = 8.dp))
            }
            val mark = when (r.status) { "ok" -> "ok"; "warn" -> "!!"; "bad" -> "xx"; else -> "--" }
            val tint = when (r.status) {
                "warn", "bad" -> fg
                "ok" -> fg.copy(alpha = 0.85f)
                else -> fg.copy(alpha = 0.6f)
            }
            Text("[$mark] ${r.name}: ${r.value}", color = tint, fontSize = 13.sp, fontFamily = FontFamily.Monospace,
                fontWeight = if (r.status == "warn" || r.status == "bad") FontWeight.Bold else FontWeight.Normal)
            if (r.advice.isNotEmpty()) {
                Text(r.advice, color = palette.soft(0.6f), fontSize = 12.sp, modifier = Modifier.padding(start = 34.dp))
            }
        }
    }
}

@Composable
private fun SettingRow(
    title: String,
    explanation: String,
    palette: Palette,
    trailing: (@Composable () -> Unit)? = null,
    control: (@Composable () -> Unit)? = null,
) {
    val fg = Color(palette.fg)
    var open by remember(title) { mutableStateOf(false) }
    val cut = remember(explanation) { firstSentence(explanation) }
    val folded = cut.length < explanation.length
    val accent = palette.accent()
    val about: @Composable () -> Unit = {
        Text(
            buildAnnotatedString {
                append(if (open || !folded) explanation else cut)
                if (folded) withStyle(SpanStyle(color = accent, fontWeight = FontWeight.Medium)) {
                    append(if (open) "  less" else "  more")
                }
            },
            color = palette.soft(0.62f), fontSize = 13.sp, lineHeight = 18.sp,
            modifier = if (folded) Modifier.clickable(
                interactionSource = remember { MutableInteractionSource() }, indication = null,
            ) { open = !open } else Modifier,
        )
    }
    Box(Modifier.fillMaxWidth().padding(horizontal = 20.dp).height(1.dp).background(fg.copy(alpha = 0.07f)))
    BoxWithConstraints(Modifier.fillMaxWidth()) {
        if (maxWidth < SETTING_SIDE_BY_SIDE) {
            Column(
                Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 14.dp),
                verticalArrangement = Arrangement.spacedBy(10.dp),
            ) {
                Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        Text(title, color = fg, fontSize = 16.sp, fontWeight = FontWeight.Bold, modifier = Modifier.weight(1f))
                        trailing?.invoke()
                    }
                    about()
                }
                control?.invoke()
            }
        } else {
            Row(
                Modifier.fillMaxWidth().padding(horizontal = 20.dp, vertical = 16.dp),
                verticalAlignment = Alignment.CenterVertically,
                horizontalArrangement = Arrangement.spacedBy(20.dp),
            ) {
                Column(Modifier.weight(1f), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Text(title, color = fg, fontSize = 16.sp, fontWeight = FontWeight.Bold)
                    about()
                }
                trailing?.invoke()
                control?.invoke()
            }
        }
    }
}

/** Up to the first full stop that ends a sentence (not one inside "e.g." or a number). */
private fun firstSentence(text: String): String {
    val m = Regex("""[.!?](\s+)(?=[A-Z"(])""").find(text) ?: return text
    return text.substring(0, m.range.first + 1)
}

/** Narrower than this, a setting's control goes under its explanation (SettingRow). */
private val SETTING_SIDE_BY_SIDE = 460.dp


/** Cell geometry: how wide/tall one grid cell is, and how far the glyph has to be squeezed horizontally to fill it. */
private data class CellMetrics(
    val w: Float,
    val h: Float,
    val fontSizeSp: Float,
    val scaleX: Float = 1f,
)

/** How to draw one codepoint: which Paint, the string, and the tracking that puts it on the grid. */
private class Glyph(val text: String, val paint: android.graphics.Paint, val spacingEm: Float)

/** Grid font, a fallback for what it does not have, and one cell of tracking. */
/** Codepoints below this (Latin, Greek, Cyrillic) are drawn in the monospace face. */
private const val MONO_END = 0x0500

private class GridPaints(
    private val main: android.graphics.Paint,
    private val fallback: android.graphics.Paint,
    private val cellW: Float,
    private val mono: android.graphics.Paint? = null,
) {
    /** Box-drawing characters are drawn as rectangles with this, not typeset — see [BoxArt]. */
    val boxPaint = android.graphics.Paint().apply { isAntiAlias = false }

    /** Skia draws text from the baseline; the wire format positions cells by their top edge. */
    val baseline: Float = -main.fontMetrics.top

    private val known = HashMap<Int, Glyph>(512)

    private val scratch = StringBuilder(256)

    /** A run of [n] copies of [glyph], built into the shared scratch. */
    fun run(glyph: Glyph, n: Int): String {
        scratch.setLength(0)
        for (k in 0 until n) scratch.append(glyph.text)
        return scratch.toString()
    }

    fun glyphFor(code: Int): Glyph = known.getOrPut(code) {
        val text = String(Character.toChars(code))
        val paint = when {
            mono != null && code in 0x21 until MONO_END && mono.hasGlyph(text) -> mono
            main.hasGlyph(text) -> main
            else -> fallback
        }
        paint.letterSpacing = 0f
        val advance = paint.measureText(text)
        Glyph(text, paint, if (advance > 0f) (cellW - advance) / paint.textSize else 0f)
    }
}

/** The Compose renderer. */
@Composable
fun GridView(palette: Palette) {
    val fontFamily = remember { FontFamily(Font(R.font.dejavu_sans)) }
    val textMeasurer = rememberTextMeasurer()
    val density = LocalDensity.current

    var viewW by remember { mutableStateOf(0) }
    var viewH by remember { mutableStateOf(0) }

    val rows = if (EngineManager.targetRows == EngineManager.AUTO_ROWS)
        EngineManager.autoRowsFor(viewW, viewH, density.density) else EngineManager.targetRows
    SideEffect { if (viewH > 0) EngineManager.noteAutoRows(EngineManager.autoRowsFor(viewW, viewH, density.density)) }
    val cell = remember(viewH, density, rows) {
        if (viewH <= 0) null
        else {
            val px = (viewH / rows.toFloat()).coerceIn(6f, 72f)
            val sp = with(density) { px.toSp() }
            val layout = textMeasurer.measure(
                "█",
                style = TextStyle(fontSize = sp, fontFamily = fontFamily),
            )
            val natural = layout.size.width.toFloat()
            val h = layout.size.height.toFloat()

            val target = h * 0.5f
            CellMetrics(target, h, sp.value, scaleX = target / natural)
        }
    }

    val context = LocalContext.current
    val paints = remember(cell) {
        val size = with(density) { (cell?.fontSizeSp ?: 12f).sp.toPx() }
        val squeeze = cell?.scaleX ?: 1f
        val main = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            typeface = ResourcesCompat.getFont(context, R.font.dejavu_sans)
            textSize = size
            textScaleX = squeeze
        }
        val fallback = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            typeface = android.graphics.Typeface.MONOSPACE
            textSize = size
            textScaleX = squeeze
        }
        val mono = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            typeface = ResourcesCompat.getFont(context, R.font.dejavu_sans_mono)
            textSize = size
            val natural = measureText("M")
            textScaleX = if (cell != null && natural > 0f) cell.w / natural else squeeze
        }
        GridPaints(main, fallback, cell?.w ?: size, mono)
    }

    val gridW = if (cell != null) (viewW / cell.w).toInt().coerceIn(8, 400) else 0
    val gridH = if (cell != null) (viewH / cell.h).toInt().coerceIn(8, 200) else 0

    LaunchedEffect(gridW, gridH, cell) {
        EngineManager.setGrid(gridW, gridH)
        cell?.let { EngineManager.cellW = it.w; EngineManager.cellH = it.h }
        cell?.let {
            android.util.Log.i(
                "spektr",
                "grid ${gridW}x${gridH}  cell %.1fx%.1f px (%.2f:1)  glyph squeeze %.3f"
                    .format(it.w, it.h, it.h / it.w, it.scaleX)
            )
        }
    }

    val blitter = remember { FieldBlitter() }
    val gridRenderer = remember {
        GridRenderer(
            ResourcesCompat.getFont(context, R.font.dejavu_sans) ?: android.graphics.Typeface.DEFAULT,
            android.graphics.Typeface.MONOSPACE,
            ResourcesCompat.getFont(context, R.font.dejavu_sans_mono),
        )
    }

    val sceneRenderer = remember { SceneRenderer() }

    var scaledFor by remember { mutableStateOf(0 to 0) }

    Box(
        Modifier.fillMaxSize().onSizeChanged { size ->
            viewW = size.width
            viewH = size.height
        }
    ) {
        val frame = EngineManager.lastFrame
        if (frame?.isScene == true) {
            AndroidView(
                factory = { ctx ->
                    GLSurfaceView(ctx).apply {
                        setEGLContextClientVersion(3)
                        setEGLConfigChooser(8, 8, 8, 0, 0, 0)
                        preserveEGLContextOnPause = true
                        setRenderer(sceneRenderer.also { it.submitPalette(palette) })
                        renderMode = GLSurfaceView.RENDERMODE_CONTINUOUSLY
                    }
                },
                update = { gl ->
                    if (viewW > 0 && viewH > 0 && (viewW to viewH) != scaledFor) {
                        scaledFor = viewW to viewH
                        val longest = maxOf(viewW, viewH)
                        if (longest > SceneRenderer.FIXED_LONG_SIDE) {
                            val k = SceneRenderer.FIXED_LONG_SIDE.toFloat() / longest
                            gl.holder.setFixedSize(
                                (viewW * k).toInt().coerceAtLeast(1),
                                (viewH * k).toInt().coerceAtLeast(1),
                            )
                        } else {
                            gl.holder.setSizeFromLayout()
                        }
                    }
                    sceneRenderer.submitPalette(palette)
                    sceneRenderer.submit(frame)
                },
                modifier = Modifier.fillMaxSize(),
            )
        } else if (frame != null && !gridRenderer.failed && cell != null) {
            val glow = EngineManager.glow
            val glowPx = with(density) { (if (glow == "strong") 14.dp else if (glow == "soft") 7.dp else 0.dp).toPx() }
            val glowAlpha = if (glow == "strong") 0.9f else 0.6f
            val textPx = with(density) { cell.fontSizeSp.sp.toPx() }
            val sink = remember { GridSink() }
            val make: (FrameBuf) -> GridRenderer.Input = { f ->
                GridRenderer.Input(f, palette, cell.w, cell.h, textPx, cell.scaleX, glowPx, glowAlpha)
            }
            SideEffect { sink.make = make }
            DisposableEffect(Unit) {
                EngineManager.frameSink = { f ->
                    val m = sink.make
                    val v = sink.view
                    if (m == null || v == null || gridRenderer.failed) false
                    else {
                        gridRenderer.submit(m(f))
                        v.requestRender()
                        true
                    }
                }
                EngineManager.glRunner = { r ->
                    val v = sink.view
                    if (v == null || gridRenderer.failed) false else { v.queueEvent(r); true }
                }
                onDispose {
                    EngineManager.frameSink = null
                    EngineManager.glRunner = null
                    sink.view = null
                }
            }
            AndroidView(
                factory = { ctx ->
                    GLSurfaceView(ctx).apply {
                        setEGLContextClientVersion(3)
                        setEGLConfigChooser(8, 8, 8, 0, 0, 0)
                        preserveEGLContextOnPause = true
                        setRenderer(gridRenderer)
                        renderMode = GLSurfaceView.RENDERMODE_WHEN_DIRTY
                    }.also { sink.view = it }
                },
                update = { gl ->
                    gridRenderer.submit(make(gridRenderer.showing ?: frame))
                    gl.requestRender()
                },
                modifier = Modifier.fillMaxSize(),
            )
        } else if (frame != null) {
            val sharp = rememberGraphicsLayer()
            val halo = rememberGraphicsLayer()
            val glow = EngineManager.glow
            val radius = with(density) { (if (glow == "strong") 14.dp else 7.dp).toPx() }
            val glowOn = glow != "off" && android.os.Build.VERSION.SDK_INT >= 31
            Canvas(
                Modifier.fillMaxSize().alpha(CaptureController.brightness()).drawWithContent {
                    if (!glowOn) {
                        drawContent()
                        return@drawWithContent
                    }
                    sharp.record { this@drawWithContent.drawContent() }
                    drawLayer(sharp)
                    halo.renderEffect = BlurEffect(radius, radius, TileMode.Decal)
                    halo.blendMode = BlendMode.Screen
                    halo.alpha = if (glow == "strong") 0.9f else 0.6f
                    halo.record { drawLayer(sharp) }
                    drawLayer(halo)
                }
            ) {
                if (frame.isField) {
                    blitter.draw(this, frame, palette)
                    return@Canvas
                }
                val c = cell ?: return@Canvas
                drawGrid(frame, palette, c, paints)
            }
        }
    }
}

/** Draws a field frame as one filtered bitmap. */
private class FieldBlitter {
    private var bitmap: android.graphics.Bitmap? = null
    private var pixels = IntArray(0)
    private var lut = IntArray(0)
    private var lutFor: Palette? = null

    fun draw(
        scope: androidx.compose.ui.graphics.drawscope.DrawScope,
        frame: FrameBuf,
        palette: Palette,
    ) {
        val n = frame.size
        if (n <= 0) return
        var bmp = bitmap
        if (bmp == null || bmp.width != frame.w || bmp.height != frame.h) {
            bmp?.recycle()
            bmp = android.graphics.Bitmap.createBitmap(
                frame.w, frame.h, android.graphics.Bitmap.Config.ARGB_8888
            )
            bitmap = bmp
            pixels = IntArray(n)
        }
        if (lutFor != palette) {
            lut = IntArray(256) { palette.bg }
            for (i in palette.ramp.indices) lut[i] = palette.ramp[i]
            lutFor = palette
        }
        val src = frame.cidx ?: return
        val dst = pixels
        val table = lut
        for (i in 0 until n) dst[i] = table[src[i].toInt() and 0xFF]
        bmp.setPixels(dst, 0, frame.w, 0, 0, frame.w, frame.h)

        scope.drawIntoCanvas { canvas ->
            val paint = android.graphics.Paint().apply {
                isFilterBitmap = true
                isDither = true
            }
            val dstRect = android.graphics.Rect(
                0, 0, scope.size.width.toInt(), scope.size.height.toInt()
            )
            canvas.nativeCanvas.drawBitmap(bmp, null, dstRect, paint)
        }
    }
}

private fun androidx.compose.ui.graphics.drawscope.DrawScope.drawGrid(
    frame: FrameBuf,
    palette: Palette,
    cell: CellMetrics,
    paints: GridPaints,
) {
    val cols = frame.w
    val rows = frame.h
    if (cols <= 0 || rows <= 0) return
    if (frame.isScene || frame.codes.isEmpty()) return
    val ramp = palette.ramp
    val rampColor = { idx: Int -> if (idx < ramp.size) Color(ramp[idx]) else Color(0xFF000000) }
    val bgIndex = { i: Int -> if (frame.planes == 3) frame.bidx!![i].toInt() and 0xFF else -1 }
    val baseline = paints.baseline

    var i = 0
    if (frame.planes == 3) {
        while (i < rows * cols) {
            val row = i / cols
            val col = i - row * cols
            val bg = bgIndex(i)
            val color = if (bg >= 0) rampColor(bg) else Color(palette.bg)
            var j = i + 1
            val rowEnd = (row + 1) * cols
            while (j < rowEnd && bgIndex(j) == bg) j++
            drawRect(
                color,
                topLeft = Offset(col * cell.w, row * cell.h),
                size = Size((j - i) * cell.w, cell.h),
            )
            i = j
        }
    }

    i = 0
    while (i < rows * cols) {
        val row = i / cols
        val col = i - row * cols
        val code = frame.codes[i]
        val fg = frame.cidx!![i].toInt() and 0xFF
        var j = i + 1
        val rowEnd = (row + 1) * cols
        while (j < rowEnd && frame.codes[j] == code && (frame.cidx!![j].toInt() and 0xFF) == fg) j++
        if (code != 0 && BoxArt.handles(code)) {
            val paint = paints.boxPaint
            paint.color = ramp.getOrElse(fg) { 0xFF000000.toInt() }
            drawIntoCanvas { canvas ->
                BoxArt.draw(canvas.nativeCanvas, code, j - i, col * cell.w, row * cell.h, cell.w, cell.h, paint)
            }
        } else if (code != 0) {
            val glyph = paints.glyphFor(code)
            val paint = glyph.paint
            paint.color = ramp.getOrElse(fg) { 0xFF000000.toInt() }
            paint.letterSpacing = glyph.spacingEm
            val text = if (j - i == 1) glyph.text else paints.run(glyph, j - i)
            drawIntoCanvas { canvas ->
                canvas.nativeCanvas.drawText(
                    text, col * cell.w, row * cell.h + baseline, paint,
                )
            }
        }
        i = j
    }
}

/** What the render thread needs to hand a frame to the GPU grid view without Compose. */
private class GridSink {
    @Volatile var make: ((FrameBuf) -> GridRenderer.Input)? = null
    @Volatile var view: GLSurfaceView? = null
}
