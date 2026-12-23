"""The Accounts page. Uses the system's AccountsService, which asks for a
password before changing anything.

Each person can have a picture, and sign in with a password, a PIN (numbers only)
or no password. A PIN is a password made of numbers, marked "PIN" in the
account's password hint so the login screen asks for a PIN with a number keyboard.
"""
import glob
import os
import re
import subprocess
import tempfile

from gi.repository import GdkPixbuf, Gio, GLib, Gtk

import look
from widgets import card, label, row

SERVICE = "org.freedesktop.Accounts"
STANDARD, ADMIN = 0, 1
REGULAR, NO_PASSWORD = 0, 2              # AccountsService password modes
PIN_HINT = "PIN"


def sign_in_kind(user):
    if user.get("PasswordMode") == NO_PASSWORD:
        return "none"
    return "pin" if user.get("PasswordHint") == PIN_HINT else "password"


def picture(user=None, size=40, path=None):
    """A picture in a circle: the account's, or the Zack OS default (the same in Light
    and Dark, so changing the theme never changes anyone's picture)."""
    if path is None:
        path = (user or {}).get("IconFile") or ""
        if not (path and os.path.isfile(path)):
            path = look.DEFAULT_PICTURE
    if path and os.path.isfile(path):
        try:
            pixbuf = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size, size, False)
            area = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
            area.set_size_request(size, size)

            def draw(_a, cr):
                cr.arc(size / 2, size / 2, size / 2, 0, 6.2832)
                cr.clip()
                from gi.repository import Gdk
                Gdk.cairo_set_source_pixbuf(cr, pixbuf, 0, 0)
                cr.paint()
            area.connect("draw", draw)
            return area
        except GLib.Error:
            pass
    return Gtk.Image(icon_name="avatar-default", pixel_size=size)


def square_picture(path, size=512):
    """The middle square of a photo, saved as a PNG for AccountsService."""
    original = GdkPixbuf.Pixbuf.new_from_file(path)
    side = min(original.get_width(), original.get_height())
    middle = original.new_subpixbuf((original.get_width() - side) // 2, (original.get_height() - side) // 2,
                                    side, side)
    small = middle.scale_simple(size, size, GdkPixbuf.InterpType.HYPER)
    handle, out = tempfile.mkstemp(suffix=".png", prefix="zackos-picture-")
    os.close(handle)
    os.chmod(out, 0o644)
    small.savev(out, "png", [], [])
    return out


def scrambled(password):
    """The form passwords are stored in. Passed on stdin so it never shows in a process list."""
    return subprocess.run(["openssl", "passwd", "-6", "-stdin"], input=password + "\n",
                          text=True, capture_output=True, check=True).stdout.strip()


