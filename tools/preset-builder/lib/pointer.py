"""Point and click with 86Box's relative mouse (automation `mouse dx dy buttons`), for guests
that need a mouse (BeOS's installer and DriveSetup).

The guest accelerates the pointer, so a move is never computed once: the pointer is found in a
screenshot after each step and the rest of the way is corrected, until it is within a few
pixels.

Finding the pointer: locate() moves it 2 counts down and right and takes what changed, the old
cursor and the new one; the bottom-right of that is the new cursor's box. (A template match
would also hit any shape that looks like the cursor, and the cursor changes over text.) What
changes on screen by itself (an animated logo, a clock) is measured from two frames without a
move and left out, and only a window around where the pointer should be is searched.
calibrate() learns the cursor's size and where its hot spot sits in that box, by homing it into
the top-left corner, where the hot spot is at 0,0.
"""
import os

import numpy as np
from PIL import Image

THRESHOLD = 24          # summed RGB difference that counts as a changed pixel


def _grow(mask, n):
    """mask dilated by n pixels (a square), without scipy."""
    out = mask.copy()
    for dy in range(-n, n + 1):
        for dx in range(-n, n + 1):
            out |= np.roll(np.roll(mask, dy, 0), dx, 1)
    return out


class Pointer:
    def __init__(self, e):
        self.e = e
        self.size = None            # the cursor's box, (h, w)
        self.hot = (0, 0)           # the hot spot in that box
        self.gain = 1.3             # pixels per count: corrected as the pointer moves
        self.pos = None
        self.matched = True
        self.steps = None           # pixels per report of BIG and of 1 count, from measure_steps()

    def frame(self):
        p = os.path.join(self.e.vmdir, "pointer.png")
        for _ in range(60):
            try:
                self.e.cmd(f"screenshot {p}")
                break
            except Exception as err:            # before the first frame
                if "no frame" not in str(err):
                    raise
                self.e.step(1000)
        f = np.asarray(Image.open(p).convert("RGB")).astype(np.int16)
        self.height, self.width = f.shape[:2]
        return f

    @staticmethod
    def changed(a, b):
        if a.shape != b.shape:                  # the mode changed: everything did
            return np.ones(b.shape[:2], bool)
        return np.abs(a - b).sum(2) > THRESHOLD

    def nudge(self, dx, dy, chunk=2, step_ms=20, button=0):
        """Move by dx, dy counts in small chunks: one big report is accelerated the most."""
        n = max(abs(dx), abs(dy)) // chunk + 1
        sx = sy = 0
        for i in range(1, n + 1):
            tx, ty = round(dx * i / n), round(dy * i / n)
            self.e.cmd(f"mouse {tx - sx} {ty - sy} {button}")
            self.e.step(step_ms)
            sx, sy = tx, ty

    def home(self):
        for _ in range(3):
            self.e.cmd("mouse -3000 -3000 0")
            self.e.step(150)
        self.pos = (0, 0)

    def _noise(self, a, frames=1, step_ms=60):
        """What changes by itself, from a and frames a moment later each."""
        out = None
        for _ in range(frames):
            self.e.step(step_ms)
            c = self.changed(a, self.frame())
            out = c if out is None else out | c
        return _grow(out, 2)

    def calibrate(self, tries=3):
        for n in range(tries):
            try:
                return self._calibrate()
            except RuntimeError:
                if n == tries - 1:
                    raise
                self.e.step(1000)

    def _calibrate(self):
        self.home()
        corner = self.frame()
        self.nudge(60, 60)
        out = self.frame()
        self.home()
        back = self.frame()
        noise = self._noise(back, frames=8, step_ms=100)     # an animated icon, a clock
        # The cursor out in the open: what changed between out and back, near where it went
        # and away from the corner.
        diff = self.changed(out, back) & ~noise
        diff[:40, :40] = False                 # the cursor in the corner (up to 32x32)
        diff[240:, :] = False
        diff[:, 240:] = False
        ys, xs = np.nonzero(diff)
        if len(xs) < 10:
            raise RuntimeError("pointer: the cursor didn't show up when moved")
        y0, x0, y1, x1 = ys.min(), xs.min(), ys.max(), xs.max()
        box = diff[y0:y1 + 1, x0:x1 + 1]
        if max(box.shape) > 48:
            raise RuntimeError(f"pointer: the cursor's box came out {box.shape}: something else moved")
        self.size = box.shape
        sy, sx = np.nonzero(box)
        colours = out[y0:y1 + 1, x0:x1 + 1][sy, sx]
        self.sprite = (sy, sx, colours)
        # The hot spot: the offset (hx, hy) at which the cursor, drawn at (-hx, -hy), matches
        # what the corner shows.
        best = -1
        for hy in range(box.shape[0]):
            for hx in range(box.shape[1]):
                py, px = sy - hy, sx - hx
                ok = (py >= 0) & (px >= 0)
                if ok.sum() < 6:
                    continue
                score = (np.abs(corner[py[ok], px[ok]] - colours[ok]).sum(1) < THRESHOLD).mean() * ok.sum()
                if score > best:
                    best, self.hot = score, (hx, hy)
        self.pos = (0, 0)
        return self.hot

    def locate(self, around=None, radius=80):
        """The hot spot's screen position (after locate's own 2-count move), or None. around:
        where it should be, to search near there first."""
        # BeOS hides the cursor while one types, until the mouse moves: wake it (there and
        # back), then let the last move's redraw finish.
        self.nudge(2, 2)
        self.nudge(-2, -2)
        self.e.step(200)
        a = self.frame()
        noise = self._noise(a)
        around = around if around is not None else self.pos
        # Down and right, unless that would push it against the bottom or right edge: there
        # it moves up and left, and the new cursor is at the top-left of what changed.
        H, W = a.shape[:2]
        sx = -1 if around is not None and around[0] > W - 40 else 1
        sy = -1 if around is not None and around[1] > H - 40 else 1
        self.nudge(2 * sx, 2 * sy)
        self.e.step(120)                       # the guest redraws the cursor a little later
        self._b = self.frame()
        diff = self.changed(a, self._b) & ~noise
        whole = True
        if around is not None:
            x, y = around
            win = np.zeros_like(diff)
            win[max(0, y - radius):max(0, y + radius), max(0, x - radius):max(0, x + radius)] = True
            if (diff & win).sum() >= 6:
                diff &= win
                whole = False
        ys, xs = np.nonzero(diff)
        if len(xs) < 6:
            return None
        h, w = self.size
        frame = self.last = self._b
        # Where in (around) what changed the cursor's picture matches best.
        y0, y1 = max(0, ys.min() - h), min(frame.shape[0] - 1, ys.max())
        x0, x1 = max(0, xs.min() - w), min(frame.shape[1] - 1, xs.max())
        sy_, sx_, col = self.sprite
        gh, gw = y1 - y0 + 1, x1 - x0 + 1
        score = np.zeros((gh, gw), np.int32)
        pad = np.zeros((frame.shape[0] + h, frame.shape[1] + w, 3), np.int16) - 999
        pad[:frame.shape[0], :frame.shape[1]] = frame
        for yy, xx, c in zip(sy_, sx_, col):
            sub = pad[y0 + yy:y0 + yy + gh, x0 + xx:x0 + xx + gw]
            score += np.abs(sub - c).sum(2) < THRESHOLD
        by, bx = np.unravel_index(np.argmax(score), score.shape)
        self.matched = score[by, bx] >= 0.6 * len(sy_)
        if self.matched:
            left, top = x0 + int(bx), y0 + int(by)
        elif whole and around is not None:     # far from where it should be, and not the cursor
            return None
        else:                                  # not seen whole (an edge, or it changed shape)
            left = int(xs.max()) - w + 1 if sx > 0 else int(xs.min())
            top = int(ys.max()) - h + 1 if sy > 0 else int(ys.min())
        self.pos = (int(left) + self.hot[0], int(top) + self.hot[1])
        return self.pos

    # Open loop. The guest's acceleration depends on each report's size only, so reports of one
    # size move the pointer a fixed number of pixels each, fractions kept (measured on BeOS:
    # 1.208 px for 1 count, 7.267 for 4). From the corner, BIG-count reports then 1-count ones,
    # x then y, put it within about a pixel of anywhere, without looking.
    BIG = 4

    def _reports(self, c, n, axis):
        for _ in range(n):
            self.e.cmd(f"mouse {c if axis == 0 else 0} {c if axis == 1 else 0} 0")
            self.e.step(20)

    def _from_home(self, n_big, n_one):
        self.home()
        for axis in (0, 1):
            self._reports(self.BIG, n_big[axis], axis)
            self._reports(1, n_one[axis], axis)
        self.e.step(200)

    def measure_steps(self):
        """Pixels per report of BIG counts and of 1 count, from where 10 and 40 BIG reports, and
        40 and 160 one-count reports, take the pointer (differences: locate()'s own move cancels)."""
        if self.size is None:
            self.calibrate()
        out = []
        for big, (n1, n2) in ((True, (10, 40)), (False, (40, 160))):
            at = []
            for n in (n1, n2):
                self._from_home((n, n) if big else (0, 0), (0, 0) if big else (n, n))
                pos = self.locate()
                if pos is None or not self.matched:
                    return None
                at.append(pos)
            out.append(((at[1][0] - at[0][0]) / (n2 - n1), (at[1][1] - at[0][1]) / (n2 - n1)))
        self.steps = out
        return out

    def goto(self, x, y):
        """Open loop to (x, y); False if the steps couldn't be measured."""
        if self.steps is None and self.measure_steps() is None:
            return False
        (bx, by), (ox, oy) = self.steps
        n_big, n_one = [], []
        for d, b, o in ((x, bx, ox), (y, by, oy)):
            nb = max(0, int((d - 2 * o) // b))       # leave the rest to 1-count reports
            n_big.append(nb)
            n_one.append(max(0, int(round((d - nb * b) / o))))
        self._from_home(n_big, n_one)
        self.pos = (x, y)
        return True

    def slide_to(self, x, y):
        """From where goto() or slide_to() left it, x first, then y, without going by the corner
        (an open submenu closes when the pointer leaves its parent item for long)."""
        (bx, by), (ox, oy) = self.steps
        for axis, d, b, o in ((0, x - self.pos[0], bx, ox), (1, y - self.pos[1], by, oy)):
            sign = 1 if d >= 0 else -1
            nb = max(0, int((abs(d) - 2 * o) // b))
            n1 = max(0, int(round((abs(d) - nb * b) / o)))
            self._reports(sign * self.BIG, nb, axis)
            self._reports(sign, n1, axis)
        self.e.step(200)
        self.pos = (x, y)

    def move_to(self, x, y, tries=12, within=4, strict=False, open_loop=True):
        """open_loop: first near by goto(), when the steps can be measured (not open_loop: a
        path from the corner would cross other things, such as open menus). Then by looking:
        within a few pixels, each look moving the pointer 2 counts; unless strict (a small
        target, such as a checkbox), near is enough where the cursor's shape changes."""
        if self.size is None:
            self.calibrate()
        if open_loop and self.goto(x, y):
            # Near: then corrected by looking (the steps measured can be some percent off).
            pos = self.locate((x, y), 60)
            if pos is None or not self.matched:
                return (x, y)                   # another cursor shape there: trust the counts
        else:
            pos = self.locate()
        for n in range(tries):
            if pos is None:
                self.home()
                pos = (0, 0)
            dx, dy = x - pos[0], y - pos[1]
            if abs(dx) <= within and abs(dy) <= within:
                return pos
            # Where the cursor changes shape under it (a text field's I-beam, a row's edge) the
            # estimates swing by a few pixels either way: after half the tries, near is enough.
            if not strict and n >= tries // 2 and abs(dx) <= 10 and abs(dy) <= 10:
                return pos
            # A cursor of another shape (an I-beam: over a text field) is placed by dead
            # reckoning, which drifts: near enough is enough there.
            if not strict and not self.matched and abs(dx) <= 12 and abs(dy) <= 12:
                return pos
            # less the 2 counts the next locate() moves (down-right, or up-left near an edge)
            nx = -2 if x > self.width - 40 else 2
            ny = -2 if y > self.height - 40 else 2
            cx, cy = int(round(dx / self.gain)) - nx, int(round(dy / self.gain)) - ny
            self.nudge(cx, cy)
            new = self.locate((x, y), 80 + max(abs(dx), abs(dy)) // 2)
            if new is None or not self.matched:
                # Another cursor (an I-beam over text), or none told apart from the screen:
                # where the counts sent should have put it.
                self.matched = False
                new = (int(pos[0] + (cx + nx) * self.gain), int(pos[1] + (cy + ny) * self.gain))
                self.pos = new
            if os.environ.get("POINTER_DEBUG"):
                print(f"pointer: at {pos} want {x},{y} sent {cx},{cy} now {new} gain {self.gain:.2f}")
            if new is not None and self.matched:
                moved = max(abs(new[0] - pos[0]), abs(new[1] - pos[1]))
                asked = max(abs(cx + nx), abs(cy + ny))
                # Re-estimated on larger moves only: a small one is mostly the guest's rounding
                # and the 2 counts of locate(). BeOS's acceleration stays near 1.3-1.5.
                if asked >= 12 and moved:
                    self.gain = min(2.0, max(0.8, moved / asked))
            pos = new
        raise RuntimeError(f"pointer: couldn't reach {x},{y} (at {pos})")

    def press(self, button=1, double=False):
        for _ in range(2 if double else 1):
            self.e.cmd(f"mouse 0 0 {button}")
            self.e.step(80)
            self.e.cmd("mouse 0 0 0")
            self.e.step(120)
        self.e.step(500)

    def click(self, x, y, button=1, double=False):
        self.move_to(x, y)
        self.press(button, double)

    def drag(self, x0, y0, x1, y1, button=1):
        self.move_to(x0, y0)
        self.e.cmd(f"mouse 0 0 {button}")
        self.e.step(150)
        self.nudge(int(round((x1 - x0) / self.gain)), int(round((y1 - y0) / self.gain)), button=button)
        self.e.step(150)
        self.e.cmd("mouse 0 0 0")
        self.e.step(500)
