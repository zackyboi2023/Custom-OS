"""Battery and power page: battery level, power mode, the lid and low battery."""
import glob
import os
import subprocess

from gi.repository import Gio, GLib, Gtk

from widgets import card, label, row

UPOWER = "org.freedesktop.UPower"
CHANNEL = "xfce4-power-manager"
# What closing the lid does. The numbers are Xfce's power manager settings.
LID = [("1", "Sleep"), ("3", "Lock the screen"), ("0", "Turn off the screen only")]
MODES = [("power-saver", "Battery saver"), ("balanced", "Balanced"), ("performance", "Best performance")]
CHARGING, DISCHARGING, FULL = 1, 2, 4


# What the computer says it is (SMBIOS chassis types): laptop, notebook, sub-notebook,
# portable, tablet, convertible, detachable
LAPTOP_CHASSIS = {8, 9, 10, 14, 30, 31, 32}


def has_battery(root=""):
    """A battery that powers the computer, not one in a mouse or headphones."""
    for supply in glob.glob(f"{root}/sys/class/power_supply/*"):
        try:
            with open(f"{supply}/type") as file:
                if file.read().strip() != "Battery":
                    continue
        except OSError:
            continue
        try:
            with open(f"{supply}/scope") as file:
                if file.read().strip() == "Device":
                    continue
        except OSError:
            pass
        return True
    return False


def is_laptop(root=""):
    try:
        with open(f"{root}/sys/class/dmi/id/chassis_type") as file:
            if int(file.read().strip()) in LAPTOP_CHASSIS:
                return True
    except (OSError, ValueError):
        pass
    return has_battery(root) or os.path.isdir(f"{root}/proc/acpi/button/lid")


def title():
    return "Battery and power" if is_laptop() else "Power"


def proxy(name, path, interface):
    try:
        # Starts the service if it only runs on demand; a proxy alone doesn't
        Gio.bus_get_sync(Gio.BusType.SYSTEM, None).call_sync(
            name, path, "org.freedesktop.DBus.Peer", "Ping", None, None, Gio.DBusCallFlags.NONE, 3000, None)
        return Gio.DBusProxy.new_for_bus_sync(Gio.BusType.SYSTEM, Gio.DBusProxyFlags.NONE, None,
                                              name, path, interface, None)
    except GLib.Error:
        return None


def value(dbus, prop, default=None):
    found = dbus.get_cached_property(prop) if dbus else None
    return found.unpack() if found is not None else default


def xfconf_get(prop, default):
    run = subprocess.run(["xfconf-query", "-c", CHANNEL, "-p", f"/xfce4-power-manager/{prop}"],
                         capture_output=True, text=True)
    return run.stdout.strip() if run.returncode == 0 else default


def xfconf_set(prop, number):
    subprocess.run(["xfconf-query", "-c", CHANNEL, "-p", f"/xfce4-power-manager/{prop}",
                    "-n", "-t", "uint", "-s", str(number)], capture_output=True)


def duration(seconds):
    hours, minutes = divmod(round(seconds / 60), 60)
    if hours:
        return f"{hours} h {minutes} min"
    return f"{minutes} min"


def chooser(options, current, changed):
    combo = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
    for key, text in options:
        combo.append(key, text)
    if not combo.set_active_id(current):
        combo.set_active(0)
    combo.connect("changed", lambda c: changed(c.get_active_id()))
    return combo


def words(title, detail):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    box.pack_start(label(title), False, False, 0)
    box.pack_start(label(detail, "dim-label", wrap=True), False, False, 0)
    return box


class PowerPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.battery = proxy(UPOWER, "/org/freedesktop/UPower/devices/DisplayDevice", f"{UPOWER}.Device")
        laptop = is_laptop()
        battery = has_battery() and bool(value(self.battery, "IsPresent", False))

        # --- Battery ---
        self.level = Gtk.LevelBar(min_value=0, max_value=100, valign=Gtk.Align.CENTER, width_request=180)
        self.big = label("", "cp-heading")
        self.detail = label("", "dim-label")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        box.pack_start(self.big, False, False, 0)
        box.pack_start(self.detail, False, False, 0)
        if battery:
            self.pack_start(card(row(Gtk.Image(icon_name="battery", pixel_size=40), box, self.level)),
                            False, False, 6)
            self.battery.connect("g-properties-changed", lambda *_: self.show_battery())
            self.show_battery()

        # --- Power mode ---
        self.profiles, offered = None, []
        for name, path in ((f"{UPOWER}.PowerProfiles", "/org/freedesktop/UPower/PowerProfiles"),
                           ("net.hadess.PowerProfiles", "/net/hadess/PowerProfiles")):
            found = proxy(name, path, name)
            offered = [entry["Profile"] for entry in value(found, "Profiles", [])]
            if offered:
                self.profiles = found
                break
        if offered:
            self.mode_buttons = {}
            buttons = Gtk.Box(valign=Gtk.Align.CENTER)
            buttons.get_style_context().add_class("linked")
            group = None
            for key, text in MODES:
                if key == "power-saver" and not battery:
                    text = "Power saver"
                if key in offered:
                    button = Gtk.RadioButton(label=text, group=group, draw_indicator=False)
                    group = group or button
                    button.connect("toggled", self.mode_changed, key)
                    buttons.pack_start(button, False, False, 0)
                    self.mode_buttons[key] = button
            self.pack_start(card(row(words("Power mode", ("Battery saver makes the battery last longer. " if battery else
                                            "Power saver uses less electricity and runs quieter. ") +
                                           "Best performance is faster but runs hotter."), buttons)),
                            False, False, 0)
            self.profiles.connect("g-properties-changed", lambda *_: self.show_mode())
            self.show_mode()

        # --- Lid ---
        if laptop:
            current = xfconf_get("lid-action-on-battery", "1")

            def lid_changed(choice):
                xfconf_set("lid-action-on-battery", choice)
                xfconf_set("lid-action-on-ac", choice)
            self.pack_start(card(row(words("When I close the lid", "Sleep saves the most battery."),
                                     chooser(LID, current, lid_changed))), False, False, 0)

        # --- Low battery ---
        if battery:
            levels = [(str(n), f"{n}%") for n in (5, 10, 15, 20)]
            current = xfconf_get("critical-power-level", "10")
            self.pack_start(card(row(words("Warn me when the battery gets low", "You get a message, "
                                           "and the laptop sleeps if it runs nearly empty."),
                                     chooser(levels, current, lambda n: xfconf_set("critical-power-level", n)))),
                            False, False, 0)

        if not battery and not offered:
            self.pack_start(label("This computer has no power modes to choose from.", "dim-label"), False, False, 0)

        more = Gtk.Button(label="More power settings", halign=Gtk.Align.START, relief=Gtk.ReliefStyle.NONE)
        more.connect("clicked", lambda _: subprocess.Popen(["xfce4-power-manager-settings"],
                                                           start_new_session=True))
        self.pack_start(more, False, False, 0)

    def show_battery(self):
        percent = round(value(self.battery, "Percentage", 0))
        state = value(self.battery, "State", 0)
        self.level.set_value(percent)
        self.big.set_text(f"{percent}%")
        if state == CHARGING:
            left = value(self.battery, "TimeToFull", 0)
            self.detail.set_text(f"Charging, full in {duration(left)}" if left else "Charging")
        elif state == DISCHARGING:
            left = value(self.battery, "TimeToEmpty", 0)
            self.detail.set_text(f"About {duration(left)} left" if left else "On battery")
        elif state == FULL:
            self.detail.set_text("Fully charged")
        else:
            self.detail.set_text("Plugged in")

    def show_mode(self):
        active = value(self.profiles, "ActiveProfile", "")
        if active in self.mode_buttons:
            self.updating = True
            self.mode_buttons[active].set_active(True)
            self.updating = False

    def mode_changed(self, button, key):
        if not button.get_active() or getattr(self, "updating", False):
            return
        self.profiles.call("org.freedesktop.DBus.Properties.Set",
                           GLib.Variant("(ssv)", (self.profiles.get_interface_name(), "ActiveProfile",
                                                  GLib.Variant("s", key))),
                           Gio.DBusCallFlags.NONE, -1, None, self.mode_set)

    def mode_set(self, dbus, result):
        try:
            dbus.call_finish(result)
        except GLib.Error as error:
            print(f"Couldn't change the power mode: {error.message}")
            self.show_mode()        # put the buttons back as they really are
