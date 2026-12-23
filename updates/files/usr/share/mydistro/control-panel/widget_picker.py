"""Widgets page: choose which desktop widgets show (up to 7) and their order.

Each chosen widget gets a number, 1 to 7. The desktop puts them in a grid two cells
wide, in that order, so nothing overlaps: small = 1x1, medium = 2x1, large = 2x2
(see /usr/share/mydistro/widget_layout.py). Add only shows when there's room left
on this screen. The choice is kept in
~/.config/mydistro/widgets.json, which the widgets program
(/usr/libexec/mydistro/widgets) watches, so changes show straight away.
"""
import json
import os
import subprocess

import sys

from gi.repository import Gdk, GLib, Gtk

from widgets import card, label, row

sys.path.insert(0, "/usr/share/mydistro")
import widget_layout as layout  # noqa: E402  (the same layout the desktop uses)

CONF = os.path.join(GLib.get_home_dir(), ".config/mydistro")
CHOICES = os.path.join(CONF, "widgets.json")
TOOL = "/usr/libexec/mydistro/appearance"
MOST = 7
DEFAULT_ORDER = ["weather", "clock", "music", "calendar", "welcome"]
DEFAULT_CITIES = ["London", "New York", "Tokyo"]

# key: (name, size, what it shows). Keep in step with KINDS in the widgets program.
ALL = {
    "clock": ("Clock", "small", "The time, with a ring that fills up each minute"),
    "music": ("Music", "small", "What's playing, with play, back and next"),
    "battery": ("Battery", "small", "Battery level, time left and power mode"),
    "system": ("System", "small", "How busy the processor, graphics, memory and disk are"),
    "world-clocks": ("World clocks", "small", "The time in three cities you choose"),
    "status": ("Zack OS status", "small", "Your version, and whether an update is ready"),
    "weather": ("Weather", "medium", "The temperature and the next few hours"),
    "calendar": ("Calendar", "medium", "This month and the next holidays"),
    "welcome": ("Welcome", "medium", "\u201cHave a good day!\u201d in a new language each time"),
    "quick-controls": ("Quick controls", "medium", "Wi-Fi, Bluetooth, Dark mode, Do Not Disturb and volume"),
    "photos": ("Photos", "large", "A slideshow of your Pictures folder"),
    "news": ("News", "large", "The top stories from BBC News"),
}
SIZES = (("small", "Small", "1 \u00d7 1: one cell"),
         ("medium", "Medium", "2 \u00d7 1: both cells across, one row"),
         ("large", "Large", "2 \u00d7 2: both cells across, two rows"))
GRID = {"small": "1\u00d71", "medium": "2\u00d71", "large": "2\u00d72"}
CITIES = ["London", "Paris", "Berlin", "Madrid", "Rome", "Istanbul", "Moscow", "Dubai", "Lagos", "Nairobi",
          "Cairo", "Johannesburg", "Mumbai", "Karachi", "Dhaka", "Bangkok", "Singapore", "Hong Kong",
          "Beijing", "Seoul", "Tokyo", "Sydney", "Auckland", "New York", "Toronto", "Chicago",
          "Los Angeles", "Mexico City", "S\u00e3o Paulo", "Buenos Aires", "Kingston"]


def load():
    try:
        with open(CHOICES) as file:
            data = json.load(file)
    except (OSError, ValueError):
        data = {}
    order = []
    for key in data.get("order", DEFAULT_ORDER):
        if key in ALL and key not in order:
            order.append(key)
    data["order"] = order[:MOST]
    data.setdefault("cities", list(DEFAULT_CITIES))
    return data


def save(data):
    os.makedirs(CONF, exist_ok=True)
    with open(CHOICES + ".new", "w") as file:
        json.dump(data, file, indent=1)
    os.replace(CHOICES + ".new", CHOICES)


def words(title, detail):
    box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    box.pack_start(label(title), False, False, 0)
    if detail:
        box.pack_start(label(detail, "dim-label", wrap=True), False, False, 0)
    return box


def badge(text, kind="cp-number"):
    tag = Gtk.Label(label=text, valign=Gtk.Align.CENTER)
    tag.get_style_context().add_class(kind)
    return tag


def icon_button(icon, tip, action, sensitive=True):
    button = Gtk.Button(valign=Gtk.Align.CENTER, tooltip_text=tip, sensitive=sensitive)
    button.add(Gtk.Image(icon_name=icon, pixel_size=14))
    button.get_style_context().add_class("cp-small-button")
    button.connect("clicked", lambda _b: action())
    return button


