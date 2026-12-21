# spektr installer for Windows.
#
#   irm https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.ps1 | iex
#
# Puts spektr in %LOCALAPPDATA%\spektr, adds it to your PATH and the Start
# Menu. Run it again to update. To remove it, run spektr-uninstall. No Python
# needed, and no admin rights.
#
# The new copy is unpacked beside the old one, checked, and only then put in
# its place. If anything fails before that, the spektr you had is untouched.
#
# Settings, as environment variables, all optional:
#   SPEKTR_VERSION      a release to install, like v0.6.0 (default: the latest)
#   SPEKTR_DIR          where to install (default: %LOCALAPPDATA%\spektr)
#   SPEKTR_FROM         install this local spektr.exe or spektr-windows.zip
#   SPEKTR_FORCE        install again even when that version is already there
#   SPEKTR_NO_PATH      leave PATH alone
#   SPEKTR_NO_SHORTCUT  no Start Menu entry
#   SPEKTR_NO_LAUNCH    do not offer to start spektr at the end
#   NO_COLOR            plain text
#
# Written for Windows PowerShell 5.1, which is what `irm | iex` runs in, and
# kept to ASCII: the glyphs are built from code points, so the script reads the
# same whatever encoding it was fetched in. PowerShell does not tell $a from
# $A: mind the short names.

