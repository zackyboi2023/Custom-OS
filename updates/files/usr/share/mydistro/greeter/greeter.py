#!/usr/bin/python3
"""The Zack OS login screen (a LightDM greeter).

Two steps, like a Mac:
  1. The time, the date and "Welcome" in a different language every few seconds.
     Press any key or click to go on.
  2. Your picture and name, a password box, and Sleep / Restart / Shut Down.

/usr/libexec/mydistro/greeter starts this, and starts the classic login screen
instead if this one ever fails, so you can always sign in. The startup sound
plays once per boot (turn it off in Control Panel > Personalisation).

To change how it looks, edit CSS below; to add languages, add to WELCOMES.
"""
import datetime
import glob
import math
import os
import subprocess
import sys

import cairo
import gi

gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
gi.require_version("Gtk", "3.0")
gi.require_version("LightDM", "1")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, LightDM  # noqa: E402


def sign_in_kind(name):
    """How this person signs in: "password", "pin" (numbers only) or "none". Set in
    Control Panel > Accounts; read from AccountsService."""
    try:
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        path = bus.call_sync("org.freedesktop.Accounts", "/org/freedesktop/Accounts", "org.freedesktop.Accounts",
                             "FindUserByName", GLib.Variant("(s)", (name,)), None, Gio.DBusCallFlags.NONE,
                             3000, None)[0]
        found = bus.call_sync("org.freedesktop.Accounts", path, "org.freedesktop.DBus.Properties", "GetAll",
                              GLib.Variant("(s)", ("org.freedesktop.Accounts.User",)), None,
                              Gio.DBusCallFlags.NONE, 3000, None)[0]
    except GLib.Error:
        return "password"
    if found.get("PasswordMode") == 2:
        return "none"
    return "pin" if found.get("PasswordHint") == "PIN" else "password"


HINTS = {"password": "Enter Password", "pin": "Enter PIN", "none": "Press Enter to sign in"}

WALLPAPER = "/usr/share/backgrounds/mydistro/zackos-light.jpg"
SOUND = "/usr/share/sounds/mydistro/startup.wav"
SOUND_OFF = "/etc/mydistro/login-sound-off"
BACK_TO_CLOCK = 60          # seconds on the sign-in page with nothing typed

# "Welcome" in many languages; the clock screen fades between them
WELCOMES = [
    "Welcome", "Bienvenue", "Willkommen", "Bienvenido", "Benvenuto", "Bem-vindo", "Welkom",
    "Välkommen", "Velkommen", "Tervetuloa", "Velkomin", "Witaj", "Vítejte", "Üdvözöljük",
    "Bun venit", "Hoş geldiniz", "Καλώς ήρθατε", "Добро пожаловать", "Ласкаво просимо",
    "Croeso", "Fáilte", "Karibu", "Selamat datang", "Chào mừng", "ようこそ", "환영합니다",
    "欢迎", "स्वागत है", "أهلاً وسهلاً", "ברוכים הבאים",
]

CSS = b"""
* { font-family: "Noto Sans"; }
window, stack, box { background: transparent; }
label { color: white; text-shadow: 0 1px 4px rgba(0, 0, 0, 0.35); }
.date { font-size: 24px; font-weight: 500; }
.time { font-size: 136px; font-weight: 700; letter-spacing: -3px; }
.welcome { font-size: 32px; font-weight: 300; }
.hint { font-size: 14px; color: rgba(255, 255, 255, 0.85); }
.status { font-size: 13px; font-weight: 500; }
.name { font-size: 24px; font-weight: 600; }
.message { font-size: 13px; }
.placeholder { font-size: 15px; color: rgba(255, 255, 255, 0.72); text-shadow: none; }
.caps { font-size: 12px; color: rgba(255, 255, 255, 0.85); }
entry.password {
    background: rgba(255, 255, 255, 0.22); border: 1px solid rgba(255, 255, 255, 0.35);
    border-radius: 18px; color: white; caret-color: white; box-shadow: none;
    padding: 6px 12px 6px 16px; min-height: 22px; font-size: 15px; background-image: none;
}
entry.password:focus { border-color: rgba(255, 255, 255, 0.7); }
entry.password image { color: white; }
entry.password:disabled { color: rgba(255, 255, 255, 0.6); }
entry.name-box { border-radius: 18px; }
button.plain { background: none; border: none; box-shadow: none; padding: 0; }
.circle {
    background: rgba(255, 255, 255, 0.18); border-radius: 999px;
    min-width: 54px; min-height: 54px; border: 1px solid rgba(255, 255, 255, 0.25);
}
button.plain:hover .circle { background: rgba(255, 255, 255, 0.32); }
button.plain:focus .circle { border-color: rgba(255, 255, 255, 0.8); }
.circle image { color: white; }
.power-label { font-size: 13px; font-weight: 500; }
.small-name { font-size: 12px; }
"""


