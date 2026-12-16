"""The Date and time page. Changes go through timedatectl, which asks for a
password when one is needed."""
import subprocess
import threading
import time

from gi.repository import GLib, Gtk

import system
from widgets import card, label, row


class ClockPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.loading = False
        self.zones = {}
        for zone in system.output("timedatectl", "list-timezones").split():
            area, _, city = zone.partition("/")
            if city:
                self.zones.setdefault(area, []).append(city)

        self.now = label("", "cp-title")
        self.today = label("", "dim-label")
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        words.pack_start(self.now, False, False, 0)
        words.pack_start(self.today, False, False, 0)
        self.pack_start(card(words), False, False, 0)

        self.area = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        self.city = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        for area in self.zones:
            self.area.append(area, area)
        self.area.connect("changed", self.area_changed)
        self.city.connect("changed", self.city_changed)
        title = Gtk.Box(valign=Gtk.Align.CENTER)
        title.pack_start(label("Timezone"), False, False, 0)
        self.pack_start(card(row(title, self.area, self.city)), False, False, 0)

        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("state-set", self.set_automatic)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        words.pack_start(label("Set the time automatically"), False, False, 0)
        words.pack_start(label("Uses the internet to keep the clock right.", "dim-label"), False, False, 0)
        self.entry = Gtk.Entry(width_chars=17, valign=Gtk.Align.CENTER)
        self.entry.connect("activate", self.set_time)
        button = Gtk.Button(label="Change", valign=Gtk.Align.CENTER)
        button.connect("clicked", self.set_time)
        by_hand = Gtk.Box(valign=Gtk.Align.CENTER)
        by_hand.pack_start(label("Set it yourself (year-month-day hour:minute)"), False, False, 0)
        self.manual = row(by_hand, self.entry, button)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.pack_start(row(words, self.switch), False, False, 0)
        box.pack_start(self.manual, False, False, 0)
        self.pack_start(card(box), False, False, 0)

        self.problem = label("", wrap=True)
        self.pack_start(self.problem, False, False, 0)
        self.connect("map", lambda _: self.load())
        GLib.timeout_add_seconds(1, self.tick)
        self.tick()

    def tick(self):
        time.tzset()
        self.now.set_text(time.strftime("%H:%M"))
        self.today.set_text(time.strftime("%A %d %B %Y").replace(" 0", " "))
        return True

    def load(self):
        facts = dict(line.split("=", 1) for line in system.output("timedatectl", "show").splitlines() if "=" in line)
        self.loading = True
        area, _, city = facts.get("Timezone", "").partition("/")
        if area in self.zones:
            self.area.set_active_id(area)
            self.fill_cities(area)
            self.city.set_active_id(city)
        automatic = facts.get("NTP") == "yes"
        self.switch.set_active(automatic)
        self.switch.set_sensitive(facts.get("CanNTP") == "yes")
        self.manual.set_visible(not automatic)
        self.entry.set_text(time.strftime("%Y-%m-%d %H:%M"))
        self.loading = False
        self.tick()

    def fill_cities(self, area):
        self.city.remove_all()
        for city in self.zones[area]:
            self.city.append(city, city.replace("_", " "))

    def area_changed(self, _combo):
        if not self.loading:
            self.loading = True     # wait for a city to be picked
            self.fill_cities(self.area.get_active_id())
            self.loading = False
            self.city.popup()

    def city_changed(self, _combo):
        if not self.loading and self.city.get_active_id():
            self.apply("set-timezone", f"{self.area.get_active_id()}/{self.city.get_active_id()}")

    def set_automatic(self, _switch, on):
        if not self.loading:
            self.apply("set-ntp", "true" if on else "false")
        return False

    def set_time(self, _widget):
        self.apply("set-time", self.entry.get_text().strip())

    def apply(self, *change):
        def work():
            run = subprocess.run(["timedatectl", *change], text=True, capture_output=True)
            GLib.idle_add(finished, run)

        def finished(run):
            self.problem.set_text("That wasn't changed. " + run.stderr.strip() if run.returncode else "")
            self.load()
            if change[0] == "set-timezone" and not run.returncode:
                # The taskbar clock only notices a new timezone when it restarts
                subprocess.Popen(["xfce4-panel", "--restart"])
        threading.Thread(target=work, daemon=True).start()
