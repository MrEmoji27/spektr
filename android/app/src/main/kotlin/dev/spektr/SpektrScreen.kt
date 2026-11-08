@file:OptIn(androidx.compose.foundation.layout.ExperimentalLayoutApi::class)

package dev.spektr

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
import androidx.compose.ui.graphics.drawscope.drawIntoCanvas
import androidx.compose.ui.graphics.nativeCanvas
import androidx.compose.ui.layout.onSizeChanged
import androidx.compose.ui.platform.LocalClipboardManager
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.platform.LocalDensity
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
private enum class Sheet { None, Mode, Theme, ThemeEditor, Font, Settings, Changelog }

/**
 * The changelog, as shipped in the APK's assets.
 *
 * Read once and remembered: it is a few kilobytes, and re-reading it every
 * recomposition to draw the same text would be work for nothing.
 */
@Composable
private fun rememberChangelog(): List<String> {
    val context = LocalContext.current
    return remember {
        runCatching {
            reflow(context.assets.open("CHANGELOG.md").bufferedReader().readLines())
        }.getOrElse { listOf("The changelog did not ship with this build.") }
    }
}

/**
 * The changelog is wrapped at 100 columns in the file; on screen each of those breaks showed as a
 * line ending mid-sentence. A line that is not blank, not a heading, bullet or table row, joins
 * the line before it, unless that one is a heading or blank.
 */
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

/**
 * Just enough Markdown to read a changelog, and no more.
 *
 * Headings, bullets and `**bold**` are what this document is made of. A real
 * Markdown renderer would be a dependency and a lot of surface area to display
 * one file that we also write.
 */
private fun markdownLine(raw: String): AnnotatedString = buildAnnotatedString {
    var text = raw.trimEnd()
    var indent = ""
    if (text.startsWith("- ")) {
        indent = "  •  "
        text = text.removePrefix("- ")
    }
    append(indent)
    // Split on ** and alternate plain/bold; backticks become plain text, since
    // a monospace run inside a proportional paragraph reads worse than none.
    val parts = text.replace("`", "").split("**")
    parts.forEachIndexed { i, part ->
        if (i % 2 == 1) {
            withStyle(SpanStyle(fontWeight = FontWeight.Bold)) { append(part) }
        } else {
            append(part)
        }
    }
}

/**
 * The v2 screen: loading, idle (pick and start), or the grid with chrome.
 *
 * Mode and theme are pickable now. The chrome is tap-to-toggle over the grid:
 * the panel is meant to be watched, and a permanent row of controls across a
 * visualiser is the thing you notice instead of the picture.
 */
