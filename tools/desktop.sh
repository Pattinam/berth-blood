#!/bin/bash
# A desktop that draws into memory, to look at berth's real window: nothing of it shows on your screen, and
# nothing in it reaches your own session. It is KDE's window manager with a message bus, a runtime folder and
# settings of its own (or it would remember its screen among yours); the program runs in it, a picture is
# taken, and all of it goes away again.
#
#   tools/desktop.sh [options] OUT.png [--] PROGRAM [ARGUMENTS...]
#
#   --wait SECONDS   how long the program runs before the picture (3)
#   --size WxH       the screen, in points (1440x900)
#   --scale N        of the screen, a whole number (1); more than 1 needs kscreen-doctor
#   --env NAME=VALUE for the program alone (as often as you like)
#   --own-home       the program gets an empty home folder: no settings of yours, and none written
#   --podman         the program may reach your Podman's socket (it is linked into the runtime folder)
#   --computer NAME  berth knows this one, by the name that `ssh` has for it, as in test-computer.sh; --own-home too
#   --socket PATH    this one instead: a Podman of test-podman.sh, where anything may be deleted
#   --press "STEPS"  keys and mouse once the program has started, before the picture; see press.py
#
#   tools/desktop.sh --podman --scale 2 /tmp/berth.png ./berth-blood
#   tools/desktop.sh --press 'key:j wait:1 shot:/tmp/one.png key:enter wait:1' /tmp/two.png ./berth-blood --demo
#
# What the program says goes to OUT.png.log. Several can run side by side.
# It needs kwin_wayland, dbus-run-session and spectacle: on Debian and Ubuntu
#   sudo apt install kwin-wayland dbus kde-spectacle libkscreen-bin
# The idea is from BoltTorrent's tools/linux/desktop.sh, which does this with sway, labwc and Xvfb.
set -euo pipefail

wait=3 size=1440x900 scale=1 home= podman= press= computer= env=()
while [ $# -gt 0 ]; do
    case $1 in
        --wait) wait=$2; shift ;;
        --size) size=$2; shift ;;
        --scale) scale=$2; shift ;;
        --env) env+=("$2"); shift ;;
        --own-home) home=1 ;;
        --computer) computer=$2 home=1; shift ;;
        --podman) podman=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/podman/podman.sock ;;
        # What is built has to go there too: berth does that with Podman's command.
        --socket) podman=$2; env+=("BERTH_PODMAN=${BERTH_TEST_PODMAN:-podman --remote --url unix://$2}"); shift ;;
        --press) press=$2; shift ;;
        -h | --help) sed -n '2,/^set /{/^#/p}' "$0"; exit ;;
        -*) echo "desktop.sh: unknown option $1" >&2; exit 2 ;;
        *) break ;;
    esac
    shift
done
[ $# -ge 2 ] || { sed -n '2,/^set /{/^#/p}' "$0" >&2; exit 2; }
out=$(realpath -m "$1"); shift
[ "$1" != -- ] || shift
program=$(command -v "$1") || { echo "desktop.sh: no program $1" >&2; exit 2; }
program=$(realpath "$program"); shift
for need in kwin_wayland dbus-run-session spectacle; do
    command -v $need >/dev/null || { echo "desktop.sh: $need is not installed (see the top of this file)" >&2; exit 2; }
done

T=$(mktemp -d "${TMPDIR:-/tmp}/berth-desktop.XXXXXX")
# The bus starts helpers (a wallet, a portal) that would outlive the desktop. They are known by its runtime
# folder, which nothing else on the computer has.
cleanup() {
    for signal in TERM KILL; do
        for environ in /proc/[0-9]*/environ; do
            if tr '\0' '\n' 2> /dev/null < "$environ" | grep -qxF "XDG_RUNTIME_DIR=$T/run"; then
                pid=${environ#/proc/}
                kill -$signal "${pid%/environ}" 2> /dev/null || true
            fi
        done 2> /dev/null
        sleep 0.2
        rm -rf "$T" 2> /dev/null && return
    done
}
trap cleanup EXIT
mkdir -m 700 "$T/run"; mkdir "$T/home" "$T/desktop"
if [ -n "$computer" ]; then
    mkdir -p "$T/home/.config/berth"
    printf '[[computers]]\nssh = "%s"\n' "$computer" > "$T/home/.config/berth/settings.toml"
fi
if [ -n "$podman" ]; then
    mkdir "$T/run/podman"
    ln -s "$podman" "$T/run/podman/podman.sock"
fi

{
    echo 'export QT_QPA_PLATFORM=wayland'
    # KWin chooses the scale by itself, whatever its --scale says, and has to be told again.
    [ "$scale" = 1 ] || printf 'kscreen-doctor output.Virtual-0.scale.%q > /dev/null 2>&1; sleep 0.3\n' "$scale"
    # The program gets your folders back, or an empty home.
    printf 'env '
    folders=(XDG_CONFIG_HOME XDG_CACHE_HOME XDG_STATE_HOME XDG_DATA_HOME)
    printf -- '-u %s ' "${folders[@]}"
    for v in "${folders[@]}"; do
        [ -n "$home" ] || [ -z "${!v-}" ] || printf '%q ' "$v=${!v}"
    done
    [ -z "$home" ] || printf 'HOME=%q ' "$T/home"
    printf '%q ' "${env[@]}" "$program" "$@"
    printf '> %q 2>&1 & program=$!\n' "$out.log"
    printf 'sleep %q\n' "$wait"
    if [ -n "$press" ]; then
        # As the shell takes words apart, so that a step in quotes may have spaces.
        mapfile -t steps < <(python3 -c 'import shlex, sys; print(*shlex.split(sys.argv[1]), sep="\n")' "$press")
        printf '%q ' "$(dirname "$(realpath "$0")")/press.py" "${steps[@]}"
        printf '>> %q 2>&1\n' "$out.log"
    fi
    printf 'timeout 10 spectacle -b -n -f -o %q > /dev/null 2>&1\n' "$out"
    echo 'kill $program; wait $program'
} > "$T/session.sh"

rm -f "$out"
own=(XDG_CONFIG_HOME="$T/desktop/config" XDG_CACHE_HOME="$T/desktop/cache"
    XDG_STATE_HOME="$T/desktop/state" XDG_DATA_HOME="$T/desktop/data")
# KWin gives pictures only to programs it knows, unless it is told that this is a test.
env "${own[@]}" XDG_RUNTIME_DIR="$T/run" KWIN_SCREENSHOT_NO_PERMISSION_CHECKS=1 \
    KWIN_WAYLAND_NO_PERMISSION_CHECKS=1 timeout $((${wait%.*} + ${#press} / 4 + 30)) dbus-run-session -- kwin_wayland --virtual \
    --width "$((${size%x*} * scale))" --height "$((${size#*x} * scale))" \
    --no-lockscreen --no-global-shortcuts --socket "berth-desktop-$$" \
    --exit-with-session "bash $T/session.sh" > "$T/kwin.log" 2>&1 || true
[ -s "$out" ] || { echo "desktop.sh: no picture was taken. KWin's last words:" >&2; tail -n 5 "$T/kwin.log" >&2; exit 1; }
echo "$out"
