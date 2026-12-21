#!/bin/sh
# spektr installer for Linux and macOS.
#
#   curl -fsSL https://raw.githubusercontent.com/MrEmoji27/spektr/main/install.sh | sh
#
# Linux on x86-64 gets the release binary in ~/.local/bin, no Python needed.
# macOS and other machines get spektr from PyPI through uv, which brings its
# own Python. Run it again to update. No sudo.
#
# The new binary is checked before it takes the old one's place. If anything
# fails before that, the spektr you had is untouched.
#
# Settings, as environment variables, all optional:
#   SPEKTR_VERSION     a release to install, like v0.6.0 (default: the latest)
#   SPEKTR_DIR         where the binary goes (default: ~/.local/bin)
#   SPEKTR_FROM        install this local spektr binary instead of downloading
#   SPEKTR_FORCE       install again even when that version is already there
#   SPEKTR_USE_UV      install from PyPI with uv even where a binary exists
#   SPEKTR_NO_LAUNCH   do not offer to start spektr at the end
#   NO_COLOR           plain text
#
# Plain POSIX sh: it has to run in dash, busybox and the old bash on a Mac.
# Everything is in functions and the last line starts them, so a download cut
# off half way runs nothing.

set -eu

REPO="MrEmoji27/spektr"
RELEASES="https://github.com/$REPO/releases"
DIR="${SPEKTR_DIR:-$HOME/.local/bin}"
WIDE=52
TMP=""
LOG=""
HAD=""
STEP=""
VERSION=""
# the animation: frames drawn, which sheet plays, rows under it, the frame of the last hit, loudness
FRAME=0
SHEET=""
BELOW=0
HIT=99999
LOUD=80
TTY=""

# -- output --------------------------------------------------------------------

LIVE=0
[ -t 1 ] && [ "${TERM:-dumb}" != dumb ] && LIVE=1
COLOR=0
[ "$LIVE" = 1 ] && [ -z "${NO_COLOR:-}" ] && COLOR=1
E=$(printf '\033')
# the console without a window has no braille in its font
BRAILLE=1; [ "${TERM:-}" = linux ] && BRAILLE=0
ROWS=24; COLUMNS_=80
if [ "$LIVE" = 1 ]; then
    size=$( (stty size </dev/tty) 2>/dev/null) || size=""
    case "$size" in
        0*|"") ;;
        *" "*) ROWS="${size% *}"; COLUMNS_="${size#* }" ;;
    esac
fi

# The site's colours. The blue is only ever a ground with white on it: as thin
# text on a black terminal nobody can read it, and white on blue reads on a
# light terminal too. Terminals that do not say they have 24-bit colour (Apple's
# Terminal, most ssh) get the nearest of the 256.
RESET=""; BLUE=""; WHITE=""; SOFT=""; SILVER=""; FAINT=""; RED=""; BOLD=""; DIM=""; WIPE=""
if [ "$COLOR" = 1 ]; then
    RESET="$E[0m"; BOLD="$E[1m"; DIM="$E[2m"; WIPE="$E[K"
    case "${COLORTERM:-}" in
        truecolor|24bit)
            BLUE="$E[48;2;0;0;242m"; WHITE="$E[38;2;242;242;242m"
            SOFT="$E[38;2;160;160;242m"; SILVER="$E[38;2;201;201;242m"; FAINT="$E[38;2;82;82;242m"; RED="$E[38;2;255;80;80m" ;;
        *)
            BLUE="$E[48;5;21m"; WHITE="$E[38;5;255m"
            SOFT="$E[38;5;147m"; SILVER="$E[38;5;189m"; FAINT="$E[38;5;63m"; RED="$E[38;5;203m" ;;
    esac
elif [ "$LIVE" = 1 ]; then
    WIPE="                    "
fi

