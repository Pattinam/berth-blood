# Working on Berth in Blood

What Berth does is decided in [Berth](https://github.com/pattinam/berth) and its `DESIGN.md`; this version follows it.
A change to how it behaves belongs there first. Here belong faults of this version, and what Blood can do better.

## Where things are
The code is in `src/`, the tests of `x.blood` beside it in `x_tests.blood`.
- `main.blood` opens the window; `app.blood` holds what Berth knows and what every key does (`App.on`).
- `outside.blood` alone talks to the world, between two pictures: sockets, SSH, shells, files. `App` only asks.
- `feed.blood` reads a computer's Podman, `act.blood` starts and stops, `quadlet.blood` knows units of systemd.
- `writing.blood` is our own text box, of one line or many. `form.blood` puts several on a sheet: `run_sheet.blood`
  and `build_sheet.blood` hold those to run and to build, `run_image.blood` and `build_image.blood` what they mean.
- `logs.blood` says where the logs are, how high they are and what of them is seen, `strip.blood` how the left panes
  fold and when a button says what it does. `lines.blood` and `strips.blood` draw these.
- `frame.blood` is the window's own frame, and `frame.c` its way to `tools/ui/berth_frame.c`, which
  `tools/blood-local.sh` puts into its copy of Blood's `ui` with `tools/ui/ui-frame.patch`. When a new Blood no longer
  fits, the script says so: make the patch anew.
- `view.blood`, `page.blood`, `opened.blood`, `disk.blood`, `sheet.blood`, `sheets.blood` draw the rest. `theme.blood`
  has the colours.
- `demo.blood` invents two computers, for `--demo`, the tests and the pictures.

## Before a change is sent
- `tools/blood-local.sh build` says in seconds what the compiler refuses; the tests take minutes to compile.
- `tools/blood-local.sh` builds, tests and measures with wgpu-native in your home folder, without `sudo`.
  Name the tests you want (`test berth.app_tests berth.act_tests`): all of the workspace at once needs over 8 GB.
- Lines are at most 100 letters wide, as in Blood's own source. Blood has no formatter yet: `tools/fold-lines.py` folds
  those that are wider and leaves the others alone, `--check` only names the files.
- `check` finds one fault that is not ours, in Blood's own `guide_tests.blood`.
- Actions are tried only on containers that nobody needs:
  `tools/test-podman.sh tools/blood-local.sh test berth.real_tests berth.real_build_tests` makes a throwaway Podman,
  `tools/test-computer.sh tools/blood-local.sh test berth.quadlet_tests berth.real_build_tests` a throwaway computer
  with systemd and SSH.
- `tools/desktop.sh` runs Berth in a desktop that nobody sees, presses keys in it and takes pictures.
- `tools/blood-local.sh shots` makes a program that opens the demo with one thing open. Such pictures stay out of Git:
  it holds only the two of the README, which `tools/pictures.py` makes when they are out of date.
- `tools/icons-to-blood.py` turns `assets/icons` into strokes.
- No real project, computer or person in code, tests, pictures or commits.
- Code taken from elsewhere is named at the top of its file and in `NOTICE`, and its license has to fit Apache 2.0.
  So nothing of BoltTorrent after 2.4.1, for it is under the GPL since then.

End commits with `Signed-off-by:` (`git commit -s`): it says that you may give the change away under Apache 2.0
([DCO](https://developercertificate.org)).
