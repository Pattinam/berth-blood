#!/usr/bin/env python3
"""A panel's tray without a panel, for the desktop that desktop.sh makes: it takes in the icons that programs
offer by D-Bus (StatusNotifierItem), and does what a person would do with them.

  tools/tray.py watch [PROGRAM ARGUMENTS...]   is the tray, and runs the program; it ends with the program
  tools/tray.py show                           clicks the icon
  tools/tray.py menu                           writes its tooltip and the lines of its menu
  tools/tray.py choose "Quit"                  chooses that line of its menu

  tools/desktop.sh --press 'key:ctrl-w wait:1 shot:/tmp/away.png run:"tools/tray.py show" wait:1' \\
      /tmp/back.png tools/tray.py watch ./berth-blood --demo

It refuses your own session's bus, where the panel has the tray. It needs dbus-python and PyGObject: on Debian
and Ubuntu, sudo apt install python3-dbus python3-gi
"""
import os, subprocess, sys, threading, time

import dbus, dbus.service
from dbus.mainloop.glib import DBusGMainLoop
from gi.repository import GLib

WATCHER, ITEM, MENU = "org.kde.StatusNotifierWatcher", "org.kde.StatusNotifierItem", "com.canonical.dbusmenu"
PROPERTIES = "org.freedesktop.DBus.Properties"


class Watcher(dbus.service.Object):
    items = []

    @dbus.service.method(WATCHER, in_signature="s", sender_keyword="sender")
    def RegisterStatusNotifierItem(self, service, sender=None):
        # Some send their name, some only the object's path.
        self.items.append(f"{sender if service.startswith('/') else service}")
        self.StatusNotifierItemRegistered(service)

    @dbus.service.method(WATCHER, in_signature="s")
    def RegisterStatusNotifierHost(self, service):
        pass

    @dbus.service.signal(WATCHER, signature="s")
    def StatusNotifierItemRegistered(self, service):
        pass

    @dbus.service.method(PROPERTIES, in_signature="ss", out_signature="v")
    def Get(self, _, name):
        return self.GetAll("")[name]

    @dbus.service.method(PROPERTIES, in_signature="s", out_signature="a{sv}")
    def GetAll(self, _):
        return {"RegisteredStatusNotifierItems": dbus.Array(self.items, signature="s"),
                "IsStatusNotifierHostRegistered": True, "ProtocolVersion": dbus.Int32(0)}


def watch(bus, program):
    if WATCHER in bus.list_names():
        sys.exit("tray.py: this session has a tray already")
    name = dbus.service.BusName(WATCHER, bus)
    Watcher(name, "/StatusNotifierWatcher")
    loop, code = GLib.MainLoop(), [0]

    def run():
        code[0] = subprocess.call(program)
        loop.quit()

    if program:
        threading.Thread(target=run, daemon=True).start()
    loop.run()
    sys.exit(code[0])


def item(bus):
    of = dbus.Interface(bus.get_object(WATCHER, "/StatusNotifierWatcher"), PROPERTIES)
    all = [i for i in of.Get(WATCHER, "RegisteredStatusNotifierItems") if bus.name_has_owner(i)]
    if not all:
        sys.exit("tray.py: no icon is in the tray")
    return bus.get_object(all[-1], "/StatusNotifierItem")


def lines(bus, icon):
    path = dbus.Interface(icon, PROPERTIES).Get(ITEM, "Menu")
    menu = dbus.Interface(bus.get_object(icon.bus_name, path), MENU)
    _, (_, _, all) = menu.GetLayout(0, -1, [])
    return menu, [(int(i), str(p.get("label", "---")), bool(p.get("enabled", True))) for i, p, _ in all]


def main():
    what, rest = (sys.argv[1:] or ["--help"])[0], sys.argv[2:]
    if what not in ("watch", "show", "menu", "choose"):
        sys.exit(__doc__)
    if "berth-desktop" not in os.environ.get("XDG_RUNTIME_DIR", ""):
        sys.exit("tray.py: this is not a desktop of desktop.sh")
    DBusGMainLoop(set_as_default=True)
    bus = dbus.SessionBus()
    if what == "watch":
        watch(bus, rest)
    icon = item(bus)
    if what == "show":
        dbus.Interface(icon, ITEM).Activate(0, 0)
    elif what == "menu":
        tip = dbus.Interface(icon, PROPERTIES).Get(ITEM, "ToolTip")
        print(f"{tip[2]}: {tip[3]}".replace("\n", " | "))
        for _, label, on in lines(bus, icon)[1]:
            print(f"  {label}{'' if on else '  (only said)'}")
    else:
        menu, all = lines(bus, icon)
        number = next((i for i, label, on in all if on and label == rest[0]), None)
        if number is None:
            sys.exit(f"tray.py: no line {rest[0]!r}")
        menu.Event(number, "clicked", dbus.String("", variant_level=1), dbus.UInt32(time.time()))


main()
