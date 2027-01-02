#!/bin/bash
# Builds, checks or tests the Blood version of berth with wgpu-native in your home folder, without sudo.
#
#   tools/blood-local.sh build             # makes berth-blood
#   tools/blood-local.sh bench             # how long a picture takes to lay out
#   tools/blood-local.sh shots             # makes berth-shots: the demo with one thing open, for pictures
#   tools/blood-local.sh test | check | …  # any command of `blood`, with its options
#
# wgpu-native draws Blood's windows. If it is installed in /usr/local you don't need this script: run
# `blood build` here. Blood lets a package that it downloads read headers from system folders only, so with
# the library elsewhere the packages have to be your own: this script puts a clone of Blood, at the release your
# compiler has, and berth into one workspace, and names the library to Clang the way Blood's guide says
# (pkg/ui/README.md, "install wgpu-native outside the system search paths").
#
#   WGPU_NATIVE   the unpacked release v29 of https://github.com/gfx-rs/wgpu-native (~/.local/wgpu-native)
#   BERTH_BLOOD   where the workspace is kept (~/.cache/berth-blood)
#
# The program finds the library where it lay when it was built: such a build is for this computer only.
set -euo pipefail
here=$(dirname "$(dirname "$(realpath "$0")")")
wgpu=${WGPU_NATIVE:-$HOME/.local/wgpu-native}
work=${BERTH_BLOOD:-$HOME/.cache/berth-blood}
blood=$(command -v blood || echo "$HOME/.local/blood/blood")
[ $# -ge 1 ] || { sed -n '2,19p' "$0" >&2; exit 2; }
[ -x "$blood" ] || { echo "blood-local.sh: blood is not installed: https://blood-lang.org" >&2; exit 2; }
for need in include/webgpu/webgpu.h lib/libwgpu_native.so; do
    [ -e "$wgpu/$need" ] || { echo "blood-local.sh: there is no $wgpu/$need (see the top of this file)" >&2; exit 2; }
done

version=$("$blood" --version | awk '{print $2}')
source=$work/blood-$version
if [ ! -d "$source" ]; then
    mkdir -p "$work"
    rm -rf "$source.part"
    git -c advice.detachedHead=false clone -q --depth 1 --branch "v$version" \
        https://github.com/anomalyco/blood "$source.part"
    mv "$source.part" "$source"
fi

space=$work/space
mkdir -p "$space/berth"
rsync -a --delete "$source/pkg/" "$space/pkg/"
rsync -a --delete --delete-excluded --include "/package.blood" --include "/src/" --include "/src/*.blood" --include "/src/frame.c" --exclude "*" "$here/" "$space/berth/"
# In a workspace a package is found by its name, and needs no leave to call back.
sed -i 's/, source: \.Blood//; s/, allow_callbacks: \[[^]]*\]//' "$space/berth/package.blood"
printf 'Workspace { members: ["berth", "pkg/**"] }\n' > "$space/workspace.blood"
# On Linux `ui` 0.0.25 keeps Ctrl Q for itself and tells the program only that its window was closed, which for
# berth means the tray. In this copy the key goes to the program, like every other.
keys=$space/pkg/ui/linux/shell_linux.c
taken='if (primary \&\& (mods \& MOD_SUPER) == 0 \&\& (sym == XKB_KEY_q || sym == XKB_KEY_Q)) {'
sed -i "s/$taken/if (false) { \/\/ berth: the program's own key/" "$keys"
grep -q "berth: the program's own key" "$keys" || {
    echo "blood-local.sh: Blood $version treats Ctrl Q in another way: look at $keys, and change this script" >&2; exit 2; }
# And the desktop draws no frame around the window: berth has its own (see tools/ui/berth_frame.c). If `ui` has changed
# too much for that, the desktop draws one as before, and berth shows no buttons for the window. The same patch lets two
# fingers scroll sideways, and gives the window the name of its menu entry, by which the desktop finds its icon.
if patch -s -f --dry-run -d "$space/pkg/ui" -p1 < "$here/tools/ui/ui-frame.patch" > /dev/null; then
    patch -s -f -d "$space/pkg/ui" -p1 < "$here/tools/ui/ui-frame.patch"
    cp "$here/tools/ui/berth_frame.c" "$space/pkg/ui/linux/"
else
    echo "blood-local.sh: tools/ui/ui-frame.patch does not fit Blood $version: the desktop will draw the window's frame, nothing scrolls sideways, and the taskbar may show no icon" >&2
fi
# No ending: Blood knows Clang by the name.
cat > "$work/wgpu-clang" <<W
#!/bin/sh
exec clang -DUI_LINUX_HAS_WGPU=1 -I"$wgpu/include" -L"$wgpu/lib" -Wl,-rpath,"$wgpu/lib" "\$@"
W
chmod +x "$work/wgpu-clang"

command=$1; shift
cd "$space"
export BLOOD_CC=$work/wgpu-clang
case $command in
    build) exec "$blood" build berth.main -o "$here/berth-blood" "$@" ;;
    shots) exec "$blood" build berth.shots.main -o "$here/berth-shots" "$@" ;;
    bench) "$blood" build berth.bench.main -o "$work/bench" > /dev/null && exec "$work/bench" ;;
    *) exec "$blood" "$command" "$@" ;;
esac