begin() { STEP="$1"; [ "$LIVE" = 1 ] && printf '  ▸ %-24s' "$STEP"; return 0; }
# line <mark> <detail> <length of it>. It may wrap in a narrow window: count the rows it takes, the
# sheet above is found by them.
line() {
    if [ "$LIVE" = 1 ]; then
        HIT=$FRAME; play
        BELOW=$((BELOW + (28 + $3 + COLUMNS_) / COLUMNS_))
        printf '\r'
    fi
    printf '  %s %-24s%s%s\n' "$1" "$STEP" "$2" "$WIPE"
}
done_() { line "$BOLD✓$RESET" "$DIM$1$RESET" ${#1}; }
warn() { line "$BOLD!$RESET" "$1" ${#1}; }

# fail <why> [what to do]...
fail() {
    LOUD=0; HIT=99999; play rest            # the music stops
    [ "$LIVE" = 1 ] && printf '\r%s' "$WIPE"
    printf '\n  %s✗%s %s%s%s\n' "$RED" "$RESET" "$BOLD" "$1" "$RESET"
    shift
    for hint in "$@"; do [ -n "$hint" ] && printf '    %s\n' "$hint"; done
    [ -n "$HAD" ] && printf '    %sYour spektr %s is untouched and still works.%s\n' "$DIM" "$HAD" "$RESET"
    printf '\n'
    exit 1
}

# What to clear up however this ends, Ctrl+C included.
tidy() {
    [ -n "$TMP" ] && rm -f "$TMP"
    [ -n "$LOG" ] && rm -f "$LOG"
    [ -n "$TTY" ] && stty "$TTY" </dev/tty 2>/dev/null
    TTY=""
    [ "$COLOR" = 1 ] && printf '%s[?25h%s' "$E" "$RESET"
    return 0
}

# strip <width> <lit>: a strip of spectrum on the blue, its first <lit> bars playing and the rest waiting.
strip() {
    awk -v w="$1" -v f="$FRAME" -v lit="$2" -v on="$BLUE$WHITE" -v off="$FAINT" -v end="$RESET" 'BEGIN {
        split("▁ ▂ ▃ ▄ ▅ ▆ ▇ █", g, " "); t = f * 0.06
        printf "%s", on
        for (i = 0; i < w; i++) {
            if (i >= lit) { if (!dark++) printf "%s", off; printf "·"; continue }
            h = 0.5 + 0.5 * sin(t * 7 + i * 0.55) * cos(t * 3.1 - i * 0.23)
            printf "%s", g[int(h * 7 + 0.5) + 1]
        }
        printf "%s", end }'
}

nap() { sleep 0.03 2>/dev/null || sleep 1; }
# seconds, with a fraction where date has one (a Mac's prints the N)
now() { date +%s.%N 2>/dev/null | grep -v N || date +%s; }
since() { awk -v a="$1" -v b="$(now)" 'BEGIN { print b - a }'; }

# Keep the sheet playing until process <pid> ends; give back how it ended.
play_until() {
    while [ "$LIVE" = 1 ] && kill -0 "$1" 2>/dev/null; do
        play
        spin
        nap
    done
    wait "$1"
}
spin() {
    set -- ⠋ ⠙ ⠹ ⠸ ⠼ ⠴ ⠦ ⠧ ⠇ ⠏
    [ "$BRAILLE" = 1 ] || set -- '|' / - '\' '|' / - '\' '|' /
    shift $((FRAME / 2 % 10))
    printf '\r  %s %-24s' "$1" "$STEP"
}

# -- the banner --------------------------------------------------------------------

row() { printf '  %s%s%s%s\n' "$BLUE" "$WHITE" "$1" "$RESET"; }
blank() { row "$(printf '%*s' "$WIDE" '')"; }

# The name, a dot a character: 84 by 20, seven cells of braille a letter.
ART='    #####      ########     ###########   ####    #####  ############  #########    
   ########    ##########   ###########   ####   ###### #############  ###########  
  #########    ##########   ###########   ####   #####  #############  ###########  
  ##########   ###########  ###########   ####  ######  #############  ############ 
 ####   ####   ####  #####  #####         ####  #####   #############  ####   ##### 
 ####   ####   ####   ####  ####          #### #####        #####      ####    #### 
 #####         ####   ####  ####          #### #####         ####      ####    #### 
 ########      ####   ####  ##########    #########          ####      ####   ##### 
  #########    ####  #####  ###########   #########          ####      ###########  
  ##########   ###########  ###########   ##########         ####      ###########  
    ########   ##########   ###########   ##########         ####      ##########   
      #######  #########    #####         ##########         ####      #########    
        #####  #######      ####          ##### #####        ####      #### #####   
 ####    ####  ####         ####          #####  ####        ####      ####  #####  
 ####    ####  ####         ####          ####   #####       ####      ####  #####  
 ####   #####  ####         ###########   ####   #####       ####      ####   ####  
 ###########   ####         ############  ####    #####      ####      ####   ##### 
  ##########   ####         ############  ####    #####      ####      ####   ##### 
  #########    ####         ############  ####    #####      ####      ####    #####
    ######     ####         ###########   ####     #####     ####      ####    #####'

# Every braille character in order, made here because no two awks agree on printing one by number.
CELLS=""
cells() {
    CELLS=$(for a in 240 241 242 243; do for b in 20 21 22 23 24 25 26 27; do for c in 0 1 2 3 4 5 6 7; do
        printf "\\342\\$a\\$b$c "
    done; done; done)
}

# frame head|floor <up> [rest]: the sheet with the name on it, or only the floor of one, drawn <up>
# rows up, and back to the start of this line.
#
# The tune: nothing here listens. It is a drum loop at 120, worked out from the frame number alone:
# kick low, snare in the middle, hat on top, a lead wandering between. What is real is what moves
# it: a finished step is a hit, the speed of the download is how loud it plays, and a failure stops
# it. Every letter hears its own part of the range and hops to it.
frame() {
    printf '%s\n' "$ART" | awk -v what="$1" -v up="$2" -v rest="${3:-}" -v f="$FRAME" -v hf="$HIT" -v loud="$LOUD" \
        -v cells="$CELLS" -v blue="$BLUE" -v soft="$SOFT" -v silver="$SILVER" -v white="$WHITE" -v end="$RESET" -v e="$E" '
        function g(x, at, w) { x = (x - at) / w; return exp(-x * x) }
        function mod(a, b) { return a - b * int(a / b) }
        function level(u,   v, k) {
            v = loud / 100 * fade * (0.12 + 0.06 * sin(t * 2.3 + u * 9) + 0.05 * sin(t * 3.7 - u * 17) \
                + kick * g(u, 0.06, 0.20) + 0.75 * snare * g(u, 0.45, 0.16) + 0.55 * hat * g(u, 0.95, 0.18) \
                + lead * g(u, at, 0.08)) + hit
            if (t < 2) for (k = 0; k < 6; k++) if (t >= land[k])
                v += 0.9 * exp(-7 * (t - land[k])) * g(u, (k + 0.5) / 6, 0.07)
            if (bars) v *= 0.78 + 0.30 * sin((u * 34 - 0.5) * 2.4 + t * 5)      # no two bars alike
            return v < 0 ? 0 : (v > 1 ? 1 : v)
        }
        # the character for the 2 by 4 dots whose lowest left one is at column x, height y
        function cell(x, y,   n) {
            n = dot(x, y + 3) + 2 * dot(x, y + 2) + 4 * dot(x, y + 1) + 8 * dot(x + 1, y + 3) \
                + 16 * dot(x + 1, y + 2) + 32 * dot(x + 1, y + 1) + 64 * dot(x, y) + 128 * dot(x + 1, y)
            return n ? c[n + 1] : " "
        }
        function dot(x, y) {
            if (bars) return (x - 1) % 3 < 2 && x > 0 && x < 103 && y < high[int((x - 1) / 3)]
            y -= hop[int(x / 14)]
            return y >= 0 && y < 20 && substr(art[20 - y], x + 1, 1) == "#"
        }
        { art[NR] = $0 }
        END {
            split(cells, c, " ")
            t = rest ? 8.03 : f * 0.06; fade = t < 1.2 ? t / 1.2 : 1
            for (i = 0; i < 6; i++) land[i] = 0.4 + 0.12 * i
            kick = 1.2 * exp(-4.5 * mod(t, 0.5)); snare = 1.2 * exp(-5 * mod(t + 0.5, 1)); hat = 1.3 * exp(-9 * mod(t, 0.25))
            n = sin(int(t * 4) * 12.9898) * 43758.5453; n -= int(n); if (n < 0) n++
            at = 0.2 + 0.6 * n; lead = 0.85 * exp(-3 * mod(t, 0.25))
            hit = (!rest && f >= hf) ? 0.55 * exp(-5 * (f - hf) * 0.06) : 0
            out = up ? e "[?2026h\r" e "[" up "A" : ""
            if (what == "head") {
                for (i = 0; i < 6; i++) {
                    if (rest) hop[i] = 0
                    else if (t < land[i]) { n = (land[i] - t) / 0.3; n = 26 * n * n; hop[i] = n > 24 ? 24 : int(n) }
                    else hop[i] = int(4 * level((i + 0.5) / 6) + 0.5)
                }
                for (r = 5; r >= 0; r--) {
                    out = out "  " blue white "     "
                    for (x = 0; x < 84; x += 2) out = out cell(x, 4 * r)
                    out = out "     " end "\n"
                }
                out = out sprintf("  %s%52s%s\n", blue, "", end)
                out = out sprintf("  %s%s     %-47s%s\n", blue, soft, "a music visualiser for your terminal", end)
            }
            bars = 1
            for (i = 0; i < 34; i++) high[i] = int(1.5 + 11 * level((i + 0.5) / 34))
            tint[0] = soft; tint[1] = silver; tint[2] = white
            for (r = 2; r >= 0; r--) {
                out = out "  " blue tint[r]
                for (x = 0; x < 104; x += 2) out = out cell(x, 4 * r)
                out = out end "\n"
            }
            n = up - (what == "head" ? 11 : 3)
            if (n > 0) out = out e "[" n "B"
            if (up) out = out "\r" e "[?2026l"
            printf "%s", out
        }'
}

# Draw the playing sheet again where it stands. Not once it has scrolled out of the window.
play() {
    FRAME=$((FRAME + 1))
    [ -n "$SHEET" ] || return 0
    tall=3; [ "$SHEET" = head ] && tall=11
    [ $((BELOW + tall)) -lt "$ROWS" ] || return 0
    frame "$SHEET" $((BELOW + tall)) "${1:-}"
}

banner() {
    printf '\n'
    if [ "$LIVE" = 0 ]; then
        printf '  spektr, a music visualiser for your terminal\n\n'
        return
    fi
    if [ "$BRAILLE" = 0 ]; then
        blank
        for art in \
            ' ████  █████  ██████ █    █ ██████ █████  ' \
            '█      █    █ █      █   █    █    █    █ ' \
            ' ████  █████  █████  ████     █    █████  ' \
            '     █ █      █      █   █    █    █  █   ' \
            ' ████  █      ██████ █    █   █    █   █  '
        do row "     $art     "; done
        blank
        row "$(printf '     %s%-47s' "$SOFT" 'a music visualiser for your terminal')"
        blank
        printf '\n'
        return
    fi
    cells
    if [ "$COLOR" = 0 ] || [ "$COLUMNS_" -lt 56 ]; then
        frame head 0 rest
        printf '\n'
        return
    fi
    printf '%s[?25l\n\n\n\n\n\n\n\n\n\n\n\n' "$E"
    SHEET=head; BELOW=1
    while [ $FRAME -lt 26 ]; do play; nap; done
}

# -- 1. the system -------------------------------------------------------------------

look() {
    begin 'Checking your system'
    OS=$(uname -s)
    ARCH=$(uname -m)
    HOW=uv
    if [ -n "${SPEKTR_FROM:-}" ]; then
        HOW=local
    elif [ "$OS" = Linux ] && [ -z "${SPEKTR_USE_UV:-}" ]; then
        case "$ARCH" in x86_64|amd64) HOW=binary ;; esac
    fi
    NAME="$OS"
    [ "$OS" = Darwin ] && NAME=macOS
    case "$HOW" in
        binary) done_ "$NAME, $ARCH" ;;
        local)  done_ "$NAME, $ARCH, a local build" ;;
        uv)     done_ "$NAME, $ARCH, through Python (uv brings its own)" ;;
    esac
    command -v curl >/dev/null 2>&1 || [ "$HOW" = local ] ||
        fail 'spektr needs curl to install.' 'Install curl, then run this again.'
}

