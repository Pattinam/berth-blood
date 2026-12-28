#!/bin/bash
# What berth costs while nobody touches it: the time to its first picture, processor and memory.
#
#   tools/measure.sh [options of desktop.sh] -- PROGRAM [ARGUMENTS...]
#   tools/measure.sh --podman -- ./berth-blood
#
# It runs in a private desktop (see desktop.sh), settles for 6 seconds, and is watched for 20. Close what keeps
# the computer busy first, and measure a release build. BERTH_WATCH=60 watches for longer.
set -euo pipefail
here=$(dirname "$(realpath "$0")")
options=()
while [ $# -gt 0 ] && [ "$1" != -- ]; do options+=("$1"); shift; done
[ $# -ge 2 ] || { sed -n '2,8p' "$0" >&2; exit 2; }
shift
program=$(realpath "$(command -v "$1")"); shift
watch=${BERTH_WATCH:-20}
T=$(mktemp -d "${TMPDIR:-/tmp}/berth-measure.XXXXXX")
trap 'rm -rf "$T"' EXIT
cat > "$T/watched" <<'W'
#!/bin/bash
# The watcher looks at this process, which becomes the program.
watch=$1; shift
(
    spent() { sed 's/.*) //' "/proc/$$/stat" | awk '{print $12 + $13}'; }
    sleep 6; a=$(spent); sleep "$watch"; b=$(spent)
    awk -v t=$((b - a)) -v hz="$(getconf CLK_TCK)" -v s="$watch" \
        'BEGIN { printf "processor while idle: %.2f%% of one\n", t / hz / s * 100 }'
    awk '/^(VmRSS|RssAnon)/ { printf "memory, %s %.0f MB\n", $1, $2 / 1024 }' "/proc/$$/status"
) &
exec "$@"
W
chmod +x "$T/watched"
"$here/desktop.sh" "${options[@]}" --env BERTH_TIMES=1 --wait $((watch + 7)) "$T/last.png" "$T/watched" "$watch" "$program" "$@" > /dev/null
cat "$T/last.png.log"
