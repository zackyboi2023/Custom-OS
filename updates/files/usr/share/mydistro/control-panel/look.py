"""How Control Panel looks: like System Settings on a Mac, in Zack OS's frosted glass.

  - red / yellow / green window buttons at the top left
  - a floating glass sidebar, with your account at the top and coloured icons in
    small groups
  - the page's name in the toolbar, with back and forward
  - settings grouped in rounded boxes with thin lines between the rows

Follows Light and Dark by itself. To change a colour, edit LIGHT or DARK; to change
a sidebar icon, edit CHIPS; the sidebar's groups are GROUPS. The glass blur and the
window's shadow come from KWin, asked for by /usr/libexec/mydistro/window-helper (its
GLASS list); the rounded corners are drawn here (border-radius below, the same as there).
"""
import os
import pwd

import cairo
from gi.repository import Gdk, GdkPixbuf, GLib, Gtk

ACCENT = "#2F7BFF"
# Everyone's picture until they choose one: the same in Light and Dark
DEFAULT_PICTURE = "/usr/share/mydistro/avatars/default.png"
PICTURES = "/usr/share/mydistro/avatars"          # the built-in ones to pick from
FONT = '"Inter", "Noto Sans", sans-serif'

LIGHT = dict(window="rgba(244, 246, 251, 0.86)", side="rgba(255, 255, 255, 0.55)",
             side_edge="rgba(255, 255, 255, 0.95)", card="rgba(255, 255, 255, 0.80)",
             card_hover="rgba(255, 255, 255, 0.95)", edge="rgba(15, 31, 61, 0.06)",
             line="rgba(15, 31, 61, 0.08)", text="#0F1F3D", dim="#5B6A86",
             field="rgba(15, 31, 61, 0.06)", button="rgba(255, 255, 255, 0.95)",
             button_hover="#FFFFFF", button_edge="rgba(15, 31, 61, 0.14)", off="rgba(15, 31, 61, 0.14)",
             row_hover="rgba(15, 31, 61, 0.05)", idle_light="#CDCFD6", glyph="rgba(0, 0, 0, 0.55)")
DARK = dict(window="rgba(24, 27, 48, 0.88)", side="rgba(255, 255, 255, 0.07)",
            side_edge="rgba(255, 255, 255, 0.12)", card="rgba(255, 255, 255, 0.07)",
            card_hover="rgba(255, 255, 255, 0.12)", edge="rgba(255, 255, 255, 0.06)",
            line="rgba(255, 255, 255, 0.08)", text="#F2F4FF", dim="rgba(225, 230, 255, 0.62)",
            field="rgba(255, 255, 255, 0.08)", button="rgba(255, 255, 255, 0.12)",
            button_hover="rgba(255, 255, 255, 0.18)", button_edge="rgba(255, 255, 255, 0.08)",
            off="rgba(255, 255, 255, 0.20)", row_hover="rgba(255, 255, 255, 0.07)",
            idle_light="#4A4D5E", glyph="rgba(0, 0, 0, 0.60)")

# Sidebar icons: page -> (colour of the rounded square, icon names to try in order)
CHIPS = {
    "home": ("#5F8CFF", ["go-home-symbolic", "user-home-symbolic"]),
    "updates": ("#FF9F43", ["software-update-available-symbolic", "view-refresh-symbolic"]),
    "security": ("#22B573", ["security-high-symbolic", "channel-secure-symbolic"]),
    "wifi": ("#2F7BFF", ["network-wireless-symbolic", "network-wireless-signal-excellent-symbolic"]),
    "display": ("#5B6CFF", ["video-display-symbolic", "computer-symbolic"]),
    "network": ("#2D9CDB", ["bluetooth-active-symbolic", "network-workgroup-symbolic"]),
    "devices": ("#7A869E", ["input-keyboard-symbolic", "input-mouse-symbolic"]),
    "personalise": ("#A463FF", ["preferences-desktop-appearance-symbolic", "applications-graphics-symbolic"]),
    "apps": ("#3FB5E8", ["view-app-grid-symbolic", "view-grid-symbolic", "applications-other-symbolic"]),
    "power": ("#2BB24C", ["battery-full-symbolic", "system-shutdown-symbolic"]),
    "accounts": ("#FF6B8A", ["system-users-symbolic", "avatar-default-symbolic"]),
    "time": ("#FF8A3D", ["preferences-system-time-symbolic", "alarm-symbolic"]),
    "about": ("#8E8E93", ["help-about-symbolic", "dialog-information-symbolic"]),
    "widgets": ("#14B8A6", ["view-grid-symbolic", "view-app-grid-symbolic", "preferences-desktop-symbolic"]),
}

