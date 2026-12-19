"""Security page: firewall, backups, updates and restore points at a glance."""
import json
import os
import shutil
import subprocess
import threading
import time

from gi.repository import Gio, GLib, Gtk

import system
from widgets import card, label, row

UFW = "/etc/ufw/ufw.conf"
RESTORE_INDEX = "/var/lib/mydistro/restore-points.json"
BACKUP_DUE = 14 * 86400         # after this long, a backup counts as out of date
CANCELLED = (126, 127)


def firewall_on():
    try:
        with open(UFW) as file:
            return "ENABLED=yes" in file.read()
    except OSError:
        return None             # no firewall installed


def last_backup():
    """When Backups (Déjà Dup) last finished, 0 for never, None if it isn't installed."""
    source = Gio.SettingsSchemaSource.get_default()
    if not source or not source.lookup("org.gnome.DejaDup", True):
        return None
    text = Gio.Settings(schema_id="org.gnome.DejaDup").get_string("last-backup")
    moment = GLib.DateTime.new_from_iso8601(text, GLib.TimeZone.new_utc()) if text else None
    return moment.to_unix() if moment else 0


def restore_points():
    try:
        with open(RESTORE_INDEX) as file:
            return json.load(file)["points"]
    except (OSError, ValueError, KeyError):
        return []


def words(title, detail):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    box.pack_start(label(title), False, False, 0)
    text = label(detail, "dim-label", wrap=True)
    box.pack_start(text, False, False, 0)
    return box, text


class SecurityPage(Gtk.Box):
    def __init__(self, open_page):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.open_page = open_page

        self.icon = Gtk.Image(pixel_size=40)
        self.title = label("", "cp-heading")
        self.summary = label("", "dim-label", wrap=True)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        top.pack_start(self.title, False, False, 0)
        top.pack_start(self.summary, False, False, 0)
        self.pack_start(card(row(self.icon, top)), False, False, 6)

        box, self.firewall_text = words("Firewall", "")
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("state-set", self.firewall_changed)
        self.firewall_card = card(row(box, self.switch))
        self.pack_start(self.firewall_card, False, False, 0)

        box, self.backup_text = words("Backups", "")
        button = Gtk.Button(label="Open Backups", valign=Gtk.Align.CENTER)
        button.connect("clicked", lambda _: subprocess.Popen(["deja-dup"], start_new_session=True))
        self.backup_card = card(row(box, button))
        self.pack_start(self.backup_card, False, False, 0)

        box, self.updates_text = words("Updates", "")
        button = Gtk.Button(label="Open Updates", valign=Gtk.Align.CENTER)
        button.connect("clicked", lambda _: self.open_page("updates"))
        self.pack_start(card(row(box, button)), False, False, 0)

        box, self.restore_text = words("System Restore", "")
        button = Gtk.Button(label="Open System Restore", valign=Gtk.Align.CENTER)
        button.connect("clicked", lambda _: self.open_page("updates"))
        self.restore_card = card(row(box, button))
        self.pack_start(self.restore_card, False, False, 0)

        self.busy = False
        self.connect("map", lambda _: self.update())
        GLib.timeout_add_seconds(5, self.update)

    def update(self):
        if not self.get_mapped():
            return True     # only while the page is showing
        problems = []
        live = system.is_live()

        firewall = firewall_on()
        self.firewall_card.set_visible(firewall is not None)
        if not self.busy and firewall is not None:
            self.switch.set_state(firewall)
            self.switch.set_sensitive(True)
        self.firewall_text.set_text(
            "On. Other computers on the network can't connect to this one. Your apps can still go online."
            if firewall else "Off. Turn it on unless an app or game needs other computers to connect to it.")
        if firewall is False:
            problems.append("the firewall is off")

        backup = last_backup()
        self.backup_card.set_visible(backup is not None and not live)
        if backup:
            self.backup_text.set_text(f"Your files were last backed up {system.when(backup)}.")
            if time.time() - backup > BACKUP_DUE:
                problems.append("your last backup is over two weeks old")
        elif backup == 0:
            self.backup_text.set_text("Your files aren't backed up yet. Use a USB drive or a cloud account, "
                                      "so a broken or lost laptop doesn't mean lost photos and documents.")
            if not live:
                problems.append("your files aren't backed up")

        automatic = system.automatic()
        self.updates_text.set_text("Installed automatically." if automatic else
                                   "Automatic updates are off, so security fixes wait for you.")
        if not automatic and not live:
            problems.append("automatic updates are off")

        points = restore_points()
        self.restore_card.set_visible(not live)
        if points:
            self.restore_text.set_text(f"{len(points)} restore point{'s' if len(points) > 1 else ''}. "
                                       f"The newest is from {system.when(points[0]['created'])}.")
        else:
            self.restore_text.set_text("No restore points yet. One is made before the next update.")

        if problems:
            self.icon.set_from_icon_name("dialog-warning", Gtk.IconSize.DIALOG)
            self.title.set_text("Worth a look")
            text = "; ".join(problems)
            self.summary.set_text(text[0].upper() + text[1:] + ".")
        else:
            self.icon.set_from_icon_name("security-high", Gtk.IconSize.DIALOG)
            self.title.set_text("Your computer is protected")
            done = ["firewall on" if firewall else "", "updates automatic",
                    "files backed up" if backup and not live else ""]
            text = ", ".join(part for part in done if part)
            self.summary.set_text(text[0].upper() + text[1:] + ".")
        return True

    def firewall_changed(self, switch, on):
        self.busy = True
        switch.set_sensitive(False)

        def work():
            subprocess.run(["pkexec", "/usr/libexec/mydistro/firewall", "on" if on else "off"],
                           capture_output=True)
            GLib.idle_add(done)

        def done():
            self.busy = False
            self.update()
        threading.Thread(target=work, daemon=True).start()
        return True
