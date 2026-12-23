"""The Apps page's desktop and dock settings.

New apps go on the desktop and in the dock by /usr/libexec/mydistro/desktop-shortcuts,
which looks for the two "no-..." files below. Desktop icons are shown by Xfce's
desktop (xfdesktop), so that switch is its setting.
"""
import glob
import os
import subprocess

from gi.repository import GLib, Gtk

import look
from widgets import card, label, row

CONF = os.path.join(GLib.get_home_dir(), ".config/mydistro")
NO_DESKTOP = os.path.join(CONF, "no-desktop-shortcuts")
NO_DOCK = os.path.join(CONF, "no-dock-new-apps")


def words(title, detail):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    box.pack_start(label(title), False, False, 0)
    box.pack_start(label(detail, "dim-label", wrap=True), False, False, 0)
    return box


def switch(active, changed):
    widget = Gtk.Switch(active=active, valign=Gtk.Align.CENTER)
    widget.connect("notify::active", lambda w, _p: changed(w.get_active()))
    return widget


def flag(path, on):
    """The setting is on unless its "no-..." file is there."""
    if on:
        if os.path.exists(path):
            os.remove(path)
    else:
        os.makedirs(CONF, exist_ok=True)
        open(path, "w").close()


def desktop_folder():
    return GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_DESKTOP) or \
        os.path.join(GLib.get_home_dir(), "Desktop")


def app_icons():
    """App shortcuts on the desktop (not your files or folders)."""
    found = []
    for path in glob.glob(os.path.join(desktop_folder(), "*.desktop")):
        try:
            with open(path, errors="replace") as file:
                if "Type=Application" in file.read():
                    found.append(path)
        except OSError:
            pass
    return found


def icons_shown():
    run = subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-p", "/desktop-icons/style"],
                         capture_output=True, text=True)
    return run.stdout.strip() != "0"


def show_icons(on):
    # 2 = files and app icons, 0 = none. Nothing is deleted.
    subprocess.run(["xfconf-query", "-c", "xfce4-desktop", "-p", "/desktop-icons/style",
                    "-n", "-t", "int", "-s", "2" if on else "0"], capture_output=True)


class AppsSettings(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.pack_start(card(row(words("Show icons on the desktop", "Turn off for a clear desktop. "
                                       "Nothing is deleted: turn it back on to see them again."),
                                 switch(icons_shown(), show_icons))), False, False, 0)
        self.pack_start(card(row(words("Put new apps on the desktop", "Apps you install get a desktop "
                                       "icon. Removing the app removes the icon."),
                                 switch(not os.path.exists(NO_DESKTOP), lambda on: flag(NO_DESKTOP, on)))),
                        False, False, 0)
        self.remove_button = Gtk.Button(label="Remove", valign=Gtk.Align.CENTER)
        self.remove_button.connect("clicked", self.remove_icons)
        self.remove_words = words("Remove app icons from the desktop", "")
        self.pack_start(card(row(self.remove_words, self.remove_button)), False, False, 0)
        self.pack_start(card(row(words("Add new apps to the dock", "Apps you install are pinned in the "
                                       "dock straight away, next to your other apps."),
                                 switch(not os.path.exists(NO_DOCK), lambda on: flag(NO_DOCK, on)))),
                        False, False, 0)
        self.connect("map", lambda *_: self.count())     # up to date each time the page opens
        self.count()

    def count(self):
        icons = len(app_icons())
        detail = self.remove_words.get_children()[1]
        if icons:
            detail.set_text(f"{icons} app icon{'s' if icons != 1 else ''} on the desktop. "
                            "The apps stay installed; your own files and folders stay.")
        else:
            detail.set_text("There are no app icons on the desktop.")
        self.remove_button.set_sensitive(bool(icons))

    def remove_icons(self, _button):
        icons = app_icons()
        dialog = Gtk.MessageDialog(transient_for=self.get_toplevel(), modal=True,
                                   message_type=Gtk.MessageType.QUESTION, buttons=Gtk.ButtonsType.NONE,
                                   text=f"Remove {len(icons)} app icon{'s' if len(icons) != 1 else ''} "
                                        "from the desktop?")
        look.style_dialog(dialog)
        dialog.format_secondary_text("The apps stay installed, in Spotlight and the dock.")
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Remove", Gtk.ResponseType.OK).get_style_context().add_class("destructive-action")
        answer = dialog.run()
        dialog.destroy()
        if answer == Gtk.ResponseType.OK:
            for path in icons:
                try:
                    os.remove(path)
                except OSError:
                    pass
        self.count()


def shortcuts_card():
    return AppsSettings()
