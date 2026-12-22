#!/usr/bin/env python3
"""Draws the Zack OS window title bars (the xfwm4 part of the ZackOS-Light and
ZackOS-Dark themes): Mac-style red / yellow / green buttons on the left, a centred
title, and a bar the same colour as the app below it.

Run it after changing a colour or size here; it writes the images into
updates/files/usr/share/themes/ZackOS-*/xfwm4/. Needs Pillow (pip install pillow).
The rounded window corners and shadows come from picom, not these images.
"""
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
THEMES = os.path.join(HERE, "..", "updates", "files", "usr", "share", "themes")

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


if __name__ == "__main__":
    for mode, colours in MODES.items():
        make(mode, colours)