# The sidebar's groups, top to bottom, with a small gap between groups (like a Mac)
GROUPS = [["home"], ["wifi", "network"], ["display", "widgets", "personalise", "devices", "power"],
          ["apps", "accounts", "time"], ["updates", "security", "about"]]

CSS = """
/* The window: frosted glass with no title bar */
.cp-window, .cp-window.csd, .cp-window.solid-csd {
    background-color: {window}; color: {text}; font-family: {font};
}
/* Rounded corners: GTK draws them (KWin puts the frosted glass and the shadow behind,
   through /usr/libexec/mydistro/window-helper, which knows these radii) */
.cp-window { border-radius: 22px; }
.cp-window decoration { border-radius: 22px; box-shadow: none; margin: 0; border: none; }
.cp-no-titlebar { min-height: 0; padding: 0; margin: 0; background: none; border: none; box-shadow: none; }
.cp-window label { color: {text}; text-shadow: none; }
.cp-window .dim-label, .cp-window .dim-label label { color: {dim}; opacity: 1; }
.cp-window scrolledwindow, .cp-window viewport, .cp-window stack,
.cp-window list, .cp-window flowbox, .cp-window flowboxchild {
    background-color: transparent; background-image: none; border: none;
}

/* Red / yellow / green window buttons. Their symbols show when you point at them,
   and they go grey when the window isn't the one you're using. */
button.cp-light {
    min-width: 13px; min-height: 13px; padding: 0; margin: 0 4px 0 0; border-radius: 50%;
    border: 1px solid rgba(0, 0, 0, 0.12); background-image: none; box-shadow: none;
}
button.cp-light label { color: transparent; font-size: 9px; font-weight: bold; margin-top: -1px; }
.cp-lights:hover button.cp-light label { color: {glyph}; }
button.cp-close { background-color: #FF5F57; }
button.cp-minimise { background-color: #FEBC2E; }
button.cp-zoom { background-color: #28C840; }
.cp-window:backdrop button.cp-light { background-color: {idle_light}; border-color: transparent; }

/* The floating sidebar */
.cp-sidebar {
    background-color: {side}; border: 1px solid {side_edge}; border-radius: 18px;
    margin: 8px 0 8px 8px; box-shadow: 0 2px 10px rgba(10, 20, 60, 0.08);
}
.cp-account { padding: 6px 8px; margin: 0 10px 6px; border-radius: 10px; }
.cp-account:hover { background-color: {row_hover}; }
.cp-account-name { font-weight: 600; }
.cp-account-note { font-size: 0.85em; color: {dim}; }
.cp-side row {
    padding: 3px 8px; margin: 0 10px; border-radius: 8px; min-height: 24px;
    background-color: transparent; color: {text}; outline: none;
}
.cp-side row:hover { background-color: {row_hover}; }
.cp-side row:selected, .cp-side row:selected:hover { background-color: {accent}; }
.cp-side row:selected label { color: #FFFFFF; }
.cp-side row label { font-weight: 500; }
.cp-chip { border-radius: 6px; min-width: 22px; min-height: 22px; }
.cp-chip image { color: #FFFFFF; }
{chips}

/* Search box */
.cp-window entry {
    border-radius: 9px; background-color: {field}; background-image: none;
    border: none; box-shadow: none; color: {text}; min-height: 30px;
}
.cp-window entry image { color: {dim}; }

/* Toolbar: back / forward and the page's name */
.cp-toolbar { min-height: 52px; padding: 0 18px; }
.cp-page-title { font-weight: 700; font-size: 1.15em; margin-left: 6px; }
button.cp-nav {
    min-width: 28px; min-height: 28px; padding: 0; border-radius: 8px;
    background-color: transparent; background-image: none; border: none; box-shadow: none;
}
button.cp-nav:hover { background-color: {row_hover}; }
button.cp-nav image { color: {text}; }
button.cp-nav:disabled image { color: {off}; }

/* Pages: settings in rounded groups with thin lines between the rows */
.cp-title      { font-size: 1.6em; font-weight: 700; }
.cp-heading    { font-size: 1.15em; font-weight: 600; }
.cp-subheading { font-weight: 700; font-size: 0.95em; margin: 10px 0 0 4px; }
.cp-strong     { font-weight: bold; }
.cp-card, .cp-group, .cp-window button.cp-tile {
    background-color: {card}; background-image: none; border-radius: 14px;
    border: 1px solid {edge}; box-shadow: none;
}
.cp-card       { padding: 12px 16px; }
.cp-group .cp-card {
    background-color: transparent; border: none; border-radius: 0;
    border-bottom: 1px solid {line}; margin: 0 0 0 16px; padding-left: 0;
}
.cp-group .cp-card:last-child { border-bottom: none; }
.cp-window button.cp-tile { padding: 12px 14px; color: {text}; }
.cp-window button.cp-tile:hover { background-color: {card_hover}; }
.cp-tile:focus { box-shadow: inset 0 0 0 2px {accent}; }

/* Buttons, switches and lists */
.cp-window button:not(.cp-tile):not(.cp-light):not(.cp-nav):not(.cp-account):not(.flat):not(.suggested-action):not(.destructive-action):not(.cp-picture-choice) {
    border-radius: 8px; background-color: {button}; background-image: none;
    border: 1px solid {button_edge}; box-shadow: 0 1px 1px rgba(0, 0, 0, 0.04);
    color: {text}; padding: 4px 12px;
}
.cp-window button:not(.cp-tile):not(.cp-light):not(.cp-nav):not(.cp-account):not(.flat):not(.suggested-action):not(.destructive-action):not(.cp-picture-choice):hover {
    background-color: {button_hover};
}
.cp-window button label { color: inherit; }
.cp-window button.suggested-action { background-color: {accent}; color: #FFFFFF; border-color: {accent}; }
.cp-window button.destructive-action { background-color: #E5484D; color: #FFFFFF; border-color: #E5484D; }
.cp-window combobox button { padding: 4px 10px; }
.cp-window button.flat:not(.cp-tile):not(.cp-account), .cp-window button.cp-link {
    background-color: transparent; background-image: none; border: none; box-shadow: none;
    border-radius: 8px; color: {accent};
}
.cp-window button.cp-link label { color: {accent}; }
.cp-window button.flat:not(.cp-tile):not(.cp-account):hover, .cp-window button.cp-link:hover {
    background-color: {row_hover};
}

.cp-window switch {
    border-radius: 13px; background-color: {off}; background-image: none;
    border: none; box-shadow: none; min-width: 42px; min-height: 24px; padding: 0;
    color: transparent; font-size: 0;
}
.cp-window switch:checked { background-color: {accent}; }
.cp-window switch slider {
    border-radius: 50%; min-width: 20px; min-height: 20px; margin: 2px;
    background-color: #FFFFFF; background-image: none; border: none;
    box-shadow: 0 1px 3px rgba(0, 0, 0, 0.25);
}
.cp-window switch image { color: transparent; }

.cp-window progressbar trough, .cp-window levelbar trough {
    border-radius: 6px; background-color: {off}; background-image: none; border: none; min-height: 8px;
}
.cp-window progressbar progress, .cp-window levelbar block.filled {
    border-radius: 6px; background-color: {accent}; background-image: none; border: none; min-height: 8px;
}
.cp-window .linked > button:checked { background-color: {accent}; color: #FFFFFF; }
.cp-window scrollbar { background-color: transparent; border: none; }

/* Pop-ups (dialogs) in the same glass, with a red close light and a title */
.cp-window.cp-dialog { border-radius: 16px; }
.cp-dialog decoration { border-radius: 16px; box-shadow: none; margin: 0; border: none; }
.cp-dialog-bar { min-height: 38px; padding: 0 12px; background-color: {window}; border-radius: 16px 16px 0 0;
    border-radius: 16px 16px 0 0; }
.cp-window button.suggested-action:disabled { opacity: 0.45; }
.cp-dialog filechooser actionbar, .cp-dialog filechooser actionbar > revealer > box,
.cp-dialog .dialog-action-box, .cp-dialog .dialog-action-area {
    background: none; border: none; box-shadow: none;
}
.cp-dialog-title { font-weight: 700; }
.cp-dialog .dialog-action-area, .cp-dialog buttonbox { margin: 0 14px 14px; }
.cp-dialog messagedialog .titlebar, .cp-dialog .message-area { padding: 6px 20px 4px; }
.cp-dialog label.title { font-weight: 700; font-size: 1.1em; }
.cp-dialog radiobutton radio, .cp-dialog checkbutton check { border-radius: 50%; }
.cp-dialog checkbutton check { border-radius: 5px; }
.cp-dialog radiobutton radio:checked, .cp-dialog checkbutton check:checked {
    background-color: {accent}; background-image: none; border-color: {accent}; color: #FFFFFF;
}
.cp-window button.cp-picture-choice { border-radius: 50%; padding: 3px; background: none;
    border: 3px solid transparent; box-shadow: none; }
.cp-window button.cp-picture-choice:hover { border-color: alpha({accent}, 0.4); }
.cp-window flowboxchild:hover, .cp-window flowboxchild:selected { background: none; }
.cp-window button.cp-picture-choice.chosen { border-color: {accent}; }

/* Widgets page: the position numbers, size labels and small buttons */
.cp-number {
    background-color: {accent}; color: #FFFFFF; border-radius: 11px; min-width: 22px; min-height: 22px;
    font-weight: 700; font-size: 0.9em;
}
.cp-window label.cp-number { color: #FFFFFF; }
.cp-size { background-color: {field}; border-radius: 8px; padding: 2px 8px; font-size: 0.85em; color: {dim}; }
.cp-window button.cp-small-button { padding: 4px 6px; min-width: 0; min-height: 0; }
.cp-window scrollbar slider { border-radius: 8px; background-color: {off}; min-width: 6px; }
"""


