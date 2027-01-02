# Berth in Blood: design

How Berth looks and behaves is in [Berth's DESIGN.md](https://github.com/pattinam/berth/blob/main/DESIGN.md), and holds here
too. This file has only what is about Blood. **(owner)** marks a decision by the owner.

- Berth goes on in Rust, and this version does what it does. (owner)
- It keeps its own copies of fonts, icons and test tools, so that it can be built alone. (owner)
- The code is in `src/`. (owner)
- Its program, menu entry and tray icon are called `berth-blood`, so that both can be installed. (owner) The settings
  are one file for both.

## The same in Blood and in Rust, 28 December 2026
Measured on one laptop, one after the other, with `tools/measure.sh` and the real containers. Blood is 0.0.25.

| | Blood (`ui`) | Rust (GPUI) |
|---|---|---|
| First picture | 0.10 s | 0.12 s |
| Processor while idle | 0.95% of one | 0.4% of one |
| Memory (its own part) | 114 MB (28) | 132 MB (36) |
| Slowest answer to a key | 18 ms | 9 ms |
| Program | 3.6 MB, and 9.3 MB of wgpu-native | 43 MB |
| Lines, with tests and icons, before Blood's were folded at 100 letters | 10,800 | 12,100 |

The answer to a key is from the usage page, after the same dozen keys in the demo. It and the first picture are not
timed at quite the same moment in the two. In the tray the Blood version used 0.05% of a processor. For the first
screen alone, a build from nothing took 33 s in Blood and 3 min 53 s in Rust; after a change, 31 s and 42 s.

What the Blood version cannot do, because `ui` cannot on Linux yet:
- no frame of our own: the desktop draws a title bar above ours. `tools/blood-local.sh` changes that in its copy
  (`tools/ui/`): there our bar moves the window and has its three buttons, and the edges resize it. What is missing
  beside Rust is the shadow. Without the script, or if Blood has changed too much for it, the desktop's frame is back;
- it does not hear of two fingers that move sideways, and names its window after the title, by which the desktop finds
  no icon. The same script changes both;
- it does not hear that the desktop has minimized it, so it goes into the tray only when it is closed, or by its own
  button;
- it cannot bring its window to the front: it closes it and opens it anew, and the desktop puts that in front;
- `ui` keeps Ctrl Q and only says that the window was closed: `tools/blood-local.sh` changes that in its copy, and
  without the script Ctrl Q leads into the tray;
- no screen readers;
- logs move sideways by whole letters (Shift H and L, or Shift and the wheel);
- boxes that are starting are pale, not striped;
- the usage page names the graphics card's driver, not the card;
- long settings pages scroll by the wheel, not by Page Down.

Worth knowing in Blood:
- `on_input` belongs after the part it listens to. Inside, it does nothing, and nobody says so.
- A text box is focused by the names of all it lies in (`LOG_BOX` in `app.blood`).
- Child processes and sockets have to be ended by whoever began them: so `App` only asks, and `outside.blood` does.
- A text box holds one line, and tells nobody where its cursor is. The editor of units and the fields of the sheets
  are therefore our own (`Text` in `writing.blood`): a text with a cursor, and all keys through `on_input`.
- `priv` hides a method from the other files of its own namespace too, though not a function.
- A row squeezes its parts until all of them fit, a text down to nothing. What may be too much for it has to be counted
  first, as the names over the logs are.
- `v.last_id()` is the last part inside once a row is closed. Its own is `v.scope_id().child(key)`.
- A row paints rectangles only before its first part; later ones are left out without a word.
- What is wholly unseen cannot have the cursor. A card that fades in begins at 2%, or its text box stays without.
- A socket that has ended is always ready: whoever still waits for it goes round and round (`Wire.waits`).
- Without a window `ui` looks 250 times a second, so Berth then waits by itself (`berth.home.wait`).
- There is no package for D-Bus. `bus.blood` holds as much of it as the tray needs.
- `ui` needs wgpu-native in `/usr/local`, or `tools/blood-local.sh`.
