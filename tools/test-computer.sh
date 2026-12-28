#!/bin/bash
# Another computer to try berth with, that is only a container: systemd, SSH, and a Podman of its own whose
# containers belong to systemd (Quadlet). Nothing in it reaches your Podman, your systemd or your SSH settings.
# It goes away again at the end; what stays is its image, in ~/.cache/berth-computer.
#
#   tools/test-computer.sh PROGRAM [ARGUMENTS...]
#   tools/test-computer.sh ssh attic systemctl --user status web
#   tools/test-computer.sh tools/blood-local.sh test berth.quadlet_tests
#   tools/test-computer.sh tools/desktop.sh --computer attic /tmp/berth.png ./berth-blood
#
# While the program runs, `ssh attic` reaches that computer, for it alone: an `ssh` of ours is first in PATH.
# BERTH_TEST_COMPUTER holds the name. In its ~/.config/containers/systemd are:
#   web       of shop: runs, needs db, starts again always, and has something secret in its Environment
#   db        of shop, with a volume
#   lamp      fails each time: it has no such image
#
# It needs podman, and once the internet. The program inside is Fedora's, with its Podman and Quadlet.
set -euo pipefail
[ $# -ge 1 ] || { sed -n '2,19p' "$0" >&2; exit 2; }
image=${BERTH_TEST_IMAGE:-docker.io/library/alpine:3.25.1}
base=${BERTH_TEST_BASE:-quay.io/fedora/fedora:43}
C=${XDG_CACHE_HOME:-$HOME/.cache}/berth-computer
mkdir -p "$C/root"
# Podman wants its working folders to be the same each time, so there is one such computer at a time.
T=${XDG_RUNTIME_DIR:-/tmp}/berth-computer
exec 9> "$C/lock"
flock -w 300 9 || { echo "test-computer.sh: another one is still running" >&2; exit 1; }
podman unshare rm -rf "$T"
mkdir -p -m 700 "$T/run" "$T/tmp" "$T/bin"
pod=(podman --root "$C/root" --runroot "$T/run" --tmpdir "$T/tmp" --cgroup-manager cgroupfs --events-backend file)
id=
cleanup() {
    [ -z "$id" ] || "${pod[@]}" rm -f -t 0 -v "$id" > /dev/null 2>&1 || true
    podman unshare rm -rf "$T" 2> /dev/null || rm -rf "$T"
}
trap cleanup EXIT

if ! "${pod[@]}" image exists localhost/berth-computer; then
    echo "test-computer.sh: making its image, once" >&2
    "${pod[@]}" build -q -t localhost/berth-computer - > /dev/null 9>&- <<F
FROM $base
RUN dnf -y -q install systemd podman openssh-server openssh-clients procps-ng findutils && dnf clean all \\
 && chmod u+s /usr/bin/newuidmap /usr/bin/newgidmap && systemctl enable sshd && ssh-keygen -A && useradd -m keeper && mkdir -p /var/lib/systemd/linger \\
 && touch /var/lib/systemd/linger/keeper && printf 'keeper:10000:50000\n' | tee /etc/subuid > /etc/subgid
CMD ["/sbin/init"]
F
fi

ssh-keygen -q -t ed25519 -N '' -f "$T/key"
id=$("${pod[@]}" run -d --privileged --systemd=always --hostname attic -p 127.0.0.1::22 localhost/berth-computer 9>&-)
port=$("${pod[@]}" port "$id" 22 | head -1 | sed 's/.*://')
as() { "${pod[@]}" exec -i -u keeper -w /home/keeper -e XDG_RUNTIME_DIR=/run/user/1000 "$id" "$@"; }
for _ in $(seq 100); do as systemctl --user is-active -q default.target 2> /dev/null && break; sleep 0.2; done
as sh -c 'umask 077; mkdir -p .ssh; cat > .ssh/authorized_keys' < "$T/key.pub"
podman image exists "$image" || podman pull -q "$image" > /dev/null
podman save -q "$image" | as podman load -q > /dev/null

as sh -s <<F
mkdir -p .config/containers/systemd/shop; cd .config/containers/systemd
printf '[Network]\n' > shop/shop.network
printf '[Volume]\nVolumeName=shop-data\n' > shop/shop-data.volume
cat > shop/db.container <<'U'
[Unit]
Description=What the shop has

[Container]
Image=$image
ContainerName=shop-db
Exec=sh -c 'echo db is ready; trap "exit 0" TERM; while :; do sleep 0.2; done'
Network=shop.network
Volume=shop-data.volume:/data
U
cat > shop/web.container <<'U'
[Unit]
Description=The page of the shop
Requires=db.service
After=db.service

[Container]
Image=$image
ContainerName=shop-web
Environment=COLOUR=green
Environment=API_TOKEN=not-for-every-eye
Exec=sh -c 'echo web is ready; trap "exit 0" TERM; while :; do sleep 0.2; done'
Network=shop.network

[Service]
Restart=always

[Install]
WantedBy=default.target
U
cat > lamp.container <<'U'
[Container]
Image=localhost/no-such-lamp:1
Pull=never
U
systemctl --user daemon-reload
systemctl --user enable -q --now podman.socket
systemctl --user start web.service
F

cat > "$T/config" <<F
Host attic
    HostName 127.0.0.1
    Port $port
    User keeper
    IdentityFile $T/key
    IdentitiesOnly yes
    UserKnownHostsFile $T/known
    StrictHostKeyChecking accept-new
    LogLevel ERROR
F
printf '#!/bin/sh\nexec %s -F %s "$@"\n' "$(command -v ssh)" "$T/config" > "$T/bin/ssh"
chmod +x "$T/bin/ssh"
export PATH=$T/bin:$PATH BERTH_TEST_COMPUTER=attic
"$@" 9>&-
