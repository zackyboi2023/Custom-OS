"""System Restore and the early updates switch, on the Updates page."""
import json
import os
import subprocess
import threading
import time

from gi.repository import GLib, Gtk

import system
import look
from widgets import card, label, row

INDEX = "/var/lib/mydistro/restore-points.json"
BUSY = "/run/mydistro-restore-point"
HELPER = "/usr/libexec/mydistro/restore-points"
EARLY = "/etc/apt/sources.list.d/mydistro-early.sources"
CANCELLED = (126, 127)      # pkexec: the password box was closed


def words(title, detail):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    box.pack_start(label(title), False, False, 0)
    box.pack_start(label(detail, "dim-label", wrap=True), False, False, 0)
    return box


def early_card():
    switch = Gtk.Switch(active=os.path.exists(EARLY), valign=Gtk.Align.CENTER)

    def changed(_switch, on):
        def work():
            subprocess.run(["pkexec", "/usr/libexec/mydistro/update-channel", "early" if on else "normal"],
                           capture_output=True)
            GLib.idle_add(lambda: switch.set_state(os.path.exists(EARLY)))
        threading.Thread(target=work, daemon=True).start()
        return True     # set_state above shows whether it really changed
    switch.connect("state-set", changed)
    return card(row(words("Get updates early",
                          "New versions arrive here before everyone else. Turn this on for a "
                          "computer you test on."), switch))


class RestoreSection(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.pack_start(label("System Restore", "cp-subheading"), False, False, 0)
        self.make = Gtk.Button(label="Make a restore point", valign=Gtk.Align.CENTER)
        self.make.connect("clicked", lambda _: self.run_helper(["create"]))
        self.about = label("", "dim-label", wrap=True)
        top = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        top.pack_start(label("Go back to how the system was before an update"), False, False, 0)
        top.pack_start(self.about, False, False, 0)
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14)
        box.pack_start(row(top, self.make), False, False, 0)
        box.pack_start(self.list, False, False, 0)
        self.pack_start(card(box), False, False, 0)
        self.shown = None
        self.working = False
        self.problem = ""
        self.update()
        GLib.timeout_add_seconds(2, self.update)

    def update(self):
        try:
            with open(INDEX) as file:
                data = json.load(file)
        except (OSError, ValueError):
            data = {"points": [], "skipped": ""}
        busy = os.path.exists(BUSY)
        now = (json.dumps(data), busy, self.working, self.problem)
        if now == self.shown:
            return True
        self.shown = now

        if busy:
            text = ("Making a restore point… The first one takes several minutes. "
                    "You can keep using the computer.")
        elif self.problem:
            text = self.problem
        else:
            text = ("One is made before each new version of the system, and before other updates "
                    "once a week. Your files aren't affected.")
        if data.get("skipped"):
            text += (f" Version {data['skipped']} is being skipped because you went back from it;"
                     " the next version installs as normal.")
        self.about.set_text(text)
        self.make.set_sensitive(not busy and not self.working)

        for child in self.list.get_children():
            child.destroy()
        for point in data["points"]:
            when = time.strftime("%a %-d %b %Y, %H:%M", time.localtime(point["created"]))
            button = Gtk.Button(label="Go back…", valign=Gtk.Align.CENTER)
            button.set_sensitive(not busy and not self.working)
            button.connect("clicked", lambda _, p=point, w=when: self.confirm(p, w))
            self.list.pack_start(row(words(when, point["comment"]), button), False, False, 0)
        if not data["points"] and not busy:
            self.list.pack_start(label("No restore points yet.", "dim-label"), False, False, 0)
        self.list.show_all()
        return True

    def confirm(self, point, when):
        dialog = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True,
                                   message_type=Gtk.MessageType.WARNING,
                                   text=f"Go back to {when}?")
        look.style_dialog(dialog)
        dialog.format_secondary_text(
            "The system goes back to how it was then, and the computer restarts straight away. "
            "Save your work first.\n\nYour files aren't affected, but apps and settings changes "
            "made since then are undone.")
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        go = dialog.add_button("Go back and restart", Gtk.ResponseType.OK)
        go.get_style_context().add_class("destructive-action")
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.OK:
            self.run_helper(["restore", point["name"]])

    def run_helper(self, arguments):
        self.working = True
        self.problem = ""
        self.update()

        def work():
            run = subprocess.run(["pkexec", HELPER, *arguments], capture_output=True, text=True)
            GLib.idle_add(finished, run)

        def finished(run):
            self.working = False
            if run.returncode and run.returncode not in CANCELLED:
                lines = (run.stderr or run.stdout).strip().splitlines()
                self.problem = lines[-1] if lines else "That didn't work."
                if "GB needed" in run.stdout:
                    self.problem = "There isn't enough free disk space for a restore point."
            self.update()
        threading.Thread(target=work, daemon=True).start()


def extra_cards():
    """What goes under automatic updates. Nothing on the USB stick."""
    if system.is_live():
        return []
    return [early_card(), RestoreSection()]