@Composable
fun SpektrScreen(onStartCapture: () -> Unit, onStopCapture: () -> Unit) {
    val engine = EngineManager.engine
    val error = EngineManager.error
    val palette = EngineManager.palette
    val capturing = CaptureController.live

    val view = LocalView.current
    LaunchedEffect(capturing) {
        view.keepScreenOn = capturing
    }

    // Once per process: the app's own start screen, while Python loads and a moment after.
    var introDone by remember { mutableStateOf(false) }
    Surface(color = Color(palette?.bg ?: 0xFF000000.toInt()), modifier = Modifier.fillMaxSize()) {
        // One picture for home and capture alike, outside the branch that swaps the controls. It was
        // inside each screen, so start and stop tore the GL surface down and built a new one (a
        // fresh context, the glyph atlas again, a black frame) right where the fade should land.
        // Its brightness is CaptureController.brightness(): 0.35 at home, up on start, down on stop.
        if (error == null && engine != null && palette != null) {
            GridView(palette)
            // Lyric lines in their own script, shaped by the platform over the grid (LyricOverlay).
            if (EngineManager.lyricScript == "native") {
                AndroidView(
                    factory = { LyricOverlay(it) },
                    update = { it.ramp = palette.ramp; it.invalidate() },
                    modifier = Modifier.fillMaxSize(),
                )
            }
            // Lyrics and Lyric Line as real text (LyricStage); the grid under them keeps only the backdrop.
            if (EngineManager.lyricText == "real" && EngineManager.mode in EngineManager.STAGE_MODES) {
                AndroidView(
                    factory = { LyricStage(it) },
                    update = { it.ramp = palette.ramp; it.invalidate() },
                    modifier = Modifier.fillMaxSize(),
                )
            }
        }
        when {
            error != null -> ErrorView(error)
            engine == null || palette == null -> if (introDone) LoadingView() else Unit
            // The controls cross over in a moment instead of swapping in one frame; only the
            // controls, the picture under them is the one GridView above and never moves.
            // A glide stop shows home while the picture is still settling, over a slower cross.
            else -> Crossfade(targetState = capturing && !CaptureController.gliding,
                animationSpec = tween(if (CaptureController.gliding) 900 else 300), label = "controls") { live ->
                if (live) CaptureView(engine, palette, onStopCapture) else IdleView(engine, palette, onStartCapture)
            }
        }
        if (!introDone && error == null) {
            StartScreen(
                ramp = EngineManager.introRamp,
                bg = EngineManager.introBg,
                ready = engine != null && palette != null,
                onDone = { introDone = true },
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
    Chip(if (compact) "" else EngineManager.theme, palette, leading = { ThemeDot(palette) },
        description = "theme: ${EngineManager.theme}") { onSheet(Sheet.Theme) }
    val on = EngineManager.shuffle
    Chip(if (compact) "" else "shuffle", palette, icon = ShellIcons.Shuffle, emphasis = on,
        description = if (on) "shuffle on" else "shuffle off") { EngineManager.useShuffle(!on) }
    // Only with a lyric mode on screen: real-text faces for Lyrics and Lyric Line, the art fonts
    // for the grid ones (Bootleg, TTY, classic grid lyrics).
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
        color = Color(palette.fg).copy(alpha = 0.55f),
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

    // The mode draws behind this too (SpektrScreen's GridView), dimmed, before any consent has
    // been given: home shows the mode you are about to pick instead of describing it by name.
    // The wordmark sits high, so the mode's own message in the middle stays clear of it; the
    // controls sit in the bar at the bottom, where a thumb reaches.
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val compact = maxWidth < COMPACT_BAR
        Column(
            Modifier.align(Alignment.TopCenter).padding(top = maxHeight * 0.2f),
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
            LyricAccessHint(palette)
            // Out of the way while a panel is open: the panel covered half of it.
            AnimatedVisibility(
                visible = sheet == Sheet.None,
                enter = fadeIn(tween(220)) + slideInVertically(tween(260)) { it / 2 },
                exit = fadeOut(tween(180)) + slideOutVertically(tween(220)) { it / 2 },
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
    // The grace stop dims the picture (CaptureController.brightness) to the home screen's level,
    // and the same view goes on at that brightness under the home controls: no cut.
    val stopping = CaptureController.state == CaptureController.State.Stopping
    var sheet by remember { mutableStateOf(Sheet.None) }
    var chrome by remember { mutableStateOf(true) }
    // Any touch on the bar starts its clock again; a panel open, or a stop winding down, keeps it up.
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
        // A tap anywhere on the picture shows or hides the controls. No ripple
        // and no indication: the target is the whole visualiser, and a ripple
        // across it is a flash of grey over the thing being watched.
        Box(
            Modifier.fillMaxSize().clickable(
                interactionSource = remember { MutableInteractionSource() },
                indication = null,
            ) { chrome = !chrome; poke++ }
        )
        AnimatedVisibility(
            visible = chrome,
            enter = fadeIn(tween(220)),
            exit = fadeOut(tween(320)),
            modifier = Modifier.align(Alignment.TopStart),
        ) {
            val (name, family) = heroName()
            Text(name, color = fg.copy(alpha = 0.45f), fontSize = 18.sp, fontWeight = FontWeight.Bold,
                fontFamily = family, letterSpacing = 0.7.sp,
                // Bare text, no backing: the name is quiet and the picture shows round it.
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
                        // Smooth draws the grid's picture; real text has none to smooth.
                        if (EngineManager.mode !in EngineManager.scenes && !EngineManager.onStage) {
                            Chip(if (compact) "" else "smooth", palette, icon = ShellIcons.Smooth,
                                emphasis = EngineManager.smooth, description = "smooth") {
                                EngineManager.useSmooth(!EngineManager.smooth)
                            }
                        }
                        Chip(if (EngineManager.deck == "boxed" && !compact) "settings" else "", palette,
                            icon = ShellIcons.Settings, description = "settings") { sheet = Sheet.Settings }
                        BarDivider(palette)
                        // While it winds down, a second tap ends it now, and the label says so.
                        Chip(if (stopping) "stop now" else "stop", palette, icon = ShellIcons.Stop,
                            kind = ChipKind.Accent, onClick = onStop)
                    }
                    // How long until the bar hides itself.
                    Box(Modifier.width(120.dp).height(3.dp).background(fg.copy(alpha = 0.15f), RoundedCornerShape(2.dp))) {
                        Box(Modifier.fillMaxHeight().fillMaxWidth(left.value).background(fg.copy(alpha = 0.5f), RoundedCornerShape(2.dp)))
                    }
                }
            }
        }
    }
    Pickers(engine, palette, sheet) { sheet = it }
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

/**
 * A panel on the right, not a bottom sheet.
 *
 * A bottom sheet reads a fling on its list as a swipe down, so scrolling the mode list closed it.
 * This one closes only on purpose: the close chip, the back gesture, or a tap on the picture
 * beside it. Picking keeps it open, so the mode or theme can be judged live behind it.
 */
@Composable
private fun Pickers(engine: PyEngine, palette: Palette, sheet: Sheet, onSheet: (Sheet) -> Unit) {
    if (sheet == Sheet.None) return
    LaunchedEffect(sheet) {
        if (sheet == Sheet.Theme) EngineManager.loadSwatches()
        if (sheet == Sheet.Font && !EngineManager.onStage) EngineManager.loadFontsFor()
        // The panel that loaded dozens of faces to show its tiles is shut: those faces go too,
        // except the ones chosen (EngineManager.pruneFaces).
        if (sheet != Sheet.Font) EngineManager.pruneFaces()
    }
    BackHandler { onSheet(Sheet.None) }
    val fg = Color(palette.fg)
    val bg = Color(palette.bg)
    val quiet = remember { MutableInteractionSource() }
    val swallow = remember { MutableInteractionSource() }
    BoxWithConstraints(Modifier.fillMaxSize()) {
        val wide = maxWidth > 700.dp
        val panelWidth = if (wide) (maxWidth * 0.42f).coerceIn(420.dp, 680.dp) else maxWidth - 16.dp
        val shape = RoundedCornerShape(20.dp)
        val shown = remember { MutableTransitionState(false).apply { targetState = true } }
        Box(
            Modifier.fillMaxSize()
                .background(Color.Black.copy(alpha = if (wide) 0.2f else 0.55f))
                .clickable(interactionSource = quiet, indication = null) { onSheet(Sheet.None) }
        )
        AnimatedVisibility(
            visibleState = shown,
            enter = fadeIn(tween(180)) + slideInHorizontally(tween(260)) { it / 4 },
            modifier = Modifier.align(Alignment.CenterEnd),
        ) {
        Column(
            Modifier
                .padding(8.dp)
                .width(panelWidth)
                .fillMaxHeight()
                .shadow(24.dp, shape, clip = false)
                .clip(shape)
                .background(bg, shape)            // opaque: the bar under it showed through
                .border(1.dp, fg.copy(alpha = 0.18f), shape)
                // Taps on the panel itself must not fall through to the scrim and close it.
                .clickable(interactionSource = swallow, indication = null) {}
                .padding(top = 14.dp),
        ) {
            Row(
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
                    Sheet.None -> ""
                }
                Text(
                    title, color = fg, fontSize = 24.sp, fontWeight = FontWeight.Bold,
                    modifier = Modifier.weight(1f),
                )
                Chip("", palette, icon = ShellIcons.Close, description = "close") { onSheet(Sheet.None) }
            }
            Box(Modifier.weight(1f).fillMaxWidth()) {
                when (sheet) {
                    Sheet.Mode -> ModeGrid(engine, palette) { EngineManager.selectMode(it) }
                    Sheet.Theme -> ThemeGrid(EngineManager.themeNames, EngineManager.swatches, palette,
                        onNew = { onSheet(Sheet.ThemeEditor) }) {
                        EngineManager.selectTheme(it)
                    }
                    Sheet.ThemeEditor -> ThemeEditor(palette) { onSheet(Sheet.Theme) }
                    Sheet.Font -> FontGrid(palette)
                    Sheet.Settings -> SettingsWithTabs(palette, onSheet)
                    Sheet.Changelog -> ChangelogList(palette)
                    Sheet.None -> Unit
                }
            }
        }
        }
    }
}

/** The settings' sections, as the tabs name them, and the heading each jumps to. */
private val SETTING_TABS = listOf(
    "lyrics" to "song and lyrics", "picture" to "picture", "motion" to "bars and motion",
    "device" to "this device", "about" to "about",
)

/** The settings list under a row of tabs: one per section, lit while that section is on screen. */
@Composable
private fun SettingsWithTabs(palette: Palette, onSheet: (Sheet) -> Unit) {
    val scroll = rememberScrollState()
    val anchors = remember { mutableStateMapOf<String, Int>() }
    val scope = rememberCoroutineScope()
    // A tab tapped stays lit until the list is scrolled by hand; else the section at the top is lit.
    var picked by remember { mutableStateOf<String?>(null) }
    var jumping by remember { mutableStateOf(false) }
    LaunchedEffect(scroll.isScrollInProgress) {
        if (scroll.isScrollInProgress && !jumping) picked = null
    }
    val here = picked
        ?: SETTING_TABS.lastOrNull { (_, heading) -> (anchors[heading] ?: Int.MAX_VALUE) <= scroll.value + 40 }?.first
        ?: SETTING_TABS.first().first
    Column(Modifier.fillMaxSize()) {
        Row(
            Modifier.fillMaxWidth().horizontalScroll(rememberScrollState()).padding(horizontal = 20.dp, vertical = 6.dp),
        ) {
            ChoiceRow(palette) {
                for ((tab, heading) in SETTING_TABS) {
                    Chip(tab, palette, emphasis = tab == here) {
                        anchors[heading]?.let { y ->
                            picked = tab
                            scope.launch {
                                jumping = true
                                scroll.animateScrollTo(y)
                                jumping = false
                            }
                        }
                    }
                }
            }
        }
        Box(Modifier.fillMaxWidth().height(1.dp).background(Color(palette.fg).copy(alpha = 0.08f)))
        // Room under the last section for it to come to the top: the tablet and about sections are
        // short, and the list stopped at the bottom before "this device" reached the top, so its tab
        // seemed to go nowhere (2026-11-08).
        BoxWithConstraints(Modifier.weight(1f).fillMaxWidth()) {
            val room = maxHeight
            Column(Modifier.fillMaxSize().verticalScroll(scroll)) {
                CompositionLocalProvider(LocalAnchors provides anchors) {
                    SettingsList(palette, onSheet)
                }
                Spacer(Modifier.height(room))
            }
        }
    }
}

private val GROUP_TITLES = mapOf(
    "scenes" to "scenes", "spectrum" to "spectrum", "stereo" to "stereo",
    "scope" to "scope & wave", "particles" to "particles", "wild" to "wild",
    "fields" to "fields", "lofi" to "lo-fi", "terrain" to "terrain", "cosmos" to "cosmos",
    "jp" to "japan", "lyric" to "lyrics", "off" to "off",
)

/**
 * Every mode in tiles, one section per family, opened at the family of the mode in use. Kept bare on
 * purpose (the user, 2026-11-08): no search, no tabs, just the families.
 */
@Composable
private fun ModeGrid(engine: PyEngine, palette: Palette, onPick: (String) -> Unit) {
    val current = EngineManager.mode
    val sections = remember(engine) {
        engine.modes.groupBy { engine.groups[it] ?: "other" }.toList()
    }
    // Each section's title as a flattened index: one title per section, then its tiles.
    val starts = remember(sections) {
        var at = 0
        sections.map { (_, names) -> at.also { at += 1 + names.size } }
    }
    val home = remember(engine) { sections.indexOfFirst { current in it.second }.coerceAtLeast(0) }
    // Opens at the family of the mode in use; nothing above the grid, nothing that reads the scroll.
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
    val current = EngineManager.theme
    val byName = remember(swatches) { swatches.associateBy { it.name } }
    var filter by remember { mutableStateOf(0) }
    val mine = EngineManager.userThemes
    val filters = if (mine.isEmpty()) listOf("all", "dark", "light") else listOf("all", "dark", "light", "yours")
    // Light by its background's luminance; a theme not measured yet counts as dark.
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
                val label = if (name in mine) "$name (yours)" else name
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

/** Real-text faces for the stage modes, each tile named in its own face; then the script fonts. */
@Composable
private fun StageFontGrid(palette: Palette) {
    val current = EngineManager.stageFonts[EngineManager.mode].orEmpty()
    val choices = listOf("") + EngineManager.STAGE_FONT_CHOICES
    val context = LocalContext.current
    val scripts = remember { EngineManager.SCRIPT_FONTS.groupBy { it.script }.toList() }
    // Where each section starts in the grid: the faces at 0, then a title and its tiles per script.
    val starts = remember(scripts) {
        var at = choices.size
        listOf(0) + scripts.map { (_, fonts) -> at.also { at += 1 + fonts.size } }
    }
    val grid = rememberLazyGridState()
    val scope = rememberCoroutineScope()
    val here = starts.indexOfLast { it <= grid.firstVisibleItemIndex }.coerceAtLeast(0)
    Column(Modifier.fillMaxSize()) {
    PanelTabs(listOf("faces") + scripts.map { it.first.lowercase() }, here, palette) { i ->
        scope.launch { grid.animateScrollToItem(starts[i]) }
    }
    LazyVerticalGrid(
        columns = GridCells.Adaptive(190.dp),
        state = grid,
        modifier = Modifier.weight(1f).fillMaxWidth().padding(horizontal = 12.dp).padding(top = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp),
        verticalArrangement = Arrangement.spacedBy(8.dp),
    ) {
        items(choices.size, key = { "stage:" + choices[it] }) { k ->
            val key = choices[k]
            val face = remember(key) {
                if (key.isEmpty()) null
                else FontFamily(androidx.compose.ui.text.font.Typeface(android.graphics.Typeface.create(key, android.graphics.Typeface.NORMAL)))
            }
            Tile(if (key.isEmpty()) "default" else key.removePrefix("sans-serif-").replace("-", " "),
                key == current, palette, fontFamily = face) {
                EngineManager.useStageFont(key)
            }
        }
        // The songs' own scripts: each tile says its name and a few words in its script, set in it.
        for ((script, fonts) in scripts) {
            item(key = "script:$script", span = { GridItemSpan(maxLineSpan) }) {
                SectionTitle(script, fonts.size, palette)
            }
            items(fonts.size, key = { fonts[it].key }) { k ->
                val f = fonts[k]
                val face = remember(f.key) {
                    FontFamily(androidx.compose.ui.text.font.Typeface(
                        EngineManager.typefaceFor(context, f.key, android.graphics.Typeface.NORMAL)))
                }
                Tile("${f.name}   ${f.sample}", f.key == current, palette, fontFamily = face) {
                    EngineManager.useStageFont(f.key)
                }
            }
        }
        item(span = { GridItemSpan(maxLineSpan) }) { Spacer(Modifier.height(24.dp)) }
    }
    }
}

/** The grid font each grid lyric mode draws in by default: its "default" tile shows that one. */
private val MODE_GRID_FONT = mapOf("Bootleg" to "alphabet", "TTY" to "standard")

/**
 * The fonts the mode on screen can draw its words in; "default" is the mode's own.
 *
 * Bootleg, TTY and grid Lyric Line draw in cells, like a terminal: each tile shows the font as the
 * grid would draw it, in the grid's own monospace face, so the pick is made by eye, not by name.
 */
@Composable
private fun FontGrid(palette: Palette) {
    if (EngineManager.onStage) return StageFontGrid(palette)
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
        // Bootleg draws a line in another script as real text (lyrics script native): its font here.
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

/**
 * One grid font: its name, then a small screen of cells with the font's rendering of a word, sized
 * so the widest row fits. Filled when it is the one in use, like [Tile].
 */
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
            .clickable(onClick = onClick)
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
                Text("...", color = fg.copy(alpha = 0.3f), fontSize = 12.sp)
            } else if (rows.isEmpty() || cols == 0) {
                Text("cannot draw this word", color = fg.copy(alpha = 0.4f), fontSize = 11.sp)
            } else {
                // DejaVu Sans Mono's advance is 0.602 em; rows sit flush, as on the grid.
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
        Text(title.uppercase(), color = fg.copy(alpha = 0.7f), fontSize = 12.sp, fontWeight = FontWeight.Bold,
            letterSpacing = 1.2.sp)
        Text("  $count", color = fg.copy(alpha = 0.4f), fontSize = 12.sp)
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
            .clickable(onClick = onClick)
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

/**
 * Splits the changelog into its versions.
 *
 * Everything before the first `##` is the document's own preamble and belongs
 * to no release, so it is returned separately rather than folded into the
 * first one — collapsing the newest version should not hide the explanation
 * of what the file is.
 */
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
    // The newest is open and the rest are shut. What people want from a
    // changelog is what changed *this* time; the older entries are there to
    // be looked up, not to be scrolled past on the way.
    val open = remember(versions) { mutableStateListOf(*Array(versions.size) { it == 0 }) }
    // Paragraphs opened by hand, as "release:line"; all start folded.
    val unfolded = remember(versions) { mutableStateListOf<String>() }

    // The file's own heading and its note to developers are left out: the panel says what it is.
    Column(Modifier.fillMaxSize()) {
    if (versions.size > 1) {
        // "spektr 0.7.0" is "0.7.0"; "Android v0.5.0 — ships in spektr 0.7.0" is "android 0.5.0".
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
                    // Only when there is a count worth showing: a release
                    // written as plain paragraphs has no `###` headings, and
                    // "0 sections" reads as an empty release rather than as
                    // one that simply is not subdivided.
                    val sections = release.body.count { it.startsWith("### ") }
                    if (!open[v] && sections > 0) {
                        Text(
                            "$sections sections",
                            color = fg.copy(alpha = 0.5f),
                            fontSize = 12.sp,
                        )
                    }
                }
            }
            if (open[v]) {
                // A paragraph that opens with a bold headline folds to that headline; a tap opens
                // it. Everything else (headings, bullets, tables) shows as it is.
                items(release.body.size) { i ->
                    val raw = release.body[i]
                    val m = HEADLINE.matchEntire(raw.trim())
                    if (m == null) {
                        ChangelogLine(raw, fg)
                    } else {
                        val key = "$v:$i"
                        val shown = key in unfolded
                        Column(Modifier.fillMaxWidth().padding(vertical = 3.dp)) {
                            Row(
                                Modifier.fillMaxWidth()
                                    .clip(RoundedCornerShape(10.dp))
                                    .clickable { if (shown) unfolded.remove(key) else unfolded.add(key) }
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
                                Text(markdownLine(m.groupValues[2].trim()), color = fg.copy(alpha = 0.85f), fontSize = 14.sp,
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
private fun ChangelogLine(raw: String, fg: Color) {
    when {
        raw.isBlank() -> Spacer(Modifier.height(10.dp))

        // `##` never reaches here — those are the collapsible release headers,
        // drawn by ChangelogList itself.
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

        // A table row would wrap into nonsense at this width, and the
        // changelog's tables are all "measurement | number" pairs that
        // read fine as one line. The |---|---| separator carries nothing.
        raw.startsWith("|") ->
            if (raw.replace("-", "").replace("|", "").isBlank()) {
                Spacer(Modifier.height(2.dp))
            } else {
                Text(
                    raw.trim('|', ' ').replace("|", "   ·   "),
                    color = fg.copy(alpha = 0.85f),
                    fontSize = 13.sp,
                )
            }

        else -> Text(
            markdownLine(raw),
            color = fg.copy(alpha = 0.85f),
            fontSize = 14.sp,
            lineHeight = 20.sp,
        )
    }
}

@Composable
private fun SettingsList(palette: Palette, onSheet: (Sheet) -> Unit = {}) {
    val fg = Color(palette.fg)
    Column(Modifier.fillMaxWidth().padding(bottom = 24.dp)) {
        val context = LocalContext.current
        PanelHeading("song and lyrics", palette)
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

        // Native script: an experiment, Android first (LyricOverlay says how it is drawn).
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
            "The word the sweep reaches in the real-text lyrics: \"jump\" hops it up and lights it, " +
                "\"glow\" lights it in place, \"off\" leaves the sweep alone.",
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
            "Moves the words against the music. The player says where the song is, but what " +
                "you hear comes later through a Bluetooth headset, about 150 to 250 ms: set " +
                "\"later\" until each line lights as it is sung.",
            palette,
        ) {
            ChoiceRow(palette) {
                Chip("earlier", palette) { EngineManager.useLyricDelay(delay - EngineManager.LYRIC_DELAY_STEP_MS) }
                Chip("0", palette, emphasis = delay == 0) { EngineManager.useLyricDelay(0) }
                Chip("later", palette) { EngineManager.useLyricDelay(delay + EngineManager.LYRIC_DELAY_STEP_MS) }
            }
        }

        PanelHeading("picture", palette)
        SettingRow(
            "shuffle",
            "Changes the mode, the theme or both on its own, every few seconds. Off, or pick what " +
                "it changes, then how often. Picking " +
                "something yourself starts the clock again.",
            palette,
        ) {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                // One control: off, or what it shuffles (picking that turns it on).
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

        // Bars keep their width and gutters only appear where there is room
        // for them, so a high count thins the picture out instead of ruling
        // dark lines between the bars — which is what a fixed one-column
        // gutter per band did once counts could be pushed past the screen.
        PanelHeading("bars and motion", palette)
        SettingRow(
            "bars  " + (if (EngineManager.bands == 0) "auto" else EngineManager.bands),
            "How many spectrum bars the meter modes draw (Bars, Bricks, Ladder, VU). \"auto\" " +
                "fits the screen; a fixed number past the analyser's native resolution asks it " +
                "for real extra bands rather than stretched copies of its neighbours.",
            palette,
        ) {
            // Seven short choices: one joined control, as the other rows.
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

        // Motion is how the bars move, not what they measure: the analysis is
        // upstream of it and identical under both profiles. "glide" is the
        // slower, centred character — cava's smoothing reproduced without its
        // frame-rate coupling.
        SettingRow(
            "motion",
            "How the bars move. \"snappy\" chases every hit; \"glide\" rises lazily, " +
                "sinks for most of a second and lets a hot bar lean into its neighbours — " +
                "the relaxed look people know from cava.",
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

        // Log scale: the useful range is multiplicative — 0.5 and 2.0 are the
        // same size of change in opposite directions — and a linear slider
        // over 0.15..8 puts everything under 1.0 in the first eighth of it.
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

        PanelHeading("this device", palette)
        DoctorSection(palette)

        PanelHeading("about", palette)
        SettingRow("what's new", "What changed in each version of spektr, newest first.", palette) {
            Chip("open", palette, icon = ShellIcons.New) { onSheet(Sheet.Changelog) }
        }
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
    val rows = EngineManager.doctorRows ?: return
    Column(Modifier.fillMaxWidth().padding(horizontal = 20.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
        var area = ""
        for (r in rows) {
            if (r.area != area) {
                area = r.area
                Text(area, color = fg.copy(alpha = 0.65f), fontSize = 12.sp, fontWeight = FontWeight.Bold,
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
                Text(r.advice, color = fg.copy(alpha = 0.6f), fontSize = 12.sp, modifier = Modifier.padding(start = 34.dp))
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
    // The first sentence says what it is; the rest is behind "more", so the list reads as a list.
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
            color = fg.copy(alpha = 0.62f), fontSize = 13.sp, lineHeight = 18.sp,
            modifier = if (folded) Modifier.clickable(
                interactionSource = remember { MutableInteractionSource() }, indication = null,
            ) { open = !open } else Modifier,
        )
    }
    // Side by side only where there is room. In portrait the sheet is about
    // 420 dp wide and a row of seven chips took all of it: the explanation got
    // a column one letter wide and ran down the sheet (2026-11-07). Narrow, the
    // explanation goes on top and the control under it.
    // A hairline between rows, so each setting reads as its own thing.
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
private val SETTING_SIDE_BY_SIDE = 600.dp


/**
 * Cell geometry: how wide/tall one grid cell is, and how far the glyph has to
 * be squeezed horizontally to fill it. See where this is built for why the
 * cell is forced to 2:1 rather than taken as the font gives it.
 */
private data class CellMetrics(
    val w: Float,
    val h: Float,
    val fontSizeSp: Float,
    val scaleX: Float = 1f,
)

/** How to draw one codepoint: which Paint, the string, and the tracking that puts it on the grid. */
private class Glyph(val text: String, val paint: android.graphics.Paint, val spacingEm: Float)

/**
 * Grid font, a fallback for what it does not have, and one cell of tracking.
 *
 * Two separate problems, both invisible from the Python side.
 *
 * **Coverage.** DejaVu Sans has braille, the block elements and box drawing —
 * nearly everything the modes emit — but not halfwidth katakana, and Matrix is
 * built entirely out of it. A custom Typeface carries no system fallback, so
 * those cells draw as tofu. Anything DejaVu lacks goes to a MONOSPACE Paint,
 * which resolves through the platform chain and reaches Noto Sans CJK.
 *
 * **Advance.** This is what made a dozen modes look broken. The renderer
 * measures one cell from U+2588 and draws a whole run as a single string —
 * which only lands on the grid if every glyph advances by exactly one cell,
 * and in DejaVu almost none of them do. Braille is 0.7324 em against the full
 * block's 0.7690: every braille glyph in a run lands 4.8% of a cell to the
 * left of the one before it, so a hundred-cell row finishes five cells adrift
 * and the picture shears. Every braille mode was affected — Locket, Tunnel,
 * Dither Storm, Gonio, Valentine — and the block-element modes were not, which
 * is why Kaleidoscope looked perfect in v1 and hid the bug.
 *
 * The fix is tracking, not scaling: `letterSpacing` pads each glyph's advance
 * out to exactly one cell without touching its shape, and Minikin splits that
 * padding either side, so the glyph also ends up centred in its box. One
 * drawText per run still, and the run stays on the grid however wide the
 * glyph is.
 */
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

    // Cached per codepoint: hasGlyph and measureText both allocate a String,
    // and the alternative is doing that per cell per frame.
    private val known = HashMap<Int, Glyph>(512)

    // One builder for the whole frame rather than one per run.
    private val scratch = StringBuilder(256)

    /**
     * A run of [n] copies of [glyph], built into the shared scratch.
     *
     * appendCodePoint would be wrong here even though the glyph is one
     * codepoint: [Glyph.text] already holds the surrogate pair for the astral
     * codepoints some modes emit, so appending the string is both correct and
     * cheaper than re-encoding it.
     */
    fun run(glyph: Glyph, n: Int): String {
        scratch.setLength(0)
        for (k in 0 until n) scratch.append(glyph.text)
        return scratch.toString()
    }

    fun glyphFor(code: Int): Glyph = known.getOrPut(code) {
        val text = String(Character.toChars(code))
        // Letters go in the monospace face, sized so one fills one cell: in the
        // squeezed proportional face an i sat in a sea of padding and lyrics
        // read "I t h  e n  p a a t h a" (2026-11-07, portrait). Braille,
        // blocks and other scripts keep the main face, whose shapes the modes
        // were tuned on.
        val paint = when {
            mono != null && code in 0x21 until MONO_END && mono.hasGlyph(text) -> mono
            main.hasGlyph(text) -> main
            else -> fallback
        }
        // Measured with tracking off, or the measurement includes the tracking
        // left over from whichever run was drawn last.
        paint.letterSpacing = 0f
        val advance = paint.measureText(text)
        Glyph(text, paint, if (advance > 0f) (cellW - advance) / paint.textSize else 0f)
    }
}

/**
 * The Compose renderer. Measures its own cell metrics from the grid font,
 * reports the resulting cell counts to [EngineManager] (which renders at
 * exactly that size), and draws each frame run-length-encoded: one rect per
 * background run, one drawText per foreground run — the same idea
 * make_strips uses on desktop, reimplemented against the wire format.
 */
@Composable
fun GridView(palette: Palette) {
    val fontFamily = remember { FontFamily(Font(R.font.dejavu_sans)) }
    val textMeasurer = rememberTextMeasurer()
    val density = LocalDensity.current

    var viewW by remember { mutableStateOf(0) }
    var viewH by remember { mutableStateOf(0) }

    // Glyph size derives from the view height and the chosen row count; the
    // cell metrics are the measured glyph box. U+2588 (full block) is
    // measured: it is the widest glyph the modes emit, so nothing ever
    // overflows a cell.
    // Auto: as many rows as the screen holds at the tablet's row height for this orientation;
    // a rotation is a new view size, so the count follows the way the screen is held.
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

            // The cell is forced to 2:1, and the glyphs are squeezed to fit it.
            //
            // Every mode in the engine assumes a terminal cell: about twice as
            // tall as it is wide. That assumption is load-bearing — it is why
            // Radial's rings are round, why Fireworks' bursts are spherical,
            // and why the modes that halve a vertical velocity or a dx do so.
            // DejaVu Sans in a Compose line box is 1.57:1, not 2:1, so every
            // one of those corrections was over-correcting by 27%: bursts came
            // out two and a half times wider than tall, and a rocket climbing
            // a given number of dot rows rose 21% less far up the screen than
            // the mode intended.
            //
            // Squeezing horizontally rather than padding vertically, because a
            // block element has to keep tiling: U+2588 fills its advance box,
            // so scaling the box scales the fill and solid areas stay solid.
            // Adding leading instead would put a gap between every row.
            val target = h * 0.5f
            CellMetrics(target, h, sp.value, scaleX = target / natural)
        }
    }

    // One Paint for the whole grid, not a TextStyle per run.
    //
    // The first version called Compose's drawText once per run with a freshly
    // built TextStyle. Every one of those is a full text layout — measure and
    // shape — and the new style object each time meant nothing could be cached
    // between them. On the tablet that was 93 ms a frame at the 50th
    // percentile against a 33 ms target, with the GPU idle at 5 ms: all of it
    // was text layout on the CPU.
    //
    // A grid renderer does not need layout. Every cell is one glyph in a known
    // box, so this is a direct Skia draw with a reusable Paint — set the
    // colour, draw the run, move on.
    val context = LocalContext.current
    val paints = remember(cell) {
        val size = with(density) { (cell?.fontSizeSp ?: 12f).sp.toPx() }
        val squeeze = cell?.scaleX ?: 1f
        val main = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            typeface = ResourcesCompat.getFont(context, R.font.dejavu_sans)
            textSize = size
            textScaleX = squeeze
        }
        // MONOSPACE rather than a second bundled font: it resolves through the
        // platform's fallback chain, which reaches Noto Sans CJK, so the app
        // does not carry a CJK font to draw forty-five katakana.
        val fallback = android.graphics.Paint(android.graphics.Paint.ANTI_ALIAS_FLAG).apply {
            typeface = android.graphics.Typeface.MONOSPACE
            textSize = size
            textScaleX = squeeze
        }
        // Monospace letters, scaled so the advance is exactly one cell: no
        // padding, so text reads as it does in a terminal.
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

    // One bitmap and one pixel buffer for the whole session, resized only when
    // the field's shape changes. Allocating a 470x270 Bitmap per frame at 30
    // fps is 130k ints of garbage a frame, and the collector notices.
    val blitter = remember { FieldBlitter() }
    val gridRenderer = remember {
        GridRenderer(
            ResourcesCompat.getFont(context, R.font.dejavu_sans) ?: android.graphics.Typeface.DEFAULT,
            android.graphics.Typeface.MONOSPACE,
            ResourcesCompat.getFont(context, R.font.dejavu_sans_mono),
        )
    }

    // Held explicitly: GLSurfaceView exposes setRenderer but no getter, so
    // the update path talks to this instance directly.
    val sceneRenderer = remember { SceneRenderer() }

    // The surface size the scene view was last scaled for. Held so the clamp
    // is applied once per layout rather than on every recomposition — a
    // setFixedSize call tears the surface down and builds it again.
    var scaledFor by remember { mutableStateOf(0 to 0) }

    // The scene branch is the port's exclusive: when a scene is selected,
    // Python ships parameters rather than a picture and a fragment shader
    // draws the frame. The frame itself is the switch — no separate view
    // toggle exists.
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
                        // Asked for rather than inherited: the default chooser
                        // takes 565 colour, and a scene shaded through a
                        // 64-entry ramp bands visibly at five bits of blue.
                        // No depth buffer — a raymarcher sorts along its own
                        // ray and never needs one.
                        setEGLConfigChooser(8, 8, 8, 0, 0, 0)
                        preserveEGLContextOnPause = true
                        setRenderer(sceneRenderer.also { it.submitPalette(palette) })
                        renderMode = GLSurfaceView.RENDERMODE_CONTINUOUSLY
                    }
                },
                update = { gl ->
                    // Render below native and let the display scale up. A
                    // raymarcher is fill-bound and this panel is four
                    // megapixels — the whole frame is one shader, so the cost
                    // is exactly the pixel count.
                    //
                    // Applied here rather than at construction because the
                    // view has not been measured when the factory runs: doing
                    // it there read zeroes, skipped the clamp, and rendered
                    // every frame at full resolution.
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
            // The GPU path: one textured draw per frame, see GridRenderer.
            val glow = EngineManager.glow
            val glowPx = with(density) { (if (glow == "strong") 14.dp else if (glow == "soft") 7.dp else 0.dp).toPx() }
            val glowAlpha = if (glow == "strong") 0.9f else 0.6f
            val textPx = with(density) { cell.fontSizeSp.sp.toPx() }
            // Frames go from the render thread to the GL view directly (EngineManager.frameSink);
            // composition only carries what the frame is drawn with: palette, cell, glow. Brightness
            // the renderer reads itself, each frame.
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
                    // The first frame, and redraws for a new palette or glow while the engine is
                    // between frames; after that the sink delivers. Redraw what is on screen, not
                    // `frame`: lastFrame only changes with the kind of frame, so it can be minutes
                    // old, and drawing it flashed an old picture on every recomposition.
                    gridRenderer.submit(make(gridRenderer.showing ?: frame))
                    gl.requestRender()
                },
                modifier = Modifier.fillMaxSize(),
            )
        } else if (frame != null) {
            // The captured frame, not a fresh read: the draw lambda runs after
            // recomposition, and re-reading lastFrame there could hand the
            // glyph path a planes == 5 frame whose codes array is empty —
            // which is exactly the crash this once produced.
            val sharp = rememberGraphicsLayer()
            val halo = rememberGraphicsLayer()
            val glow = EngineManager.glow
            val radius = with(density) { (if (glow == "strong") 14.dp else 7.dp).toPx() }
            val glowOn = glow != "off" && android.os.Build.VERSION.SDK_INT >= 31
            Canvas(
                // Every frame recomposes this path (no frame sink here), so the brightness read in
                // composition follows the start and stop fades.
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

/**
 * Draws a field frame as one filtered bitmap.
 *
 * The picture arrives at whatever resolution the mode's own geometry has —
 * for Chladni's half-blocks that is two rows per cell, and rendered at 4x the
 * grid it is 472x272 — and is stretched to the view. Bilinear, deliberately:
 * the nodal lines of a Chladni figure are smooth curves, and the whole
 * complaint about the glyph renderer was that it drew them as staircases.
 */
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
            // 256 entries so the byte index needs no bounds check per pixel,
            // with everything past the ramp — FIELD_EMPTY included — reading
            // as the background.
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
    // A float-field frame carries no glyphs at all; it belongs to the GL
    // branch. Guarded here too, so a stale hand-off can never index an
    // empty codes array.
    if (frame.isScene || frame.codes.isEmpty()) return
    val ramp = palette.ramp
    val rampColor = { idx: Int -> if (idx < ramp.size) Color(ramp[idx]) else Color(0xFF000000) }
    val bgIndex = { i: Int -> if (frame.planes == 3) frame.bidx!![i].toInt() and 0xFF else -1 }
    val baseline = paints.baseline

    // Background plane first, run-length over same-coloured cells per row.
    //
    // Only when there is one. A two-plane mode has no per-cell background, so
    // every rect this pass drew was the surface's own colour painted over
    // itself — one wasted rect per row, every frame, for nothing visible.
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

    // Foreground plane: runs of same glyph + same colour, one drawText each.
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
            // Tracking is set per run, not once: two codepoints sharing a
            // Paint want different padding, and whichever ran last would
            // otherwise decide it.
            paint.letterSpacing = glyph.spacingEm
            // The run is one glyph repeated. A run of one — much the commonest
            // case on a mode with fine detail, where a whole row can be
            // hundreds of one-cell runs — draws the cached string directly;
            // building a StringBuilder to hold a single character was
            // thousands of allocations a frame for nothing.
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
