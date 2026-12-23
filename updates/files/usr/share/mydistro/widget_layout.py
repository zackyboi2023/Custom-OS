"""Where the desktop widgets go: a grid two cells wide, like widgets on a Mac or iPhone.
Used by the widgets themselves (/usr/libexec/mydistro/widgets) and by Control
Panel > Widgets' preview, so the two always agree.

  small  = 1 x 1 cells   (Clock, Music, Battery, System, World clocks, Zack OS status)
  medium = 2 x 1 cells   (Weather, Calendar, Welcome, Quick controls)
  large  = 2 x 2 cells   (Photos, News)

The rules:
  - the grid is always exactly TWO cells wide: nothing goes past it
  - widgets go in their numbered order; each takes the first free space it fits,
    reading left to right, top to bottom, so a small one can fill a gap
  - nothing overlaps: every cell belongs to one widget at most
  - widgets always keep their size (they only grow with Control Panel > Display >
    Scale): if there isn't room for one, it's left off rather than everything
    shrinking, and Control Panel says "No room" before you add it
"""

COLUMNS = 2
CELL_W, CELL_H = 172, 170   # one cell, before shrinking or growing
GAP = 16                    # between cells, both ways
MARGIN_LEFT, MARGIN_TOP, MARGIN_BOTTOM = 20, 16, 12

SPANS = {"small": (1, 1), "medium": (2, 1), "large": (2, 2)}
KIND = {
    "clock": "small", "music": "small", "battery": "small", "system": "small", "world-clocks": "small",
    "status": "small",
    "weather": "medium", "calendar": "medium", "welcome": "medium", "quick-controls": "medium",
    "photos": "large", "news": "large",
}


def pixels(kind):
    """A widget's size on the desktop (before shrinking or growing)."""
    cols, rows = SPANS[kind]
    return cols * CELL_W + (cols - 1) * GAP, rows * CELL_H + (rows - 1) * GAP


def cells(order):
    """Puts each widget in the grid, in order: key -> (column, row, columns, rows)."""
    taken, spots = set(), {}
    for key in order:
        cols, rows = SPANS[KIND[key]]
        row = 0
        while key not in spots:
            for col in range(COLUMNS - cols + 1):
                need = {(col + c, row + r) for c in range(cols) for r in range(rows)}
                if not need & taken:
                    taken |= need
                    spots[key] = (col, row, cols, rows)
                    break
            row += 1
    return spots


def arrange(order, area, prefer=1.0):
    """order: widget keys, numbered 1, 2, 3... ; area: (x, y, width, height) of the
    usable screen. Returns (zoom, box, spots, grid): box is the widget area on
    screen (x, y, width, height); spots maps each key to its (x, y, width, height),
    or None if it's left off; grid maps each key to its cells."""
    ax, ay, aw, ah = area
    top, height, left = ay + MARGIN_TOP, ah - MARGIN_TOP - MARGIN_BOTTOM, ax + MARGIN_LEFT
    width = COLUMNS * CELL_W + (COLUMNS - 1) * GAP
    grid = cells(order)
    rows = max((r + h for _c, r, _w, h in grid.values()), default=0)

    def tall(n):
        return n * CELL_H + max(n - 1, 0) * GAP

    # The size you chose in Display > Scale; only smaller if one column of two
    # cells is wider than half the screen. Never shrunk to fit more in.
    zoom = min(prefer, (aw * 0.5 - MARGIN_LEFT) / width)
    fit_rows = rows
    while fit_rows and tall(fit_rows) * zoom > height + 0.5:
        fit_rows -= 1                         # rows below this are left off
    box = (left, top, round(width * zoom), round(min(height, tall(fit_rows) * zoom)) if fit_rows else 0)

    spots, taken = {}, []
    for key in order:
        col, row, cols, rows_ = grid[key]
        if row + rows_ > fit_rows:
            spots[key] = None
            continue
        rect = (round(left + col * (CELL_W + GAP) * zoom), round(top + row * (CELL_H + GAP) * zoom),
                round((cols * CELL_W + (cols - 1) * GAP) * zoom), round((rows_ * CELL_H + (rows_ - 1) * GAP) * zoom))
        # Last check: inside the widget area and not touching another widget
        inside = (rect[0] >= box[0] and rect[1] >= box[1] and rect[0] + rect[2] <= box[0] + box[2] + 1
                  and rect[1] + rect[3] <= box[1] + box[3] + 1)
        clear = all(rect[0] + rect[2] <= o[0] or o[0] + o[2] <= rect[0] or
                    rect[1] + rect[3] <= o[1] or o[1] + o[3] <= rect[1] for o in taken)
        spots[key] = rect if inside and clear else None
        if spots[key]:
            taken.append(rect)
    return zoom, box, spots, grid


def room_for(order, key, area, prefer=1.0):
    """Whether adding this widget would still fit on this screen."""
    _z, _b, spots, _g = arrange(order + [key], area, prefer)
    return all(spots.values())
