"""Small building blocks shared by the pages."""
from gi.repository import Gtk, Pango


def label(text, style=None, wrap=False):
    widget = Gtk.Label(label=text, xalign=0)
    if style:
        widget.get_style_context().add_class(style)
    if wrap:
        widget.set_line_wrap(True)
        widget.set_line_wrap_mode(Pango.WrapMode.WORD_CHAR)
        widget.set_max_width_chars(60)
    return widget


def card(child):
    frame = Gtk.Box()
    frame.get_style_context().add_class("cp-card")
    frame.pack_start(child, True, True, 0)
    return frame


def row(*widgets):
    """Side by side; the text takes up the spare room."""
    box = Gtk.Box(spacing=16)
    for widget in widgets:
        box.pack_start(widget, isinstance(widget, Gtk.Box), True, 0)
    return box


def tile(title, detail, icon, on_click):
    words = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2, valign=Gtk.Align.CENTER)
    words.pack_start(label(title), False, False, 0)
    note = label(detail, "dim-label", wrap=True)
    note.set_max_width_chars(30)
    words.pack_start(note, False, False, 0)
    button = Gtk.Button(relief=Gtk.ReliefStyle.NONE)
    button.get_style_context().add_class("cp-tile")
    button.add(row(Gtk.Image(icon_name=icon, pixel_size=40), words))
    button.connect("clicked", lambda _: on_click())
    return button


def tiles(children):
    grid = Gtk.FlowBox(homogeneous=True, selection_mode=Gtk.SelectionMode.NONE, valign=Gtk.Align.START,
                       min_children_per_line=1, max_children_per_line=3, row_spacing=8, column_spacing=8)
    for child in children:
        grid.add(child)
        child.get_parent().set_can_focus(False)
    return grid
