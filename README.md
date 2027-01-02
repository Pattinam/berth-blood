# Berth in Blood

The desktop app [Berth](https://github.com/pattinam/berth) for Podman containers, grouped by project, written in
[Blood](https://blood-lang.org). It does what Berth in Rust does, and the two can run side by side: they share their
settings, and each has an icon of its own in the tray.

![Berth with three projects: each is a stack of boxes, one box for every 32 MB of memory](design/projects.png)

Berth goes on in Rust. This version is there to see how far Blood and its `ui` package go for a whole app: live
containers, logs, graphs, an editor, other computers through SSH, a tray icon. `DESIGN.md` compares the two, and says
what `ui` cannot do on Linux yet.

## Try it

It needs Linux with Wayland, Blood 0.0.30, Clang, and [wgpu-native](https://github.com/gfx-rs/wgpu-native) v29
unpacked in `~/.local/wgpu-native`:

    git clone https://github.com/pattinam/berth-blood && cd berth-blood
    tools/blood-local.sh build
    ./berth-blood --demo     # two invented computers: try everything, nothing is real
    ./berth-blood            # your own containers

`tools/install.sh` puts it into `~/.local` and your menu, which also gives the window its icon in the taskbar;
`tools/install.sh --remove` takes it away again. Such a build is for the computer it was made on.

Podman's socket has to be on, here and on every other computer: `systemctl --user enable --now podman.socket`

What it does, its keys and its settings are in [Berth's README](https://github.com/pattinam/berth#readme).

![One container open: its figures, a graph and its logs](design/container.png)

## The rest

`CONTRIBUTING.md` says how to work on it, `src/` holds the code and its tests, `tools/` the scripts.

Copyright 2026-2027 Arun Chandrasekaran. Apache 2.0, see [LICENSE](LICENSE). Parts of the window come from
[BoltTorrent](https://github.com/Piwqust/BoltTorrent/tree/v2.4.1) 2.4.1 by Piwqust; [NOTICE](NOTICE) names everyone's work.
