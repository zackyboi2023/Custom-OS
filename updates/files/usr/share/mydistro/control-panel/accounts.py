"""The Accounts page. Uses the system's AccountsService, which asks for a
password before changing anything."""
import os
import re
import subprocess

from gi.repository import Gio, GLib, Gtk

from widgets import card, label, row

SERVICE = "org.freedesktop.Accounts"
STANDARD, ADMIN = 0, 1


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
        words.pack_start(label(f"{kind}, signs in as {user['UserName']}", "dim-label"), False, False, 0)
        parts = [Gtk.Image(icon_name="avatar-default", pixel_size=40), words]
        change = Gtk.Button(label="Change password…", valign=Gtk.Align.CENTER)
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
        dialog = Gtk.Dialog(title=title, transient_for=self.window, modal=True, resizable=False)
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

    def change_password(self, user):
        name = user["RealName"] or user["UserName"]
        dialog, (first, second), message = self.form(
            f"New password for {name}", "Change", [("New password", True), ("Again", True)])
        while dialog.run() == Gtk.ResponseType.OK:
            problem = self.password_problem(first.get_text(), second.get_text())
            if not problem:
                self.user(user["path"], "SetPassword", GLib.Variant("(ss)", (scrambled(first.get_text()), "")))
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
        dialog.add_button("Cancel", Gtk.ResponseType.CANCEL)
        dialog.add_button("Delete files", 2).get_style_context().add_class("destructive-action")
        dialog.add_button("Keep files", 1)
        dialog.set_default_response(Gtk.ResponseType.CANCEL)
        answer = dialog.run()
        dialog.destroy()
        if answer in (1, 2):
            self.service("DeleteUser", GLib.Variant("(xb)", (user["Uid"], answer == 2)))