# -- 2a. the release binary ----------------------------------------------------------

# The checksum GitHub publishes for the asset called spektr, out of the release's JSON.
digest_of() {
    tr ',' '\n' | awk '
        /"name": *"/ { ours = ($0 ~ /"name": *"spektr"/) }
        ours && /"digest": *"sha256:/ { sub(/.*sha256:/, ""); sub(/".*/, ""); print; exit }'
}

sha256() {
    if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d ' ' -f 1
    elif command -v shasum >/dev/null 2>&1; then shasum -a 256 "$1" | cut -d ' ' -f 1
    fi
}

download() {
    tag="${SPEKTR_VERSION:-}"
    [ -n "$tag" ] && tag="v${tag#v}"
    begin 'Finding the release'
    want=latest
    [ -n "$tag" ] && want="tags/$tag"
    json=$(curl -fsSL --connect-timeout 15 --max-time 30 -H 'User-Agent: spektr-installer' \
        "https://api.github.com/repos/$REPO/releases/$want" 2>/dev/null) || json=""
    [ -n "$tag" ] || tag=$(printf '%s' "$json" | tr ',' '\n' | sed -n 's/.*"tag_name": *"\([^"]*\)".*/\1/p' | head -n 1)
    sum=$(printf '%s' "$json" | digest_of)
    # GitHub's API counts requests per address and can say no; the plain link still works
    if [ -n "$tag" ]; then url="$RELEASES/download/$tag/spektr"; else url="$RELEASES/latest/download/spektr"; fi
    done_ "${tag:-the latest}"

    if [ -n "$HAD" ] && [ "$HAD" = "${tag#v}" ] && [ -z "${SPEKTR_FORCE:-}" ]; then
        CURRENT=1
        return
    fi

    begin 'Downloading spektr'
    total=0
    [ "$LIVE" = 1 ] && total=$(curl -fsSIL --connect-timeout 15 "$url" 2>/dev/null | tr -d '\r' |
        awk 'tolower($1) == "content-length:" { n = $2 } END { print n + 0 }')
    LOG=$(mktemp)
    began=$(now)
    curl -fsSL --connect-timeout 15 --speed-limit 1 --speed-time 30 --retry 3 "$url" -o "$TMP" 2>"$LOG" &
    pid=$!
    had=0; best=1
    while [ "$LIVE" = 1 ] && kill -0 "$pid" 2>/dev/null; do
        got=$(wc -c <"$TMP" | tr -d ' ')
        step=$((got - had)); had=$got
        [ "$step" -gt "$best" ] && best=$step
        LOUD=$(((LOUD * 7 + 25 + 75 * step / best) / 8))
        play
        set -- $(awk -v g="$got" -v n="$total" 'BEGIN {
            printf "%d %.0f %.0f", (n > 0) ? 20 * g / n : 0, g / 1048576, n / 1048576 }')
        of="MB"; [ "$total" -gt 0 ] && of="/ $3 MB"
        printf '\r  ▸ %-24s%s %s%s %s%s%s' "$STEP" "$(strip 20 "$1")" "$DIM" "$2" "$of" "$RESET" "$WIPE"
        nap
    done
    LOUD=80
    wait "$pid" || fail 'The download failed.' "$(tail -n 1 "$LOG")" "By hand: $RELEASES" \
        'Is the network blocking it? A phone hotspot is enough.'
    note=$(awk -v g="$(wc -c < "$TMP")" -v t="$(since "$began")" 'BEGIN {
        printf "%.0f MB in %.0f s", g / 1048576, (t < 1) ? 1 : t }')
    if [ -n "$sum" ]; then
        real=$(sha256 "$TMP")
        if [ -n "$real" ]; then
            [ "$real" = "$sum" ] || fail 'The download does not match the release.' \
                'Something on the way changed it. Try again, or try another network.'
            note="$note, checksum matches"
        fi
    fi
    done_ "$note"
}

