#!/usr/bin/env python3
"""Draws the Zack OS window title bars: Mac-style red / yellow / green buttons on the
left, a centred title, and a bar the same colour as the app below it.

Zack OS's window manager is KWin, so the title bars are KWin (Aurorae) themes, in
updates/files/usr/share/aurorae/themes/ZackOS-Light and ZackOS-Dark, with rounded top
corners and a soft shadow. The same look is also drawn for xfwm4 (the window manager
Zack OS falls back to if KWin can't start), in usr/share/themes/ZackOS-*/xfwm4.

Run it after changing a colour or size here. Needs Pillow (pip install pillow).
"""
import base64
import io
import os
from PIL import Image, ImageChops, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
THEMES = os.path.join(HERE, "..", "updates", "files", "usr", "share", "themes")
AURORAE = os.path.join(HERE, "..", "updates", "files", "usr", "share", "aurorae", "themes")

HEIGHT = 30          # title bar height
BUTTON = 20          # width of each button's image (the circle sits in the middle)
CIRCLE = 13          # traffic light size
EDGE = 1             # window edge (left, right, bottom)
SS = 4               # drawn at 4x then shrunk, for smooth circles

LIGHTS = {"close": "#FF5F57", "hide": "#FEBC2E", "maximize": "#28C840"}

MODES = {
    "Light": dict(bar="#E8EAEF", bar_idle="#F1F2F5", line="#D3D6DE", text="#2E3648", text_idle="#9AA0AE",
                  idle_light="#CDCFD6", edge_line="#C9CDD6"),
    "Dark": dict(bar="#2F343F", bar_idle="#353A46", line="#232730", text="#E3E7F0", text_idle="#7C8191",
                 idle_light="#4A4D5E", edge_line="#20232B"),
}


def rgb(colour, alpha=255):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5)) + (alpha,)


def darker(colour, amount=0.18):
    r, g, b, _a = rgb(colour)
    return "#%02X%02X%02X" % tuple(round(c * (1 - amount)) for c in (r, g, b))


def bar(width, colour, line, line_side=None):
    """A piece of the title bar: its colour, with a thin line along the bottom."""
    image = Image.new("RGBA", (width, HEIGHT), rgb(colour))
    draw = ImageDraw.Draw(image)
    draw.line([(0, HEIGHT - 1), (width, HEIGHT - 1)], fill=rgb(line))
    return image


def light(fill, symbol=None, glyph=(0, 0, 0, 140)):
    """One traffic light, optionally with its symbol (shown when you point at it)."""
    big = Image.new("RGBA", (BUTTON * SS, HEIGHT * SS), (0, 0, 0, 0))
    draw = ImageDraw.Draw(big)
    cx, cy, r = BUTTON * SS / 2, HEIGHT * SS / 2, CIRCLE * SS / 2
    draw.ellipse([cx - r, cy - r, cx + r, cy + r], fill=rgb(fill), outline=rgb(darker(fill, 0.12)),
                 width=SS)
    w, s = round(1.3 * SS), r * 0.45
    if symbol == "close":
        draw.line([(cx - s, cy - s), (cx + s, cy + s)], fill=glyph, width=w)
        draw.line([(cx - s, cy + s), (cx + s, cy - s)], fill=glyph, width=w)
    elif symbol == "hide":
        draw.line([(cx - s * 1.15, cy), (cx + s * 1.15, cy)], fill=glyph, width=w)
    elif symbol == "maximize":
        draw.line([(cx - s * 1.15, cy), (cx + s * 1.15, cy)], fill=glyph, width=w)
        draw.line([(cx, cy - s * 1.15), (cx, cy + s * 1.15)], fill=glyph, width=w)
    return big.resize((BUTTON, HEIGHT), Image.LANCZOS)


