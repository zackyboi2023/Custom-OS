"""The Updates page."""
import subprocess
import threading
import time

from gi.repository import GLib, Gtk, Pango

import restore
import system
from widgets import card, label, row


class UpdatesPage(Gtk.Box):
    def __init__(self, on_change):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.on_change = on_change      # tells the Home page when things change
        self.main, self.others = None, []
        self.loaded = False
        self.busy = False
        self.error = ""

        # Status: what's going on, and the one button that matters right now
        self.icon = Gtk.Image(pixel_size=48)
        self.title = label("", "cp-heading")
        self.detail = label("", "dim-label", wrap=True)
        self.button = Gtk.Button(valign=Gtk.Align.CENTER)
        self.button.connect("clicked", lambda _: self.action())
        self.bar = Gtk.ProgressBar(no_show_all=True)
        text = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        for widget in (self.title, self.detail, self.bar):
            text.pack_start(widget, False, False, 0)
        self.pack_start(card(row(self.icon, text, self.button)), False, False, 0)

        # What will be installed
        self.list = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.list_card = card(self.list)
        self.list_card.set_no_show_all(True)
        self.pack_start(self.list_card, False, False, 0)

        # Automatic updates
        self.switch = Gtk.Switch(valign=Gtk.Align.CENTER)
        self.switch.connect("state-set", self.set_automatic)
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        words.pack_start(label("Install updates automatically"), False, False, 0)
        words.pack_start(label("Checks every day and installs in the background. Never restarts by itself.",
                               "dim-label", wrap=True), False, False, 0)
        self.automatic_card = card(row(words, self.switch))
        self.pack_start(self.automatic_card, False, False, 0)
        for extra in restore.extra_cards():
            self.pack_start(extra, False, False, 0)

        # History
        self.pack_start(label("Update history", "cp-subheading"), False, False, 0)
        self.history = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.pack_start(card(self.history), False, False, 0)

        self.show_automatic()
        self.refresh()
        self.poll()
        GLib.timeout_add(700, self.poll)

    # --- Finding out ---

    def refresh(self):
        """Works out what can be installed. Takes a second, so not on the main thread."""
        def work():
            found = system.available(), system.history()
            GLib.idle_add(self.loaded_updates, *found)
        threading.Thread(target=work, daemon=True).start()

    def loaded_updates(self, updates, past):
        self.main, self.others = updates
        self.loaded = True
        self.show_history(past)
        self.show_status()

    def poll(self):
        """Follows the background service. It carries on if this window closes."""
        status = system.worker_status()
        state = status.get("state")
        if state in ("checking", "installing"):
            self.busy = True
            self.error = ""
            self.show_busy(status)
        elif self.busy:
            self.busy = False
            self.error = status.get("error", "") if state == "error" else ""
            self.loaded = False
            self.refresh()
        return True

    # --- Showing it ---

    def show_busy(self, status):
        installing = status["state"] == "installing"
        self.icon.set_from_icon_name("system-software-update", Gtk.IconSize.DIALOG)
        self.title.set_text("Installing updates" if installing else "Checking for updates")
        self.detail.set_text(f"{status['message']} You can keep using the computer, or close this window."
                             if installing else "This usually takes a few seconds.")
        self.button.hide()
        self.bar.show()
        if status.get("percent") is None:
            self.bar.pulse()
        else:
            self.bar.set_fraction(status["percent"] / 100)
        if installing:
            self.list_card.hide()

    def show_status(self):
        if self.busy:
            return
        name = system.os_release().get("NAME", "This system")
        count = len(self.others) + bool(self.main)
        self.bar.hide()
        self.button.get_style_context().remove_class("suggested-action")
        last = system.last_checked()
        checked = f"Last checked {system.when(last)}." if last else "This computer hasn't checked yet."

        if system.is_live():
            look = ("dialog-information", "Updates start after you install",
                    f"You're trying {name} from a USB stick, where changes aren't kept. "
                    "Use the Install icon on the desktop first.", None, None)
        elif self.error:
            look = ("dialog-warning", "Updates didn't work", self.error, "Try again",
                    self.install if count else self.check)
        elif count:
            total = sum(item["size"] for item in self.others + ([self.main] if self.main else []))
            look = ("software-update-available",
                    f"{name} {self.main['new']} is ready" if self.main
                    else f"{count} update{'s' if count > 1 else ''} ready",
                    f"{system.size(total)} to download. {checked}", "Install now", self.install)
            self.button.get_style_context().add_class("suggested-action")
        elif system.restart_needed():
            look = ("system-reboot", "Restart to finish updating",
                    "Some updates only take effect after a restart.", "Restart…",
                    lambda: subprocess.Popen(["xfce4-session-logout"]))
        elif system.sign_out_needed():
            look = ("system-log-out", "Sign out to finish updating",
                    "Desktop changes appear the next time you sign in.", "Sign out…",
                    lambda: subprocess.Popen(["xfce4-session-logout"]))
        elif not last or time.time() - last > 7 * 86400:
            look = ("system-software-update", "Time to check for updates", checked, "Check for updates", self.check)
        else:
            look = ("security-high", "You're up to date", checked, "Check for updates", self.check)

        icon, title, detail, button, self.action = look
        if not system.connected() and not system.is_live():
            detail += f" This copy only gets Debian's updates, not {name}'s."
        self.icon.set_from_icon_name(icon, Gtk.IconSize.DIALOG)
        self.title.set_text(title)
        self.detail.set_text(detail)
        self.button.set_visible(bool(button))
        if button:
            self.button.set_label(button)
        self.automatic_card.set_visible(not system.is_live())
        self.show_list(count)
        self.on_change(icon, title, detail)

    def show_list(self, count):
        for child in self.list.get_children():
            child.destroy()
        if not count or system.is_live():
            self.list_card.hide()
            return
        if self.main:
            name = system.os_release().get("NAME")
            self.list.pack_start(label(f"What's new in {name} {self.main['new']}", "cp-strong"), False, False, 0)
            self.list.pack_start(label(self.main["notes"] or "Improvements and fixes.", wrap=True), False, False, 0)
        if self.others:
            many = len(self.others) > 1
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6, margin_top=8, margin_start=18)
            for item in self.others:
                line = label(f"{item['name']}  {item['new']}")
                line.set_ellipsize(Pango.EllipsizeMode.END)
                box.pack_start(line, False, False, 0)
                about = label(item["about"], "dim-label")
                about.set_ellipsize(Pango.EllipsizeMode.END)
                box.pack_start(about, False, False, 0)
            more = Gtk.Expander(label=f"{len(self.others)} {'other ' if self.main else ''}update{'s' if many else ''}")
            more.add(box)
            self.list.pack_start(more, False, False, 0)
        self.list_card.set_no_show_all(False)
        self.list_card.show_all()

    def show_history(self, past):
        for child in self.history.get_children():
            child.destroy()
        for title, names, date in past:
            words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
            words.pack_start(label(title), False, False, 0)
            if names:
                detail = label(names, "dim-label")
                detail.set_ellipsize(Pango.EllipsizeMode.END)
                detail.set_tooltip_text(names)
                words.pack_start(detail, False, False, 0)
            self.history.pack_start(row(words, label(date, "dim-label")), False, False, 0)
        if not past:
            self.history.pack_start(label("Nothing yet.", "dim-label"), False, False, 0)
        self.history.show_all()

    def show_automatic(self):
        self.switch.handler_block_by_func(self.set_automatic)
        self.switch.set_active(system.automatic())
        self.switch.handler_unblock_by_func(self.set_automatic)

    # --- Doing it ---

    def action(self):
        pass        # replaced by show_status

    def check(self):
        self.start("mydistro-update-check.service", "checking")

    def install(self):
        self.start("mydistro-update-install.service", "installing")

    def start(self, unit, state):
        self.busy = True
        self.error = ""
        self.show_busy({"state": state, "message": "Getting ready…"})

        def work():
            run = subprocess.run(["systemctl", "start", unit], text=True, capture_output=True)
            GLib.idle_add(finished, run)

        def finished(run):
            # The service reports its own problems; this is for when it can't start.
            if run.returncode and system.worker_status().get("state") != "error":
                self.busy = False
                self.error = run.stderr.strip() or "The update service could not be started."
                self.show_status()
            else:
                self.busy = True
                self.poll()
        threading.Thread(target=work, daemon=True).start()

    def set_automatic(self, _switch, on):
        def work():
            subprocess.run(["pkexec", "/usr/libexec/mydistro/auto-updates", "on" if on else "off"],
                           capture_output=True)
            GLib.idle_add(self.show_automatic)      # flips back if the password was cancelled
        threading.Thread(target=work, daemon=True).start()
        return False
