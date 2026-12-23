#!/usr/bin/env python3
"""Draws the Zack OS profile pictures: the default one every account starts with,
and the built-in ones to pick from in Control Panel > Accounts > Change picture.

They don't depend on the theme, so switching Light and Dark never changes anyone's
picture. Run it after changing a colour or shape here; it writes PNGs into
updates/files/usr/share/mydistro/avatars/. Needs Pillow (pip install pillow).
"""
import math
import os
from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "updates", "files", "usr", "share", "mydistro", "avatars")
SIZE, SS = 512, 2


def gradient(top, bottom):
    image = Image.new("RGB", (SIZE * SS, SIZE * SS))
    draw = ImageDraw.Draw(image)
    for y in range(SIZE * SS):
        t = y / (SIZE * SS - 1)
        draw.line([(0, y), (SIZE * SS, y)], fill=tuple(round(a + (b - a) * t) for a, b in zip(top, bottom)))
    return image


def hexc(colour):
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def person(draw, colour):
    """The default: a simple head and shoulders."""
    s = SIZE * SS
    draw.ellipse([s * 0.34, s * 0.20, s * 0.66, s * 0.52], fill=colour)
    draw.ellipse([s * 0.16, s * 0.58, s * 0.84, s * 1.18], fill=colour)


def star(draw, colour):
    s = SIZE * SS
    points = []
    for i in range(10):
        r = s * (0.30 if i % 2 == 0 else 0.13)
        a = -math.pi / 2 + i * math.pi / 5
        points.append((s / 2 + r * math.cos(a), s * 0.52 + r * math.sin(a)))
    draw.polygon(points, fill=colour)


def planet(draw, colour):
    """A planet with a ring: the back of the ring, the planet, then the front."""
    s = SIZE * SS
    ring = [s * 0.10, s * 0.40, s * 0.90, s * 0.64]
    width = int(s * 0.035)
    draw.arc(ring, 180, 360, fill=colour, width=width)
    draw.ellipse([s * 0.31, s * 0.27, s * 0.69, s * 0.65], fill=colour)
    draw.arc(ring, 0, 180, fill=colour, width=width)


def wave(draw, colour):
    s = SIZE * SS
    for n in range(3):
        y = s * (0.40 + n * 0.12)
        points = [(x, y + math.sin(x / s * 2 * math.pi * 1.5) * s * 0.05) for x in range(0, s + 1, 8)]
        draw.line(points, fill=colour, width=int(s * 0.045), joint="curve")


def leaf(draw, colour):
    s = SIZE * SS
    draw.chord([s * 0.22, s * 0.22, s * 0.86, s * 0.86], 135, 315, fill=colour)
    draw.chord([s * 0.14, s * 0.14, s * 0.78, s * 0.78], 315, 135, fill=colour)
    draw.line([(s * 0.30, s * 0.70), (s * 0.70, s * 0.30)], fill=(255, 255, 255, 0), width=int(s * 0.02))


def mountain(draw, colour):
    s = SIZE * SS
    draw.polygon([(s * 0.10, s * 0.74), (s * 0.40, s * 0.32), (s * 0.58, s * 0.56), (s * 0.68, s * 0.44),
                  (s * 0.90, s * 0.74)], fill=colour)
    draw.ellipse([s * 0.62, s * 0.20, s * 0.76, s * 0.34], fill=colour)


def heart(draw, colour):
    s = SIZE * SS
    draw.ellipse([s * 0.24, s * 0.28, s * 0.52, s * 0.56], fill=colour)
    draw.ellipse([s * 0.48, s * 0.28, s * 0.76, s * 0.56], fill=colour)
    draw.polygon([(s * 0.255, s * 0.47), (s * 0.745, s * 0.47), (s * 0.5, s * 0.78)], fill=colour)


def bolt(draw, colour):
    s = SIZE * SS
    draw.polygon([(s * 0.56, s * 0.16), (s * 0.30, s * 0.56), (s * 0.48, s * 0.56), (s * 0.42, s * 0.86),
                  (s * 0.70, s * 0.44), (s * 0.52, s * 0.44)], fill=colour)


PICTURES = [
    ("default", "#8FB4FF", "#4A63E0", person),
    ("star", "#FFD36E", "#FF8A3D", star),
    ("planet", "#B08CFF", "#5B3FD6", planet),
    ("wave", "#6FE0FF", "#1C7BE0", wave),
    ("leaf", "#8BE8A6", "#1E9E62", leaf),
    ("mountain", "#9FD0FF", "#3D6FCC", mountain),
    ("heart", "#FF9FB8", "#E5487A", heart),
    ("bolt", "#FFE27A", "#F2A900", bolt),
]


def make():
    os.makedirs(OUT, exist_ok=True)
    for name, top, bottom, shape in PICTURES:
        image = gradient(hexc(top), hexc(bottom))
        layer = Image.new("RGBA", image.size, (0, 0, 0, 0))
        shape(ImageDraw.Draw(layer), (255, 255, 255, 235))
        image = image.convert("RGBA")
        image.alpha_composite(layer)
        image = image.resize((SIZE, SIZE), Image.LANCZOS).convert("RGB")
        image.save(os.path.join(OUT, f"{name}.png"))
    print("made", len(PICTURES), "pictures in", OUT)


if __name__ == "__main__":
    make()