def lighter(colour, amount=0.28):
    r, g, b = (int(colour[i:i + 2], 16) for i in (1, 3, 5))
    return "#%02X%02X%02X" % tuple(round(c + (255 - c) * amount) for c in (r, g, b))


def dark_now():
    name = Gtk.Settings.get_default().get_property("gtk-theme-name") or ""
    return "dark" in name.lower()


_provider = None


def apply_style(*_):
    """Loads the look for the current mode; called again when Light/Dark changes."""
    global _provider
    colours = dict(DARK if dark_now() else LIGHT, accent=ACCENT, font=FONT)
    # Mac-style icons: a soft top-to-bottom shine on each colour
    chips = "\n".join(f".cp-chip-{key} {{ background-image: linear-gradient(to bottom, {lighter(c)}, {c}); }}"
                      for key, (c, _n) in CHIPS.items())
    css = CSS.replace("{chips}", chips)
    for key, value in colours.items():
        css = css.replace("{" + key + "}", value)
    provider = Gtk.CssProvider()
    provider.load_from_data(css.encode())
    screen = Gdk.Screen.get_default()
    if _provider:
        Gtk.StyleContext.remove_provider_for_screen(screen, _provider)
    Gtk.StyleContext.add_provider_for_screen(screen, provider, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
    _provider = provider


def follow_mode():
    apply_style()
    Gtk.Settings.get_default().connect("notify::gtk-theme-name", apply_style)


# --- Pieces of the window ---

def no_titlebar():
    """An empty title bar: GTK then lets the window draw its own top, which is
    the traffic lights in the sidebar and the toolbar over the page."""
    bar = Gtk.Box()
    bar.get_style_context().add_class("cp-no-titlebar")
    bar.set_size_request(-1, 0)
    return bar


def draggable(widget, window):
    """Moves the window when you drag this part, and double-click fills the screen."""
    box = Gtk.EventBox(visible_window=False)
    box.add(widget)

    def pressed(_box, event):
        if event.button != 1:
            return False
        if event.type == Gdk.EventType._2BUTTON_PRESS:
            window.unmaximize() if window.is_maximized() else window.maximize()
        else:
            window.begin_move_drag(event.button, int(event.x_root), int(event.y_root), event.time)
        return True
    box.connect("button-press-event", pressed)
    return box


def traffic_lights(window):
    lights = Gtk.Box(halign=Gtk.Align.START, valign=Gtk.Align.CENTER, margin_start=18, margin_top=14,
                     margin_bottom=8)
    lights.get_style_context().add_class("cp-lights")
    for kind, glyph, action in (("cp-close", "\u00d7", window.close),
                                ("cp-minimise", "\u2212", window.iconify),
                                ("cp-zoom", "+", lambda: window.unmaximize() if window.is_maximized()
                                 else window.maximize())):
        button = Gtk.Button(can_focus=False, valign=Gtk.Align.CENTER)
        button.add(Gtk.Label(label=glyph))
        for name in ("cp-light", kind):
            button.get_style_context().add_class(name)
        button.connect("clicked", lambda _b, action=action: action())
        lights.pack_start(button, False, False, 0)
    return lights


def chip(key):
    """The coloured rounded square with a white icon, for the sidebar."""
    colour, names = CHIPS.get(key, CHIPS["about"])
    theme = Gtk.IconTheme.get_default()
    name = next((n for n in names if theme.has_icon(n)), names[-1])
    box = Gtk.Box(valign=Gtk.Align.CENTER, hexpand=False)
    box.set_size_request(22, 22)
    box.get_style_context().add_class("cp-chip")
    box.get_style_context().add_class(f"cp-chip-{key}")
    box.set_center_widget(Gtk.Image(icon_name=name, pixel_size=13))
    return box


def real_name():
    try:
        name = pwd.getpwuid(os.getuid()).pw_gecos.split(",")[0].strip()
    except KeyError:
        name = ""
    return name or GLib.get_user_name()


def account_icon():
    """The picture AccountsService has for you (what the login screen shows)."""
    try:
        from gi.repository import Gio
        bus = Gio.bus_get_sync(Gio.BusType.SYSTEM)
        path = bus.call_sync("org.freedesktop.Accounts", "/org/freedesktop/Accounts",
                             "org.freedesktop.Accounts", "FindUserByName",
                             GLib.Variant("(s)", (GLib.get_user_name(),)), None, 0, 2000, None)[0]
        icon = bus.call_sync("org.freedesktop.Accounts", path, "org.freedesktop.DBus.Properties", "Get",
                             GLib.Variant("(ss)", ("org.freedesktop.Accounts.User", "IconFile")),
                             None, 0, 2000, None)[0]
        return icon
    except Exception:
        return ""


def picture_file():
    for path in (account_icon(), f"/var/lib/AccountsService/icons/{GLib.get_user_name()}",
                 os.path.expanduser("~/.face")):
        if os.path.isfile(path) and os.access(path, os.R_OK):
            return path
    return None


_AVATARS = []           # every picture of you on screen, to redraw when it changes


def refresh_avatars():
    """Call after your picture changes (only when you choose a new one)."""
    for load in list(_AVATARS):
        load()


def avatar(size=34):
    """The account picture in a circle (the Zack OS default until one is chosen)."""
    area = Gtk.DrawingArea(valign=Gtk.Align.CENTER)
    area.set_size_request(size, size)
    state = {"picture": None}

    def load():
        state["picture"] = None
        path = picture_file() or (DEFAULT_PICTURE if os.path.isfile(DEFAULT_PICTURE) else None)
        if path:
            try:
                state["picture"] = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, size * 2, size * 2, False)
            except GLib.Error:
                pass
        area.queue_draw()
    load()
    _AVATARS.append(load)
    area.connect("destroy", lambda _a: _AVATARS.remove(load) if load in _AVATARS else None)
    letter = (real_name()[:1] or "?").upper()

    def draw(_area, cr):
        cr.arc(size / 2, size / 2, size / 2, 0, 6.2832)
        cr.clip()
        picture = state["picture"]
        if picture:
            cr.scale(0.5, 0.5)
            Gdk.cairo_set_source_pixbuf(cr, picture, 0, 0)
            cr.paint()
            return
        shade = cairo.LinearGradient(0, 0, 0, size)
        shade.add_color_stop_rgb(0, 0.55, 0.62, 1.0)
        shade.add_color_stop_rgb(1, 0.18, 0.40, 0.95)
        cr.set_source(shade)
        cr.paint()
        cr.set_source_rgb(1, 1, 1)
        cr.select_font_face("Inter", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(size * 0.45)
        ext = cr.text_extents(letter)
        cr.move_to(size / 2 - ext.width / 2 - ext.x_bearing, size / 2 - ext.height / 2 - ext.y_bearing)
        cr.show_text(letter)
    area.connect("draw", draw)
    return area


def account_card(on_click):
    """Your picture and name at the top of the sidebar; opens Accounts."""
    button = Gtk.Button(relief=Gtk.ReliefStyle.NONE, can_focus=False)
    button.get_style_context().add_class("cp-account")
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER)
    name = Gtk.Label(label=real_name(), xalign=0, ellipsize=3)
    name.get_style_context().add_class("cp-account-name")
    note = Gtk.Label(label="Zack OS account", xalign=0)
    note.get_style_context().add_class("cp-account-note")
    words.pack_start(name, False, False, 0)
    words.pack_start(note, False, False, 0)
    inside = Gtk.Box(spacing=10)
    inside.pack_start(avatar(), False, False, 0)
    inside.pack_start(words, True, True, 0)
    button.add(inside)
    button.connect("clicked", lambda _b: on_click())
    return button


