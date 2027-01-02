#!/bin/bash
# Puts berth-blood among your programs, in your own folders and without sudo; or takes it away again. The desktop
# also needs this to know its icon, for it finds that by the menu entry.
#
#   tools/install.sh            builds it, and installs to ~/.local
#   tools/install.sh --remove   takes away what the first one put there; settings stay
#
# PREFIX=/usr/local tools/install.sh installs elsewhere. The Rust version may be installed beside it.
set -euo pipefail
here=$(dirname "$(dirname "$(realpath "$0")")")
prefix=${PREFIX:-$HOME/.local}
bin=$prefix/bin/berth-blood
entry=$prefix/share/applications/berth-blood.desktop
icon=$prefix/share/icons/hicolor/scalable/apps/berth-blood.svg
# Where src/main.blood looks for them.
share=$prefix/share/berth-blood

case ${1-} in
    "") ;;
    --remove)
        rm -fv -- "${bin:?}" "${entry:?}" "${icon:?}"
        rm -rfv -- "${share:?}/fonts"
        [ ! -d "$share" ] || rmdir --ignore-fail-on-non-empty -- "$share"
        exit ;;
    *) sed -n '2,/^set /{/^#/p}' "$0"; exit 2 ;;
esac

"$here/tools/blood-local.sh" build
install -Dm755 "$here/berth-blood" "$bin"
install -Dm644 -t "$share/fonts" "$here"/assets/fonts/*
install -Dm644 "$here/assets/desktop/berth-blood.svg" "$icon"
# With its whole path, for a menu may not look into ~/.local/bin.
install -d "$(dirname "$entry")"
sed "s|^Exec=berth-blood$|Exec=\"$bin\"|" "$here/assets/desktop/berth-blood.desktop" > "$entry"
echo "Berth (Blood) is in $bin, and in your menu."
case :$PATH: in *":$prefix/bin:"*) ;; *) echo "$prefix/bin is not in your PATH, so a terminal does not find it by name." ;; esac