class AccountsPage(Gtk.Box):
    def __init__(self, window):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.window = window
        self.users = []
        self.bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        self.people = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        self.pack_start(self.people, False, False, 0)
        add = Gtk.Button(label="Add a person…", halign=Gtk.Align.START)
        add.connect("clicked", lambda _: self.add_person())
        self.pack_start(add, False, False, 0)
        self.problem = label("", wrap=True)
        self.pack_start(self.problem, False, False, 0)
        self.connect("map", lambda _: self.load())

    # --- Talking to the service ---

    def call(self, path, interface, method, arguments=None, done=None):
        def finished(bus, result):
            try:
                reply = bus.call_finish(result)
            except GLib.Error as error:
                Gio.DBusError.strip_remote_error(error)
                cancelled = "authenti" in error.message.lower() or "authoriz" in error.message.lower()
                self.problem.set_text("Nothing was changed: the password wasn't entered." if cancelled
                                      else f"That didn't work: {error.message}")
                self.load()
                return
            self.problem.set_text("")
            if done:
                done(reply)
            else:
                self.load()
        self.bus.call(SERVICE, path, interface, method, arguments, None,
                      Gio.DBusCallFlags.ALLOW_INTERACTIVE_AUTHORIZATION, 180000, None, finished)

    def service(self, method, arguments=None, done=None):
        self.call("/org/freedesktop/Accounts", SERVICE, method, arguments, done)

    def user(self, path, method, arguments, done=None):
        self.call(path, SERVICE + ".User", method, arguments, done)

    # --- Showing people ---

    def load(self):
        try:
            paths = self.bus.call_sync(SERVICE, "/org/freedesktop/Accounts", SERVICE, "ListCachedUsers",
                                       None, None, Gio.DBusCallFlags.NONE, 5000, None)[0]
            self.users = [self.details(path) for path in paths]
        except GLib.Error as error:
            self.problem.set_text(f"The list of accounts isn't available: {error.message}")
            return
        self.users.sort(key=lambda user: (user["Uid"] != os.getuid(), user["RealName"].lower()))
        for child in self.people.get_children():
            child.destroy()
        for user in self.users:
            self.people.pack_start(self.person(user), False, False, 0)
        self.people.show_all()

    def details(self, path):
        found = self.bus.call_sync(SERVICE, path, "org.freedesktop.DBus.Properties", "GetAll",
                                   GLib.Variant("(s)", (SERVICE + ".User",)), None,
                                   Gio.DBusCallFlags.NONE, 5000, None)[0]
        return dict(found, path=path)

    def person(self, user):
        me = user["Uid"] == os.getuid()
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
        words.pack_start(label((user["RealName"] or user["UserName"]) + (" (you)" if me else "")), False, False, 0)
        kind = "Administrator" if user["AccountType"] == ADMIN else "Standard"
        how = {"none": "no password", "pin": "a PIN", "password": "a password"}[sign_in_kind(user)]
        words.pack_start(label(f"{kind}, signs in as {user['UserName']} with {how}", "dim-label"),
                         False, False, 0)
        parts = [picture(user), words]
        photo = Gtk.Button(label="Change picture…", valign=Gtk.Align.CENTER)
        photo.connect("clicked", lambda _: self.change_picture(user))
        parts.append(photo)
        change = Gtk.Button(label="Sign-in options…", valign=Gtk.Align.CENTER)
        change.connect("clicked", lambda _: self.change_password(user))
        parts.append(change)
        if not me:
            remove = Gtk.Button(label="Remove…", valign=Gtk.Align.CENTER)
            remove.connect("clicked", lambda _: self.remove(user))
            parts.append(remove)
        return card(row(*parts))

    # --- Changing things ---

    def form(self, title, button, fields, extra=None):
        """A small dialog of text boxes. Returns (dialog, boxes, message)."""
        dialog = look.style_dialog(Gtk.Dialog(transient_for=self.window, modal=True, resizable=False), title)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button(button, Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        dialog.set_default_response(Gtk.ResponseType.OK)
        grid = Gtk.Grid(column_spacing=14, row_spacing=10, margin=18)
        boxes = []
        for number, (name, secret) in enumerate(fields):
            box = Gtk.Entry(visibility=not secret, width_chars=26, activates_default=True)
            if secret:
                box.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            grid.attach(label(name), 0, number, 1, 1)
            grid.attach(box, 1, number, 1, 1)
            boxes.append(box)
        if extra:
            grid.attach(extra, 1, len(fields), 1, 1)
        message = label("", wrap=True)
        message.set_max_width_chars(38)
        grid.attach(message, 0, len(fields) + 1, 2, 1)
        dialog.get_content_area().add(grid)
        dialog.show_all()
        return dialog, boxes, message

    @staticmethod
    def password_problem(first, second):
        if len(first) < 6:
            return "Use at least 6 characters for the password."
        if first != second:
            return "The two passwords don't match."
        return ""

    def change_picture(self, user):
        """A Zack OS picture, or your own photo. Only changes when you press Use."""
        name = user["RealName"] or user["UserName"]
        dialog = look.style_dialog(Gtk.Dialog(transient_for=self.window, modal=True, resizable=False),
                                   f"Picture for {name}")
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        use = dialog.add_button("Use picture", Gtk.ResponseType.OK)
        use.get_style_context().add_class("suggested-action")
        use.set_sensitive(False)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=14, margin=20)
        chosen = {"path": None}
        preview = Gtk.Box(halign=Gtk.Align.CENTER)
        box.pack_start(preview, False, False, 0)

        def show(path):
            for child in preview.get_children():
                preview.remove(child)
            preview.pack_start(picture(size=96, path=path), False, False, 0)
            preview.show_all()

        def choose(path, button=None):
            chosen["path"] = path
            for other in grid.get_children():
                other.get_style_context().remove_class("chosen")
            if button:
                button.get_style_context().add_class("chosen")
            show(path)
            use.set_sensitive(True)
        current = user.get("IconFile") or ""
        show(current if os.path.isfile(current) else look.DEFAULT_PICTURE)
        box.pack_start(label("Zack OS pictures", "cp-subheading"), False, False, 0)
        grid = Gtk.FlowBox(max_children_per_line=4, min_children_per_line=4, selection_mode=Gtk.SelectionMode.NONE,
                           column_spacing=10, row_spacing=10, homogeneous=True)
        for path in sorted(glob.glob(os.path.join(look.PICTURES, "*.png")),
                           key=lambda p: (not p.endswith("/default.png"), p)):
            button = Gtk.Button(can_focus=False)     # not "flat": that style would hide the ring
            button.get_style_context().add_class("cp-picture-choice")
            button.add(picture(size=56, path=path))
            button.connect("clicked", lambda b, path=path: choose(path, b))
            grid.add(button)
        box.pack_start(grid, False, False, 0)
        own = Gtk.Button(label="Choose your own photo\u2026", halign=Gtk.Align.CENTER)
        box.pack_start(own, False, False, 0)

        def browse(_b):
            chooser = look.style_dialog(Gtk.FileChooserDialog(transient_for=dialog, modal=True,
                                                              action=Gtk.FileChooserAction.OPEN),
                                        "Choose a photo")
            chooser.add_button("Cancel", Gtk.ResponseType.CANCEL)
            chooser.add_button("Open", Gtk.ResponseType.ACCEPT).get_style_context().add_class("suggested-action")
            images = Gtk.FileFilter()
            images.set_name("Pictures")
            for kind in ("image/png", "image/jpeg", "image/webp", "image/gif", "image/bmp"):
                images.add_mime_type(kind)
            chooser.add_filter(images)
            # A Control Panel-sized window (GTK would bring back the last size, which
            # can be the whole screen and hide the Open button)
            chooser.set_default_size(820, 540)
            chooser.set_position(Gtk.WindowPosition.CENTER_ON_PARENT)
            chooser.connect("map", lambda w: GLib.idle_add(lambda: w.resize(820, 540) and False))
            pictures = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_PICTURES)
            if pictures and os.path.isdir(pictures):
                chooser.set_current_folder(pictures)
            if chooser.run() == Gtk.ResponseType.ACCEPT:
                try:
                    choose(square_picture(chooser.get_filename()))
                except GLib.Error:
                    self.problem.set_text("That photo couldn't be opened. Try a PNG or JPEG.")
            chooser.destroy()
        own.connect("clicked", browse)
        dialog.get_content_area().add(box)
        dialog.show_all()
        answer = dialog.run()
        dialog.destroy()
        if answer != Gtk.ResponseType.OK or not chosen["path"]:
            return
        path = chosen["path"]
        mine = user["Uid"] == os.getuid()
        if mine:
            try:
                import shutil
                shutil.copyfile(path, os.path.expanduser("~/.face"))
            except OSError:
                pass

        def saved(_reply):
            self.load()
            if mine:
                look.refresh_avatars()         # the sidebar card too
        # AccountsService keeps its own copy; the login screen and Control Panel show it.
        self.user(user["path"], "SetIconFile", GLib.Variant("(s)", (path,)), saved)

    def change_password(self, user):
        """Password, PIN (numbers only) or no password."""
        name = user["RealName"] or user["UserName"]
        dialog = look.style_dialog(Gtk.Dialog(transient_for=self.window, modal=True, resizable=False),
                                   f"How {name} signs in")
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Save", Gtk.ResponseType.OK).get_style_context().add_class("suggested-action")
        dialog.set_default_response(Gtk.ResponseType.OK)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10, margin=18)
        use_password = Gtk.RadioButton(label="Password: letters, numbers or both (6 or more)")
        use_pin = Gtk.RadioButton(label="PIN: numbers only (4 to 8)", group=use_password)
        use_none = Gtk.RadioButton(label="No password", group=use_password)
        for choice in (use_password, use_pin, use_none):
            box.pack_start(choice, False, False, 0)
        grid = Gtk.Grid(column_spacing=14, row_spacing=10, margin_top=6)
        first = Gtk.Entry(visibility=False, width_chars=24, activates_default=True)
        second = Gtk.Entry(visibility=False, width_chars=24, activates_default=True)
        first_name, second_name = label("New password"), label("Again")
        grid.attach(first_name, 0, 0, 1, 1)
        grid.attach(first, 1, 0, 1, 1)
        grid.attach(second_name, 0, 1, 1, 1)
        grid.attach(second, 1, 1, 1, 1)
        box.pack_start(grid, False, False, 0)
        warning = label("Anyone who can use this computer can open this account, and changing system "
                        "settings won't ask for a password either.", "dim-label", wrap=True)
        warning.set_max_width_chars(44)
        box.pack_start(warning, False, False, 0)
        message = label("", wrap=True)
        message.set_max_width_chars(44)
        box.pack_start(message, False, False, 0)
        dialog.get_content_area().add(box)

        def chosen(*_):
            pin, none = use_pin.get_active(), use_none.get_active()
            grid.set_visible(not none)
            warning.set_visible(none)
            first_name.set_text("New PIN" if pin else "New password")
            for entry in (first, second):
                entry.set_input_purpose(Gtk.InputPurpose.PIN if pin else Gtk.InputPurpose.PASSWORD)
                entry.set_max_length(8 if pin else 0)
            message.set_text("")
        for choice in (use_password, use_pin, use_none):
            choice.connect("toggled", chosen)
        {"pin": use_pin, "none": use_none}.get(sign_in_kind(user), use_password).set_active(True)
        dialog.show_all()
        chosen()
        while dialog.run() == Gtk.ResponseType.OK:
            if use_none.get_active():
                self.user(user["path"], "SetPasswordMode", GLib.Variant("(i)", (NO_PASSWORD,)))
                break
            text = first.get_text()
            if use_pin.get_active():
                if not re.fullmatch(r"[0-9]{4,8}", text):
                    problem = "Use 4 to 8 numbers for the PIN."
                elif text != second.get_text():
                    problem = "The two PINs don't match."
                else:
                    problem = ""
                hint = PIN_HINT
            else:
                problem = self.password_problem(text, second.get_text())
                hint = ""
            if not problem:
                self.user(user["path"], "SetPassword", GLib.Variant("(ss)", (scrambled(text), hint)))
                break
            message.set_text(problem)
        dialog.destroy()

    def add_person(self):
        admin = Gtk.CheckButton(label="Can install apps and change the system")
        dialog, (full, login, first, second), message = self.form(
            "Add a person", "Add",
            [("Full name", False), ("Sign-in name", False), ("Password", True), ("Password again", True)], admin)
        # Suggest a sign-in name from the full name
        full.connect("changed", lambda _: login.set_text(
            re.sub(r"[^a-z0-9]", "", (full.get_text().lower().split() or [""])[0])))
        while dialog.run() == Gtk.ResponseType.OK:
            name = login.get_text().strip()
            if not re.fullmatch(r"[a-z][a-z0-9_-]{0,30}", name):
                problem = "The sign-in name needs to start with a letter and use only small letters, numbers, - and _."
            elif any(name == user["UserName"] for user in self.users):
                problem = "Someone already uses that sign-in name."
            else:
                problem = self.password_problem(first.get_text(), second.get_text())
            if not problem:
                secret = scrambled(first.get_text())
                self.service("CreateUser", GLib.Variant("(ssi)", (
                    name, full.get_text().strip() or name, ADMIN if admin.get_active() else STANDARD)),
                    lambda reply: self.user(reply[0], "SetPassword", GLib.Variant("(ss)", (secret, ""))))
                break
            message.set_text(problem)
        dialog.destroy()

    def remove(self, user):
        name = user["RealName"] or user["UserName"]
        if user["AccountType"] == ADMIN and sum(u["AccountType"] == ADMIN for u in self.users) == 1:
            self.problem.set_text(f"{name} is the only administrator, so this account can't be removed.")
            return
        dialog = Gtk.MessageDialog(transient_for=self.window, modal=True, message_type=Gtk.MessageType.WARNING,
                                   text=f"Remove {name}?",
                                   secondary_text="You can keep their files in the Home folder, or delete them "
                                                  "for good. Deleted files can't be brought back.")
        look.style_dialog(dialog)
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Delete files", 2).get_style_context().add_class("destructive-action")
        dialog.add_button("Keep files", 1)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        answer = dialog.run()
        dialog.destroy()
        if answer in (1, 2):
            self.service("DeleteUser", GLib.Variant("(xb)", (user["Uid"], answer == 2)))
