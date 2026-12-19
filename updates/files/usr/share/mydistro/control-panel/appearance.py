"""Light or dark, widgets and effects: the top of the Personalisation page.
/usr/libexec/mydistro/appearance and /usr/libexec/mydistro/effects do the work."""
import os
import subprocess

from gi.repository import GdkPixbuf, GLib, Gtk

from widgets import card, label, row

CONF = os.path.join(GLib.get_user_config_dir(), "mydistro")
TOOL = "/usr/libexec/mydistro/appearance"
PREVIEWS = {"light": "/usr/share/backgrounds/mydistro/zackos-light.jpg",
            "dark": "/usr/share/backgrounds/mydistro/zackos-dark.jpg"}


def current():
    try:
        with open(os.path.join(CONF, "appearance")) as file:
            return file.read().strip() or "light"
    except OSError:
        return "light"


def words(title, detail):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    box.pack_start(label(title), False, False, 0)
    box.pack_start(label(detail, "dim-label", wrap=True), False, False, 0)
    return box


def appearance_card():
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
    box.pack_start(words("Appearance", "Light or dark for windows, the top bar, the dock and the wallpaper."),
                   False, False, 0)
    choices = Gtk.Box(spacing=16)
    group = None
    for mode, title in (("light", "Light"), ("dark", "Dark")):
        button = Gtk.RadioButton(group=group, draw_indicator=False, relief=Gtk.ReliefStyle.NONE)
        group = group or button
        inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin=4)
        try:
            picture = GdkPixbuf.Pixbuf.new_from_file_at_scale(PREVIEWS[mode], 176, 110, False)
            inside.pack_start(Gtk.Image.new_from_pixbuf(picture), False, False, 0)
        except GLib.Error:
            pass
        inside.pack_start(label(title), False, False, 0)
        button.add(inside)
        button.set_active(current() == mode)
        button.connect("toggled", lambda b, m=mode: b.get_active() and subprocess.Popen([TOOL, m]))
        choices.pack_start(button, False, False, 0)
    box.pack_start(choices, False, False, 0)

    widgets = Gtk.Switch(active=not os.path.exists(os.path.join(CONF, "no-widgets")), valign=Gtk.Align.CENTER)
    widgets.connect("notify::active", lambda s, _: subprocess.Popen([TOOL, "widgets", "on" if s.get_active() else "off"]))
    box.pack_start(row(words("Desktop widgets", "Weather, clock, timer, calendar and music on the desktop."),
                       widgets), False, False, 0)

    place = Gtk.Entry(text=read_place(), placeholder_text="Found from your internet connection",
                      width_chars=26, valign=Gtk.Align.CENTER)
    place.connect("activate", place_changed)
    place.connect("focus-out-event", lambda entry, _event: place_changed(entry) and False)
    box.pack_start(row(words("Weather place", "A town or city, for the weather widget and the top bar."), place),
                   False, False, 0)

    simple = Gtk.Switch(active=os.path.exists(os.path.join(CONF, "reduce-effects")), valign=Gtk.Align.CENTER)
    simple.connect("notify::active", effects_changed)
    box.pack_start(row(words("Reduce effects", "Turns off frosted glass and rounded corners. "
                                               "Try this if the computer feels slow."), simple), False, False, 0)
    return card(box)


def read_place():
    try:
        with open(os.path.join(CONF, "weather-place")) as file:
            return file.read().strip()
    except OSError:
        return ""


def place_changed(entry):
    """Saves the place and restarts the widgets so they fetch its weather."""
    place = entry.get_text().strip()
    if place == read_place():
        return
    os.makedirs(CONF, exist_ok=True)
    with open(os.path.join(CONF, "weather-place"), "w") as file:
        file.write(place + "\n")
    cache = os.path.join(GLib.get_user_cache_dir(), "zackos", "weather.json")
    if os.path.exists(cache):
        os.remove(cache)
    if not os.path.exists(os.path.join(CONF, "no-widgets")):
        subprocess.Popen([TOOL, "widgets", "on"])


def effects_changed(switch, _property):
    marker = os.path.join(CONF, "reduce-effects")
    if switch.get_active():
        os.makedirs(CONF, exist_ok=True)
        open(marker, "w").close()
        subprocess.run(["pkill", "-u", str(os.getuid()), "-x", "picom"])
    else:
        if os.path.exists(marker):
            os.remove(marker)
        subprocess.Popen(["/usr/libexec/mydistro/effects"], start_new_session=True)