def make(mode, c):
    folder = os.path.join(THEMES, f"ZackOS-{mode}", "xfwm4")
    os.makedirs(folder, exist_ok=True)
    save = lambda image, name: image.save(os.path.join(folder, name + ".png"))  # noqa: E731

    for state, colour in (("active", c["bar"]), ("inactive", c["bar_idle"])):
        for part in ("title-1", "title-2", "title-3", "title-4", "title-5"):
            save(bar(8, colour, c["line"]), f"{part}-{state}")
        save(bar(EDGE, colour, c["line"]), f"top-left-{state}")
        save(bar(EDGE, colour, c["line"]), f"top-right-{state}")
        side = Image.new("RGBA", (EDGE, 8), rgb(c["edge_line"]))
        save(side, f"left-{state}")
        save(side, f"right-{state}")
        bottom = Image.new("RGBA", (8, EDGE), rgb(c["edge_line"]))
        for part in ("bottom", "bottom-left", "bottom-right"):
            save(bottom.resize((EDGE if part != "bottom" else 8, EDGE)), f"{part}-{state}")

    for name, colour in LIGHTS.items():
        names = [name] + (["maximize-toggled"] if name == "maximize" else [])
        for out in names:
            save(light(colour), f"{out}-active")
            save(light(c["idle_light"]), f"{out}-inactive")
            save(light(colour, name), f"{out}-prelight")
            save(light(darker(colour), name), f"{out}-pressed")
    # Buttons Zack OS doesn't show (menu, shade, stick): empty
    blank = Image.new("RGBA", (1, HEIGHT), (0, 0, 0, 0))
    for name in ("menu", "shade", "shade-toggled", "stick", "stick-toggled"):
        for state in ("active", "inactive", "prelight", "pressed"):
            save(blank, f"{name}-{state}")

    with open(os.path.join(folder, "themerc"), "w") as file:
        file.write(f"""# Zack OS {mode} window title bars, drawn by themes/make-window-theme.py
active_text_color={c['text']}
inactive_text_color={c['text_idle']}
button_offset=8
button_spacing=0
full_width_title=true
title_alignment=center
title_horizontal_offset=0
title_vertical_offset_active=0
title_vertical_offset_inactive=0
title_shadow_active=false
title_shadow_inactive=false
show_app_icon=false
shadow_delta_height=0
shadow_delta_width=0
shadow_delta_x=0
shadow_delta_y=0
shadow_opacity=0
""")
    print("made", folder)


# ----- KWin (Aurorae) -----
RADIUS = 10          # the window's top corners
PAD = dict(left=34, right=34, top=26, bottom=42)    # room around the window for its shadow
SHADOW = dict(blur=15, drop=9, active=0.34, inactive=0.17)


def png(image):
    data = io.BytesIO()
    image.save(data, "png")
    return "data:image/png;base64," + base64.b64encode(data.getvalue()).decode()


