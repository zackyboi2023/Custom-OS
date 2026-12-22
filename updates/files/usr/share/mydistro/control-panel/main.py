"""Control Panel. Open a page directly with: mydistro-control-panel updates"""
import shlex
import shutil
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import Gdk, Gio, GLib, Gtk  # noqa: E402

from accounts import AccountsPage  # noqa: E402
from appearance import appearance_card  # noqa: E402
from clock import ClockPage  # noqa: E402
import look  # noqa: E402
from widget_picker import WidgetsPage  # noqa: E402
from display import DisplayPage  # noqa: E402
from nightlight import night_light_card  # noqa: E402
from power import PowerPage, is_laptop, title as power_title  # noqa: E402
from security import SecurityPage  # noqa: E402
from shortcuts import shortcuts_card  # noqa: E402
import system  # noqa: E402
from tiles import ADVANCED, PAGES  # noqa: E402
from updates import UpdatesPage  # noqa: E402
from widgets import card, label, row, tile, tiles  # noqa: E402
from wifi import WifiPage  # noqa: E402


SIDE_WIDTH = 236


def launch(command):
    subprocess.Popen(shlex.split(command), start_new_session=True)


def installed(entries):
    return [entry for entry in entries if shutil.which(shlex.split(entry[3])[0])]


# Pages with their own file: (key, title, icon, words that find them in a search)
OWN_PAGES = [
    ("updates", "Updates", "system-software-update", "updates upgrade patch version security install"),
    ("security", "Security", "security-high", "security firewall protect virus backup backups restore safe"),
    ("wifi", "Wi-Fi", "network-wireless", "wifi wi-fi wireless internet network connect password online dns google cloudflare"),
    ("display", "Display", "preferences-desktop-display", "display screen size scale resolution bigger smaller zoom text monitor"),
    ("widgets", "Widgets", "view-grid", "widgets desktop weather clock music calendar battery system news photos world clocks quick controls"),
    ("power", power_title(), "battery" if is_laptop() else "preferences-system-power", "battery power charge charging lid sleep saver performance mode low"),
    ("accounts", "Accounts", "system-users", "accounts users people family password add remove administrator"),
    ("time", "Date and time", "preferences-system-time", "date time clock timezone"),
    ("about", "About", "computer", "about version memory storage processor name computer specs"),
]


