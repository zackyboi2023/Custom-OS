"""The switch on the Apps page for putting new apps on the desktop.

The work is done by /usr/libexec/mydistro/desktop-shortcuts, which looks for this file.
"""
import os

from gi.repository import GLib, Gtk

from widgets import card, label, row

TURNED_OFF = os.path.join(GLib.get_home_dir(), ".config/mydistro/no-desktop-shortcuts")


def shortcuts_card():
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    words.pack_start(label("Put new apps on the desktop"), False, False, 0)
    words.pack_start(label("Apps you install get a desktop icon. Removing the app removes the icon.",
                           "dim-label", wrap=True), False, False, 0)
    switch = Gtk.Switch(active=not os.path.exists(TURNED_OFF), valign=Gtk.Align.CENTER)
    switch.connect("notify::active", changed)
    return card(row(words, switch))


def changed(switch, _property):
    if switch.get_active():
        if os.path.exists(TURNED_OFF):
            os.remove(TURNED_OFF)
    else:
        os.makedirs(os.path.dirname(TURNED_OFF), exist_ok=True)
        open(TURNED_OFF, "w").close()
