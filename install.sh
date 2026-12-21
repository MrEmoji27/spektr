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
LOGO_W=41
WIDE=54
TMP=""
LOG=""
HAD=""
STEP=""
VERSION=""

# -- output --------------------------------------------------------------------

LIVE=0
[ -t 1 ] && [ "${TERM:-dumb}" != dumb ] && LIVE=1
COLOR=0
[ "$LIVE" = 1 ] && [ -z "${NO_COLOR:-}" ] && COLOR=1
E=$(printf '\033')

# The site's colours. The blue is only ever a ground with white on it: as thin
# text on a black terminal nobody can read it, and white on blue reads on a
# light terminal too. Terminals that do not say they have 24-bit colour (Apple's
# Terminal, most ssh) get the nearest of the 256.
RESET=""; BLUE=""; WHITE=""; SOFT=""; FAINT=""; RED=""; BOLD=""; DIM=""; WIPE=""
if [ "$COLOR" = 1 ]; then
    RESET="$E[0m"; BOLD="$E[1m"; DIM="$E[2m"; WIPE="$E[K"
    case "${COLORTERM:-}" in
        truecolor|24bit)
            BLUE="$E[48;2;0;0;242m"; WHITE="$E[38;2;242;242;242m"
            SOFT="$E[38;2;160;160;242m"; FAINT="$E[38;2;82;82;242m"; RED="$E[38;2;255;80;80m" ;;
        *)
            BLUE="$E[48;5;21m"; WHITE="$E[38;5;255m"
            SOFT="$E[38;5;147m"; FAINT="$E[38;5;63m"; RED="$E[38;5;203m" ;;
    esac
elif [ "$LIVE" = 1 ]; then
    WIPE="                    "
fi

begin() { STEP="$1"; [ "$LIVE" = 1 ] && printf '  ▸ %-24s' "$STEP"; return 0; }
line() { if [ "$LIVE" = 1 ]; then printf '\r'; fi; printf '  %s %-24s%s%s\n' "$1" "$STEP" "$2" "$WIPE"; }
done_() { line "$BOLD✓$RESET" "$DIM$1$RESET"; }
warn() { line "$BOLD!$RESET" "$1"; }

# fail <why> [what to do]...
fail() {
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
    [ "$COLOR" = 1 ] && printf '%s[?25h%s' "$E" "$RESET"
    return 0
}

# strip <width> <seconds> <lit>: a strip of spectrum on the blue, its first <lit>
# bars playing and the rest waiting.
strip() {
    awk -v w="$1" -v t="$2" -v lit="$3" -v on="$BLUE$WHITE" -v off="$FAINT" -v end="$RESET" 'BEGIN {
        split("▁ ▂ ▃ ▄ ▅ ▆ ▇ █", g, " ")
        printf "%s", on
        for (i = 0; i < w; i++) {
            if (i >= lit) { if (!dark++) printf "%s", off; printf "·"; continue }
            h = 0.5 + 0.5 * sin(t * 7 + i * 0.55) * cos(t * 3.1 - i * 0.23)
            printf "%s", g[int(h * 7 + 0.5) + 1]
        }
        printf "%s", end }'
}

nap() { sleep 0.08 2>/dev/null || sleep 1; }
# seconds, with a fraction where date has one (a Mac's prints the N)
now() { date +%s.%N 2>/dev/null | grep -v N || date +%s; }
since() { awk -v a="$1" -v b="$(now)" 'BEGIN { print b - a }'; }

# Keep a strip playing by the step's name until process <pid> ends; give back how it ended.
play_until() {
    began=$(now)
    while [ "$LIVE" = 1 ] && kill -0 "$1" 2>/dev/null; do
        printf '\r  ▸ %-24s%s' "$STEP" "$(strip 24 "$(since "$began")" 24)"
        nap
    done
    wait "$1"
}

# -- the banner --------------------------------------------------------------------

row() { printf '  %s%s%s%s\n' "$BLUE" "$WHITE" "$1" "$RESET"; }
blank() { row "$(printf '%*s' "$WIDE" '')"; }

sheet() {  # sheet <seconds>, or nothing for the motto
    blank
    for art in \
        ' ####  #####  ###### #    # ###### ##### ' \
        '#      #    # #      #   #    #    #    #' \
        ' ####  #####  #####  ####     #    ##### ' \
        '     # #      #      #   #    #    #  #  ' \
        ' ####  #      ###### #    #   #    #   # '
    do row "   $(printf '%s' "$art" | sed 's/#/█/g')          "; done
    blank
    if [ -n "${1:-}" ]; then
        printf '  %s   %s%s          %s\n' "$BLUE" "$(strip "$LOGO_W" "$1" "$LOGO_W")" "$BLUE" "$RESET"
    else
        row "$(printf '   %s%-51s' "$SOFT" 'a music visualiser for your terminal')"
    fi
    blank
}

banner() {
    printf '\n'
    if [ "$LIVE" = 0 ]; then
        printf '  spektr, a music visualiser for your terminal\n\n'
        return
    fi
    if [ "$COLOR" = 1 ]; then
        printf '%s[?25l' "$E"
        for t in 0 0.08 0.16 0.24 0.32 0.4 0.48 0.56 0.64 0.72; do
            sheet "$t"
            printf '%s[9A' "$E"
            nap
        done
    fi
    sheet
    printf '\n'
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
    while [ "$LIVE" = 1 ] && kill -0 "$pid" 2>/dev/null; do
        t=$(since "$began")
        set -- $(awk -v g="$(wc -c < "$TMP")" -v n="$total" 'BEGIN {
            printf "%d %.0f %.0f", (n > 0) ? 24 * g / n : 0, g / 1048576, n / 1048576 }')
        of="MB"; [ "$total" -gt 0 ] && of="/ $3 MB"
        printf '\r  ▸ %-24s%s %s%s %s%s%s' "$STEP" "$(strip 24 "$t" "$1")" "$DIM" "$2" "$of" "$RESET" "$WIPE"
        nap
    done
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
            [ -n "$WHY" ] && printf '    %s%s%s\n' "$DIM" "$WHY" "$RESET"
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

note() { printf '\n  %s!%s %s\n' "$BOLD" "$RESET" "$1"; shift; for l in "$@"; do printf '    %s\n' "$l"; done; }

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
    printf '\n'
    [ "$LIVE" = 1 ] && blank
    row "$(printf '   %s%-51s' "$BOLD" "$title")"
    blank
    for pair in 'Start it|spektr' 'Every option|spektr --help' 'Something wrong|spektr --doctor' "Remove it|$gone"; do
        row "$(printf '   %s%-18s%s%-33s' "$SOFT" "${pair%%|*}" "$WHITE" "${pair#*|}")"
    done
    [ "$LIVE" = 1 ] && blank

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
    [ "$COLOR" = 1 ] && printf '%s[?25h' "$E"
    printf '  Play some music, then press Enter to start spektr (n to stop here) '
    read -r answer </dev/tty || return 0
    case "$answer" in [nN]*) return 0 ;; esac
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