def read(path, default=""):
    try:
        with open(path) as file:
            return file.read().strip() or default
    except OSError:
        return default


def cover(pixbuf, width, height):
    """Scales a picture to fill width x height, cutting off what spills over."""
    scale = max(width / pixbuf.get_width(), height / pixbuf.get_height())
    scaled = pixbuf.scale_simple(max(1, round(pixbuf.get_width() * scale)),
                                 max(1, round(pixbuf.get_height() * scale)), GdkPixbuf.InterpType.BILINEAR)
    x = (scaled.get_width() - width) // 2
    y = (scaled.get_height() - height) // 2
    return scaled.new_subpixbuf(x, y, width, height).copy()


def blurred(path, width, height):
    """A soft version of the wallpaper for the sign-in step: a ready-made one
    (name-blur.jpg) if there is one, otherwise shrunk and stretched back up."""
    ready = path.rsplit(".", 1)[0] + "-blur.jpg"
    if os.path.exists(ready):
        return cover(GdkPixbuf.Pixbuf.new_from_file(ready), width, height)
    small = cover(GdkPixbuf.Pixbuf.new_from_file(path), max(1, width // 24), max(1, height // 24))
    return small.scale_simple(width, height, GdkPixbuf.InterpType.BILINEAR)


def play_startup_sound():
    """Once per boot, unless turned off."""
    if os.path.exists(SOUND_OFF) or not os.path.exists(SOUND):
        return
    boot = read("/proc/sys/kernel/random/boot_id")
    marker = os.path.expanduser("~/.cache/zackos-startup-sound")
    if boot and read(marker) == boot:
        return
    try:
        os.makedirs(os.path.dirname(marker), exist_ok=True)
        with open(marker, "w") as file:
            file.write(boot + "\n")
    except OSError:
        pass
    # The login screen's own sound output can start muted (a sound card's untouched
    # setting), so it's turned up to a moderate level first. This is only the login
    # screen's volume; your desktop keeps its own.
    loud_enough = ("{ pactl set-sink-mute @DEFAULT_SINK@ 0 && pactl set-sink-volume @DEFAULT_SINK@ 40%; } "
                   "|| { wpctl set-mute @DEFAULT_AUDIO_SINK@ 0 && wpctl set-volume @DEFAULT_AUDIO_SINK@ 0.4; }")
    # Then whichever sound system is running; each tries the next if it can't play
    command = f"{loud_enough}; pw-play '{SOUND}' || paplay '{SOUND}' || aplay -q '{SOUND}'"
    subprocess.Popen(["sh", "-c", command], start_new_session=True,
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def battery():
    """(percent, charging) for a laptop battery, or None."""
    for supply in glob.glob("/sys/class/power_supply/*"):
        if read(f"{supply}/type") == "Battery" and read(f"{supply}/scope", "System") != "Device":
            try:
                return int(read(f"{supply}/capacity", "0")), read(f"{supply}/status") in ("Charging", "Full")
            except ValueError:
                return None
    return None


class Avatar(Gtk.DrawingArea):
    """A round picture of the person: theirs, or the Zack OS default (their first
    letter only if even that is missing)."""

    def __init__(self, size):
        super().__init__()
        self.size = size
        self.set_size_request(size, size)
        self.picture, self.letter = None, "?"
        self.connect("draw", self.on_draw)

    def show_user(self, user):
        self.letter = (user.get_real_name() or user.get_name() or "?")[:1].upper()
        self.picture = None
        image = user.get_image()
        if not (image and os.path.exists(image)):
            # The Zack OS default, the same everywhere and in Light and Dark
            image = "/usr/share/mydistro/avatars/default.png"
        if image and os.path.exists(image):
            try:
                self.picture = cover(GdkPixbuf.Pixbuf.new_from_file(image), self.size, self.size)
            except GLib.Error:
                pass
        self.queue_draw()

    def on_draw(self, _widget, cr):
        r = self.size / 2
        cr.arc(r, r, r - 1, 0, 2 * math.pi)
        if self.picture:
            cr.save()
            cr.clip()
            Gdk.cairo_set_source_pixbuf(cr, self.picture, 0, 0)
            cr.paint()
            cr.restore()
        else:
            glow = cairo.LinearGradient(0, 0, self.size, self.size)
            glow.add_color_stop_rgb(0, 0.42, 0.62, 1.0)
            glow.add_color_stop_rgb(1, 0.55, 0.36, 0.95)
            cr.set_source(glow)
            cr.fill()
            cr.select_font_face("Noto Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
            cr.set_font_size(self.size * 0.44)
            extents = cr.text_extents(self.letter)
            cr.move_to(r - extents.width / 2 - extents.x_bearing, r - extents.height / 2 - extents.y_bearing)
            cr.set_source_rgb(1, 1, 1)
            cr.show_text(self.letter)
        cr.new_path()                       # so the ring doesn't start with a line from the letter
        cr.arc(r, r, r - 1, 0, 2 * math.pi)
        cr.set_source_rgba(1, 1, 1, 0.35)
        cr.set_line_width(1.5)
        cr.stroke()
        return True


class Background(Gtk.DrawingArea):
    """The wallpaper, fading into its blurred version for the sign-in step."""

    def __init__(self, path, width, height):
        super().__init__()
        self.blur = 0.0
        try:
            self.sharp = cover(GdkPixbuf.Pixbuf.new_from_file(path), width, height)
            self.soft = blurred(path, width, height)
        except GLib.Error:
            self.sharp = self.soft = None
        self.connect("draw", self.on_draw)

    def on_draw(self, widget, cr):
        width, height = widget.get_allocated_width(), widget.get_allocated_height()
        if self.sharp:
            Gdk.cairo_set_source_pixbuf(cr, self.sharp, 0, 0)
            cr.paint()
            if self.blur > 0:
                Gdk.cairo_set_source_pixbuf(cr, self.soft, 0, 0)
                cr.paint_with_alpha(self.blur)
        else:
            cr.set_source_rgb(0.12, 0.28, 0.62)
            cr.paint()
        # A little shade behind the big white clock, and over everything when signing in
        shade = cairo.LinearGradient(0, 0, 0, height * 0.55)
        shade.add_color_stop_rgba(0, 0, 0, 0, 0.22)
        shade.add_color_stop_rgba(1, 0, 0, 0, 0)
        cr.set_source(shade)
        cr.paint()
        cr.set_source_rgba(0.02, 0.05, 0.15, 0.22 * self.blur)
        cr.rectangle(0, 0, width, height)
        cr.fill()
        return False

    def animate_to(self, target):
        start, began = self.blur, GLib.get_monotonic_time()

        def step():
            t = min(1.0, (GLib.get_monotonic_time() - began) / 350_000)
            self.blur = start + (target - start) * (1 - (1 - t) ** 3)
            self.queue_draw()
            return t < 1.0
        GLib.timeout_add(16, step)


class LoginScreen(Gtk.Window):
    def __init__(self, greeter, monitor):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        self.greeter = greeter
        area = monitor.get_geometry()
        self.set_decorated(False)
        self.move(area.x, area.y)
        self.set_default_size(area.width, area.height)
        self.set_size_request(area.width, area.height)
        self.connect("key-press-event", self.on_key)
        self.connect("button-press-event", self.on_click)
        self.add_events(Gdk.EventMask.BUTTON_PRESS_MASK)

        self.users = LightDM.UserList.get_instance().get_users()
        self.user = None
        self.prompt_ready, self.waiting = False, None
        self.last_activity = GLib.get_monotonic_time()

        # The wallpaper: the one last chosen by the first person on the list (light or dark)
        wallpaper = WALLPAPER
        for user in self.users:
            if user.get_background() and os.path.exists(user.get_background()):
                wallpaper = user.get_background()
                break
        overlay = Gtk.Overlay()
        self.background = Background(wallpaper, area.width, area.height)
        overlay.add(self.background)
        self.pages = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=350)
        overlay.add_overlay(self.pages)
        self.status = Gtk.Label(halign=Gtk.Align.END, valign=Gtk.Align.START, margin_top=14, margin_end=22)
        self.status.get_style_context().add_class("status")
        overlay.add_overlay(self.status)
        self.add(overlay)

        self.pages.add_named(self.clock_page(area), "clock")
        self.pages.add_named(self.sign_in_page(), "sign-in")
        self.choose_user(self.first_user())
        self.tick()
        GLib.timeout_add_seconds(1, self.tick)
        GLib.timeout_add(3200, self.next_welcome)

    # --- Step 1: the clock ---

    def clock_page(self, area):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, halign=Gtk.Align.CENTER,
                      margin_top=int(area.height * 0.10))
        self.date = Gtk.Label()
        self.date.get_style_context().add_class("date")
        self.time = Gtk.Label()
        self.time.get_style_context().add_class("time")
        self.welcomes = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=900)
        for i, word in enumerate(WELCOMES):
            label = Gtk.Label(label=word)
            label.get_style_context().add_class("welcome")
            self.welcomes.add_named(label, str(i))
        for widget in (self.date, self.time, self.welcomes):
            top.pack_start(widget, False, False, 0)
        page.pack_start(top, False, False, 0)
        hint = Gtk.Label(label="Press any key or click to sign in", valign=Gtk.Align.END, vexpand=True,
                         margin_bottom=56)
        hint.get_style_context().add_class("hint")
        page.pack_end(hint, True, True, 0)
        return page

    def next_welcome(self):
        if self.pages.get_visible_child_name() == "clock":
            number = (int(self.welcomes.get_visible_child_name()) + 1) % len(WELCOMES)
            self.welcomes.set_visible_child_name(str(number))
        return True

    def tick(self):
        now = datetime.datetime.now()
        self.time.set_text(now.strftime("%H:%M"))
        self.date.set_text(now.strftime("%A %-d %B"))
        power = battery()
        if power:
            self.status.set_text(f"{'Charging  ' if power[1] else ''}{power[0]}%")
        idle = (GLib.get_monotonic_time() - self.last_activity) / 1e6
        if self.pages.get_visible_child_name() == "sign-in" and idle > BACK_TO_CLOCK \
                and not self.password.get_text():
            self.show_clock()
        return True

    # --- Step 2: signing in ---

    def sign_in_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        middle = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12, halign=Gtk.Align.CENTER,
                         valign=Gtk.Align.CENTER, vexpand=True)
        # Everyone else, as small pictures to switch to
        self.others = Gtk.Box(spacing=26, halign=Gtk.Align.CENTER, margin_bottom=18)
        middle.pack_start(self.others, False, False, 0)
        self.avatar = Avatar(132)
        self.avatar.set_halign(Gtk.Align.CENTER)
        middle.pack_start(self.avatar, False, False, 0)
        self.name = Gtk.Label()
        self.name.get_style_context().add_class("name")
        middle.pack_start(self.name, False, False, 4)
        # With no list of people (hidden), a box for the user name
        self.username = Gtk.Entry(placeholder_text="User name", width_chars=24, halign=Gtk.Align.CENTER)
        self.username.get_style_context().add_class("password")
        self.username.connect("activate", lambda *_: self.password.grab_focus())
        middle.pack_start(self.username, False, False, 0)
        self.password = Gtk.Entry(visibility=False, width_chars=24,
                                  halign=Gtk.Align.CENTER, input_purpose=Gtk.InputPurpose.PASSWORD)
        self.password.get_style_context().add_class("password")
        self.password.set_icon_from_icon_name(Gtk.EntryIconPosition.SECONDARY, "go-next-symbolic")
        self.password.set_icon_tooltip_text(Gtk.EntryIconPosition.SECONDARY, "Sign in")
        self.password.connect("icon-press", lambda *_: self.submit())
        self.password.connect("activate", lambda *_: self.submit())
        self.password.connect("changed", lambda *_: self.touch())
        # "Enter Password" stays in the box until you type (GTK 3 hides its own when the box is chosen)
        field = Gtk.Overlay(halign=Gtk.Align.CENTER)
        field.add(self.password)
        self.hint = Gtk.Label(label="Enter Password", halign=Gtk.Align.START, valign=Gtk.Align.CENTER,
                              margin_start=17)
        self.hint.get_style_context().add_class("placeholder")
        field.add_overlay(self.hint)
        field.set_overlay_pass_through(self.hint, True)
        self.password.connect("changed", lambda entry: self.hint.set_visible(not entry.get_text()))
        middle.pack_start(field, False, False, 0)
        self.message = Gtk.Label()
        self.message.get_style_context().add_class("message")
        middle.pack_start(self.message, False, False, 0)
        self.caps = Gtk.Label(label="Caps Lock is on")
        self.caps.get_style_context().add_class("caps")
        self.caps.set_no_show_all(True)
        middle.pack_start(self.caps, False, False, 0)
        Gdk.Keymap.get_for_display(Gdk.Display.get_default()).connect("state-changed", self.update_caps)
        page.pack_start(middle, True, True, 0)

        # Sleep, Restart, Shut Down
        power = Gtk.Box(spacing=44, halign=Gtk.Align.CENTER, margin_bottom=44)
        choices = [("Restart", "system-reboot-symbolic", LightDM.get_can_restart(), LightDM.restart),
                   ("Shut Down", "system-shutdown-symbolic", LightDM.get_can_shutdown(), LightDM.shutdown)]
        if LightDM.get_can_suspend():
            choices.insert(0, ("Sleep", "weather-clear-night-symbolic", True, LightDM.suspend))
        for title, icon, allowed, action in choices:
            if allowed:
                power.pack_start(self.round_button(title, icon, action), False, False, 0)
        page.pack_end(power, False, False, 0)
        return page

    def round_button(self, title, icon, action):
        button = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
        button.get_style_context().add_class("plain")
        inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        circle = Gtk.Box(halign=Gtk.Align.CENTER)
        circle.get_style_context().add_class("circle")
        circle.pack_start(Gtk.Image(icon_name=icon, pixel_size=22, hexpand=True, halign=Gtk.Align.CENTER),
                          True, True, 0)
        inside.pack_start(circle, False, False, 0)
        label = Gtk.Label(label=title)
        label.get_style_context().add_class("power-label")
        inside.pack_start(label, False, False, 0)
        button.add(inside)
        button.connect("clicked", lambda *_: self.power(action))
        return button

    def power(self, action):
        try:
            action()
        except GLib.Error as error:
            self.say(f"Couldn't do that: {error.message}")

    def first_user(self):
        hint = self.greeter.get_select_user_hint()
        for user in self.users:
            if user.get_name() == hint:
                return user
        for user in self.users:
            if user.get_logged_in():
                return user
        return self.users[0] if self.users else None

    def choose_user(self, user):
        self.user = user
        for child in self.others.get_children():
            self.others.remove(child)
        if user:
            self.avatar.show_user(user)
            self.name.set_text(user.get_real_name() or user.get_name())
            self.username.hide()
            self.username.set_no_show_all(True)
            for other in self.users:
                if other is not user:
                    self.others.pack_start(self.person_button(other), False, False, 0)
            self.others.show_all()
            self.start_authentication(user.get_name())
        else:
            self.name.set_text("")
            self.avatar.letter = "?"
            self.username.set_no_show_all(False)
        self.say("")

    def person_button(self, user):
        button = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
        button.get_style_context().add_class("plain")
        inside = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        picture = Avatar(56)
        picture.show_user(user)
        picture.set_halign(Gtk.Align.CENTER)
        inside.pack_start(picture, False, False, 0)
        label = Gtk.Label(label=user.get_real_name() or user.get_name())
        label.get_style_context().add_class("small-name")
        inside.pack_start(label, False, False, 0)
        button.add(inside)
        button.connect("clicked", lambda *_: (self.choose_user(user), self.password.grab_focus()))
        return button

    def start_authentication(self, name):
        if self.greeter.get_in_authentication():
            self.greeter.cancel_authentication()
        self.prompt_ready, self.waiting = False, None
        self.ready, self.kind = False, sign_in_kind(name)
        self.hint.set_text(HINTS[self.kind])
        self.password.set_input_purpose(Gtk.InputPurpose.PIN if self.kind == "pin" else Gtk.InputPurpose.PASSWORD)
        self.password.set_max_length(8 if self.kind == "pin" else 0)
        self.greeter.authenticate(name)

    # LightDM asks for the password, says something, or says whether it worked
    def on_prompt(self, _greeter, text, kind):
        if kind == LightDM.PromptType.SECRET:
            self.prompt_ready = True
            if self.waiting is not None:
                password, self.waiting = self.waiting, None
                self.greeter.respond(password)
        else:                                   # anything else it asks goes in the box
            self.hint.set_text(text.rstrip(": "))
            self.password.set_visibility(True)
            self.prompt_ready = True

    def on_message(self, _greeter, text, _kind):
        self.say(text)

    def on_done(self, greeter):
        if greeter.get_is_authenticated() and not getattr(self, "submitted", False):
            # No password: wait for Enter or the arrow, so it never signs in (or
            # unlocks) by itself
            self.ready = True
            self.hint.set_text(HINTS["none"])
            self.password.set_sensitive(True)
            self.password.grab_focus()
            return
        self.submitted = False
        if greeter.get_is_authenticated():
            self.say("")
            sessions = [s.get_key() for s in LightDM.get_sessions()]
            wanted = (self.user.get_session() if self.user else None) or greeter.get_default_session_hint()
            session = wanted if wanted in sessions else (sessions[0] if sessions else None)
            try:
                greeter.start_session_sync(session)
            except GLib.Error as error:
                self.say(f"Couldn't start the desktop: {error.message}")
                self.password.set_sensitive(True)
            return
        self.password.set_text("")
        self.password.set_sensitive(True)
        self.password.set_visibility(False)
        self.hint.set_text(HINTS.get(getattr(self, "kind", "password"), "Enter Password"))
        self.password.grab_focus()
        self.say("Wrong PIN. Try again." if getattr(self, "kind", "") == "pin" else "Wrong password. Try again.")
        self.shake()
        self.start_authentication(self.user.get_name() if self.user else self.username.get_text().strip())

    def submit(self):
        self.submitted = True
        if getattr(self, "ready", False):            # no password: already let in
            self.ready = False
            self.on_done(self.greeter)
            return
        password = self.password.get_text()
        if not self.user:
            name = self.username.get_text().strip()
            if not name:
                self.username.grab_focus()
                return
            if not self.greeter.get_in_authentication() or self.greeter.get_authentication_user() != name:
                self.start_authentication(name)
        self.password.set_sensitive(False)
        self.say("")
        if self.prompt_ready:
            self.prompt_ready = False
            self.greeter.respond(password)
        else:
            self.waiting = password

    def say(self, text):
        self.message.set_text(text)

    def shake(self):
        began = GLib.get_monotonic_time()

        def step():
            t = min(1.0, (GLib.get_monotonic_time() - began) / 450_000)
            dx = int(math.sin(t * math.pi * 6) * 14 * (1 - t))
            self.password.set_margin_start(max(0, dx) * 2)
            self.password.set_margin_end(max(0, -dx) * 2)
            return t < 1.0
        GLib.timeout_add(16, step)

    def update_caps(self, keymap):
        self.caps.set_visible(keymap.get_caps_lock_state() and self.pages.get_visible_child_name() == "sign-in")

    # --- Moving between the two steps ---

    def touch(self):
        self.last_activity = GLib.get_monotonic_time()

    def show_sign_in(self):
        if self.pages.get_visible_child_name() != "sign-in":
            self.pages.set_visible_child_name("sign-in")
            self.background.animate_to(1.0)
            (self.password if self.user else self.username).grab_focus()
            self.update_caps(Gdk.Keymap.get_for_display(Gdk.Display.get_default()))
        self.touch()

    def show_clock(self):
        self.password.set_text("")
        self.say("")
        self.caps.hide()
        self.pages.set_visible_child_name("clock")
        self.background.animate_to(0.0)

    def on_click(self, _widget, _event):
        if self.pages.get_visible_child_name() == "clock":
            self.show_sign_in()
        self.touch()
        return False

    def on_key(self, _widget, event):
        self.touch()
        if self.pages.get_visible_child_name() == "clock":
            self.show_sign_in()
            # Typing straight away goes into the password box
            if event.string and event.string.isprintable() and self.user:
                self.password.set_text(event.string)
                self.password.set_position(-1)
            return True
        if event.keyval == Gdk.KEY_Escape:
            self.show_clock()
            return True
        return False