& {
if ($ExecutionContext.SessionState.LanguageMode -ne 'FullLanguage') {
    Write-Host ''
    Write-Host '  This PC keeps PowerShell locked down, so this installer cannot run here.'
    Write-Host '  Try Python instead:  py -m pip install --user spektr-audio'
    Write-Host '  Then start it with:  py -m spektr_audio'
    Write-Host ''
    return
}
Set-StrictMode -Version 2
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'

$Repo = 'MrEmoji27/spektr'
$Releases = "https://github.com/$Repo/releases"
$Dir = if ($env:SPEKTR_DIR) { $env:SPEKTR_DIR } else { Join-Path $env:LOCALAPPDATA 'spektr' }
$Dir = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Dir).TrimEnd('\')
$Exe = Join-Path $Dir 'spektr.exe'
$Fresh = Join-Path $Dir '.new'
$Spare = Join-Path $Dir '.old'
$Mine = @('spektr.exe', '_internal')          # what an install is made of; nothing else in $Dir is ours
$State = @{ Step = ''; Temp = $null; Why = ''; Sheet = ''; Below = 0; Start = 0.0; Hit = 99.0; Loud = 0.8 }
$Took = [Diagnostics.Stopwatch]::StartNew()

# -- output ------------------------------------------------------------------

$oldEncoding = [Console]::OutputEncoding
try { [Console]::OutputEncoding = [Text.Encoding]::UTF8 } catch {}
$Live = (-not [Console]::IsOutputRedirected) -or [bool]$env:SPEKTR_ANIMATE
$Color = $Live -and -not $env:NO_COLOR -and $Host.UI.SupportsVirtualTerminal
$Esc = [char]27

$Blocks = -join (0x2581..0x2588 | ForEach-Object { [char]$_ })
$Full = [string][char]0x2588
$Dot = [string][char]0x00B7
$Tick = [string][char]0x2713
$Cross = [string][char]0x2717
$Arrow = [string][char]0x25B8

# Does the window have braille? Windows Terminal and the newer ones do; the old console's fonts
# draw boxes. A terminal that Windows opened by itself (Start, Run) sets no variable, so ask
# which one Windows hands new consoles to: nothing chosen means Windows Terminal on 11 22H2 and up.
$Dots = [bool]($env:WT_SESSION -or $env:TERM_PROGRAM)
if (-not $Dots) {
    $hand = ''
    try { $hand = "$((Get-ItemProperty 'HKCU:\Console\%%Startup' -ErrorAction Stop).DelegationTerminal)" } catch {}
    if ($hand -match '^\{?B23D10C0-') { $Dots = $false }                     # the old console, by choice
    elseif ($hand -match '[1-9a-f]') { $Dots = $true }
    else { $Dots = [Environment]::OSVersion.Version.Build -ge 22621 -and [bool](Get-Command wt.exe -ErrorAction SilentlyContinue) }
}
$Spin = if ($Dots) { 0x280B, 0x2819, 0x2839, 0x2838, 0x283C, 0x2834, 0x2826, 0x2827, 0x2807, 0x280F | ForEach-Object { [string][char]$_ } }
        else { '|', '/', '-', '\', '|', '/', '-', '\', '|', '/' }

# The site's colours. The blue is only ever a ground with white on it: as thin
# text on a black terminal nobody can read it, and white on blue reads on a
# light terminal too. Everything off the blue is the terminal's own colour.
$Reset = ''; $Blue = ''; $White = ''; $Soft = ''; $Silver = ''; $Faint = ''; $Red = ''; $Strong = ''; $Quiet = ''
if ($Color) {
    $Reset = "$Esc[0m"; $Strong = "$Esc[1m"; $Quiet = "$Esc[2m"
    $Blue = "$Esc[48;2;0;0;242m"           # 0000f2
    $White = "$Esc[38;2;242;242;242m"      # f2f2f2
    $Soft = "$Esc[38;2;160;160;242m"       # the white at 66% on the blue
    $Silver = "$Esc[38;2;201;201;242m"     # halfway from that to the white
    $Faint = "$Esc[38;2;82;82;242m"        # and at 34%
    $Red = "$Esc[38;2;255;80;80m"          # failures only
}

# The window in characters; no height where there is none (redirected, the ISE), so nothing is redrawn.
function Window {
    try { @{ Width = [Math]::Max(30, [Console]::WindowWidth); Height = [Console]::WindowHeight } } catch { @{ Width = 80; Height = 0 } }
}
function Say([string]$text) { [Console]::Out.Write($text) }
function Dim([string]$text) { "$Quiet$text$Reset" }
function Bold([string]$text) { "$Strong$text$Reset" }
function Wipe { if ($Color) { "$Esc[K" } elseif ($Live) { ' ' * 30 } else { '' } }

function Begin([string]$what) {
    $State.Step = $what
    if ($Live) { Say "  $Arrow $($what.PadRight(24))" }
}
# A step's line may wrap in a narrow window: count the rows it takes, the sheet above is found by them.
function Tall([string]$detail) { if ($Live) { $State.Below += [Math]::Ceiling((29 + $detail.Length) / (Window).Width) } }
function Done([string]$detail) { Hit; Play; Tall $detail; Say "`r  $(Bold $Tick) $($State.Step.PadRight(24))$(Dim $detail)$(Wipe)`n" }
function Warn([string]$detail) { Hit; Play; Tall $detail; Say "`r  $(Bold '!') $($State.Step.PadRight(24))$detail$(Wipe)`n" }

# Say why, say what to do, stop. The catch at the bottom ends it quietly: no red PowerShell
# error with line numbers under a message that already said it.
function Fail([string]$why, [string[]]$hints = @()) {
    $State.Loud = 0.0; $State.Hit = 9999.0; Play $true        # the music stops
    Say "`r$(Wipe)`n  $Red$Cross$Reset $(Bold $why)`n"
    foreach ($hint in $hints) { if ($hint) { Say "    $hint`n" } }
    if ($State.ContainsKey('Before')) { Say "    $(Dim "Your spektr $($State.Before) is untouched and still works.")`n" }
    throw 'spektr-stop'
}

# A strip of spectrum on the blue, its first $lit bars playing and the rest waiting.
function Strip([int]$width, [double]$t, [int]$lit) {
    $on = New-Object Text.StringBuilder
    for ($i = 0; $i -lt [Math]::Min($lit, $width); $i++) {
        $h = 0.5 + 0.5 * [Math]::Sin($t * 7.0 + $i * 0.55) * [Math]::Cos($t * 3.1 - $i * 0.23)
        [void]$on.Append($Blocks[[int][Math]::Round($h * 7)])
    }
    "$Blue$White$on$Faint$($Dot * [Math]::Max(0, $width - $lit))$Reset"
}

# Wait for a .NET task, a spinner turning by the step's name instead of a frozen line.
function Await($task, [double]$limit) {
    $clock = [Diagnostics.Stopwatch]::StartNew()
    $k = 0
    while (-not $task.IsCompleted -and $clock.Elapsed.TotalSeconds -lt $limit) {
        Play
        if ($Live) { Say "`r  $($Spin[($k -shr 1) % 10]) $($State.Step.PadRight(24))" }
        $k++
        Start-Sleep -Milliseconds 20
    }
    if ($task.IsFaulted) { throw $task.Exception.GetBaseException() }
    if (-not $task.IsCompleted) { throw "no answer in $limit seconds" }
    return $task.Result
}

# -- the banner ----------------------------------------------------------------

# The name, a dot a character: 84 by 20, seven cells of braille a letter.
$Art = @(
    '    #####      ########     ###########   ####    #####  ############  #########    ',
    '   ########    ##########   ###########   ####   ###### #############  ###########  ',
    '  #########    ##########   ###########   ####   #####  #############  ###########  ',
    '  ##########   ###########  ###########   ####  ######  #############  ############ ',
    ' ####   ####   ####  #####  #####         ####  #####   #############  ####   ##### ',
    ' ####   ####   ####   ####  ####          #### #####        #####      ####    #### ',
    ' #####         ####   ####  ####          #### #####         ####      ####    #### ',
    ' ########      ####   ####  ##########    #########          ####      ####   ##### ',
    '  #########    ####  #####  ###########   #########          ####      ###########  ',
    '  ##########   ###########  ###########   ##########         ####      ###########  ',
    '    ########   ##########   ###########   ##########         ####      ##########   ',
    '      #######  #########    #####         ##########         ####      #########    ',
    '        #####  #######      ####          ##### #####        ####      #### #####   ',
    ' ####    ####  ####         ####          #####  ####        ####      ####  #####  ',
    ' ####    ####  ####         ####          ####   #####       ####      ####  #####  ',
    ' ####   #####  ####         ###########   ####   #####       ####      ####   ####  ',
    ' ###########   ####         ############  ####    #####      ####      ####   ##### ',
    '  ##########   ####         ############  ####    #####      ####      ####   ##### ',
    '  #########    ####         ############  ####    #####      ####      ####    #####',
    '    ######     ####         ###########   ####     #####     ####      ####    #####'
)
$Blocky = @(
    ' ####  #####  ###### #    # ###### #####  ',
    '#      #    # #      #   #    #    #    # ',
    ' ####  #####  #####  ####     #    #####  ',
    '     # #      #      #   #    #    #  #   ',
    ' ####  #      ###### #    #   #    #   #  '
)
$Wide = 52
$Motto = 'a music visualiser for your terminal'
$HeadRows = 11                                 # the name 6, a blank, the motto, the floor 3
$FloorRows = 3

function Row([string]$inside) { "  $Blue$White$inside$Reset`n" }

# A cell of braille from two columns of four dots, each a number whose lowest bit is the lowest dot.
$Glyph = New-Object 'char[]' 256
for ($i = 0; $i -lt 256; $i++) {
    $mask = 0; $k = 0
    foreach ($bit in 0x80, 0x20, 0x10, 0x08, 0x40, 0x04, 0x02, 0x01) { if ($i -shr $k -band 1) { $mask += $bit }; $k++ }
    $Glyph[$i] = if ($mask) { [char](0x2800 + $mask) } else { ' ' }
}
$Column = New-Object 'long[]' 84
for ($y = 0; $y -lt 20; $y++) {
    $line = $Art[$y]; $bit = [long]1 -shl (19 - $y)
    for ($x = 0; $x -lt 84; $x++) { if ($line[$x] -eq '#') { $Column[$x] += $bit } }
}

# Letter $i standing $hop dots above its line: six rows of text, kept once made.
$Shapes = @{}
function Letter([int]$i, [int]$hop) {
    $key = 100 * $i + $hop
    if (-not $Shapes.ContainsKey($key)) {
        $Shapes[$key] = @(for ($r = 5; $r -ge 0; $r--) {
            -join $(for ($c = 14 * $i; $c -lt 14 * $i + 14; $c += 2) {
                $Glyph[16 * (($Column[$c] -shl $hop) -shr (4 * $r) -band 15) + (($Column[$c + 1] -shl $hop) -shr (4 * $r) -band 15)]
            })
        })
    }
    return , $Shapes[$key]
}

# The tune. Nothing here listens: that takes compiled code, and antivirus is right to dislike a
# pasted script that brings some. It is a drum loop at 120, worked out from the clock alone:
# kick low, snare in the middle, hat on top, a lead wandering between. What is real is what
# moves it: a finished step is a hit, the speed of the download is how loud it plays, and a
# failure stops it. 34 bars, then the six letters, each hearing its own part of the range.
$Spots = @(0..33 | ForEach-Object { ($_ + 0.5) / 34 }) + @(0..5 | ForEach-Object { ($_ + 0.5) / 6 })
$Low = @($Spots | ForEach-Object { [Math]::Exp(-[Math]::Pow(($_ - 0.06) / 0.20, 2)) })
$Mid = @($Spots | ForEach-Object { 0.75 * [Math]::Exp(-[Math]::Pow(($_ - 0.45) / 0.16, 2)) })
$Top = @($Spots | ForEach-Object { 0.55 * [Math]::Exp(-[Math]::Pow(($_ - 0.95) / 0.18, 2)) })
$Land = 0.40, 0.52, 0.64, 0.76, 0.88, 1.00     # when each letter comes down
function Levels([double]$t) {
    $kick = 1.2 * [Math]::Exp(-4.5 * ($t % 0.5)); $snare = 1.2 * [Math]::Exp(-5 * (($t + 0.5) % 1)); $hat = 1.3 * [Math]::Exp(-9 * ($t % 0.25))
    $note = [Math]::Sin([Math]::Floor($t * 4) * 12.9898) * 43758.5453
    $at = 0.2 + 0.6 * ($note - [Math]::Floor($note)); $lead = 0.85 * [Math]::Exp(-3 * ($t % 0.25))
    $hit = if ($t -ge $State.Hit) { 0.55 * [Math]::Exp(-5 * ($t - $State.Hit)) } else { 0.0 }
    $loud = $State.Loud * [Math]::Min(1.0, $t / 1.2)
    $out = New-Object 'double[]' 40
    for ($i = 0; $i -lt 40; $i++) {
        $u = $Spots[$i]; $d = ($u - $at) / 0.08
        $v = $loud * (0.12 + 0.06 * [Math]::Sin($t * 2.3 + $u * 9) + 0.05 * [Math]::Sin($t * 3.7 - $u * 17) +
            $kick * $Low[$i] + $snare * $Mid[$i] + $hat * $Top[$i] + $lead * [Math]::Exp(-$d * $d)) + $hit
        if ($t -lt 2) {                        # the thump of a letter landing
            for ($k = 0; $k -lt 6; $k++) {
                if ($t -ge $Land[$k]) { $d = ($u - $Spots[34 + $k]) / 0.07; $v += 0.9 * [Math]::Exp(-7 * ($t - $Land[$k]) - $d * $d) }
            }
        }
        if ($i -lt 34) { $v *= 0.78 + 0.30 * [Math]::Sin($i * 2.4 + $t * 5) }      # no two bars alike
        $out[$i] = [Math]::Max(0.0, [Math]::Min(1.0, $v))
    }
    return , $out
}

# The floor of a sheet: 34 bars, two dots and a gap each, twelve dots high.
function Floor($level) {
    $rows = ''
    for ($r = 2; $r -ge 0; $r--) {
        $text = New-Object Text.StringBuilder
        if ($Dots) {
            $nib = New-Object 'int[]' 104
            for ($i = 0; $i -lt 34; $i++) {
                $n = [Math]::Max(0, [Math]::Min(4, [int](1 + 11 * $level[$i]) - 4 * $r))
                $nib[3 * $i + 1] = $nib[3 * $i + 2] = (1 -shl $n) - 1
            }
            for ($c = 0; $c -lt 104; $c += 2) { [void]$text.Append($Glyph[16 * $nib[$c] + $nib[$c + 1]]) }
        } else {
            for ($i = 0; $i -lt 17; $i++) {
                $n = [Math]::Max(0, [Math]::Min(8, [int](1 + 23 * $level[2 * $i]) - 8 * $r))
                [void]$text.Append($(if ($n) { [string]$Blocks[$n - 1] * 2 + ' ' } else { '   ' }))
            }
            [void]$text.Append(' ')
        }
        $rows += "  $Blue$(($Soft, $Silver, $White)[$r])$text$Reset`n"
    }
    return $rows
}

# The sheet with the name on it at second $t. At rest the letters stand on their line.
function Head([double]$t, [bool]$rest = $false) {
    $level = Levels $t
    $rows = ''
    if ($Dots) {
        $six = for ($i = 0; $i -lt 6; $i++) {
            $hop = if ($rest) { 0 }
                   elseif ($t -lt $Land[$i]) { [int][Math]::Min(24, 26 * [Math]::Pow(($Land[$i] - $t) / 0.3, 2)) }
                   else { [int](4 * $level[34 + $i]) }
            , (Letter $i $hop)
        }
        for ($r = 0; $r -lt 6; $r++) {
            $rows += Row ('     ' + $six[0][$r] + $six[1][$r] + $six[2][$r] + $six[3][$r] + $six[4][$r] + $six[5][$r] + '     ')
        }
    } else {
        $rows += Row (' ' * $Wide)
        foreach ($line in $Blocky) { $rows += Row ('     ' + $line.Replace('#', $Full) + '     ') }
    }
    $rows + (Row (' ' * $Wide)) + (Row ("     $Soft" + $Motto.PadRight($Wide - 5))) + (Floor $level)
}

# Draw the playing sheet again where it stands, $State.Below rows up, and come back to the
# start of the line. Not once it has scrolled out of the window, and not without colour.
function Play([bool]$rest = $false) {
    if (-not $Color -or -not $State.Sheet) { return }
    $tall = if ($State.Sheet -eq 'head') { $HeadRows } else { $FloorRows }
    $window = Window
    if ($State.Below + $tall -ge $window.Height -or $window.Width -lt $Wide + 4) { return }
    $t = if ($rest) { 8.03 } else { $Took.Elapsed.TotalSeconds - $State.Start }
    $body = if ($State.Sheet -eq 'head') { Head $t $rest } else { Floor (Levels $t) }
    # ?2026: the terminal shows the frame whole or not at all; one that does not know it ignores it
    $back = if ($State.Below) { "$Esc[$($State.Below)B" } else { '' }
    Say "$Esc[?2026h`r$Esc[$($State.Below + $tall)A$body$back`r$Esc[?2026l"
}
function Hit { $State.Hit = $Took.Elapsed.TotalSeconds - $State.Start }

function Client {
    $c = New-Object Net.Http.HttpClient
    $c.DefaultRequestHeaders.Add('User-Agent', 'spektr-installer')
    return $c
}

function Running {
    Get-Process spektr -ErrorAction SilentlyContinue | Where-Object { try { $_.Path -eq $Exe } catch { $false } }
}

# $url into the file $to, a strip filling up. Gives back the seconds it took.
function Fetch([string]$url, [string]$to) {
    $client = Client
    $in = $null; $out = $null
    try {
        $resp = Await $client.GetAsync($url, [Net.Http.HttpCompletionOption]::ResponseHeadersRead) 30
        if (-not $resp.IsSuccessStatusCode) { throw "GitHub answered $([int]$resp.StatusCode)" }
        $total = $resp.Content.Headers.ContentLength
        $in = $resp.Content.ReadAsStreamAsync().Result
        $out = [IO.File]::Create($to)
        $buf = New-Object byte[] 262144
        $got = 0L; $drawn = 0.0; $had = 0L; $best = 1.0
        $clock = [Diagnostics.Stopwatch]::StartNew()
        while ($true) {
            $read = $in.ReadAsync($buf, 0, $buf.Length)
            if (-not $read.Wait(30000)) { throw 'the network went quiet for 30 seconds' }
            if ($read.Result -le 0) { break }
            $out.Write($buf, 0, $read.Result)
            $got += $read.Result
            $now = $clock.Elapsed.TotalSeconds
            if ($Live -and ($now - $drawn) -ge 0.03) {
                $rate = ($got - $had) / ($now - $drawn); $best = [Math]::Max($best * 0.995, $rate)
                $State.Loud = 0.9 * $State.Loud + 0.1 * (0.25 + 0.75 * $rate / $best)
                $drawn = $now; $had = $got
                Play
                $share = if ($total) { $got / $total } else { 0.0 }
                $of = if ($total) { ' / {0:N0} MB' -f ($total / 1MB) } else { ' MB' }
                $left = if ($total -and $now -gt 1) { ', {0:N0} s left' -f (($total - $got) / ($got / $now)) } else { '' }
                Say "`r  $Arrow $($State.Step.PadRight(24))$(Strip 20 $now ([int](20 * $share))) $(Dim ('{0:N0}{1}{2}' -f ($got / 1MB), $of, $left))$(Wipe)"
            }
        }
        $State.Loud = 0.8
        if ($total -and $got -ne $total) { throw 'the connection dropped part way' }
        return $clock.Elapsed.TotalSeconds
    } finally {
        if ($out) { $out.Close() }
        if ($in) { $in.Close() }
        $client.Dispose()
    }
}

# By hand: Windows PowerShell started from PowerShell 7 cannot find its own Get-FileHash.
function Sha256([string]$path) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $fs = [IO.File]::OpenRead($path)
    try { return [BitConverter]::ToString($sha.ComputeHash($fs)).Replace('-', '').ToLower() }
    finally { $fs.Close(); $sha.Dispose() }
}

# Run a spektr with $argv and give back what it printed, the sheet playing meanwhile.
function Watch([string]$program, [string[]]$argv) {
    $State.Why = ''
    $log = [IO.Path]::GetTempFileName()
    # A locked-down PC (school lab, work laptop) can refuse to start a program
    # from your user folder: "Access is denied". Remember that, do not crash.
    try {
        $p = Start-Process -FilePath $program -ArgumentList $argv -NoNewWindow -PassThru `
            -RedirectStandardOutput $log -RedirectStandardError "$log.err"
        $null = $p.Handle        # without it Windows PowerShell never learns the exit code
        $clock = [Diagnostics.Stopwatch]::StartNew(); $k = 0
        while (-not $p.HasExited) {
            Play
            if ($Live) { Say "`r  $($Spin[($k++ -shr 1) % 10]) $($State.Step.PadRight(24))" }
            if ($clock.Elapsed.TotalSeconds -gt 120) { $p.Kill(); break }
            Start-Sleep -Milliseconds 20
        }
        $p.WaitForExit()
        $text = "$(Get-Content $log -Raw -ErrorAction SilentlyContinue)".Trim()
        if ($p.ExitCode -eq 0 -and $text) { return $text }
        $State.Why = "$(Get-Content "$log.err" -ErrorAction SilentlyContinue | Where-Object { $_.Trim() } | Select-Object -Last 1)"
    } catch {
        $State.Refused = $_.Exception.GetBaseException().Message
    } finally {
        Remove-Item $log, "$log.err" -Force -ErrorAction SilentlyContinue
    }
    return $null
}

