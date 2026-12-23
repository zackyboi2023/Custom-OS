"""Display page: Scale and Resolution, like Windows' Settings > Display.
The work is done by /usr/libexec/mydistro/display."""
import json
import subprocess

from gi.repository import GLib, Gtk

import look
from widgets import card, label, row

TOOL = "/usr/libexec/mydistro/display"
KEEP_SECONDS = 15


def status():
    try:
        return json.loads(subprocess.run([TOOL, "status"], capture_output=True, text=True,
                                         timeout=15).stdout)
    except (OSError, ValueError, subprocess.TimeoutExpired):
        return {}


def words(title, detail):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    box.pack_start(label(title), False, False, 0)
    box.pack_start(label(detail, "dim-label", wrap=True), False, False, 0)
    return box


class DisplayPage(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.window = window
        now = status()

        # --- Scale ---
        self.scale = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        for percent in now.get("scales", [100, 125, 150, 175, 200]):
            self.scale.append(str(percent), f"{percent}%" + (" (Recommended)" if percent == 100 else ""))
        self.scale.set_active_id(str(now.get("scale", 100)))
        self.scale.connect("changed", self.scale_changed)
        self.pack_start(card(row(words("Scale", "Make text, apps, the top bar, the dock and the widgets "
                                       "bigger. Changes straight away."), self.scale)), False, False, 0)

        # --- Resolution ---
        self.size = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        self.current = now.get("current")
        for size in now.get("resolutions", []):
            text = size.replace("x", " × ") + (" (Recommended)" if size == now.get("recommended") else "")
            self.size.append(size, text)
        if self.current:
            self.size.set_active_id(self.current)
        self.size.set_sensitive(bool(now.get("resolutions")))
        self.size_handler = self.size.connect("changed", self.size_changed)
        self.pack_start(card(row(words("Display resolution", "A lower resolution makes everything bigger "
                                       "but less sharp. You can keep it or switch back."), self.size)),
                        False, False, 0)
        if not now.get("resolutions"):
            self.pack_start(label("This screen doesn't offer other resolutions.", "dim-label"), False, False, 0)

        # --- Turning the screen off ---
        off = now.get("screen_off", {})
        choices = now.get("screen_off_choices", [0, 1, 2, 5, 10, 15, 30, 60])
        if now.get("laptop"):
            self.pack_start(label("Turn off the screen when it isn't being used", "cp-subheading"),
                            False, False, 0)
            for when, title in (("battery", "On battery"), ("plugged-in", "When plugged in")):
                self.pack_start(card(row(words(title, "Saves battery. Any key or the mouse turns it back on."
                                               if when == "battery" else "Pick Never to keep it on."),
                                         self.screen_off_picker(when, off.get(when, 0), choices))),
                                False, False, 0)
        else:
            self.pack_start(card(row(words("Turn off the screen", "When the computer isn't being used. "
                                           "Never keeps it on."),
                                     self.screen_off_picker("both", off.get("plugged-in", 0), choices))),
                            False, False, 0)

        more = Gtk.Button(label="Extra screens and projectors", halign=Gtk.Align.START,
                          relief=Gtk.ReliefStyle.NONE)
        more.connect("clicked", lambda _: subprocess.Popen(["xfce4-display-settings"], start_new_session=True))
        self.pack_start(more, False, False, 0)

    @staticmethod
    def screen_off_picker(when, minutes, choices):
        picker = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
        for choice in choices:
            if choice == 0:
                text = "Never"
            elif choice == 60:
                text = "After 1 hour"
            else:
                text = f"After {choice} minute{'s' if choice != 1 else ''}"
            picker.append(str(choice), text)
        if not picker.set_active_id(str(minutes)):
            picker.append(str(minutes), f"After {minutes} minutes")
            picker.set_active_id(str(minutes))
        picker.connect("changed", lambda c: subprocess.Popen([TOOL, "screen-off", when, c.get_active_id()]))
        return picker

    def scale_changed(self, combo):
        subprocess.Popen([TOOL, "scale", combo.get_active_id()])

    def set_size(self, size):
        self.size.handler_block(self.size_handler)
        self.size.set_active_id(size)
        self.size.handler_unblock(self.size_handler)

    def size_changed(self, combo):
        new, old = combo.get_active_id(), self.current
        if not new or new == old:
            return
        if subprocess.run([TOOL, "resolution", new], capture_output=True).returncode != 0:
            self.set_size(old)
            return
        # Like Windows: switch back by itself unless you say the new one is fine,
        # in case the screen goes blank or unreadable.
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True,
                                   message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                                   text="Keep these display settings?")
        look.style_dialog(dialog)
        dialog.add_button("Switch back", Gtk.ResponseType.CANCEL)
        dialog.add_button("Keep changes", Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        left = [KEEP_SECONDS]

        def tick():
            left[0] -= 1
            if left[0] <= 0:
                dialog.response(Gtk.ResponseType.CANCEL)
                return False
            dialog.format_secondary_text(f"Switching back in {left[0]} seconds.")
            return True
        dialog.format_secondary_text(f"Switching back in {KEEP_SECONDS} seconds.")
        timer = GLib.timeout_add_seconds(1, tick)
        answer = dialog.run()
        if left[0] > 0:
            GLib.source_remove(timer)
        dialog.destroy()
        if answer == Gtk.ResponseType.OK:
            self.current = new
        else:
            subprocess.run([TOOL, "resolution", old], capture_output=True)
            self.set_size(old)