def toolbar(window, back, forward):
    """Back / forward and the page's name, over the page. Drag it to move the window."""
    bar = Gtk.Box(spacing=2)
    bar.get_style_context().add_class("cp-toolbar")
    buttons = []
    for icon, action in (("go-previous-symbolic", back), ("go-next-symbolic", forward)):
        button = Gtk.Button(can_focus=False, valign=Gtk.Align.CENTER)
        button.add(Gtk.Image(icon_name=icon, pixel_size=16))
        button.get_style_context().add_class("cp-nav")
        button.connect("clicked", lambda _b, action=action: action())
        bar.pack_start(button, False, False, 0)
        buttons.append(button)
    title = Gtk.Label(xalign=0, valign=Gtk.Align.CENTER)
    title.get_style_context().add_class("cp-page-title")
    bar.pack_start(title, True, True, 0)
    return draggable(bar, window), title, buttons[0], buttons[1]


def group_cards(box):
    """Puts settings that sit one after another into one rounded group with thin
    lines between them, like a Mac (instead of a separate card for each)."""
    if not isinstance(box, Gtk.Box) or box.get_orientation() != Gtk.Orientation.VERTICAL:
        return
    children = box.get_children()
    runs, run = [], []
    for child in children:
        if child.get_style_context().has_class("cp-card"):
            run.append(child)
        else:
            if len(run) > 1:
                runs.append(run)
            run = []
    if len(run) > 1:
        runs.append(run)
    for run in runs:
        position = box.get_children().index(run[0])
        group = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        group.get_style_context().add_class("cp-group")
        for card in run:
            box.remove(card)
            group.pack_start(card, False, False, 0)
        box.pack_start(group, False, False, 0)
        box.reorder_child(group, position)


