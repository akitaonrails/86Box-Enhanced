"""BeOS by mouse: finding words on the screen with Tesseract, the Deskbar's menu, and a Terminal
to type commands into (everything after the install is done from a Terminal)."""
import os
import re
import subprocess

import numpy as np

from PIL import Image, ImageOps

from .pointer import Pointer

SCALE = 2


TILE = (640, 480)          # tesseract misses most small words in a whole 1024x768 screen
OVERLAP = 100              # wider than a word: each word is whole in some tile


PAD = 12                   # tesseract drops words that touch the image's edge...


def _ocr(im, ox, oy, path, pad):
    im = im.resize((im.width * SCALE, im.height * SCALE), Image.Resampling.LANCZOS)
    if pad:
        # The pad continues the picture's own edge colour (white would make a dark-edged
        # strip, such as a menu bar, unreadable).
        edge = np.concatenate([np.asarray(im)[[0, -1]].ravel(), np.asarray(im)[:, [0, -1]].ravel()])
        im = ImageOps.expand(im, border=pad * SCALE, fill=int(np.median(edge)))
        ox, oy = ox - pad, oy - pad
    im.save(path)
    out = subprocess.run(["tesseract", path, "-", "--psm", "11", "tsv"], capture_output=True, text=True).stdout
    found = []
    for line in out.splitlines()[1:]:
        f = line.split("\t")
        if len(f) < 12 or not f[11].strip() or float(f[10]) < 30:
            continue
        x, y, w, h = (int(v) for v in f[6:10])
        found.append((f[11].strip(), ox + (x + w / 2) / SCALE, oy + (y + h / 2) / SCALE, ox + x / SCALE))
    return found


def _starts(size, tile):
    if size <= tile:
        return [0]
    out = list(range(0, size - tile, tile - OVERLAP))
    return out + [size - tile]


def words(e, box=None):
    """[(text, x, y, left)] of the words on the screen (centres, in screen pixels); box:
    (x0, y0, x1, y1). A part larger than TILE is read in overlapping tiles."""
    p = os.path.join(e.vmdir, "words.png")
    e.cmd(f"screenshot {p}")
    im = Image.open(p).convert("L")
    ox = oy = 0
    if box:
        im = im.crop(box)
        ox, oy = box[0], box[1]
    found = []
    for ty in _starts(im.height, TILE[1]):
        for tx in _starts(im.width, TILE[0]):
            tile = im.crop((tx, ty, min(tx + TILE[0], im.width), min(ty + TILE[1], im.height)))
            # ...but reads some thin strips (the Deskbar's) only without a pad: both readings.
            for pad in (0, PAD):
                for w in _ocr(tile, ox + tx, oy + ty, p, pad):
                    # one word per place: the first reading of it
                    if not any(abs(x - w[1]) < 6 and abs(y - w[2]) < 4 for t, x, y, _ in found):
                        found.append(w)
    return found


def find(e, pattern, box=None, tries=3):
    """Where the first word matching pattern is: (x, y, left), or None."""
    for _ in range(tries):
        for text, x, y, left in words(e, box):
            if re.fullmatch(pattern, text, re.I):
                return int(x), int(y), int(left)
        e.step(1000)
    return None


def menu_grey(px):
    """Which pixels are a menu's: its grey (218) or a highlighted item's (153)."""
    px = px.astype(int)
    flat = (np.abs(px - px[..., :1]) < 6).all(-1)
    return flat & ((np.abs(px[..., 0] - 218) < 10) | (np.abs(px[..., 0] - 153) < 8))


# Pixels per mouse report of Pointer.BIG (4) counts and of 1 count, x and y, under BeOS's
# default mouse settings (Pointer.measure_steps() on a plain screen, the same on the CD's
# installer and the installed system, at 640x480 and 1024x768). Measuring again over the
# desktop picture goes wrong: the cursor is hard to tell from it.
STEPS = [(7.267, 7.267), (1.208, 1.208)]


