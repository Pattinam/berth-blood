#!/bin/bash
# A second Podman beside your own, with storage of its own, to try what starts, stops and deletes. What runs
# in it sees only the containers made here, and never yours. All of it goes away again at the end.
#
#   tools/test-podman.sh PROGRAM [ARGUMENTS...]
#   tools/test-podman.sh tools/blood-local.sh test berth.real_tests
#   tools/test-podman.sh tools/desktop.sh --socket '$BERTH_TEST_SOCKET' /tmp/berth.png ./berth-blood
#
# The program finds the socket in BERTH_TEST_SOCKET (written in single quotes it is filled in here), and can say
# "$BERTH_TEST_PODMAN ps" to look for itself. In it are:
#   orchard   compose's labels; web needs api, api needs db, and db takes a second to be healthy
#   kiln      two on a network of their own, and one that fails at once; Podman can not follow the first one's log
#   volumes   orchard_data (used), loose_data (not used, with a file in it)
#
# It needs podman and the image named below, which is copied from your own Podman, or fetched.
set -euo pipefail
image=${BERTH_TEST_IMAGE:-docker.io/library/alpine:3.25.1}
[ $# -ge 1 ] || { sed -n '2,16p' "$0" >&2; exit 2; }

T=$(mktemp -d "${XDG_CACHE_HOME:-$HOME/.cache}/berth-podman.XXXXXX")
# Paths of sockets have to be short, and Podman's working files want a folder in memory.
R=$(mktemp -d "${XDG_RUNTIME_DIR:-/tmp}/bp.XXXXXX")
mkdir "$T/root" "$T/net" "$T/volumes" "$R/run" "$R/tmp"
pod=(podman --root "$T/root" --runroot "$R/run" --tmpdir "$R/tmp" --network-config-dir "$T/net"
    --volumepath "$T/volumes" --cgroup-manager cgroupfs --events-backend file)
service= health=
cleanup() {
    # The last check is let finish: it would make the folders anew after they are gone.
    rm -f "$R/checks"
    [ -z "$health" ] || wait "$health" 2> /dev/null || true
    "${pod[@]}" rm -af -t 0 > /dev/null 2>&1 || true
    [ -z "$service" ] || { kill "$service" 2> /dev/null; wait "$service" 2> /dev/null; } || true
    # Files in it belong to the containers' users, whom only this namespace may delete for.
    podman unshare rm -rf "$T" "$R" 2> /dev/null || rm -rf "$T" "$R"
}
trap cleanup EXIT

if podman image exists "$image"; then
    podman save -q "$image" | "${pod[@]}" load -q > /dev/null
else
    "${pod[@]}" pull -q "$image" > /dev/null
fi
nap=(sh -c 'trap "exit 0" TERM; echo "$0 is ready"; while :; do sleep 0.2; done')
label=(--label com.docker.compose.project=orchard --label com.docker.compose.project.working_dir="$HOME/orchard")
{
    "${pod[@]}" network create orchard
    "${pod[@]}" network create kiln
    "${pod[@]}" volume create loose_data
    "${pod[@]}" create --log-driver k8s-file --name orchard-db "${label[@]}" --label com.docker.compose.service=db --network orchard \
        -v orchard_data:/data -e DB_PASSWORD=not-a-real-one -e DB_NAME=orchard \
        --health-cmd 'test -e /tmp/ready' --health-interval disable --health-start-period 20s \
        "$image" sh -c 'trap "exit 0" TERM; sleep 1; touch /tmp/ready; echo db is ready; while :; do sleep 0.2; done'
    "${pod[@]}" create --log-driver k8s-file --name orchard-api "${label[@]}" --label com.docker.compose.service=api --network orchard \
        --requires orchard-db "$image" "${nap[@]}" api
    "${pod[@]}" create --log-driver k8s-file --name orchard-web "${label[@]}" --label com.docker.compose.service=web --network orchard \
        --requires orchard-api "$image" "${nap[@]}" web
    # The one whose log Podman can not follow: journald, while the events go to a file.
    "${pod[@]}" run -d --log-driver journald --name kiln --network kiln "$image" "${nap[@]}" kiln
    "${pod[@]}" run -d --log-driver k8s-file --name kiln-fan --network kiln "$image" "${nap[@]}" fan
    "${pod[@]}" create --log-driver k8s-file --name kiln-broken --network kiln "$image" sh -c 'echo "error: no clay" >&2; exit 3'
    "${pod[@]}" run --rm -v loose_data:/d "$image" sh -c 'echo hello > /d/letter'
} > "$T/made.log" 2>&1 || { cat "$T/made.log" >&2; exit 1; }

export BERTH_TEST_SOCKET="$R/podman.sock" BERTH_TEST_PODMAN="${pod[*]}"
"${pod[@]}" system service --time 0 "unix://$BERTH_TEST_SOCKET" > "$T/service.log" 2>&1 &
service=$!
for _ in $(seq 100); do [ -S "$BERTH_TEST_SOCKET" ] && break; sleep 0.05; done
[ -S "$BERTH_TEST_SOCKET" ] || { cat "$T/service.log" >&2; exit 1; }
# Podman's timers for health checks know only the usual storage, so they are run from here. The timers
# are not made at all: with this interval none is.
touch "$R/checks"
while sleep 0.5 && [ -e "$R/checks" ]; do "${pod[@]}" healthcheck run orchard-db || true; done > /dev/null 2>&1 &
health=$!
"${@//'$BERTH_TEST_SOCKET'/$BERTH_TEST_SOCKET}"
