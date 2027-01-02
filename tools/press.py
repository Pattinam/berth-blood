#!/usr/bin/env python3
"""Presses keys and moves the mouse in the desktop that desktop.sh makes, as a person would.

  tools/press.py STEP...

  key:j  key:ctrl-p  key:alt-f4  one key, with its modifiers
  type:text                      each letter of a text
  at:X,Y                         the pointer goes there (in points)
  click  double                  the left button
  drag:X,Y                       pressed where the pointer is, let go there
  scroll:N                       N points down (up, if less than 0)
  aside:N                        N points to the right (left, if less than 0)
                                 (GPUI ignores it: KWin does not say from which device it comes)
  wait:SECONDS
  shot:FILE.png                  a picture of the screen
  run:COMMAND                    a command of the shell, within that desktop

It speaks to KWin directly, by its protocol for test programs (org_kde_kwin_fake_input), which KWin offers
only when it runs with KWIN_WAYLAND_NO_PERMISSION_CHECKS=1: desktop.sh does that. It needs no library.
It refuses any screen but one of desktop.sh, so that nothing is ever pressed in your own session.
"""
import os, socket, struct, subprocess, sys, time

CODES = {c: 2 + i for i, c in enumerate("1234567890-=")}
CODES |= {c: 16 + i for i, c in enumerate("qwertyuiop[]")}
CODES |= {c: 30 + i for i, c in enumerate("asdfghjkl;'`")}
CODES |= {c: 44 + i for i, c in enumerate("zxcvbnm,./")}
CODES |= {"escape": 1, "backspace": 14, "tab": 15, "enter": 28, "ctrl": 29, "shift": 42, "\\": 43, "alt": 56, "space": 57,
          "home": 102, "up": 103, "pageup": 104, "left": 105, "right": 106, "end": 107, "down": 108, "pagedown": 109,
          "delete": 111, " ": 57}
CODES |= {f"f{i + 1}": 59 + i for i in range(10)} | {"f11": 87, "f12": 88}
SHIFTED = dict(zip('!@#$%^&*()_+{}:"~|<>?', "1234567890-=[];'`\\,./"))


class Desk:
    def __init__(self):
        name = os.environ.get("WAYLAND_DISPLAY", "")
        if "berth-desktop-" not in name:
            sys.exit("press.py: this is not a desktop of desktop.sh")
        self.wire = socket.socket(socket.AF_UNIX)
        self.wire.connect(os.path.join(os.environ["XDG_RUNTIME_DIR"], name))
        self.say(1, 1, struct.pack("=I", 2))  # wl_display.get_registry -> 2
        self.say(1, 0, struct.pack("=I", 3))  # wl_display.sync -> 3
        found = None
        while (event := self.hear())[0] != 3:
            who, what, body = event
            if (who, what) == (2, 0):  # wl_registry.global
                number, size = struct.unpack_from("=II", body)
                if body[8:8 + size - 1] == b"org_kde_kwin_fake_input":
                    found = number, struct.unpack_from("=I", body, 8 + (size + 3 & ~3))[0]
        if not found:
            sys.exit("press.py: KWin does not offer its fake input (KWIN_WAYLAND_NO_PERMISSION_CHECKS)")
        self.say(2, 0, struct.pack("=I", found[0]) + self.text("org_kde_kwin_fake_input")
                 + struct.pack("=II", min(found[1], 4), 4))
        self.say(4, 0, self.text("berth") + self.text("a test"))
        # KWin tells programs of the keyboard only when the first key comes, and that one they miss.
        self.fake(10, CODES["shift"], 1)
        self.fake(10, CODES["shift"], 0)
        time.sleep(0.3)

    @staticmethod
    def text(s):
        b = s.encode() + b"\0"
        return struct.pack("=I", len(b)) + b + b"\0" * (-len(b) % 4)

    def say(self, who, what, body=b""):
        self.wire.sendall(struct.pack("=II", who, (8 + len(body)) << 16 | what) + body)

    def hear(self):
        def take(n):
            b = b""
            while len(b) < n:
                more = self.wire.recv(n - len(b))
                if not more:
                    sys.exit("press.py: KWin hung up")
                b += more
            return b
        who, rest = struct.unpack("=II", take(8))
        return who, rest & 0xFFFF, take((rest >> 16) - 8)

    def fake(self, what, *numbers):
        self.say(4, what, struct.pack(f"={len(numbers)}i", *numbers))
        time.sleep(0.012)

    def key(self, chord):
        *mods, key = [chord] if len(chord) == 1 else chord[:-2].split("-") + ["-"] if chord.endswith("--") else chord.split("-")
        if key in SHIFTED or len(key) == 1 and key.isupper():
            mods, key = mods + ["shift"], SHIFTED.get(key, key.lower())
        codes = [CODES[k] for k in mods + [key]]
        for c in codes:
            self.fake(10, c, 1)
        for c in reversed(codes):
            self.fake(10, c, 0)

    def at(self, x, y):
        self.x, self.y = x, y
        self.fake(9, round(x * 256), round(y * 256))

    def step(self, step):
        what, _, of = step.partition(":")
        if what == "key":
            self.key(of)
        elif what == "type":
            for c in of:
                self.key(c)
        elif what == "at":
            self.at(*map(float, of.split(",")))
        elif what in ("click", "double"):
            for _ in range(1 if what == "click" else 2):
                self.fake(2, 0x110, 1)
                self.fake(2, 0x110, 0)
        elif what == "drag":
            x, y, (u, v) = self.x, self.y, map(float, of.split(","))
            self.fake(2, 0x110, 1)
            for i in range(1, 13):
                self.at(x + (u - x) * i / 12, y + (v - y) * i / 12)
            self.fake(2, 0x110, 0)
        elif what == "scroll":
            self.fake(3, 0, round(float(of) * 256))
        elif what == "aside":
            self.fake(3, 1, round(float(of) * 256))
        elif what == "wait":
            time.sleep(float(of))
        elif what == "run":
            subprocess.run(of, shell=True, timeout=60)
        elif what == "shot":
            subprocess.run(["timeout", "10", "spectacle", "-b", "-n", "-f", "-o", os.path.abspath(of)],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            sys.exit(f"press.py: what is {step}?")


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help"):
        sys.exit(__doc__)
    desk = Desk()
    for s in sys.argv[1:]:
        desk.step(s)
