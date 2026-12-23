"""Light or dark, widgets and effects: the top of the Personalisation page.
/usr/libexec/mydistro/appearance and /usr/libexec/mydistro/effects do the work."""
import os
import subprocess
import threading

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
    choose = Gtk.Button(label="Choose widgets…", valign=Gtk.Align.CENTER)
    choose.connect("clicked", lambda b: b.get_toplevel().open("widgets"))
    box.pack_start(row(words("Desktop widgets", "Glass cards on the desktop: up to 7, from weather to news."),
                       choose, widgets), False, False, 0)

    place = Gtk.Entry(text=read_place(), placeholder_text="Found from your internet connection",
                      width_chars=26, valign=Gtk.Align.CENTER)
    place.connect("activate", place_changed)
    place.connect("focus-out-event", lambda entry, _event: place_changed(entry) and False)
    box.pack_start(row(words("Weather place", "A town or city, for the weather widget and the top bar."), place),
                   False, False, 0)

    # The login screen (these change it for everyone, so they ask for the password)
    zack_login = Gtk.Switch(active=not os.path.exists(CLASSIC_LOGIN), valign=Gtk.Align.CENTER)
    zack_login.connect("state-set", lambda s, on: login_setting(s, "style", "zackos" if on else "classic",
                                                                 lambda: not os.path.exists(CLASSIC_LOGIN)))
    box.pack_start(row(words("Zack OS login screen", "The time and a welcome, then your picture and password. "
                                                     "Off: the classic login screen."), zack_login),
                   False, False, 0)
    sound = Gtk.Switch(active=not os.path.exists(SOUND_OFF), valign=Gtk.Align.CENTER)
    sound.connect("state-set", lambda s, on: login_setting(s, "sound", "on" if on else "off",
                                                            lambda: not os.path.exists(SOUND_OFF)))
    box.pack_start(row(words("Startup sound", "Plays once when the login screen first appears after "
                                              "switching on."), sound), False, False, 0)

    moving = Gtk.Switch(active=not os.path.exists(os.path.join(CONF, "no-animations")), valign=Gtk.Align.CENTER)
    moving.connect("notify::active", animations_changed)
    animations = row(words("Animations", "Windows spring open, pour into the dock when minimised and "
                                         "shrink away when closed, like a Mac."), moving)
    box.pack_start(animations, False, False, 0)
    simple = Gtk.Switch(active=os.path.exists(os.path.join(CONF, "reduce-effects")), valign=Gtk.Align.CENTER)
    simple.connect("notify::active", effects_changed, animations)
    animations.set_sensitive(not simple.get_active())     # they need the effects on
    box.pack_start(row(words("Reduce effects", "Turns off frosted glass and animations. "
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


CLASSIC_LOGIN = "/etc/lightdm/lightdm.conf.d/61-mydistro-classic.conf"
SOUND_OFF = "/etc/mydistro/login-sound-off"


def login_setting(switch, what, value, is_on):
    """Runs the login-screen helper as administrator, then shows how things really are
    (if the password is cancelled, the switch goes back)."""
    if getattr(switch, "settling", False):     # our own update below, not a click
        return False
    switch.set_sensitive(False)

    def work():
        subprocess.run(["pkexec", "/usr/libexec/mydistro/login-screen", what, value], capture_output=True)
        GLib.idle_add(done)

    def done():
        switch.settling = True
        switch.set_active(is_on())
        switch.set_state(is_on())
        switch.settling = False
        switch.set_sensitive(True)
    threading.Thread(target=work, daemon=True).start()
    return True


def animations_changed(switch, _property):
    """Saves the choice and has the window manager (KWin) apply it straight away."""
    marker = os.path.join(CONF, "no-animations")
    if switch.get_active():
        if os.path.exists(marker):
            os.remove(marker)
    else:
        os.makedirs(CONF, exist_ok=True)
        open(marker, "w").close()
    subprocess.Popen(["/usr/libexec/mydistro/effects", "reload"])


def effects_changed(switch, _property, animations=None):
    if animations is not None:
        animations.set_sensitive(not switch.get_active())
    marker = os.path.join(CONF, "reduce-effects")
    if switch.get_active():
        os.makedirs(CONF, exist_ok=True)
        open(marker, "w").close()
    elif os.path.exists(marker):
        os.remove(marker)
    subprocess.Popen(["/usr/libexec/mydistro/effects", "reload"])
