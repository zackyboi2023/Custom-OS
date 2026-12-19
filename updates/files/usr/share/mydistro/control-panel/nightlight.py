"""The Night light switch on the Devices page. /usr/libexec/mydistro/night-light does the work."""
import os
import subprocess

from gi.repository import GLib, Gtk

from widgets import card, label, row

ON = os.path.join(GLib.get_user_config_dir(), "mydistro/night-light")


def night_light_card():
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    words.pack_start(label("Night light"), False, False, 0)
    words.pack_start(label("Warmer colours from 8pm to 7am, which are easier on your eyes at night.",
                           "dim-label", wrap=True), False, False, 0)
    switch = Gtk.Switch(active=os.path.exists(ON), valign=Gtk.Align.CENTER)
    switch.connect("notify::active", changed)
    return card(row(words, switch))


def changed(switch, _property):
    if switch.get_active():
        os.makedirs(os.path.dirname(ON), exist_ok=True)
        open(ON, "w").close()
    elif os.path.exists(ON):
        os.remove(ON)
    subprocess.Popen(["/usr/libexec/mydistro/night-light", "now"])