class Window(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="Control Panel", default_width=980, default_height=660,
                         icon_name="preferences-system")
        self.pages = [(key, title, icon, installed(entries)) for key, title, icon, entries in PAGES]
        self.pages = [page for page in self.pages if page[3]]

        # Like System Settings on a Mac, in Zack OS's frosted glass (look.py): no title
        # bar; traffic lights in the sidebar and the page's name in a toolbar.
        self.get_style_context().add_class("cp-window")
        self.set_titlebar(look.no_titlebar())
        self.titles, self.back_list, self.forward_list = {}, [], []

        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.CROSSFADE, transition_duration=100)
        self.side = Gtk.ListBox()
        self.side.get_style_context().add_class("cp-side")
        self.side.connect("row-selected", self.selected)
        order = [key for group in look.GROUPS for key in group]
        place = lambda row: order.index(row.key) if row.key in order else len(order)  # noqa: E731
        self.side.set_sort_func(lambda a, b: place(a) - place(b))
        self.side.set_header_func(self.group_gap)

        # Home's update summary is filled in by the Updates page
        self.home_icon = Gtk.Image(icon_name="system-software-update", pixel_size=40)
        self.home_title = label("Looking for updates…", "cp-heading")
        self.home_detail = label("", "dim-label", wrap=True)
        updates = UpdatesPage(self.update_summary)

        self.add_page("home", "Home", "go-home", self.home())
        own = {"updates": updates, "security": SecurityPage(self.open), "wifi": WifiPage(), "display": DisplayPage(self), "widgets": WidgetsPage(),
               "power": PowerPage(), "accounts": AccountsPage(self), "time": ClockPage(), "about": self.about()}
        for key, title, icon, _words in OWN_PAGES[:5]:
            self.add_page(key, title, icon, own[key])
        for key, title, icon, entries in self.pages:
            box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
            if key == "personalise":
                box.pack_start(appearance_card(), False, False, 0)
            if key == "devices":
                box.pack_start(night_light_card(), False, False, 0)
            if key == "apps":
                box.pack_start(shortcuts_card(), False, False, 0)
            box.pack_start(tiles(self.entry_tile(entry) for entry in entries), False, False, 0)
            self.add_page(key, title, icon, box)
        for key, title, icon, _words in OWN_PAGES[5:]:
            self.add_page(key, title, icon, own[key])

        self.results = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.stack.add_named(self.framed("Search results", self.results), "search")

        self.search = Gtk.SearchEntry(placeholder_text="Search", margin_start=12, margin_end=12,
                                      margin_top=0, margin_bottom=8)
        self.search.connect("search-changed", self.searched)
        self.search.connect("stop-search", lambda _: self.search.set_text(""))
        self.search.connect("activate", self.open_first_result)
        self.connect("key-press-event", self.typed)

        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(self.side)
        sidebar = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=SIDE_WIDTH)
        sidebar.get_style_context().add_class("cp-sidebar")
        sidebar.pack_start(look.draggable(look.traffic_lights(self), self), False, False, 0)
        sidebar.pack_start(self.search, False, False, 0)
        sidebar.pack_start(look.account_card(lambda: self.open("accounts")), False, False, 0)
        sidebar.pack_start(scroll, True, True, 0)
        if shutil.which(ADVANCED[1]):
            more = Gtk.Button(label=ADVANCED[0], relief=Gtk.ReliefStyle.NONE, margin=10)
            more.get_style_context().add_class("cp-link")
            more.connect("clicked", lambda _: launch(ADVANCED[1]))
            sidebar.pack_start(more, False, False, 0)

        bar, self.page_title, self.back_button, self.forward_button = look.toolbar(
            self, self.go_back, self.go_forward)
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        page.pack_start(bar, False, False, 0)
        page.pack_start(self.stack, True, True, 0)
        layout = Gtk.Box()
        layout.pack_start(sidebar, False, False, 0)
        layout.pack_start(page, True, True, 0)
        self.add(layout)
        self.show_all()
        self.open("home")
        self.side.get_selected_row().grab_focus()

    # --- Pages ---

    def framed(self, title, content):
        # The page's name is in the toolbar, like a Mac
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18, margin_start=26, margin_end=26,
                      margin_top=4, margin_bottom=24)
        look.group_cards(content)
        box.pack_start(content, True, True, 0)
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.add(box)
        return scroll

    def add_page(self, key, title, icon, content):
        self.titles[key] = title
        self.stack.add_named(self.framed(title, content), key)
        line = Gtk.ListBoxRow()
        line.key = key
        box = Gtk.Box(spacing=10)
        box.pack_start(look.chip(key), False, False, 0)
        box.pack_start(label(title), True, True, 0)
        line.add(box)
        self.side.add(line)

    def home(self):
        words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4, valign=Gtk.Align.CENTER)
        words.pack_start(self.home_title, False, False, 0)
        words.pack_start(self.home_detail, False, False, 0)
        view = Gtk.Button(label="View updates", valign=Gtk.Align.CENTER)
        view.connect("clicked", lambda _: self.open("updates"))
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=18)
        box.pack_start(card(row(self.home_icon, words, view)), False, False, 0)
        box.pack_start(tiles(
            tile(title, ", ".join(entry[0] for entry in entries[:3]), icon, lambda key=key: self.open(key))
            for key, title, icon, entries in [
                ("security", "Security", "security-high", [("Firewall, backups and restore points",)]),
                ("wifi", "Wi-Fi", "network-wireless", [("Connect to the internet",)]), *self.pages,
                ("power", power_title(), "battery" if is_laptop() else "preferences-system-power",
                 [("Battery, power mode and lid",) if is_laptop() else ("Power saver and performance",)]),
                ("accounts", "Accounts", "system-users", [("Add people and change passwords",)]),
                ("time", "Date and time", "preferences-system-time", [("Clock and timezone",)])]), False, False, 0)
        return box

    def update_summary(self, icon, title, detail):
        self.home_icon.set_from_icon_name(icon, Gtk.IconSize.DND)
        self.home_title.set_text(title)
        self.home_detail.set_text(detail)

    def about(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        name = label(system.os_release().get("PRETTY_NAME", ""), "cp-heading")
        words = Gtk.Box(valign=Gtk.Align.CENTER)
        words.pack_start(name, False, False, 0)
        box.pack_start(card(row(Gtk.Image(icon_name="mydistro", pixel_size=64), words)), False, False, 0)
        grid = Gtk.Grid(column_spacing=28, row_spacing=10)
        for number, (title, value) in enumerate(system.about()):
            grid.attach(label(title, "dim-label"), 0, number, 1, 1)
            text = label(value, wrap=True)
            text.set_selectable(True)
            text.set_can_focus(False)
            grid.attach(text, 1, number, 1, 1)
        box.pack_start(card(grid), False, False, 0)
        used, words = system.disk()
        storage = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        storage.pack_start(label("Storage"), False, False, 0)
        storage.pack_start(Gtk.ProgressBar(fraction=used), False, False, 0)
        storage.pack_start(label(words, "dim-label"), False, False, 0)
        box.pack_start(card(storage), False, False, 0)
        return box

    def entry_tile(self, entry):
        title, detail, icon, command, _words = entry
        return tile(title, detail, icon, lambda: launch(command))

    # --- Getting around ---

    def open(self, key):
        for line in self.side.get_children():
            if line.key == key:
                self.search.set_text("") if hasattr(self, "search") else None
                self.side.select_row(line)
                self.show_page(key)

    def selected(self, _list, line):
        if line:
            self.show_page(line.key)

    def show_page(self, key, remember=True):
        now = self.stack.get_visible_child_name()
        if remember and now and now != key and now != "search":
            self.back_list.append(now)
            self.forward_list.clear()
        self.stack.set_visible_child_name(key)
        if hasattr(self, "page_title"):
            self.page_title.set_text(self.titles.get(key, "Search results" if key == "search" else ""))
            self.back_button.set_sensitive(bool(self.back_list))
            self.forward_button.set_sensitive(bool(self.forward_list))

    def travel(self, source, target):
        if not source:
            return
        now = self.stack.get_visible_child_name()
        key = source.pop()
        if now and now != "search":
            target.append(now)
        for line in self.side.get_children():
            if line.key == key:
                self.side.handler_block_by_func(self.selected)
                self.side.select_row(line)
                self.side.handler_unblock_by_func(self.selected)
        self.show_page(key, remember=False)

    def go_back(self):
        self.travel(self.back_list, self.forward_list)

    def go_forward(self):
        self.travel(self.forward_list, self.back_list)

    def group_gap(self, row, before):
        """A small gap between the sidebar's groups, like a Mac."""
        group = lambda r: next((i for i, g in enumerate(look.GROUPS) if r.key in g), len(look.GROUPS))  # noqa: E731
        if before and group(before) != group(row):
            if not row.get_header():
                row.set_header(Gtk.Box(height_request=8))
        else:
            row.set_header(None)

    def matches(self):
        wanted = self.search.get_text().lower().split()
        found = []
        for key, title, icon, words in OWN_PAGES:
            if all(word in words for word in wanted):
                found.append((title, "Open this page", icon, lambda key=key: self.open(key)))
        for _key, page, _icon, entries in self.pages:
            for title, detail, icon, command, words in entries:
                text = f"{title} {detail} {page} {words}".lower()
                if all(word in text for word in wanted):
                    found.append((title, detail, icon, lambda command=command: launch(command)))
        return found

    def searched(self, _entry):
        if not self.search.get_text().strip():
            line = self.side.get_selected_row()
            if self.stack.get_visible_child_name() == "search":
                self.open(line.key if line else "home")
            return
        for child in self.results.get_children():
            child.destroy()
        found = self.matches()
        self.results.pack_start(tiles(tile(*match) for match in found) if found
                                else label("Nothing found. Try a different word.", "dim-label"), False, False, 0)
        self.results.show_all()
        self.side.unselect_all()
        self.show_page("search", remember=False)

    def open_first_result(self, _entry):
        found = self.matches() if self.search.get_text().strip() else []
        if found:
            found[0][3]()

    def typed(self, _window, event):
        """Start typing anywhere (except in another text box) to search."""
        if not isinstance(self.get_focus(), Gtk.Entry) and not event.state & (Gdk.ModifierType.CONTROL_MASK | Gdk.ModifierType.MOD1_MASK):
            letter = chr(Gdk.keyval_to_unicode(event.keyval) or 0)
            if letter.isalnum():
                self.search.grab_focus_without_selecting()
                return self.search.handle_event(event)
        return False


class App(Gtk.Application):
    def __init__(self):
        super().__init__(application_id="org.mydistro.ControlPanel",
                         flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
        self.window = None

    def do_command_line(self, command_line):
        arguments = command_line.get_arguments()[1:]
        if not self.window:
            look.follow_mode()
            self.window = Window(self)
            self.window.connect("destroy", lambda _: setattr(self, "window", None))
        if arguments:
            self.window.open(arguments[0])
        self.window.present()
        return 0


GLib.set_prgname("mydistro-control-panel")
# The window's class must match the app's .desktop file, or the dock shows it as a
# separate, unknown app instead of lighting up the pinned Control Panel icon.
Gdk.set_program_class("mydistro-control-panel")
sys.exit(App().run(sys.argv))