# Run the spektr <file> with <option>; its answer lands in SAID, its last complaint in WHY.
ask() {
    [ -n "$LOG" ] || LOG=$(mktemp)
    out=$(mktemp)
    "$1" "$2" >"$out" 2>"$LOG" </dev/null &
    if play_until $!; then ok=0; else ok=1; fi
    SAID=$(cat "$out"); WHY=$(grep -v '^ *$' "$LOG" | tail -n 1) || WHY=""
    rm -f "$out"
    [ -n "$SAID" ] || ok=1
    return $ok
}

install_binary() {
    SPEKTR="$DIR/spektr"
    CURRENT=0
    mkdir -p "$DIR" 2>/dev/null && [ -w "$DIR" ] ||
        fail "This user cannot write to $DIR." 'Set SPEKTR_DIR to a folder of your own.'
    if [ -x "$SPEKTR" ]; then
        HAD=$("$SPEKTR" --version 2>/dev/null </dev/null) || HAD=""
        HAD="${HAD#spektr }"
    fi
    # beside the old one: the last step is then a rename, which happens whole or not at all
    TMP=$(mktemp "$DIR/.spektr.XXXXXX")
    if [ "$HOW" = local ]; then
        begin 'Using a local build'
        [ -f "$SPEKTR_FROM" ] || fail "There is no file at $SPEKTR_FROM."
        cp "$SPEKTR_FROM" "$TMP"
        done_ "$SPEKTR_FROM"
    else
        download
    fi
    if [ "$CURRENT" = 1 ]; then
        begin 'Checking it starts'
        VERSION="spektr $HAD"
        done_ "$VERSION, already the newest"
        libraries
        return
    fi

    # a Linux program starts with ELF; anything else is an error page
    if [ "$HOW" = binary ] && [ "$(head -c 4 "$TMP" | od -An -c | tr -d ' ')" != '177ELF' ]; then
        fail 'What came down is not spektr.' "Try again, or download it from $RELEASES"
    fi
    chmod 755 "$TMP"

    begin 'Checking it starts'
    if ! ask "$TMP" --version; then
        if [ "$HOW" = binary ] && [ -z "$HAD" ]; then
            # an old or unusual Linux: the same spektr runs there on uv's Python
            warn 'the ready-made one does not run here, so through Python instead'
            if [ -n "$WHY" ]; then
                printf '    %s%s%s\n' "$DIM" "$WHY" "$RESET"
                BELOW=$((BELOW + (3 + ${#WHY} + COLUMNS_) / COLUMNS_))
            fi
            HOW=uv
            install_uv
            return
        fi
        fail 'The new spektr does not start on this machine.' "$WHY" \
            'To run it on Python instead, set SPEKTR_USE_UV=1 and run this again.'
    fi
    VERSION="$SAID"
    done_ "$VERSION"
    begin 'Loading every mode'
    ask "$TMP" --check-modes || fail "Some of spektr's modes failed to load." "$WHY" \
        "Please tell us: https://github.com/$REPO/issues"
    done_ "$SAID"

    if [ -n "$HAD" ]; then begin 'Updating'; else begin 'Installing'; fi
    mv -f "$TMP" "$SPEKTR" || fail "The new spektr would not go into $DIR."
    TMP=""
    if [ -n "$HAD" ]; then done_ "$HAD to ${VERSION#spektr }"; else done_ "$SPEKTR"; fi
    HAD=""
    libraries
}

# The audio libraries the binary loads at run time. Without them it starts and hears nothing.
libraries() {
    [ "$OS" = Linux ] || return 0
    begin 'Audio libraries'
    have() { { ldconfig -p || /sbin/ldconfig -p; } 2>/dev/null | grep -q "$1" ||
        ls /usr/lib*/"$1"* /usr/lib/*/"$1"* >/dev/null 2>&1; }
    missing=""
    have libportaudio || missing="PortAudio"
    have libpulse || missing="${missing:+$missing and }libpulse"
    if [ -z "$missing" ]; then
        done_ 'PortAudio and libpulse are there'
        return
    fi
    warn "$missing missing"
    # shellcheck disable=SC1091
    case "$(. /etc/os-release 2>/dev/null && echo "${ID:-} ${ID_LIKE:-}")" in
        *arch*) LIBS='sudo pacman -S portaudio libpulse' ;;
        *debian*|*ubuntu*) LIBS='sudo apt install libportaudio2 libpulse0' ;;
        *fedora*|*rhel*) LIBS='sudo dnf install portaudio pulseaudio-libs' ;;
        *suse*) LIBS='sudo zypper install libportaudio2 libpulse0' ;;
        *) LIBS='install PortAudio and libpulse with your package manager' ;;
    esac
}

# -- 2b. from PyPI through uv -----------------------------------------------------------

install_uv() {
    begin 'Finding uv'
    if ! command -v uv >/dev/null 2>&1 && [ ! -x "$HOME/.local/bin/uv" ]; then
        done_ 'not here yet'
        begin 'Installing uv'
        [ -n "$LOG" ] || LOG=$(mktemp)
        (curl -LsSf https://astral.sh/uv/install.sh | sh) >"$LOG" 2>&1 &
        play_until $! || fail 'uv would not install.' "$(tail -n 1 "$LOG")" \
            'See https://docs.astral.sh/uv/ and run this again.'
    fi
    UV=$(command -v uv 2>/dev/null || echo "$HOME/.local/bin/uv")
    done_ "$("$UV" --version 2>/dev/null || echo uv)"

    begin 'Installing spektr'
    pkg="spektr-audio"
    [ -n "${SPEKTR_VERSION:-}" ] && pkg="spektr-audio==${SPEKTR_VERSION#v}"
    [ -n "$LOG" ] || LOG=$(mktemp)
    "$UV" tool install --force --python 3.12 "$pkg" >"$LOG" 2>&1 &
    play_until $! || fail 'spektr would not install.' "$(tail -n 3 "$LOG")" "Try it yourself: uv tool install $pkg"
    "$UV" tool update-shell >/dev/null 2>&1 || true
    done_ "$pkg"
    SPEKTR="$("$UV" tool dir --bin 2>/dev/null || echo "$HOME/.local/bin")/spektr"

    begin 'Checking it starts'
    ask "$SPEKTR" --version || fail 'spektr is installed but does not start.' "$WHY" "Try it yourself: $SPEKTR"
    VERSION="$SAID"
    done_ "$VERSION"
    begin 'Loading every mode'
    ask "$SPEKTR" --check-modes || fail "Some of spektr's modes failed to load." "$WHY" \
        "Please tell us: https://github.com/$REPO/issues"
    done_ "$SAID"
}

# -- done ----------------------------------------------------------------------------

note() {
    printf '\n  %s!%s %s\n' "$BOLD" "$RESET" "$1"
    BELOW=$((BELOW + 1 + (3 + ${#1} + COLUMNS_) / COLUMNS_))
    shift
    for l in "$@"; do
        printf '    %s\n' "$l"
        BELOW=$((BELOW + (3 + ${#l} + COLUMNS_) / COLUMNS_))
    done
}

# The one line that puts <folder> on PATH in the shell this person uses.
path_line() {
    case "${SHELL##*/}" in
        fish) echo "fish_add_path '$1'" ;;
        zsh)  echo "echo 'export PATH=\"$1:\$PATH\"' >> ~/.zshrc && exec zsh" ;;
        bash) rc='~/.bashrc'; [ "$OS" = Darwin ] && rc='~/.bash_profile'
              echo "echo 'export PATH=\"$1:\$PATH\"' >> $rc && exec bash" ;;
        *)    echo "export PATH=\"$1:\$PATH\"" ;;
    esac
}