def frame_pieces(c, state):
    """A model window with its shadow, cut into the nine pieces KWin stretches around
    every window: corners stay as they are, the edges stretch."""
    bar_colour = c["bar"] if state == "active" else c["bar_idle"]
    left, right, top, bottom = PAD["left"] + RADIUS, PAD["right"] + RADIUS, PAD["top"] + HEIGHT, PAD["bottom"] + RADIUS
    w, h = left + right + 40, top + bottom + 40
    x0, y0, x1, y1 = PAD["left"], PAD["top"], w - PAD["right"], h - PAD["bottom"]   # the window itself

    def shape(draw, fill, box=(x0, y0, x1, y1)):
        """Rounded at the top, square at the bottom (apps draw right to their corners)."""
        a, b, cc, d = box
        draw.rounded_rectangle([a, b, cc - 1, d - 1], RADIUS, fill=fill)
        draw.rectangle([a, b + RADIUS, cc - 1, d - 1], fill=fill)

    # Shadow: the window's shape, blurred and dropped a little, never inside the window
    k = 4
    shadow = Image.new("L", (w, h), 0)
    shape(ImageDraw.Draw(shadow), round(255 * SHADOW[state]),
          (x0 + 2, y0 + SHADOW["drop"], x1 - 2, y1 + SHADOW["drop"] // 2))
    shadow = shadow.filter(ImageFilter.GaussianBlur(SHADOW["blur"]))
    inside = Image.new("L", (w * k, h * k), 0)
    shape(ImageDraw.Draw(inside), 255, (x0 * k, y0 * k, x1 * k, y1 * k))
    inside = inside.resize((w, h), Image.LANCZOS)
    alpha = ImageChops.subtract(shadow, inside)
    image = Image.merge("RGBA", (*Image.new("RGB", (w, h), (0, 0, 0)).split(), alpha))

    # The window: title bar (rounded top, thin line under it), thin edges, see-through middle
    win = Image.new("RGBA", (w * k, h * k), (0, 0, 0, 0))
    edge_colour = rgb(c["edge_line"], 150)
    d = ImageDraw.Draw(win)
    d.rounded_rectangle([(x0 - EDGE) * k, (y0 - EDGE) * k, (x1 + EDGE) * k - 1, (y0 + HEIGHT + RADIUS) * k],
                        (RADIUS + EDGE) * k, fill=edge_colour)
    d.rounded_rectangle([x0 * k, y0 * k, x1 * k - 1, (y0 + HEIGHT + RADIUS) * k], RADIUS * k, fill=rgb(bar_colour))
    d.rectangle([(x0 - EDGE) * k, (y0 + HEIGHT - 1) * k, (x1 + EDGE) * k - 1, (y0 + HEIGHT + RADIUS + 2) * k],
                fill=(0, 0, 0, 0))
    d.rectangle([x0 * k, (y0 + HEIGHT - 1) * k, x1 * k - 1, (y0 + HEIGHT) * k - 1], fill=rgb(c["line"]))
    edge = rgb(c["edge_line"])     # a hairline just outside the app, on the sides and bottom
    d.rectangle([(x0 - EDGE) * k, (y0 + RADIUS) * k, x0 * k - 1, (y1 + EDGE) * k - 1], fill=edge)
    d.rectangle([x1 * k, (y0 + RADIUS) * k, (x1 + EDGE) * k - 1, (y1 + EDGE) * k - 1], fill=edge)
    d.rectangle([(x0 - EDGE) * k, y1 * k, (x1 + EDGE) * k - 1, (y1 + EDGE) * k - 1], fill=edge)
    image.alpha_composite(win.resize((w, h), Image.LANCZOS))

    cuts_x = {"left": (0, left), "": (left, left + 8), "right": (w - right, w)}
    cuts_y = {"top": (0, top), "": (top, top + 8), "bottom": (h - bottom, h)}
    pieces = {}
    for ny, (ya, yb) in cuts_y.items():
        for nx, (xa, xb) in cuts_x.items():
            name = (ny + nx) or "center"
            piece = image.crop((xa, ya, xb, yb))
            if name == "center":
                piece = Image.new("RGBA", piece.size, (0, 0, 0, 0))
            pieces[name] = piece
    return pieces


def maximized_pieces(c, state):
    """Filling the screen: a plain bar, no corners, edges or shadow."""
    bar_colour = c["bar"] if state == "active" else c["bar_idle"]
    top = bar(8, bar_colour, c["line"])
    clear = Image.new("RGBA", (1, 1), (0, 0, 0, 0))
    pieces = {name: clear for name in ("left", "center", "right", "bottomleft", "bottom", "bottomright")}
    pieces.update(top=top, topleft=top.crop((0, 0, 1, HEIGHT)), topright=top.crop((0, 0, 1, HEIGHT)))
    return pieces


def frame_svg(groups):
    """groups: {prefix: pieces}. Each piece becomes an image with the id KWin looks for."""
    parts, y, width = [], 0, 0
    for prefix, pieces in groups.items():
        x, row = 0, 0
        for name, piece in pieces.items():
            pw, ph = piece.size
            parts.append(f'<image id="{prefix}-{name}" x="{x}" y="{y}" width="{pw}" height="{ph}" '
                         f'preserveAspectRatio="none" xlink:href="{png(piece)}"/>')
            x += pw + 2
            row = max(row, ph)
        width = max(width, x)
        y += row + 2
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
            f'width="{width}" height="{y}" viewBox="0 0 {width} {y}">\n' + "\n".join(parts) + "\n</svg>\n")


def button_svg(name, c):
    """One traffic light in every state KWin asks for, drawn as shapes so it stays sharp."""
    colour = LIGHTS["maximize" if name == "restore" else "hide" if name == "minimize" else name]
    cx, cy, r, s = BUTTON / 2, HEIGHT / 2, CIRCLE / 2, CIRCLE / 2 * 0.45
    glyph_lines = {
        "close": [(cx - s, cy - s, cx + s, cy + s), (cx - s, cy + s, cx + s, cy - s)],
        "minimize": [(cx - s * 1.15, cy, cx + s * 1.15, cy)],
        "maximize": [(cx - s * 1.15, cy, cx + s * 1.15, cy), (cx, cy - s * 1.15, cx, cy + s * 1.15)],
    }["maximize" if name == "restore" else name]

    def state(prefix, fill, glyph, x):
        out = [f'<g id="{prefix}-center">',
               f'<rect x="{x}" y="0" width="{BUTTON}" height="{HEIGHT}" fill="none"/>',
               f'<circle cx="{x + cx}" cy="{cy}" r="{r - 0.25}" fill="{fill}" stroke="{darker(fill, 0.12)}" stroke-width="0.6"/>']
        if glyph:
            for xa, ya, xb, yb in glyph_lines:
                out.append(f'<line x1="{x + xa}" y1="{ya}" x2="{x + xb}" y2="{yb}" stroke="#000000" '
                           f'stroke-opacity="0.55" stroke-width="1.3" stroke-linecap="round"/>')
        return "\n".join(out) + "\n</g>"
    states = [("active", colour, False), ("hover", colour, True), ("pressed", darker(colour), True),
              ("inactive", c["idle_light"], False), ("hover-inactive", colour, True),
              ("pressed-inactive", darker(colour), True), ("deactivated", c["idle_light"], False),
              ("deactivated-inactive", c["idle_light"], False)]
    body = "\n".join(state(p, f, g, i * (BUTTON + 2)) for i, (p, f, g) in enumerate(states))
    width = len(states) * (BUTTON + 2)
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{HEIGHT}" '
            f'viewBox="0 0 {width} {HEIGHT}">\n{body}\n</svg>\n')