class Wallpaper(Gtk.Window):
    """Just the wallpaper, for any other screens."""

    def __init__(self, monitor):
        super().__init__(type=Gtk.WindowType.TOPLEVEL)
        area = monitor.get_geometry()
        self.set_decorated(False)
        self.move(area.x, area.y)
        self.set_size_request(area.width, area.height)
        self.add(Background(WALLPAPER, area.width, area.height))


def main():
    settings = Gtk.Settings.get_default()
    settings.set_property("gtk-theme-name", "Arc-Dark")
    settings.set_property("gtk-icon-theme-name", "Papirus-Dark")
    settings.set_property("gtk-font-name", "Noto Sans 11")
    style = Gtk.CssProvider()
    style.load_from_data(CSS)
    Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), style,
                                             Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
    # The normal arrow pointer (the bare X screen shows a cross otherwise)
    display = Gdk.Display.get_default()
    Gdk.get_default_root_window().set_cursor(Gdk.Cursor.new_from_name(display, "default"))

    greeter = LightDM.Greeter()
    greeter.connect_to_daemon_sync()
    if os.environ.get("ZACKOS_GREETER_TEST_FAIL"):          # for testing the fallback
        raise SystemExit(3)

    primary = display.get_primary_monitor() or display.get_monitor(0)
    for number in range(display.get_n_monitors()):
        monitor = display.get_monitor(number)
        if monitor != primary:
            Wallpaper(monitor).show_all()
    screen = LoginScreen(greeter, primary)
    greeter.connect("show-prompt", screen.on_prompt)
    greeter.connect("show-message", screen.on_message)
    greeter.connect("authentication-complete", screen.on_done)
    screen.show_all()
    screen.caps.hide()
    if screen.user:
        screen.username.hide()
    screen.present()
    GLib.idle_add(play_startup_sound)
    Gtk.main()


if __name__ == "__main__":
    sys.exit(main())