def style_dialog(dialog, title=""):
    """Gives a pop-up Control Panel's look: the glass, its buttons and switches, and
    a top strip with the red close light and the title (drag it to move)."""
    for name in ("cp-window", "cp-dialog"):
        dialog.get_style_context().add_class(name)
    if title:
        dialog.set_title(title)
    bar = Gtk.Box()
    bar.get_style_context().add_class("cp-dialog-bar")
    close = Gtk.Button(can_focus=False, valign=Gtk.Align.CENTER)
    close.add(Gtk.Label(label="\u00d7"))
    for name in ("cp-light", "cp-close"):
        close.get_style_context().add_class(name)
    close.connect("clicked", lambda _b: dialog.response(Gtk.ResponseType.CANCEL)
                  if isinstance(dialog, Gtk.Dialog) else dialog.close())
    lights = Gtk.Box(valign=Gtk.Align.CENTER)
    lights.get_style_context().add_class("cp-lights")
    lights.pack_start(close, False, False, 0)
    bar.pack_start(lights, False, False, 0)
    name = Gtk.Label(label=title or "", hexpand=True)
    name.get_style_context().add_class("cp-dialog-title")
    bar.set_center_widget(name)
    if isinstance(dialog, Gtk.Dialog):
        area = dialog.get_action_area()           # room around Cancel / OK
        for side in ("start", "end", "bottom"):
            getattr(area, f"set_margin_{side}")(14)
        area.set_spacing(8)
    dialog.set_titlebar(draggable(bar, dialog))
    dialog.get_titlebar().show_all()
    return dialog