# Antivirus holds a new file open for a moment, so a move gets a few tries.
function Move-Firmly([string]$from, [string]$to) {
    for ($i = 0; ; $i++) {
        try { Move-Item -LiteralPath $from -Destination $to -Force; return } catch { if ($i -ge 10) { throw } }
        Start-Sleep -Milliseconds 200
    }
}

Say "`n"
try {
if ($Color) {
    Say "$Esc[?25l"                              # no cursor flicker while it draws
    $State.Start = $Took.Elapsed.TotalSeconds
    Say ("`n" * $HeadRows + "`n")
    $State.Sheet = 'head'; $State.Below = 1
    while ($Took.Elapsed.TotalSeconds - $State.Start -lt 1.5) { Play; Start-Sleep -Milliseconds 20 }
} elseif ($Live) {
    Say ((Head 8.03 $true) + "`n")
} else {
    Say "  spektr, $Motto`n`n"
}

# -- 1. the system -----------------------------------------------------------------

Begin 'Checking your system'
$os = [Environment]::OSVersion.Version
if ($os.Major -lt 10) { Fail 'spektr needs Windows 10 or newer.' }
$arch = $env:PROCESSOR_ARCHITECTURE
if ($env:PROCESSOR_ARCHITEW6432) { $arch = $env:PROCESSOR_ARCHITEW6432 }     # a 32-bit PowerShell
$archNote = switch ($arch) {
    'AMD64' { 'x64' }
    'ARM64' { 'ARM64, running the x64 build' }
    default { Fail "spektr has no build for $arch Windows." 'Try the Python install: pip install spektr-audio' }
}
# A run cut off half way (power, a closed window) can leave the only good copy set aside.
if ((Test-Path "$Spare\spektr.exe") -and -not (Test-Path $Exe)) {
    foreach ($f in $Mine) {
        if (Test-Path "$Spare\$f") {
            if (Test-Path "$Dir\$f") { Remove-Item "$Dir\$f" -Recurse -Force }
            Move-Firmly "$Spare\$f" "$Dir\$f"
        }
    }
}
if ((Test-Path "$Dir\_internal") -and -not (Test-Path $Exe)) {
    Fail "$Dir belongs to another program." 'Set SPEKTR_DIR to a folder of its own.'
}
$before = $null
if (Test-Path $Exe) {
    try { $before = (Get-Item $Exe).VersionInfo.ProductVersion } catch {}
    if (-not $before) { $before = 'an older build' }
    $State.Before = $before
}
foreach ($left in $Fresh, $Spare) { if (Test-Path $left) { Remove-Item $left -Recurse -Force } }
Done "$(if ($os.Build -ge 22000) { 'Windows 11' } else { 'Windows 10' }), $archNote"

# -- 2. which release ------------------------------------------------------------

[Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
Add-Type -AssemblyName System.Net.Http
Add-Type -AssemblyName System.IO.Compression.FileSystem
try { [Net.WebRequest]::DefaultWebProxy.Credentials = [Net.CredentialCache]::DefaultNetworkCredentials } catch {}

$source = $env:SPEKTR_FROM
$want = $env:SPEKTR_VERSION
if ($want -and $want -notmatch '^v') { $want = "v$want" }
$file = 'spektr.exe'; $sum = ''; $tag = $want
if ($source) {
    Begin 'Using a local build'
    if (-not (Test-Path $source -PathType Leaf)) { Fail "There is no file at $source." }
    $source = (Resolve-Path $source).Path
    if ($source -match '\.zip$') { $file = 'spektr-windows.zip' }
    Done $source
} else {
    Begin 'Finding the release'
    $api = Client
    try {
        $what = if ($want) { "tags/$want" } else { 'latest' }
        $rel = (Await $api.GetStringAsync("https://api.github.com/repos/$Repo/releases/$what") 15) | ConvertFrom-Json
        $tag = $rel.tag_name
        # The folder build starts in a blink; the single exe unpacks itself on every start.
        foreach ($name in 'spektr-windows.zip', 'spektr.exe') {
            $asset = $rel.assets | Where-Object { $_.name -eq $name } | Select-Object -First 1
            if ($asset) {
                $file = $asset.name
                $digest = $asset.PSObject.Properties['digest']
                if ($digest -and "$($digest.Value)" -match '^sha256:([0-9a-f]{64})$') { $sum = $Matches[1] }
                break
            }
        }
    } catch {
        # GitHub's API counts requests per address and can say no; the plain link still works.
    } finally { $api.Dispose() }
    if ($tag) { Done $tag } else { Done 'the latest' }

    $whole = (Test-Path "$Dir\_internal") -or $file -eq 'spektr.exe'
    if ($before -and $tag -and $before -eq $tag.TrimStart('v') -and $whole -and -not $env:SPEKTR_FORCE) {
        $State.Current = $true
    }
}
$current = $State.ContainsKey('Current')

# -- 3. not while it is running: said before the download, not after ---------------

if ($before -and -not $current -and (Running)) {
    Begin 'spektr is running'
    if (-not $Live -or [Console]::IsInputRedirected) { Fail 'spektr is running.' 'Close it, then run this again.' }
    $clock = [Diagnostics.Stopwatch]::StartNew(); $k = 0
    $busy = $true
    while ($busy) {
        if ($clock.Elapsed.TotalMinutes -gt 5) { Fail 'spektr is still running.' 'Close it, then run this again.' }
        if ($k % 8 -eq 0) { $busy = [bool](Running) }           # asking Windows is slow, drawing is not
        Play
        Say "`r  $($Spin[($k -shr 1) % 10]) $('spektr is running'.PadRight(24))close it (q) and this goes on"
        $k++
        Start-Sleep -Milliseconds 20
    }
    Done 'closed, going on'
}

if ($current) {
    Begin 'Checking it starts'
    $version = Watch $Exe @('--version')
    if (-not $version) {
        $State.Remove('Before')
        Fail "The spektr $before you have does not start." 'Put it in again: set $env:SPEKTR_FORCE = 1, then run the same line.'
    }
    Done "$version, already the newest"
} else {

    # -- 4. the download, with something to watch ----------------------------------

    $got = $source
    if (-not $source) {
        $url = if ($tag) { "$Releases/download/$tag/$file" } else { "$Releases/latest/download/$file" }
        $got = Join-Path ([IO.Path]::GetTempPath()) ('spektr-' + [Guid]::NewGuid().ToString('N') + [IO.Path]::GetExtension($file))
        $State.Temp = $got
        Begin 'Downloading spektr'
        $secs = $null
        for ($try = 1; $null -eq $secs; $try++) {
            try { $secs = Fetch $url $got } catch {
                $why = $_.Exception.GetBaseException().Message.TrimEnd('.')
                if ($try -ge 3 -or $why -match 'answered 4') {
                    Fail 'The download failed.' @("$why.", "By hand: $Releases", 'Is the network blocking it? A phone hotspot is enough.')
                }
                if ($Live) { Say "`r  $(Bold '!') $($State.Step.PadRight(24))$(Dim ("$why. Trying again." -replace '^(.{45}).+$', '$1...'))$(Wipe)" }
                Start-Sleep -Seconds 2
            }
        }
        $note = '{0:N0} MB in {1:N0} s' -f ((Get-Item $got).Length / 1MB), [Math]::Max(1, $secs)
        if ($sum) {
            if ((Sha256 $got) -ne $sum) {
                Fail 'The download does not match the release.' 'Something on the way changed it. Try again, or try another network.'
            }
            $note += ', checksum matches'
        }
        Done $note
    }

    # -- 5. unpack beside the old one, and try it there -----------------------------

    Begin 'Unpacking'
    [void](New-Item -ItemType Directory -Force -Path $Fresh)
    if ($file -match '\.zip$') {
        $zip = $null
        try {
            $zip = [IO.Compression.ZipFile]::OpenRead($got)
            $n = 0; $drawn = -1.0; $clock = [Diagnostics.Stopwatch]::StartNew()
            foreach ($entry in $zip.Entries) {
                $n++
                $to = [IO.Path]::GetFullPath((Join-Path $Fresh $entry.FullName))
                if (-not $to.StartsWith("$Fresh\")) { throw 'a file in it points outside its folder' }
                if (-not $entry.Name) { continue }
                [void][IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($to))
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $to, $true)
                $now = $clock.Elapsed.TotalSeconds
                if ($Live -and ($now - $drawn) -ge 0.03) {
                    $drawn = $now
                    Play
                    Say "`r  $Arrow $($State.Step.PadRight(24))$(Strip 20 $now ([int](20 * $n / $zip.Entries.Count)))"
                }
            }
        } catch {
            Fail 'The download would not unpack.' $_.Exception.GetBaseException().Message
        } finally { if ($zip) { $zip.Dispose() } }
    } else {
        Copy-Item $got "$Fresh\spektr.exe"
    }
    # a Windows program starts with MZ; anything else is an error page
    $head = New-Object byte[] 2
    if (Test-Path "$Fresh\spektr.exe") {
        $fs = [IO.File]::OpenRead("$Fresh\spektr.exe"); [void]$fs.Read($head, 0, 2); $fs.Close()
    }
    if ($head[0] -ne 0x4D -or $head[1] -ne 0x5A) {
        Fail 'What came down is not spektr.' "Try again, or download it from $Releases"
    }
    Done $(if ($before) { 'beside the one you have' } else { 'done' })

    Begin 'Checking it starts'
    $version = Watch "$Fresh\spektr.exe" @('--version')
    if (-not $version) {
        $python = 'Or use Python: py -m pip install --user spektr-audio, then py -m spektr_audio'
        if (-not (Test-Path "$Fresh\spektr.exe")) {
            Fail 'Something deleted spektr.exe right after it was unpacked.' `
                @('Antivirus, or a school or work PC policy, took it away. Allow it there, or ask whoever runs this PC.', $python)
        }
        if ($State.ContainsKey('Refused')) {
            Fail "Windows would not let spektr.exe run: $($State.Refused)" `
                @('This PC blocks programs in your user folder (school or work lockdown, or antivirus).', $python)
        }
        Fail 'The new spektr does not start on this PC.' @($State.Why, $python)
    }
    Done $version
    # --check-modes arrived in 0.5.5; an older build would start the visualiser
    $v = [version]'0.0'
    [void][version]::TryParse(($version -replace '^spektr\s+', ''), [ref]$v)
    if ($v -ge [version]'0.5.5') {
        Begin 'Loading every mode'
        $modes = Watch "$Fresh\spektr.exe" @('--check-modes')
        if (-not $modes) { Fail "Some of spektr's modes failed to load." @($State.Why, "Please tell us: https://github.com/$Repo/issues") }
        Done $modes
    }

    # -- 6. it works: put it in place, and put the old one back if that fails -------

    Begin $(if ($before) { 'Updating' } else { 'Installing' })
    [void](New-Item -ItemType Directory -Force -Path $Spare)
    $State.Swapping = $true                    # from here the good copy may be in .old: do not clear it
    $moved = @(); $placed = @()
    try {
        foreach ($f in $Mine) { if (Test-Path "$Dir\$f") { Move-Firmly "$Dir\$f" "$Spare\$f"; $moved += $f } }
        foreach ($f in $Mine) { if (Test-Path "$Fresh\$f") { Move-Firmly "$Fresh\$f" "$Dir\$f"; $placed += $f } }
    } catch {
        $why = $_.Exception.GetBaseException().Message
        foreach ($f in $placed) { Remove-Item "$Dir\$f" -Recurse -Force -ErrorAction SilentlyContinue }
        foreach ($f in $moved) { Move-Firmly "$Spare\$f" "$Dir\$f" }
        $State.Remove('Swapping')
        Fail 'Windows would not let the new files in.' @($why, 'Close spektr everywhere, then run this again.')
    }
    $State.Remove('Swapping')
    $State.Remove('Before')

    # An uninstaller next to it, on the PATH as spektr-uninstall. It takes away what this put
    # there and nothing else: SPEKTR_DIR can be a folder with other things in it.
    $uninstall = @'
$ErrorActionPreference = 'Stop'
$dir = (Split-Path -Parent $MyInvocation.MyCommand.Path).TrimEnd('\')
$exe = Join-Path $dir 'spektr.exe'
if (Get-Process spektr -ErrorAction SilentlyContinue | Where-Object { try { $_.Path -eq $exe } catch { $false } }) {
    Write-Host '  spektr is running. Close it, then run spektr-uninstall again.'
    exit 1
}
try {
    foreach ($f in 'spektr.exe', '_internal', '.new', '.old') {
        if (Test-Path "$dir\$f") { Remove-Item "$dir\$f" -Recurse -Force }
    }
} catch {
    Write-Host "  Windows would not remove it: $($_.Exception.Message)"
    exit 1
}
# PATH as it is stored, so entries like %USERPROFILE%\bin stay as they were
$key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
$path = $key.GetValue('Path', $null, 'DoNotExpandEnvironmentNames')
if ($path) {
    $keep = @($path -split ';' | Where-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') -ne $dir }) -join ';'
    if ($keep -cne $path) {
        $key.SetValue('Path', $keep, $key.GetValueKind('Path'))
        [Environment]::SetEnvironmentVariable('SPEKTR_PATH_CHANGED', $null, 'User')
    }
}
$key.Close()
$lnk = Join-Path ([Environment]::GetFolderPath('Programs')) 'spektr.lnk'
if (Test-Path $lnk) {
    if ((New-Object -ComObject WScript.Shell).CreateShortcut($lnk).TargetPath -eq $exe) { Remove-Item $lnk -Force }
}
Write-Host '  spektr is uninstalled.'
$own = Join-Path $env:APPDATA 'spektr'
if (Test-Path $own) { Write-Host "  Your settings, themes and fonts are still in $own" }
# this file and its .cmd last, once they are no longer running; the folder only if it is empty
Start-Process cmd.exe -WindowStyle Hidden -ArgumentList '/c', `
    "ping -n 2 127.0.0.1 >nul & del /q `"$dir\uninstall.ps1`" `"$dir\spektr-uninstall.cmd`" & rmdir `"$dir`""
'@
    Set-Content -Path "$Dir\uninstall.ps1" -Value $uninstall -Encoding UTF8
    Set-Content -Path "$Dir\spektr-uninstall.cmd" -Encoding ASCII -Value `
        '@powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0uninstall.ps1"'
    Done $(if ($before) { "$before to $($version -replace '^spektr\s+', '')" } else { $Dir })
}

# -- 7. PATH and the Start Menu ----------------------------------------------------

$notes = @()
if ($env:SPEKTR_NO_PATH) {
    $notes += "PATH was left alone, so start it with: & '$Exe'"
} else {
    Begin 'Adding to PATH'
    # Straight from the registry: .NET's own call swaps %USERPROFILE% and friends in the
    # user's other entries for today's value and stores the whole PATH as plain text.
    $key = [Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Environment', $true)
    $stored = "$($key.GetValue('Path', '', 'DoNotExpandEnvironmentNames'))"
    if (@($stored -split ';' | Where-Object { [Environment]::ExpandEnvironmentVariables($_).TrimEnd('\') -eq $Dir })) {
        Done 'already there'
    } else {
        $kind = if ($stored) { $key.GetValueKind('Path') } else { [Microsoft.Win32.RegistryValueKind]::ExpandString }
        $key.SetValue('Path', $(if ($stored) { $stored.TrimEnd(';') + ';' + $Dir } else { $Dir }), $kind)
        # clearing a name nobody uses makes .NET tell every window the environment changed
        [Environment]::SetEnvironmentVariable('SPEKTR_PATH_CHANGED', $null, 'User')
        Done 'for this window and new ones'
    }
    $key.Close()
    if (-not (($env:Path -split ';') -contains $Dir)) { $env:Path = "$env:Path;$Dir" }
    # A pip install puts its own spektr.exe on PATH, and the first one there wins.
    $first = Get-Command spektr -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($first -and $first.Path -ne $Exe) {
        $notes += "Typing spektr starts another copy first: $($first.Path)"
        if ($first.Path -match '\\Scripts\\') { $notes += 'That one came with Python. To remove it: py -m pip uninstall spektr-audio' }
    }
}
if (-not $env:SPEKTR_NO_SHORTCUT) {
    Begin 'Start Menu entry'
    try {
        $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut(
            (Join-Path ([Environment]::GetFolderPath('Programs')) 'spektr.lnk'))
        $lnk.TargetPath = $Exe
        $lnk.WorkingDirectory = $env:USERPROFILE
        $lnk.IconLocation = "$Exe,0"
        $lnk.Description = 'A music visualiser for your terminal'
        $lnk.Save()
        Done 'spektr'
    } catch {
        Warn 'skipped, Windows would not make one'
    }
}
if (-not (Get-Command wt.exe -ErrorAction SilentlyContinue)) {
    $notes += 'spektr looks best in Windows Terminal, free from Microsoft: winget install Microsoft.WindowsTerminal'
}

# -- done -------------------------------------------------------------------------

$secs = [Math]::Ceiling($Took.Elapsed.TotalSeconds)
$title = if ($current) { "$version is up to date" }
         elseif ($before) { "$version is ready, updated in $secs s" }
         else { "$version is ready, installed in $secs s" }
$rows = @(@('Start it', 'spektr'), @('Every option', 'spektr --help'),
          @('Something wrong', 'spektr --doctor'), @('Remove it', 'spektr-uninstall'))
Hit; Play $true                                # the name comes to rest; the last sheet takes over
$State.Sheet = ''
Say "`n"
if ($Live) { Say (Row (' ' * $Wide)) }
Say (Row ("     $Strong" + $title.PadRight($Wide - 5)))
Say (Row (' ' * $Wide))
foreach ($r in $rows) { Say (Row ("     $Soft" + $r[0].PadRight(16) + $White + $r[1].PadRight($Wide - 21))) }
if ($Color) { Say (Floor (Levels 8.03)) } elseif ($Live) { Say (Row (' ' * $Wide)) }
$State.Below = if ($notes) { 2 } else { 1 }
$columns = if ($Live) { (Window).Width } else { 80 }
foreach ($note in $notes) { $State.Below += [Math]::Ceiling((4 + $note.Length) / $columns) }
foreach ($note in $notes) { Say "`n  $(Bold '!') $note" }
if ($notes) { Say "`n" }
Say "`n"

if ($Live -and -not $env:SPEKTR_NO_LAUNCH -and -not [Console]::IsInputRedirected) {
    # the floor plays until a key comes
    $ask = '  Play some music, then press Enter to start spektr (n to stop here) '
    if ($Color -and $columns -gt $ask.Length) { $State.Sheet = 'floor' }
    while ([Console]::KeyAvailable) { [void][Console]::ReadKey($true) }      # keys pressed while it worked
    Say $ask
    while ($true) {
        if ([Console]::KeyAvailable) {
            $key = [Console]::ReadKey($true)
            if ($key.Key -eq 'Enter') { $State.Launch = $true; break }
            if ($key.Key -eq 'Escape' -or $key.KeyChar -eq 'n' -or $key.KeyChar -eq 'q') { break }
        }
        if ($State.Sheet) { Play; Say $ask }
        Start-Sleep -Milliseconds 20
    }
    Say "`n"
}
} catch {
    if ("$($_.Exception.Message)" -ne 'spektr-stop') {
        Say "`n  $Red$Cross$Reset $(Bold 'The installer tripped over something it did not expect.')`n"
        Say "    $($_.Exception.Message) (line $($_.InvocationInfo.ScriptLineNumber))`n"
        Say "    Please tell us: https://github.com/$Repo/issues`n"
    }
    Say "`n"
    $State.Failed = $true
} finally {
    if ($Color) { Say "$Esc[?25h$Reset" }
    if ($State.Temp) { Remove-Item $State.Temp -Force -ErrorAction SilentlyContinue }
    if (Test-Path $Fresh) { Remove-Item $Fresh -Recurse -Force -ErrorAction SilentlyContinue }
    if ((Test-Path $Spare) -and -not $State.ContainsKey('Swapping')) { Remove-Item $Spare -Recurse -Force -ErrorAction SilentlyContinue }
    try { [Console]::OutputEncoding = $oldEncoding } catch {}
}
if ($State.ContainsKey('Launch')) { & $Exe }
# An exit code for whoever ran this as a file. Under `irm | iex` an exit would close the window.
if ($State.ContainsKey('Failed') -and $PSCommandPath -and (Split-Path -Leaf $PSCommandPath) -eq 'install.ps1') { exit 1 }
}