finish() {
    if [ "$HOW" = uv ]; then gone='uv tool uninstall spektr-audio'; else gone="rm $SPEKTR"; fi
    case "$gone" in *"$HOME"/*) gone="${gone%%"$HOME"/*}~/${gone#*"$HOME"/}" ;; esac
    if [ "${CURRENT:-0}" = 1 ]; then title="$VERSION is up to date"; else title="$VERSION is ready"; fi
    HIT=$FRAME; play rest                   # the name comes to rest; the last sheet takes over
    playing="$SHEET"; SHEET=""
    printf '\n'
    [ "$LIVE" = 1 ] && blank
    row "$(printf '     %s%-47s' "$BOLD" "$title")"
    blank
    for pair in 'Start it|spektr' 'Every option|spektr --help' 'Something wrong|spektr --doctor' "Remove it|$gone"; do
        row "$(printf '     %s%-16s%s%-31s' "$SOFT" "${pair%%|*}" "$WHITE" "${pair#*|}")"
    done
    if [ -n "$playing" ]; then frame floor 0 rest; elif [ "$LIVE" = 1 ]; then blank; fi
    BELOW=1

    where=$(dirname "$SPEKTR")
    first=$(command -v spektr 2>/dev/null) || first=""
    case ":$PATH:" in
        *":$where:"*) [ -z "$first" ] || [ "$first" = "$SPEKTR" ] ||
            note "Typing spektr starts another copy first: $first" ;;
        *) note "$where is not on your PATH yet. This puts it there:" "$(path_line "$where")" ;;
    esac
    [ -n "${LIBS:-}" ] && note 'spektr cannot hear your music until you run:' "$LIBS"
    [ "$OS" = Darwin ] && note 'A Mac does not let programs hear its own sound. Set that up once:' \
        "https://github.com/$REPO/blob/main/docs/macos.md"
    printf '\n'

    [ "$LIVE" = 1 ] && [ -z "${SPEKTR_NO_LAUNCH:-}" ] && [ -z "${LIBS:-}" ] && (: </dev/tty) 2>/dev/null || return 0
    # the floor plays until a key comes. Enter arrives as a carriage return: a newline would be lost
    # by $( ) and look like no key at all.
    ask='  Play some music, then press Enter to start spektr (n to stop here) '
    if [ -n "$playing" ] && [ "$COLUMNS_" -gt ${#ask} ]; then SHEET=floor; fi
    TTY=$(stty -g </dev/tty) && stty -icanon -echo -icrnl min 0 time 0 </dev/tty || return 0
    printf '%s' "$ask"
    while :; do
        case "$(dd bs=1 count=1 2>/dev/null </dev/tty)" in
            "$(printf '\r')") break ;;
            n|N|q|"$E") printf '\n'; return 0 ;;
        esac
        if [ -n "$SHEET" ]; then play; printf '%s' "$ask"; fi
        nap
    done
    printf '\n'
    tidy
    trap - EXIT
    exec "$SPEKTR" </dev/tty
}

main() {
    trap tidy EXIT
    trap 'printf "\n"; exit 130' INT TERM
    banner
    look
    if [ "$HOW" = uv ]; then install_uv; else install_binary; fi
    finish
}

main