class Desktop:
    def __init__(self, e):
        self.e = e
        self.p = Pointer(e)
        self.p.steps = STEPS

    def size(self):
        f = self.p.frame()
        return f.shape[1], f.shape[0]

    def open_menu(self):
        """Click the Deskbar's menu button (bottom left) until the menu shows."""
        w, h = self.size()
        for _ in range(3):
            self.p.click(22, h - 10)
            self.e.step(1500)
            if find(self.e, r"About|Restart|Applications", (0, 0, 200, h), tries=1):
                return
            self.e.press("esc")
            self.e.step(500)
        raise RuntimeError("BeOS: the Deskbar's menu didn't open")

    def rows(self, menu_left, anchor_y, limit_y):
        """([(y, label)], right edge) of the menu whose left edge is menu_left and which covers
        the row anchor_y (a submenu always covers its parent item's row): the words read inside
        the menu's grey, grouped by line, without what's left of an icon (OCR reads icons as
        stray marks). Rows from limit_y down are left out (the Deskbar)."""
        f = self.p.frame()
        column = f[:, menu_left + 4]
        grey = menu_grey(column)
        edge = (np.abs(column.astype(int) - 97) < 4).all(-1)    # the menu's top and bottom border
        # The run of grey down that column through anchor_y; text breaks it only between rows,
        # and a highlighted row is a darker grey (menu_grey takes both).
        top = bottom = int(anchor_y)
        gap = 0
        while top > 0 and gap <= 4 and not edge[top - 1]:
            top -= 1
            gap = 0 if grey[top] else gap + 1
        top += gap
        gap = 0
        while bottom < len(grey) - 1 and gap <= 4 and not edge[bottom + 1]:
            bottom += 1
            gap = 0 if grey[bottom] else gap + 1
        bottom = min(bottom - gap, limit_y)
        # The menu's right edge: its border, a column of grey 97 down its whole height.
        border = (np.abs(f[top:bottom + 1].astype(int) - 97) < 4).all(-1).mean(0)
        right = next((x for x in range(menu_left + 4, f.shape[1]) if border[x] > 0.7), f.shape[1] - 1)
        found = sorted((y, left, t) for t, x, y, left in words(self.e, (menu_left, top, right, bottom + 1)))
        lines = []
        for y, left, t in found:
            if lines and abs(y - lines[-1][0]) <= 6:
                lines[-1][1].append((left, t))
            else:
                lines.append((y, [(left, t)]))
        out = []
        for y, parts in lines:
            parts = [t for left, t in sorted(parts) if re.search(r"[A-Za-z]{2}", t) or len(t) > 2]
            label = " ".join(parts).strip(" >|")
            if label:
                out.append((y, label))
        self.span = (top, bottom)
        return out, right

    def submenu_left(self, parent_right, y):
        """The left edge of the submenu just opened from the item at row y: the first menu grey
        right of the parent menu's edge, along that row."""
        f = self.p.frame()
        line = menu_grey(f[int(y)])
        for x in range(parent_right, min(parent_right + 12, f.shape[1])):
            if line[x]:
                return x
        raise RuntimeError("BeOS menu: the submenu didn't open")

    def highlighted(self, menu_left, right):
        """(y, label) of the highlighted row of the menu rows() last read (grey 153 down its
        left margin), or None."""
        f = self.p.frame()
        top, bottom = self.span
        col = f[:, menu_left + 4].astype(int)
        hi = (np.abs(col - 153) < 4).all(-1)
        hi[:top] = False
        hi[bottom + 1:] = False
        # rows of the right height (a separator or the border isn't a row)
        y = top
        while y <= bottom:
            if hi[y]:
                start = y
                while y < len(hi) and hi[y]:
                    y += 1
                if y - start >= 10:
                    found = words(self.e, (menu_left, start, right, y))
                    label = " ".join(t for t, *_ in sorted(found, key=lambda w: w[3]))
                    return (start + y) / 2, label
            y += 1
        return None

    def menu(self, *path):
        """Open the Deskbar's menu and follow path, e.g. ("Applications", "Accessories", "Terminal"),
        with the pointer. Items are found by their whole label (OCR'd rows of the menu), and the
        pointer moves into a submenu along the row it opened from, then up or down in it, so it
        crosses no other item of the parent menu. (Arrow keys go to the focused window, not
        always to the menu.)"""
        self.open_menu()
        w, h = self.size()
        menu_left, anchor = 0, h - 30           # the menu opens upwards from the Deskbar
        for i, item in enumerate(path):
            # The main menu ends at the Deskbar; a submenu can reach the screen's bottom.
            rows, right = self.rows(menu_left, anchor, h - 22 if i == 0 else h - 1)
            # the label, after what OCR made of an icon (a short mark or two)
            want = r"(?:\S{1,3}\s+){0,2}" + item + r"$"
            ty = next((y for y, label in rows if re.match(want, label, re.I)), None)
            if ty is None:
                raise RuntimeError(f"BeOS menu: no {item!r} after {path[:i]} in {[l for y, l in rows]}")
            # Open loop (looking for the cursor over a busy desktop picture goes astray): to the
            # main menu's item by goto(), whose path from the corner comes down the menu's own
            # column; into a submenu by sliding along the parent's row, then up or down to the
            # item (by the corner the submenu would close).
            if i == 0:
                self.p.goto(menu_left + 40, int(ty))
            else:
                self.p.slide_to(menu_left + 12, int(anchor))
                self.p.slide_to(menu_left + 40, int(ty))
            # The highlight follows the pointer: correct by what is highlighted (the pointer's
            # search can be fooled by a submenu popping up next to it).
            for _ in range(6):
                self.e.step(800)
                at = self.highlighted(menu_left, right)
                if at and (abs(at[0] - ty) < 6 or re.match(want, at[1], re.I)):
                    break
                dy = ty - at[0] if at else 0
                self.p.slide_to(self.p.pos[0], self.p.pos[1] + int(dy))
            else:
                raise RuntimeError(f"BeOS menu: {item!r} isn't highlighted ({at})")
            if i == len(path) - 1:
                self.p.press()
            else:
                self.e.step(1000)               # the submenu opens on hover
                anchor = at[0]
                menu_left = self.submenu_left(right, anchor)

    def terminal(self):
        self.menu("Applications", "Accessories", "Terminal")
        self.e.step(5000)
        if not find(self.e, r"Welcome|\$|shell\.?"):
            raise RuntimeError("BeOS: the Terminal didn't open")


def run(e, line, wait_ms=3000):
    """Type a command line into the Terminal that has the focus."""
    e.type(line)
    e.step(200)
    e.press("enter")
    e.step(wait_ms)