def screen_area():
    display = Gdk.Display.get_default()
    monitor = display.get_primary_monitor() or display.get_monitor(0)
    a = monitor.get_workarea()
    dpi = Gtk.Settings.get_default().get_property("gtk-xft-dpi")
    prefer = max(1.0, min(2.0, dpi / 1024 / 96)) if dpi and dpi > 0 else 1.0
    return (0, 0, a.width, a.height), prefer


class Preview(Gtk.DrawingArea):
    """The widget grid, shrunk: two cells wide, with each widget's number in the
    cells it takes. Worked out by the same code the desktop uses
    (/usr/share/mydistro/widget_layout.py), for this screen."""
    def __init__(self, order):
        super().__init__(halign=Gtk.Align.CENTER, valign=Gtk.Align.START)
        self.area, prefer = screen_area()
        self.order = order
        self.zoom, self.box, self.spots, self.grid = layout.arrange(order, self.area, prefer)
        # All the rows this screen can hold at the widgets' size, so you can see how
        # much room is left (widgets never shrink to fit more in)
        z = self.zoom
        self.full_rows = max(1, int((self.area[3] - layout.MARGIN_TOP - layout.MARGIN_BOTTOM + layout.GAP * z)
                                    // ((layout.CELL_H + layout.GAP) * z)))
        self.cell = 40
        rows = max(self.full_rows, max((r + h for _c, r, _w, h in self.grid.values()), default=1))
        self.set_size_request(2 * self.cell + 6, rows * self.cell + (rows - 1) * 6)
        self.connect("draw", self.draw)

    def left_off(self):
        return [ALL[key][0] for key in self.order if self.spots.get(key) is None]

    def draw(self, _area, cr):
        c, g = self.cell, 6
        accent = (0.18, 0.48, 1.0)

        def rounded(x, y, w, h, r=5):
            cr.new_sub_path()
            cr.arc(x + w - r, y + r, r, -1.5708, 0)
            cr.arc(x + w - r, y + h - r, r, 0, 1.5708)
            cr.arc(x + r, y + h - r, r, 1.5708, 3.1416)
            cr.arc(x + r, y + r, r, 3.1416, 4.7124)
            cr.close_path()
        # Empty cells that fit on this screen
        cr.set_dash([3, 3])
        cr.set_line_width(1)
        taken = {(col + i, row + j) for col, row, w, h in self.grid.values() for i in range(w) for j in range(h)}
        for row in range(self.full_rows):
            for col in range(2):
                if (col, row) in taken:
                    continue
                rounded(col * (c + g) + 0.5, row * (c + g) + 0.5, c - 1, c - 1)
                cr.set_source_rgba(*accent, 0.35)
                cr.stroke()
        cr.set_dash([])
        for key in self.order:
            col, row, cols, rows = self.grid[key]
            x, y = col * (c + g), row * (c + g)
            w, h = cols * c + (cols - 1) * g, rows * c + (rows - 1) * g
            fits = self.spots.get(key) is not None
            rounded(x, y, w, h)
            cr.set_source_rgba(*(accent if fits else (0.9, 0.3, 0.3)), 0.25)
            cr.fill_preserve()
            cr.set_source_rgba(*(accent if fits else (0.9, 0.3, 0.3)), 0.85)
            cr.stroke()
            number = str(self.order.index(key) + 1)
            cr.select_font_face("Inter", 0, 1)
            cr.set_font_size(13)
            ext = cr.text_extents(number)
            cr.move_to(x + w / 2 - ext.width / 2 - ext.x_bearing, y + h / 2 - ext.height / 2 - ext.y_bearing)
            cr.show_text(number)


class WidgetsPage(Gtk.Box):
    def __init__(self):
        super().__init__(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.body = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        self.pack_start(self.body, False, False, 0)
        self.build()

    def change(self, data):
        save(data)
        self.build()

    def build(self):
        for child in self.body.get_children():
            self.body.remove(child)
        data = load()
        order = data["order"]

        shown = Gtk.Switch(active=not os.path.exists(os.path.join(CONF, "no-widgets")), valign=Gtk.Align.CENTER)
        shown.connect("notify::active",
                      lambda s, _p: subprocess.Popen([TOOL, "widgets", "on" if s.get_active() else "off"]))
        self.body.pack_start(card(row(words("Show widgets on the desktop", "Glass cards down the left of "
                                            "the desktop. Pick up to 7 below."), shown)), False, False, 0)

        # --- On your desktop, numbered ---
        heading = label(f"On your desktop \u2014 {len(order)} of {MOST}", "cp-subheading")
        self.body.pack_start(heading, False, False, 0)
        lines = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=0)
        lines.get_style_context().add_class("cp-group")
        if not order:
            lines.pack_start(card(label("No widgets yet. Add some below.", "dim-label")), False, False, 0)
        for i, key in enumerate(order):
            name, size, _what = ALL[key]

            def move(step, i=i):
                new = list(order)
                new[i], new[i + step] = new[i + step], new[i]
                self.change(dict(data, order=new))

            def remove(key=key):
                self.change(dict(data, order=[k for k in order if k != key]))
            parts = Gtk.Box(spacing=12)
            parts.pack_start(badge(str(i + 1)), False, False, 0)
            parts.pack_start(label(name), True, True, 0)
            parts.pack_start(badge(f"{size.capitalize()} {GRID[size]}", "cp-size"), False, False, 0)
            parts.pack_start(icon_button("go-up-symbolic", "Move up", lambda: move(-1), i > 0), False, False, 0)
            parts.pack_start(icon_button("go-down-symbolic", "Move down", lambda: move(1), i < len(order) - 1),
                             False, False, 0)
            parts.pack_start(icon_button("list-remove-symbolic", "Remove", remove), False, False, 0)
            lines.pack_start(card(parts), False, False, 0)

        columns = Gtk.Box(spacing=24)
        columns.pack_start(lines, True, True, 0)
        if order:
            side = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8, valign=Gtk.Align.START)
            side.pack_start(label("How they'll sit", "dim-label"), False, False, 0)
            preview = Preview(order)
            side.pack_start(preview, False, False, 0)
            side.pack_start(label("Two cells across. The dashed\ncells are the room left\non this screen.",
                                  "dim-label"), False, False, 0)
            missing = preview.left_off()
            if missing:
                side.pack_start(label("Too many for this screen, so left off:\n" + ", ".join(missing),
                                      "dim-label", wrap=True), False, False, 0)
            columns.pack_start(side, False, False, 0)
        self.body.pack_start(columns, False, False, 0)
        area, prefer = screen_area()
        if len(order) >= MOST:
            self.body.pack_start(label("That's the most (7). Remove one to add another.", "dim-label"),
                                 False, False, 0)

        # --- World clocks: the three cities ---
        if "world-clocks" in order:
            cities = (data.get("cities") or DEFAULT_CITIES)[:3]
            pickers = Gtk.Box(spacing=8)
            for n in range(3):
                pick = Gtk.ComboBoxText(valign=Gtk.Align.CENTER)
                for city in CITIES:
                    pick.append(city, city)
                pick.set_active_id(cities[n] if n < len(cities) else DEFAULT_CITIES[n])

                def chose(combo, n=n):
                    new = list(cities) + DEFAULT_CITIES[len(cities):]
                    new[n] = combo.get_active_id()
                    save(dict(load(), cities=new[:3]))
                pick.connect("changed", chose)
                pickers.pack_start(pick, False, False, 0)
            self.body.pack_start(card(row(words("World clocks", "The three cities it shows."), pickers)),
                                 False, False, 0)

        # --- Add widgets, by size ---
        for size, title, note in SIZES:
            self.body.pack_start(label(f"{title} widgets \u2014 {GRID[size]}", "cp-subheading"), False, False, 0)
            group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
            group.get_style_context().add_class("cp-group")
            for key, (name, kind, what) in ALL.items():
                if kind != size:
                    continue
                if key in order:
                    action = Gtk.Label(label=f"On the desktop \u2014 {order.index(key) + 1}", valign=Gtk.Align.CENTER)
                    action.get_style_context().add_class("dim-label")
                elif len(order) < MOST and not layout.room_for(order, key, area, prefer):
                    action = Gtk.Label(label="No room", valign=Gtk.Align.CENTER,
                                       tooltip_text="Not enough space left on this screen. Remove a widget, "
                                                    "or pick a smaller one.")
                    action.get_style_context().add_class("dim-label")
                else:
                    action = Gtk.Button(label="Add", valign=Gtk.Align.CENTER, sensitive=len(order) < MOST)
                    action.connect("clicked", lambda _b, key=key: self.change(dict(data, order=order + [key])))
                group.pack_start(card(row(words(name, what), action)), False, False, 0)
            self.body.pack_start(group, False, False, 0)
            self.body.pack_start(label(note, "dim-label"), False, False, 0)

        reset = Gtk.Button(label="Back to the usual widgets", halign=Gtk.Align.START, relief=Gtk.ReliefStyle.NONE)
        reset.get_style_context().add_class("cp-link")
        reset.connect("clicked", lambda _b: self.change(dict(data, order=list(DEFAULT_ORDER))))
        self.body.pack_start(reset, False, False, 0)
        self.body.show_all()