def make_kwin(mode, c):
    name = f"ZackOS-{mode}"
    folder = os.path.join(AURORAE, name)
    os.makedirs(folder, exist_ok=True)
    groups = {"decoration": frame_pieces(c, "active"), "decoration-inactive": frame_pieces(c, "inactive"),
              "decoration-maximized": maximized_pieces(c, "active"),
              "decoration-maximized-inactive": maximized_pieces(c, "inactive")}
    with open(os.path.join(folder, "decoration.svg"), "w") as f:
        f.write(frame_svg(groups))
    for button in ("close", "minimize", "maximize", "restore"):
        with open(os.path.join(folder, f"{button}.svg"), "w") as f:
            f.write(button_svg(button, c))
    with open(os.path.join(folder, "metadata.desktop"), "w") as f:
        f.write(f"""[Desktop Entry]
Name=Zack OS {mode}
Comment=Mac-style title bars for Zack OS (drawn by themes/make-window-theme.py)
X-KDE-PluginInfo-Name={name}
X-KDE-PluginInfo-Author=Zack OS
X-KDE-PluginInfo-Version=1.0
X-KDE-PluginInfo-License=GPL
X-KDE-ServiceTypes=KWin/Decoration
""")
    with open(os.path.join(folder, f"{name}rc"), "w") as f:
        f.write(f"""# Zack OS {mode} title bars for KWin, drawn by themes/make-window-theme.py
[General]
ActiveTextColor={','.join(str(v) for v in rgb(c['text'])[:3])}
InactiveTextColor={','.join(str(v) for v in rgb(c['text_idle'])[:3])}
TitleAlignment=Center
TitleVerticalAlignment=Center
UseTextShadow=false
Animation=150

[Layout]
BorderLeft=0
BorderRight=0
BorderBottom=0
TitleEdgeTop=0
TitleEdgeBottom=0
TitleEdgeLeft=8
TitleEdgeRight=8
TitleBorderLeft=6
TitleBorderRight=6
TitleHeight={HEIGHT}
ButtonWidth={BUTTON}
ButtonHeight={HEIGHT}
ButtonSpacing=0
ButtonMarginTop=0
ExplicitButtonSpacer=8
PaddingLeft={PAD['left']}
PaddingRight={PAD['right']}
PaddingTop={PAD['top']}
PaddingBottom={PAD['bottom']}
TitleEdgeTopMaximized=0
TitleEdgeBottomMaximized=0
TitleEdgeLeftMaximized=8
TitleEdgeRightMaximized=8
ButtonMarginTopMaximized=0
""")
    print("made", folder)


if __name__ == "__main__":
    for mode, colours in MODES.items():
        make(mode, colours)
        make_kwin(mode, colours)
