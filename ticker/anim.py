"""Football celebration animations for the LED ticker.

Each animation is a generator of (PIL image, seconds to hold it). bhticker.py plays one before the
regular text flash when a leg hits, a leg loses (ref waves it off, or just short of the marker on a near miss), or a slip cashes (game-winning field goal).

    pick(row)  -> animation name for a leg that hit, based on what the leg is
    play(name, width, text) -> frames
"""
import math
import random
import re

from PIL import Image, ImageDraw

import render as R

H = 32
FPS = 30
DT = 1.0 / FPS

GREEN = (43, 214, 123)
GOLD = R.GOLD
RED = R.RED
BLUE = R.BLUE
WHITE = R.WHITE
LEATHER = (150, 72, 24)
TURF = (0, 46, 16)
TURF_LINE = (40, 110, 60)
LANE = (58, 34, 12)
LANE_LINE = (95, 60, 25)
CONFETTI = [GOLD, BLUE, GREEN, RED, (255, 120, 200), WHITE]


# ---------------------------------------------------------------- Christmas week
# Christmas week 2026 only: Tue Dec 22 through Monday Night Football (ends 6 AM Eastern, Tue Dec 29).
# It switches itself off after that. BH_THEME=xmas or BH_THEME=off forces it, for previews.
XMAS_FROM, XMAS_TO = 1797915600, 1798542000          # 2026-12-22 05:00 UTC .. 2026-12-29 11:00 UTC
XMAS_CONFETTI = [(230, 40, 50), (40, 190, 80), GOLD, WHITE, (230, 40, 50), (40, 190, 80)]
XMAS_WORDS = {'WINNER!': 'NICE LIST!', 'COVERED!': 'WRAPPED!', 'BREAKAWAY!': 'SLEIGH RIDE!', 'CAUGHT IT!': 'UNWRAPPED!',
              'DIME!': 'DELIVERED!', 'HIT!': 'HO HO HO!', 'NO GOOD': 'NAUGHTY!', 'TOUCHDOWN!': 'HO HO TD!',
              'TD PASS!': 'GIFT TD!', 'HOUSE CALL!': 'SLED RUN!', 'DUAL THREAT!': 'DOUBLE GIFT!', 'LOCKED DOWN!': 'FROZEN!',
              'UPSET!': 'SNOWED IN!', 'COMEBACK!': 'MIRACLE!', 'CLUTCH!': 'JINGLE BELL!'}
XRED, XGREEN, XWHITE = (230, 35, 45), (35, 185, 75), (245, 245, 250)
_NORMAL_CONFETTI = list(CONFETTI)


def xmas():
    import os
    import time
    f = os.environ.get('BH_THEME', '')
    if f in ('xmas', 'off'):
        return f == 'xmas'
    return XMAS_FROM <= time.time() < XMAS_TO


def santa_hat(d, x, top):
    """Santa hat over a little player's head (top = the top of the helmet), drooping back."""
    if not xmas():
        return
    d.polygon([(x - 4, top + 2), (x + 4, top + 2), (x - 1, top - 4), (x - 5, top - 2)], fill=XRED)
    d.line((x - 4, top + 2, x + 4, top + 2), fill=XWHITE)
    d.rectangle((x - 7, top - 3, x - 6, top - 2), fill=XWHITE)


def _candy(img, box):
    """Recolor everything drawn inside box as red and white candy-cane stripes."""
    x0, y0, x1, y1 = [int(v) for v in box]
    px = img.load()
    for y in range(max(0, y0), min(img.height, y1 + 1)):
        for x in range(max(0, x0), min(img.width, x1 + 1)):
            if px[x, y] != (0, 0, 0) and px[x, y] == _candy.col:
                px[x, y] = XRED if ((x + y) // 3) % 2 else XWHITE


def _snow(frames, w):
    """Light snow drifting down over any animation."""
    flakes = [[random.uniform(0, w), random.uniform(0, H), random.uniform(0.15, 0.45), random.uniform(0, 6.3)] for _ in range(max(10, w // 7))]
    for img, hold in frames:
        img = img.copy()
        d = ImageDraw.Draw(img)
        for f in flakes:
            f[1] += f[2]
            f[0] += math.sin(f[3] + f[1] * 0.15) * 0.3
            if f[1] > H:
                f[0], f[1] = random.uniform(0, w), -1
            d.point((int(f[0]), int(f[1])), fill=(205, 215, 230) if f[2] > 0.3 else (120, 128, 140))
        yield img, hold


# ---------------------------------------------------------------- picking
def pick_loss(row):
    """Which animation fits a leg that just lost: JUST SHORT for a near miss, NO GOOD otherwise."""
    lab = (row.get('label') or '')
    m_cur = re.search(r'(\d+(?:\.\d+)?)', row.get('right') or '')
    m_line = re.search(r'(\d+(?:\.\d+)?)', lab)
    if (row.get('market') in ('prop', 'total') and m_cur and m_line
            and row.get('side') != 'under' and not re.search(r'\bunder\b', lab, re.I)):
        cur, line = float(m_cur.group(1)), float(m_line.group(1))
        if line > 0 and 0.85 <= cur / line < 1.0:
            return 'short:%g:%g' % (cur, line)
    return 'nogood'


def pick(row):
    """Which celebration fits a leg that just hit."""
    m = row.get('market')
    lab = ' ' + (row.get('label') or '').lower()
    if m == 'ml':
        return 'winner'
    if m == 'spread':
        return 'covered'
    if m == 'total':
        return 'under' if row.get('side') == 'under' or ' under' in lab or re.search(r'\bu\s*\d', lab) else 'over'
    if row.get('side') == 'under':   # an under prop held: the scoreboard stops under the line
        return 'under'
    if re.search(r'\btds?\b|touchdown', lab):
        return 'touchdown'
    if re.search(r'pass|comp\.|completion', lab):
        return 'dime'
    if re.search(r'rec\.?\b|receptions|catch', lab):
        return 'catch'
    if re.search(r'rush|carries', lab):
        return 'breakaway'
    return 'hit'


# ---------------------------------------------------------------- drawing helpers
def canvas(w, bg=(0, 0, 0)):
    img = Image.new('RGB', (w, H), bg)
    d = ImageDraw.Draw(img)
    d.fontmode = '1'
    return img, d


def dim(c, k):
    return tuple(max(0, min(255, int(v * k))) for v in c)


def ease_out(t):
    return 1 - (1 - t) ** 3


def bounce(t):
    if t < 1 / 2.75:
        return 7.5625 * t * t
    if t < 2 / 2.75:
        t -= 1.5 / 2.75
        return 7.5625 * t * t + 0.75
    if t < 2.5 / 2.75:
        t -= 2.25 / 2.75
        return 7.5625 * t * t + 0.9375
    t -= 2.625 / 2.75
    return 7.5625 * t * t + 0.984375


def football(d, cx, cy, spin=0, size=1.0):
    rx, ry = 6 * size, 3.5 * size
    if spin % 4 in (1, 3):  # mid-spiral: looks rounder
        rx, ry = 5 * size, 4 * size
    d.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=LEATHER)
    if spin % 4 != 2:
        d.line((cx - 2 * size, cy, cx + 2 * size, cy), fill=WHITE)
        d.point((cx, cy - 1), fill=WHITE)
        d.point((cx, cy + 1), fill=WHITE)


def horseshoe(d, x, y, col=BLUE, s=1.0):
    w, h = 18 * s, 24 * s
    d.arc((x, y, x + w, y + h), 0, 180, fill=col, width=max(2, int(4 * s)))
    d.line((x + 1, y, x + 1, y + h / 2), fill=col, width=max(2, int(4 * s)))
    d.line((x + w - 1, y, x + w - 1, y + h / 2), fill=col, width=max(2, int(4 * s)))
    if xmas():   # Christmas week: a candy-cane horseshoe
        _candy.col = col
        _candy(d._image, (x - 2, y - 2, x + w + 2, y + h + 2))
        return
    for k in (0.25, 0.5):  # nail holes
        d.point((x + 1, y + h * k), fill=(0, 0, 0))
        d.point((x + w - 1, y + h * k), fill=(0, 0, 0))


def _word(text, x):
    """Christmas week swaps the big words, keeping them centered where they were."""
    new = XMAS_WORDS.get(text) if xmas() else None
    if not new:
        return text, x
    if x is not None:
        x -= (R.text_w(R.F_FLASH, new) - R.text_w(R.F_FLASH, text)) // 2
    return new, x


def big_text(d, w, text, col, x=None, y=None, font=None):
    font = font or R.F_FLASH
    tw = R.text_w(font, text)
    asc, desc = font.getmetrics()
    x = (w - tw) // 2 if x is None else x
    y = (H - asc - desc) // 2 + 1 if y is None else y
    d.text((x, y), text, font=font, fill=col)
    return tw


def outline_text(d, w, text, col, edge=(0, 0, 0), x=None):
    font = R.F_FLASH
    text, x = _word(text, x)
    tw = R.text_w(font, text)
    asc, desc = font.getmetrics()
    x = (w - tw) // 2 if x is None else x
    y = (H - asc - desc) // 2 + 1
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        d.text((x + ox, y + oy), text, font=font, fill=edge)
    d.text((x, y), text, font=font, fill=col)


def slam(w, word, cols, seconds=1.3, bg=(0, 0, 0), under=None):
    """Big word that pops in and blinks between colors."""
    n = int(seconds * FPS)
    for i in range(n):
        img, d = canvas(w, bg)
        if under:
            under(img, d, i)
        col = cols[(i // 4) % len(cols)]
        outline_text(d, w, word, col)
        yield img, DT


class Particles:
    def __init__(self):
        self.p = []

    def burst(self, x, y, n, speed=(1.5, 4.0), cols=CONFETTI, up=0.0, life=(18, 32)):
        for _ in range(n):
            a = random.uniform(0, 2 * math.pi)
            v = random.uniform(*speed)
            self.p.append([x, y, math.cos(a) * v, math.sin(a) * v - up, random.choice(cols), random.randint(*life)])

    def step(self, d, gravity=0.12, drag=0.96):
        alive = []
        for q in self.p:
            q[0] += q[2]
            q[1] += q[3]
            q[2] *= drag
            q[3] = q[3] * drag + gravity
            q[5] -= 1
            if q[5] > 0:
                k = min(1.0, q[5] / 10)
                d.point((q[0], q[1]), fill=dim(q[4], k))
                alive.append(q)
        self.p = alive


# ---------------------------------------------------------------- leg animations
def anim_breakaway(w, text):
    """Rushing: a runner breaks loose and sprints across a scrolling field."""
    n = int(1.6 * FPS)
    dust = Particles()
    for i in range(n):
        t = i / n
        img, d = canvas(w, TURF)
        off = i * 9
        for k in range(-1, w // 24 + 2):
            x = k * 24 - off % 24
            d.line((x, 0, x, H), fill=TURF_LINE)
            d.line((x + 12, 14, x + 12, 17), fill=TURF_LINE)
        x = -14 + ease_out(t) * (w * 0.55)
        if i % 2 == 0:
            dust.p.append([x - 6, 27, -random.uniform(1, 3), -random.uniform(0, 0.8), (110, 140, 90), 12])
        dust.step(d, gravity=0.02)
        for s in range(3):  # speed lines
            d.line((x - 22 - s * 6, 9 + s * 6, x - 12 - s * 6, 9 + s * 6), fill=dim(WHITE, 0.5))
        _runner(d, x, 29, i)
        yield img, DT
    for f in slam(w, 'BREAKAWAY!', [GOLD, WHITE], bg=TURF, under=lambda im, d, i: _field_static(d, w)):
        yield f


def _field_static(d, w):
    for k in range(w // 24 + 1):
        d.line((k * 24, 0, k * 24, H), fill=TURF_LINE)


def _runner(d, x, ground, i):
    stride = (i // 3) % 2
    hip = (x, ground - 10)
    d.ellipse((x - 3, ground - 26, x + 3, ground - 20), fill=GOLD)          # helmet
    d.line((x + 2, ground - 23, x + 4, ground - 23), fill=WHITE)            # facemask
    santa_hat(d, x, ground - 26)
    d.line((x, ground - 20, x - 1, ground - 10), fill=BLUE, width=3)        # body
    football(d, x + 3, ground - 16, 0, 0.6)                                 # tucked ball
    if stride:
        d.line((hip[0], hip[1], x + 5, ground), fill=WHITE, width=2)
        d.line((hip[0], hip[1], x - 6, ground - 3), fill=WHITE, width=2)
    else:
        d.line((hip[0], hip[1], x + 2, ground), fill=WHITE, width=2)
        d.line((hip[0], hip[1], x - 3, ground - 1), fill=WHITE, width=2)
    d.line((x, ground - 17, x - 5, ground - 13 + stride * 2), fill=BLUE, width=2)  # arm


def anim_catch(w, text):
    """Receiving: the ball arcs across the strip and gets snagged with a burst."""
    n = int(1.3 * FPS)
    x0, x1 = 10, w - 34
    trail = []
    sparks = Particles()
    for i in range(n + 14):
        img, d = canvas(w)
        t = min(1.0, i / n)
        x = x0 + (x1 - x0) * t
        y = 26 - 22 * math.sin(math.pi * t)
        if i < n:
            trail.append((x, y))
        for k, (tx, ty) in enumerate(trail[-14::2]):
            d.point((tx, ty), fill=dim(WHITE, 0.25 + k * 0.08))
        # hands waiting at the catch point
        hx = x1 + 6
        d.ellipse((hx - 2, 19, hx + 4, 25), fill=(200, 150, 110))
        d.ellipse((hx + 2, 21, hx + 8, 27), fill=(200, 150, 110))
        if i == n:
            sparks.burst(x1, 26, 40, speed=(1, 3.5), cols=[GOLD, WHITE, GREEN], up=1)
        sparks.step(d)
        football(d, x, y, i // 2)
        yield img, DT
    for f in slam(w, 'CAUGHT IT!', [GREEN, WHITE]):
        yield f


def anim_dime(w, text):
    """Passing: a tight spiral rockets downfield into a bullseye."""
    n = int(1.1 * FPS)
    tx = w - 24
    trail = []
    for i in range(n + 16):
        img, d = canvas(w)
        t = min(1.0, i / n)
        hit = i >= n
        ring_cols = [RED, WHITE, RED, GOLD] if not hit or (i // 3) % 2 else [GOLD, GOLD, WHITE, GOLD]
        for k, r in enumerate((12, 9, 6, 3)):
            d.ellipse((tx - r, 16 - r, tx + r, 16 + r), outline=ring_cols[k])
        x = 6 + (tx - 6) * ease_out(t) if not hit else tx
        y = 22 - 14 * math.sin(math.pi * t * 0.9) if not hit else 16
        trail.append((x, y))
        for k, (px, py) in enumerate(trail[-10:]):
            d.point((px, py), fill=dim(GOLD, 0.2 + k * 0.08))
        football(d, x, y, i)
        if hit:
            r = (i - n) * 2
            d.ellipse((tx - r, 16 - r, tx + r, 16 + r), outline=dim(GOLD, max(0.2, 1 - (i - n) / 16)))
        yield img, DT
    for f in slam(w, 'DIME!', [GOLD, WHITE]):
        yield f


PX_PER_YD = 6
GOAL_X = 75 * PX_PER_YD          # world x of the goal line (ball snapped at our own 25)
ENDZONE = (16, 40, 100)


def _field_world(d, w, cam):
    """Football field in world coordinates, drawn from camera position cam."""
    d.rectangle((0, 0, w, H), fill=TURF)
    ez0 = GOAL_X - cam
    ez1 = GOAL_X + 10 * PX_PER_YD - cam
    if ez0 < w:
        d.rectangle((ez0, 0, ez1, H), fill=ENDZONE)
        for k in range(int(ez0) - 40, int(ez1), 8):  # end zone hash
            d.line((k, H, k + 20, 0), fill=dim(ENDZONE, 1.35))
        horseshoe(d, ez0 + 4, 4, dim(GOLD, 0.8), 0.9)
        if ez1 < w:
            d.rectangle((ez1, 0, w, H), fill=(6, 18, 8))
    first = int(cam // (5 * PX_PER_YD))
    for k in range(first, first + w // (5 * PX_PER_YD) + 2):
        wx = k * 5 * PX_PER_YD
        yd = 25 + k * 5
        if yd > 100:
            break
        x = wx - cam
        d.line((x, 0, x, H), fill=WHITE if yd == 100 else TURF_LINE)
        if yd % 10 == 0 and yd < 100:
            n = str(min(yd, 100 - yd))
            d.text((x - R.text_w(R.F_SMALL, n) // 2, 0), n, font=R.F_SMALL, fill=dim(WHITE, 0.55))
        for hx in range(1, 5):  # hash marks
            xx = x + hx * PX_PER_YD
            d.point((xx, 13), fill=TURF_LINE)
            d.point((xx, 19), fill=TURF_LINE)


def _player(d, x, ground, pose, i=0, jersey=BLUE):
    """Little football player. pose: run / throw_back / throw / arms_up / catch."""
    d.ellipse((x - 3, ground - 26, x + 3, ground - 20), fill=GOLD)
    d.line((x + 2, ground - 23, x + 4, ground - 23), fill=WHITE)
    santa_hat(d, x, ground - 26)
    d.line((x, ground - 20, x, ground - 10), fill=jersey, width=3)
    hip = (x, ground - 10)
    if pose == 'run':
        st = (i // 3) % 2
        d.line((hip, (x + (5 if st else 2), ground)), fill=WHITE, width=2)
        d.line((hip, (x - (6 if st else 3), ground - (3 if st else 1))), fill=WHITE, width=2)
    else:
        d.line((hip, (x + 3, ground)), fill=WHITE, width=2)
        d.line((hip, (x - 3, ground)), fill=WHITE, width=2)
    sh = (x, ground - 18)
    if pose == 'throw_back':
        d.line((sh, (x - 5, ground - 24)), fill=jersey, width=2)
        d.line((sh, (x + 4, ground - 15)), fill=jersey, width=2)
    elif pose == 'throw':
        d.line((sh, (x + 6, ground - 25)), fill=jersey, width=2)
        d.line((sh, (x - 3, ground - 14)), fill=jersey, width=2)
    elif pose in ('arms_up', 'catch'):
        d.line((sh, (x - 4, ground - 28)), fill=jersey, width=2)
        d.line((sh, (x + 4, ground - 28)), fill=jersey, width=2)
    else:
        d.line((sh, (x - 5, ground - 13 + (i // 3) % 2 * 2)), fill=jersey, width=2)


def anim_touchdown(w, text):
    """TDs: the QB drops back and lets it fly, the camera rides with the ball downfield,
    and the receiver hauls it in in the end zone. Then fireworks."""
    qb_x = 46
    rec_x = GOAL_X + 40
    cam_max = GOAL_X + 10 * PX_PER_YD + 20 - w
    drop, flight = int(0.7 * FPS), int(1.9 * FPS)
    fw = Particles()
    trail = []
    for i in range(drop + flight + int(1.8 * FPS)):
        if i < drop:  # dropback + throw
            img, d = canvas(w)
            _field_world(d, w, 0)
            pose = 'throw' if i > drop - 5 else 'throw_back'
            _player(d, qb_x - min(i, 12) * 0.6, 30, pose)
            if pose == 'throw_back':
                football(d, qb_x - min(i, 12) * 0.6 - 6, 6, 0, 0.6)
            yield img, DT
            continue
        f = min(1.0, (i - drop) / flight)
        t = f * f * (3 - 2 * f) * 0.35 + f * 0.65            # quick release, slight settle at the end
        bx = qb_x + 6 + (rec_x - qb_x - 6) * t
        by = 6 - 3 * t + 7 * math.sin(math.pi * t)            # leaves the QB's hand, rides mid-screen, drops into the hands
        size = 0.8 + 0.35 * math.sin(math.pi * t)              # 3rd person: ball looms bigger mid-flight
        cam = max(0.0, min(cam_max, bx - 110))
        img, d = canvas(w)
        _field_world(d, w, cam)
        if qb_x - cam > -10:
            _player(d, qb_x - 7 - cam, 30, 'throw')
        rx = rec_x - cam
        caught = f >= 1
        if rx < w + 10:
            run_in = 0 if t > 0.85 else (0.85 - t) * 60
            _player(d, rx - run_in, 30, 'catch' if t > 0.8 else 'run', i)
        trail.append((bx, by))
        for k, (tx, ty) in enumerate(trail[-12::2]):
            d.point((tx - cam, ty), fill=dim(WHITE, 0.2 + k * 0.1))
        if caught:
            football(d, rx, 3, 0, 0.8)
        else:
            football(d, bx - cam, by, i, size)
        if caught:
            k = i - drop - flight
            if k % 6 == 0:
                fw.burst(random.randint(20, w - 20), random.randint(4, 14), 30, speed=(1.2, 3.0),
                         cols=[random.choice(CONFETTI)], life=(14, 24))
            fw.step(d, gravity=0.05, drag=0.93)
            if k >= 6:
                outline_text(d, w, 'TOUCHDOWN!', [GOLD, WHITE, GREEN][(k // 4) % 3], x=12)
        yield img, DT


def anim_winner(w, text, word='WINNER!'):
    """Moneyline / spread: the Blue Horseshoe drops in, bounces, and sparkles."""
    n = int(1.0 * FPS)
    hx = 8
    sp = Particles()
    for i in range(n + int(1.5 * FPS)):
        img, d = canvas(w)
        t = min(1.0, i / n)
        y = -28 + 32 * bounce(t)
        horseshoe(d, hx, y)
        horseshoe(d, w - 26, y)
        if i == n:
            sp.burst(hx + 9, 16, 24, cols=XMAS_CONFETTI if xmas() else [GOLD, WHITE, BLUE])
            sp.burst(w - 17, 16, 24, cols=XMAS_CONFETTI if xmas() else [GOLD, WHITE, BLUE])
        if i > n and i % 5 == 0:
            sp.burst(random.randint(30, w - 30), random.randint(3, 28), 6, speed=(0.3, 1.2), cols=[GOLD, WHITE], life=(8, 14))
        sp.step(d, gravity=0.04)
        if i >= n - 6:
            slide = max(0.0, 1 - (i - (n - 6)) / 8)
            tw = R.text_w(R.F_FLASH, word)
            x = (w - tw) // 2 + int(slide * w)
            outline_text(d, w, word, [GOLD, WHITE][(i // 5) % 2], x=x)
        yield img, DT


def anim_covered(w, text):
    return anim_winner(w, text, 'COVERED!')


def anim_total(w, text, over=True):
    """Totals: a scoreboard counter spins up past the line."""
    m = re.search(r'(\d+(?:\.\d+)?)', text or '')
    line = float(m.group(1)) if m else 45.5
    target = int(math.floor(line)) + 1 if over else int(math.floor(line))
    n = int(1.4 * FPS)
    font = R.F_FLASH
    word = 'OVER!' if over else 'UNDER!'
    for i in range(n + int(1.3 * FPS)):
        img, d = canvas(w)
        t = min(1.0, i / n)
        val = int(round(target * ease_out(t)))
        s = '%d' % val
        # scoreboard box
        bw = R.text_w(font, '888') + 10
        bx = 6
        d.rectangle((bx, 2, bx + bw, 29), outline=GOLD)
        d.text((bx + bw - 5 - R.text_w(font, s), 6), s, font=font,
               fill=GREEN if t >= 1 and (i // 4) % 2 else (255, 140, 30))
        lt = 'LINE %s' % R.ascii_safe(('%g' % line))
        d.text((bx + bw + 8, 3), lt, font=R.F_SMALL, fill=R.DIM)
        bar_x0, bar_x1 = bx + bw + 8, w - R.text_w(font, 'UNDER!') - 18
        d.rectangle((bar_x0, 18, bar_x1, 22), outline=R.SEP)
        fill = min(1.0, val / max(1.0, line))
        d.rectangle((bar_x0 + 1, 19, bar_x0 + 1 + int((bar_x1 - bar_x0 - 2) * fill), 21), fill=GREEN if over else BLUE)
        lx = bar_x0 + int((bar_x1 - bar_x0) * min(1.0, line / max(line, target)))
        d.line((lx, 15, lx, 25), fill=WHITE)
        if t >= 1:
            tw = R.text_w(font, word)
            d.text((w - tw - 10, 6), word, font=font, fill=[GOLD, WHITE][(i // 5) % 2])
        yield img, DT


def anim_over(w, text):
    return anim_total(w, text, True)


def anim_under(w, text):
    return anim_total(w, text, False)


def anim_hit(w, text):
    """Anything else: confetti cannon from both ends."""
    c = Particles()
    for i in range(int(1.8 * FPS)):
        img, d = canvas(w)
        if i in (0, 8, 16):
            c.burst(4, 30, 30, speed=(2, 5), up=2)
            c.burst(w - 4, 30, 30, speed=(2, 5), up=2)
        c.step(d, gravity=0.15)
        if i > 6:
            outline_text(d, w, 'HIT!', [GREEN, WHITE][(i // 4) % 2])
        yield img, DT


# ---------------------------------------------------------------- injury
def _cart(d, x, i):
    """Medical cart driving left: white body, red cross, blinking light."""
    d.rectangle((x, 14, x + 30, 25), fill=WHITE)                 # body
    d.rectangle((x + 4, 8, x + 16, 14), outline=(150, 160, 180))  # windshield frame / roof
    d.line((x + 4, 8, x + 22, 8), fill=(150, 160, 180))
    d.rectangle((x + 19, 16, x + 27, 18), fill=RED)              # red cross
    d.rectangle((x + 22, 13, x + 24, 21), fill=RED)
    d.ellipse((x + 3, 23, x + 9, 29), fill=(30, 30, 30))         # wheels
    d.ellipse((x + 21, 23, x + 27, 29), fill=(30, 30, 30))
    d.rectangle((x + 9, 5, x + 11, 7), fill=(255, 176, 32) if (i // 4) % 2 else (90, 60, 10))  # light


def anim_injury(w, text):
    """A player on a slip got hurt: he's down, the medical cart drives out. INJURY."""
    drive, hold = int(1.2 * FPS), int(1.3 * FPS)
    px = w // 2 - 30
    for i in range(drive + hold):
        img, d = canvas(w, TURF)
        for k in range(0, w, 30):
            d.line((k, 0, k, H), fill=TURF_LINE)
        # player down on the field, a trainer kneeling next to him
        d.ellipse((px - 22, 23, px - 16, 29), fill=GOLD)
        d.line((px - 16, 26, px - 2, 27), fill=BLUE, width=3)
        d.line((px - 2, 27, px + 6, 29), fill=WHITE, width=2)
        d.ellipse((px + 2, 13, px + 7, 18), fill=(225, 190, 150))
        d.line((px + 4, 18, px + 4, 24), fill=(200, 40, 40), width=2)
        d.line((px + 4, 24, px + 9, 29), fill=(30, 30, 30), width=2)
        t = min(1.0, i / drive)
        _cart(d, w + 4 - (w + 4 - (px + 16)) * ease_out(t), i)
        if i > drive - 6:
            k = i - (drive - 6)
            word = 'INJURY'
            tw = R.text_w(R.F_FLASH, word)
            outline_text(d, w, word, [(255, 176, 32), WHITE][(k // 6) % 2], x=px + 60 + max(0, 30 - k * 5) if px + 60 + tw < w else 4)
        yield img, DT


# ---------------------------------------------------------------- field goal (a slip cashed)
def anim_fieldgoal(w, text):
    """Slip cashed: the game-winning field goal. Snap, kick, it splits the uprights,
    IT'S GOOD! and then money rains with the payout."""
    post_x = w - 46
    hold_x = 36
    approach, flight = int(0.6 * FPS), int(1.3 * FPS)
    sp = Particles()
    for i in range(approach + flight + int(1.0 * FPS)):
        img, d = canvas(w, TURF)
        for k in range(0, w, 30):
            d.line((k, 0, k, H), fill=TURF_LINE)
        # goal post (side view, the ball flies away from us through it)
        good = i >= approach + int(flight * 0.62)
        pc = GOLD if not good or (i // 3) % 2 else WHITE
        d.line((post_x, 31, post_x, 20), fill=pc, width=2)
        d.line((post_x - 12, 20, post_x + 12, 20), fill=pc, width=2)
        d.line((post_x - 12, 20, post_x - 12, 0), fill=pc, width=2)
        d.line((post_x + 12, 20, post_x + 12, 0), fill=pc, width=2)
        if xmas():
            _candy.col = pc
            _candy(img, (post_x - 13, 0, post_x + 13, 31))
        # holder kneeling
        d.ellipse((hold_x + 3, 16, hold_x + 9, 22), fill=GOLD)
        santa_hat(d, hold_x + 6, 16)
        d.line((hold_x + 6, 22, hold_x + 6, 27), fill=BLUE, width=3)
        d.line((hold_x + 6, 27, hold_x + 11, 30), fill=WHITE, width=2)
        if i < approach:  # kicker's run-up and swing
            kx = hold_x - 30 + i * (24 / approach)
            _player(d, kx, 30, 'run', i, jersey=(220, 220, 230))
            football(d, hold_x + 1, 27, 0, 0.7)
            if i > approach - 4:
                d.line((kx, 20, kx + 8, 24), fill=WHITE, width=2)  # leg swing
        else:
            _player(d, hold_x - 4, 30, 'arms_up' if good else 'stand', i, jersey=(220, 220, 230))
            t = (i - approach) / flight
            if t <= 1:
                bx = hold_x + 1 + (post_x - hold_x + 6) * t
                by = 27 - 30 * math.sin(math.pi * t * 0.62)
                football(d, bx, by, i, max(0.35, 0.9 - 0.55 * t))
            if good and i == approach + int(flight * 0.62):
                sp.burst(post_x, 6, 40, cols=[GOLD, WHITE], up=1)
                sp.burst(post_x, 6, 20, cols=[GREEN], up=1)
        sp.step(d)
        if good:
            k = i - (approach + int(flight * 0.62))
            if k > 3:
                outline_text(d, w, "IT'S GOOD!", [GOLD, WHITE][(k // 4) % 2], x=hold_x + 30)
        yield img, DT
    for f in _money_rain(w, text):
        yield f


def _money_rain(w, text):
    bills = [[random.uniform(0, w), random.uniform(-40, 0), random.uniform(0.5, 1.4)] for _ in range(26)]
    msg = R.ascii_safe(text or 'CASHED').upper()
    font = R.F_FLASH
    font = R.smaller(font, msg, w - 56)   # clear of both horseshoes, even on a 3-panel strip
    for i in range(int(2.4 * FPS)):
        img, d = canvas(w, (0, 18, 6))
        for b in bills:
            b[1] += b[2]
            if b[1] > H + 6:
                b[1] = -8
                b[0] = random.uniform(0, w)
            d.text((b[0], b[1]), '$', font=R.F_SMALL, fill=dim(GREEN, 0.6 + 0.4 * (b[2] > 1)))
        tw = R.text_w(font, msg)
        if tw <= w - 56:   # a long leg name on a short strip gets the room instead of the horseshoes
            horseshoe(d, 4, 4, GOLD, 0.95)
            horseshoe(d, w - 22, 4, GOLD, 0.95)
        asc, desc = font.getmetrics()
        x, y = (w - tw) // 2, (H - asc - desc) // 2 + 1
        for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            d.text((x + ox, y + oy), msg, font=font, fill=(0, 0, 0))
        d.text((x, y), msg, font=font, fill=[GOLD, WHITE][(i // 6) % 2])
        yield img, DT


# ---------------------------------------------------------------- losses
STRIPE = (20, 20, 20)


def _ref(d, x, ground, arms):
    """Referee in stripes. arms: 0..1 sweep for the wave-off (arms crossing in front)."""
    d.ellipse((x - 3, ground - 26, x + 3, ground - 20), fill=(225, 190, 150))   # face
    d.rectangle((x - 3, ground - 27, x + 3, ground - 25), fill=WHITE)           # cap
    d.line((x + 3, ground - 25, x + 5, ground - 25), fill=WHITE)                # bill
    santa_hat(d, x, ground - 27)
    for k in range(5):                                                          # striped shirt
        d.line((x - 2, ground - 19 + k * 2, x + 2, ground - 19 + k * 2), fill=WHITE if k % 2 == 0 else STRIPE, width=1)
        d.line((x - 2, ground - 18 + k * 2, x + 2, ground - 18 + k * 2), fill=STRIPE if k % 2 == 0 else WHITE, width=1)
    d.line((x - 1, ground - 9, x - 3, ground), fill=STRIPE, width=2)            # legs
    d.line((x + 1, ground - 9, x + 3, ground), fill=STRIPE, width=2)
    sw = math.sin(arms * math.pi * 2) * 13                                      # arms sweep across, waist high
    sh = ground - 18
    skin = (225, 190, 150)
    for side in (-1, 1):
        hx, hy = x + side * 3 + side * sw, sh + 4
        d.line((x + side * 3, sh, hx, hy), fill=STRIPE, width=2)
        d.rectangle((hx - 1, hy - 1, hx + 1, hy + 1), fill=skin)


def anim_nogood(w, text):
    """A leg lost: the referee waves it off. NO GOOD."""
    n = int(2.4 * FPS)
    rx = 44
    for i in range(n):
        img, d = canvas(w, TURF)
        for k in range(0, w, 30):
            d.line((k, 0, k, H), fill=TURF_LINE)
        _ref(d, rx, 30, i / 14.0)
        if i > 8:
            outline_text(d, w, 'NO GOOD', [RED, WHITE][(i // 6) % 2], x=rx + 40)
        yield img, DT


def anim_short(w, text):
    """A near miss: the runner dives for the marker and the ball is spotted just short.
    text is 'cur:line' (e.g. '64:69.5')."""
    try:
        cur, line = [float(v) for v in (text or '').split(':')[:2]]
    except ValueError:
        cur, line = 0.0, 0.0
    # Keep 'JUST SHORT' on the panels: on a narrow strip (3 panels) the marker moves left to make room,
    # and if it still won't fit the smaller font is used.
    f_short = R.F_SCORE
    room = lambda f: w - 10 - max(R.text_w(f, 'JUST SHORT'), R.text_w(R.F_SMALL, '%g / %g' % (cur, line)) if line else 0)
    if room(f_short) < 80:
        f_short = R.F_SMALL
    marker_x = max(76, min(int(w * 0.62), room(f_short)))
    spot_x = marker_x - 4                       # the ball's nose stops just shy of the line
    dash, dive = int(0.8 * FPS), int(0.5 * FPS)
    for i in range(dash + dive + int(1.6 * FPS)):
        img, d = canvas(w, TURF)
        for k in range(0, w, 30):
            d.line((k, 0, k, H), fill=TURF_LINE)
        d.line((marker_x, 0, marker_x, H), fill=(255, 215, 0), width=2)        # TV first-down line
        d.rectangle((marker_x - 1, 0, marker_x + 1, 4), fill=(255, 120, 0))   # chain stick on the sideline
        if i < dash:
            t = i / dash
            x = 10 + (spot_x - 34 - 10) * t
            _player(d, x, 30, 'run', i)
            football(d, x + 3, 14, 0, 0.6)
        else:
            k = i - dash
            t = min(1.0, k / dive)
            bx = spot_x - 34 + 28 * ease_out(t)   # body slides forward on the dive
            # diving runner, stretched out flat with the ball out in front
            d.ellipse((bx - 30, 20, bx - 24, 26), fill=GOLD)
            d.line((bx - 24, 24, bx - 8, 25), fill=BLUE, width=3)
            d.line((bx - 8, 25, bx + 2, 25), fill=BLUE, width=2)
            d.line((bx - 36, 25, bx - 30, 27), fill=WHITE, width=2)
            football(d, bx + 1, 25, 0, 0.8)
            if t >= 1:
                gap_l, gap_r = bx + 6, marker_x - 1
                if (k // 4) % 2:
                    d.line((gap_l, 29, gap_r, 29), fill=RED)     # the measurement: this much short
                    d.line((gap_l, 27, gap_l, 31), fill=RED)
                    d.line((gap_r, 27, gap_r, 31), fill=RED)
                if k > dive + 6:
                    if line:
                        stat = '%s / %s' % (('%g' % cur), ('%g' % line))
                        d.text((marker_x + 8, 1), stat, font=R.F_SMALL, fill=WHITE)
                    d.text((marker_x + 8, 13), 'JUST SHORT', font=f_short, fill=[RED, WHITE][(k // 6) % 2])
        yield img, DT


# ---------------------------------------------------------------- scoring update
def _hex(c, default):
    try:
        c = str(c).lstrip('#')
        return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))
    except (ValueError, IndexError):
        return default


# logos and team info for the score train; bhticker.py fills these in
CONTEXT = {'logos': None, 'teams': {}}


def _team_col(t):
    col = _hex(t.get('color'), BLUE)
    if sum(col) < 120:                      # near-black team colors vanish on LEDs: use the alternate
        col = _hex(t.get('alternateColor'), WHITE)
    return col


def _wheel(d, cx, cy, r, turn, col=(150, 150, 160)):
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(30, 30, 34), outline=col)
    for k in range(2):                       # two spokes that spin as the train rolls
        a = turn + k * math.pi / 2
        dx, dy = math.cos(a) * (r - 1), math.sin(a) * (r - 1)
        d.line((cx - dx, cy - dy, cx + dx, cy + dy), fill=col)


def _engine(img, d, x, col, alt, turn, pump, moving, logo=None):
    """Locomotive facing left, 46px long, with an engineer pumping his arms out of the cab."""
    body = col
    trim = alt if sum(alt) > 150 else WHITE
    # cowcatcher, boiler, cab
    d.polygon([(x, 27), (x + 6, 20), (x + 6, 27)], fill=(120, 120, 130))
    d.rectangle((x + 6, 14, x + 30, 26), fill=body)
    d.line((x + 6, 14, x + 30, 14), fill=trim)
    d.rectangle((x + 29, 6, x + 45, 26), fill=body)
    d.rectangle((x + 28, 4, x + 46, 6), fill=trim)                 # cab roof
    d.rectangle((x + 32, 9, x + 42, 17), fill=(15, 20, 35))         # window
    d.rectangle((x + 10, 8, x + 14, 14), fill=(60, 60, 70))         # smokestack
    d.rectangle((x + 9, 7, x + 15, 8), fill=(90, 90, 100))
    d.ellipse((x + 3, 17, x + 7, 21), fill=(255, 230, 120))         # headlight
    if logo is not None:                                             # team logo on a plate on the boiler
        d.ellipse((x + 15, 13, x + 28, 26), fill=(12, 16, 30), outline=trim)
        R._paste_logo(img, logo, x + 16, 14, 12)
    # engineer: head in the window, arms pumping up out of it
    skin = (225, 185, 145)
    d.ellipse((x + 35, 10, x + 40, 15), fill=skin)
    d.rectangle((x + 34, 9, x + 41, 10), fill=trim)                 # cap
    up = pump if not moving else 0.35
    for side, ax in ((-1, x + 33), (1, x + 42)):
        hy = 9 - int(7 * up)                                         # hands go up and down
        hx = ax + side * (2 + int(2 * up))
        d.line((ax, 14, hx, hy), fill=skin, width=2)
        d.rectangle((hx - 1, hy - 1, hx + 1, hy + 1), fill=skin)
    for k, wx in enumerate((x + 12, x + 22, x + 37)):
        _wheel(d, wx, 27, 4, turn + k)
    d.line((x + 12, 27, x + 37, 27), fill=(170, 170, 180))          # side rod


def _car_plain(d, x, width, edge, turn, top=5):
    d.rectangle((x, top, x + width, 25), fill=(22, 26, 40), outline=edge)
    for wx in (x + 7, x + width - 7):
        _wheel(d, wx, 27, 3, turn)


def _sleigh_engine(d, x, pump, moving, i):
    """Christmas week's locomotive, facing left and 46px long: two reindeer pulling Santa's sleigh,
    Santa waving both arms when it stops."""
    BROWN, ANT = (140, 85, 40), (200, 170, 120)
    gallop = (i // 3) % 2 if moving else 0
    for n, rx in enumerate((x + 4, x + 15)):                   # reindeer, front one red-nosed
        d.ellipse((rx, 18, rx + 8, 23), fill=BROWN)
        d.line((rx + 1, 19, rx - 1, 15), fill=BROWN, width=2)   # neck
        d.rectangle((rx - 3, 13, rx, 15), fill=BROWN)           # head
        d.line((rx - 1, 12, rx - 2, 9), fill=ANT)               # antlers
        d.line((rx, 12, rx + 2, 9), fill=ANT)
        d.point((rx - 3, 10), fill=ANT)
        for lx in (rx + 1, rx + 7):
            d.line((lx, 23, lx + (-2 if gallop else 1), 29), fill=BROWN)
        if n == 0:
            d.point((rx - 4, 14), fill=(255, 40, 40) if (i // 6) % 3 else (255, 160, 160))
    d.line((x + 12, 20, x + 15, 20), fill=GOLD)                 # harness
    d.line((x + 23, 20, x + 27, 20), fill=GOLD)
    d.polygon([(x + 26, 14), (x + 45, 14), (x + 45, 27), (x + 28, 27)], fill=(200, 25, 35))   # sleigh
    d.line((x + 26, 14, x + 45, 14), fill=GOLD)
    d.line((x + 25, 29, x + 46, 29), fill=GOLD)                 # runner, curled at the front
    d.point((x + 24, 28), fill=GOLD)
    d.point((x + 24, 27), fill=GOLD)
    d.ellipse((x + 38, 5, x + 46, 14), fill=(150, 100, 50))     # sack
    d.rectangle((x + 30, 7, x + 36, 14), fill=XRED)             # Santa
    d.ellipse((x + 31, 2, x + 35, 7), fill=(240, 200, 170))
    d.line((x + 31, 7, x + 35, 7), fill=XWHITE)                 # beard
    d.line((x + 31, 2, x + 35, 2), fill=XRED)                   # hat
    d.point((x + 36, 1), fill=XWHITE)
    up = pump if not moving else 0.2
    for side, ax in ((-1, x + 30), (1, x + 36)):
        hy = 8 - int(6 * up)
        hx = ax + side * (2 + int(2 * up))
        d.line((ax, 9, hx, hy), fill=XRED, width=2)
        d.point((hx, hy - 1), fill=XWHITE)


def _sled(d, x, width, edge, turn, top=5):
    """A car for the sleigh: a gift box on runners, with lights along its top edge."""
    d.rectangle((x, top, x + width, 25), fill=(22, 26, 40), outline=edge)
    d.line((x + 1, 27, x + width - 1, 27), fill=GOLD)
    for k in range(x + 4, x + width - 2, 9):
        d.line((k, 25, k, 27), fill=GOLD)
    for n, k in enumerate(range(x + 3, x + width - 1, 6)):
        on = (n + int(-turn)) % 3
        d.point((k, top), fill=(XRED, XGREEN, GOLD)[on])


_car = _car_plain


def anim_score(w, text, sleigh=False):
    """A game on a ticket scored: a train pulls the update in. The engine wears the scoring team's
    colors and the engineer pumps his arms; the cars carry the play and both teams' logos and scores.
    It eases in to a stop in the middle, celebrates, then pulls away.
    text: 'GAMEID|side|PLAY|away score|home score'."""
    try:
        gid, side, play, as_, hs = text.split('|')
    except ValueError:
        return
    teams = CONTEXT['teams'].get(gid)
    if not teams:
        return
    away, home, sport = teams
    logos = CONTEXT.get('logos')
    me = away if side == 'a' else home
    col = _team_col(me)
    alt = _hex(me.get('alternateColor'), WHITE)
    word = {'TOUCHDOWN': 'TD', 'FIELD GOAL': 'FG'}.get(play, play)
    gap = 4

    def layout(compact):
        # compact (3 panels): smaller play logo, both scores on one scoreboard car, so it all fits
        f_sc = R.F_BIG if compact else (R.F_FLASH if R.text_w(R.F_FLASH, '88') < 30 else R.F_BIG)
        L = 20 if compact else 24
        big = logos.get(me, sport, L) if logos else None
        txt = word if big is not None else R.ascii_safe(R._ab(me)) + ' ' + word
        pad = 3 if compact else 4
        c1 = (pad + L + pad + 1 if big is not None else 6) + R.text_w(R.F_BIG, txt) + (4 if compact else 6)
        if compact:
            cars = [('board', None, None, None, 3 + 18 + 3 + R.text_w(f_sc, as_) + 5 + R.text_w(f_sc, hs) + 3 + 18 + 3)]
        else:
            cars = [('team', t, sc, mine, 4 + 20 + 4 + R.text_w(f_sc, sc) + 6)
                    for t, sc, mine in ((away, as_, side == 'a'), (home, hs, side == 'h'))]
        total = 46 + gap + c1 + sum(gap + c[4] for c in cars)
        return dict(f_sc=f_sc, L=L, big=big, txt=txt, pad=pad, c1=c1, cars=cars, total=total)

    lay = layout(False)
    if lay['total'] > w - 4:
        lay = layout(True)
    f_big, LOGO, big_logo, play_txt, pad, c1, cars, total = (lay[k] for k in ('f_sc', 'L', 'big', 'txt', 'pad', 'c1', 'cars', 'total'))
    stop = max(2, (w - total) // 2)
    t_in, t_hold, t_out = int(1.6 * FPS), int(3.0 * FPS), int(1.4 * FPS)   # an unhurried roll in and out
    smoke = Particles()
    top, bot = R.caps(f_big)
    for i in range(t_in + t_hold + t_out):
        if i < t_in:
            p = ease_out(i / t_in)
            x = int(w + (stop - w) * p)
            moving = True
        elif i < t_in + t_hold:
            x, moving = stop, False
        else:
            p = ((i - t_in - t_hold) / t_out) ** 2          # ease in: gets going, then gone
            x = int(stop + (-total - 10 - stop) * p)
            moving = True
        img, d = canvas(w, (3, 6, 18) if sleigh else (0, 0, 0))
        if sleigh:   # a snowy night instead of the track
            d.rectangle((0, 30, w, 31), fill=(200, 210, 225))
            for k in range(-(x % 11), w, 11):
                d.point((k, 29), fill=(150, 160, 180))
        else:
            d.line((0, 31, w, 31), fill=(70, 70, 80))            # the track
            for k in range(-(x % 8), w, 8):
                d.point((k, 31), fill=(110, 90, 60))
        _car = _sled if sleigh else _car_plain
        turn = -x / 4.0
        pump = abs(math.sin(i * 0.55))
        # cars, drawn behind the engine's couplers
        cx = x + 46 + gap
        _car(d, cx, c1, col, turn, top=1)
        tx = cx + 6
        if big_logo is not None:
            R._paste_logo(img, big_logo, cx + pad, 2 + (24 - LOGO) // 2, LOGO)
            tx = cx + pad + LOGO + pad + 1
        d.text((tx, 14 - (R.caps(R.F_BIG)[0] + R.caps(R.F_BIG)[1]) // 2), play_txt, font=R.F_BIG, fill=col)
        cx += c1
        flash = not moving and (i // 5) % 2 == 0
        for kind, t, sc, mine, cw in cars:
            d.line((cx, 22, cx + gap, 22), fill=(120, 120, 130))     # coupler
            cx += gap
            if kind == 'board':
                # away logo, away score - home score, home logo
                _car(d, cx, cw, col, turn)
                bx = cx + 3
                for t2, sc2, mine2, first in ((away, as_, side == 'a', True), (home, hs, side == 'h', False)):
                    lg = logos.get(t2, sport, 18) if logos else None
                    sw = R.text_w(f_big, sc2)
                    fill = (GOLD if flash else WHITE) if mine2 else R.DIM
                    if first:
                        if lg is not None:
                            R._paste_logo(img, lg, bx, 6, 18)
                        else:
                            d.text((bx, 9), R.ascii_safe(R._ab(t2))[:3], font=R.F_SMALL, fill=WHITE)
                        bx += 18 + 3
                        d.text((bx, 15 - (top + bot) // 2), sc2, font=f_big, fill=fill)
                        bx += sw + 1
                        d.line((bx, 15, bx + 2, 15), fill=R.DIM)   # dash between the scores
                        bx += 4
                    else:
                        d.text((bx, 15 - (top + bot) // 2), sc2, font=f_big, fill=fill)
                        bx += sw + 3
                        if lg is not None:
                            R._paste_logo(img, lg, bx, 6, 18)
                        else:
                            d.text((bx, 9), R.ascii_safe(R._ab(t2))[:3], font=R.F_SMALL, fill=WHITE)
            else:
                _car(d, cx, cw, _team_col(t) if mine else (60, 70, 95), turn)
                logo = logos.get(t, sport, 18) if logos else None
                if logo is not None:
                    R._paste_logo(img, logo, cx + 4, 6, 18)
                else:
                    d.text((cx + 4, 9), R.ascii_safe(R._ab(t))[:3], font=R.F_SMALL, fill=WHITE)
                d.text((cx + 28, 15 - (top + bot) // 2), sc, font=f_big,
                       fill=(GOLD if flash else WHITE) if mine else R.DIM)
            cx += cw
        d.line((x + 46, 22, x + 46 + gap, 22), fill=(120, 120, 130))
        if sleigh:
            _sleigh_engine(d, x, pump, moving, i)
            if i % 2 == 0 and -10 < x + 46 < w + 10:   # sparkles kicked up behind the sleigh
                smoke.p.append([x + 47, random.uniform(20, 29), random.uniform(0.3, 1.0), -random.uniform(0.1, 0.5), random.choice([GOLD, XWHITE, (180, 200, 255)]), 14])
            smoke.step(d, gravity=0.0, drag=0.96)
            yield img, DT
            continue
        _engine(img, d, x, col, alt, turn, pump, moving)
        if i % (3 if moving else 6) == 0 and -10 < x + 12 < w:   # smoke from the stack
            smoke.p.append([x + 12, 5, random.uniform(0.3, 1.2), -random.uniform(0.4, 0.9), (170, 170, 180), 20])
            smoke.p.append([x + 13, 5, random.uniform(0.3, 1.2), -random.uniform(0.2, 0.7), (130, 130, 140), 16])
        smoke.step(d, gravity=-0.01, drag=0.97)
        yield img, DT

STEEL = (230, 170, 20)       # crane yellow
HAZARD = ((240, 190, 0), (25, 25, 25))


def _hazard_bar(d, x0, y, x1, h=2):
    """Yellow and black construction stripes."""
    for k in range(x0, x1 + 1):
        d.line((k, y, k, y + h - 1), fill=HAZARD[((k - x0) // 3) % 2])


def anim_score_crane(w, text):
    """A game on a ticket scored, construction style: a tower crane swings in a steel sign with the play
    and the score, sets it down, the crew welds it in place (sparks, flashing beacon), then lifts it away.
    text: 'GAMEID|side|PLAY|away score|home score'."""
    try:
        gid, side, play, as_, hs = text.split('|')
    except ValueError:
        return
    teams = CONTEXT['teams'].get(gid)
    if not teams:
        return
    away, home, sport = teams
    logos = CONTEXT.get('logos')
    me = away if side == 'a' else home
    col = _team_col(me)
    word = {'TOUCHDOWN': 'TD', 'FIELD GOAL': 'FG'}.get(play, play)
    F = R.F_BIG
    top_c, bot_c = R.caps(F)
    LG = 16

    def mark_w(t):
        lg = logos.get(t, sport, LG) if logos else None
        return LG if lg is not None else R.text_w(R.F_SMALL, R.ascii_safe(R._ab(t))[:3])

    show_me = True
    sw = 4 + mark_w(me) + 3 + R.text_w(F, word) + 11 + mark_w(away) + 3 + R.text_w(F, as_) + 7 + R.text_w(F, hs) + 3 + mark_w(home) + 4
    if sw > w - 22:                       # long play name on a narrow ticker: drop the first logo
        show_me = False
        sw -= mark_w(me) + 3
    SH = 21                               # sign height
    MAST = 12                             # the crane's tower takes the left edge
    sx_stop = MAST + max(2, (w - MAST - sw) // 2)
    y_fly, y_land = 6, 10                 # sign top while flying / set down (bottom on the ground at 30)
    t_in, t_drop, t_hold, t_out = int(1.6 * FPS), int(0.5 * FPS), int(2.6 * FPS), int(1.2 * FPS)
    sparks, dust = Particles(), Particles()

    def mark(img, d, t, x, cy):
        lg = logos.get(t, sport, LG) if logos else None
        if lg is not None:
            R._paste_logo(img, lg, x, cy - LG // 2, LG)
            return LG
        ab = R.ascii_safe(R._ab(t))[:3]
        d.text((x, cy - 5), ab, font=R.F_SMALL, fill=WHITE)
        return R.text_w(R.F_SMALL, ab)

    for i in range(t_in + t_drop + t_hold + t_out):
        sway = 0.0
        if i < t_in:
            p = ease_out(i / t_in)
            sx = int(w + 4 + (sx_stop - w - 4) * p)
            sy = y_fly
            sway = math.sin(i * 0.3) * 2.5 * (1 - p)          # swings as it travels, settles at the stop
            phase = 'in'
        elif i < t_in + t_drop:
            q = (i - t_in) / t_drop
            sx = sx_stop
            sy = y_fly + (y_land - y_fly) * min(1.0, q * 1.4) - (1 if 0.7 < q < 0.85 else 0)   # little bounce
            phase = 'drop'
            if i == t_in + t_drop - 1:
                dust.burst(sx + 2, 30, 10, speed=(0.3, 1.2), cols=[(140, 110, 70), (110, 90, 60)], up=0.4, life=(8, 16))
                dust.burst(sx + sw - 2, 30, 10, speed=(0.3, 1.2), cols=[(140, 110, 70), (110, 90, 60)], up=0.4, life=(8, 16))
        elif i < t_in + t_drop + t_hold:
            sx, sy, phase = sx_stop, y_land, 'hold'
        else:
            q = ((i - t_in - t_drop - t_hold) / t_out) ** 2
            sx, sy, phase = sx_stop, y_land + (-SH - 6 - y_land) * q, 'out'
        sy = int(round(sy))
        img, d = canvas(w)
        # ground
        d.line((0, 31, w, 31), fill=(95, 75, 45))
        for k in range(3, w, 11):
            d.point((k, 31), fill=(130, 105, 65))
        # tower crane: lattice mast on the left, jib across the top
        for yy in range(3, 31, 4):
            d.line((3, yy, 8, yy + 4), fill=STEEL)
            d.line((8, yy, 3, yy + 4), fill=STEEL)
        d.line((3, 3, 3, 31), fill=STEEL)
        d.line((8, 3, 8, 31), fill=STEEL)
        d.line((0, 1, w, 1), fill=STEEL)
        for k in range(10, w, 6):                             # jib lattice
            d.line((k, 1, k + 3, 3), fill=(170, 125, 15))
            d.line((k + 3, 3, k + 6, 1), fill=(170, 125, 15))
        d.line((10, 3, w, 3), fill=(170, 125, 15))
        d.rectangle((1, 4, 10, 8), fill=(200, 205, 215))     # operator cab
        d.rectangle((6, 5, 9, 7), fill=(30, 60, 100))
        beacon_on = phase in ('drop', 'hold') and (i // 4) % 2 == 0
        d.rectangle((4, 0, 6, 0), fill=(255, 140, 0) if beacon_on else (90, 50, 0))
        # trolley and cables
        hx = sx + sw // 2
        cx = int(hx + sway)
        d.rectangle((hx - 3, 2, hx + 3, 4), fill=(80, 80, 90))
        if sy > 4:
            d.line((hx - 1, 4, cx - sw // 2 + 6, sy), fill=(150, 150, 160))
            d.line((hx + 1, 4, cx + sw // 2 - 6, sy), fill=(150, 150, 160))
        # the steel sign
        x0 = cx - sw // 2
        d.rectangle((x0, sy, x0 + sw, sy + SH - 1), fill=(22, 26, 40), outline=(120, 125, 140))
        _hazard_bar(d, x0 + 1, sy + 1, x0 + sw - 1)
        _hazard_bar(d, x0 + 1, sy + SH - 3, x0 + sw - 1)
        for bx in (x0 + 2, x0 + sw - 2):                      # rivets
            d.point((bx, sy + 4), fill=(180, 180, 190))
            d.point((bx, sy + SH - 5), fill=(180, 180, 190))
        cy = sy + SH // 2
        ty = cy - (top_c + bot_c) // 2
        x = x0 + 4
        if show_me:
            x += mark(img, d, me, x, cy) + 3
        d.text((x, ty), word, font=F, fill=col)
        x += R.text_w(F, word) + 5
        d.line((x, sy + 4, x, sy + SH - 5), fill=(70, 75, 95))
        x += 6
        flash = phase == 'hold' and (i // 5) % 2 == 0
        x += mark(img, d, away, x, cy) + 3
        d.text((x, ty), as_, font=F, fill=(GOLD if flash else WHITE) if side == 'a' else R.DIM)
        x += R.text_w(F, as_) + 2
        d.line((x, cy, x + 2, cy), fill=R.DIM)
        x += 5
        d.text((x, ty), hs, font=F, fill=(GOLD if flash else WHITE) if side == 'h' else R.DIM)
        x += R.text_w(F, hs) + 3
        mark(img, d, home, x, cy)
        # welding sparks at the corners while it's set
        if phase == 'hold' and i % 7 == 0:
            for ex in (x0 + 1, x0 + sw - 1):
                if random.random() < 0.8:
                    sparks.burst(ex, sy + SH - 1, 7, speed=(0.6, 1.8), cols=[(255, 230, 120), WHITE, (255, 150, 30)], up=1.0, life=(6, 12))
        sparks.step(d, gravity=0.15, drag=0.94)
        dust.step(d, gravity=-0.02, drag=0.93)
        yield img, DT


def _score_sign(w_max, me, away, home, sport, word, as_, hs, side, col, flash, H=19):
    """The play + score strip used on the rocket's banner -> RGB image (or None if it can't fit)."""
    logos = CONTEXT.get('logos')
    F = R.F_BIG
    LG = 14
    top_c, bot_c = R.caps(F)

    def mk(t):
        lg = logos.get(t, sport, LG) if logos else None
        ab = R.ascii_safe(R._ab(t))[:3]
        return lg, (LG if lg is not None else R.text_w(R.F_SMALL, ab)), ab

    parts_me, parts_a, parts_h = mk(me), mk(away), mk(home)
    show_me = True
    sw = 4 + parts_me[1] + 3 + R.text_w(F, word) + 11 + parts_a[1] + 3 + R.text_w(F, as_) + 7 + R.text_w(F, hs) + 3 + parts_h[1] + 4
    if sw > w_max:
        show_me = False
        sw -= parts_me[1] + 3
    img = Image.new('RGB', (sw, H), (235, 232, 220))           # a cloth banner
    d = ImageDraw.Draw(img)
    d.fontmode = '1'
    d.rectangle((0, 0, sw - 1, H - 1), outline=col)
    cy = H // 2
    ty = cy - (top_c + bot_c) // 2

    def put(pt, x):
        lg, wd, ab = pt
        if lg is not None:
            R._paste_logo(img, lg, x, cy - LG // 2, LG)
        else:
            d.text((x, cy - 5), ab, font=R.F_SMALL, fill=(20, 24, 40))
        return wd

    ink, dimink = (20, 24, 40), (120, 120, 130)
    x = 4
    if show_me:
        x += put(parts_me, x) + 3
    d.text((x, ty), word, font=F, fill=col if sum(col) < 600 else ink)
    x += R.text_w(F, word) + 5
    d.line((x, 3, x, H - 4), fill=dimink)
    x += 6
    x += put(parts_a, x) + 3
    hot = (210, 140, 0) if flash else ink
    d.text((x, ty), as_, font=F, fill=hot if side == 'a' else dimink)
    x += R.text_w(F, as_) + 2
    d.line((x, cy, x + 2, cy), fill=dimink)
    x += 5
    d.text((x, ty), hs, font=F, fill=hot if side == 'h' else dimink)
    x += R.text_w(F, hs) + 3
    put(parts_h, x)
    return img


def _rocket_up(d, x, y, col):
    """Standing rocket, 9px wide, nose at y, 25px tall."""
    d.polygon([(x + 4, y), (x + 8, y + 6), (x, y + 6)], fill=(220, 60, 50))           # nose cone
    d.rectangle((x, y + 6, x + 8, y + 21), fill=(225, 228, 235))
    d.rectangle((x, y + 13, x + 8, y + 14), fill=col)                                 # team stripe
    d.ellipse((x + 2, y + 8, x + 6, y + 12), fill=(40, 90, 160), outline=(120, 125, 140))
    d.polygon([(x, y + 16), (x - 3, y + 24), (x, y + 21)], fill=(220, 60, 50))         # fins
    d.polygon([(x + 8, y + 16), (x + 11, y + 24), (x + 8, y + 21)], fill=(220, 60, 50))
    d.rectangle((x + 2, y + 22, x + 6, y + 24), fill=(90, 90, 100))                   # nozzle


def _flame_down(d, x, y, n, k):
    """Exhaust under a standing rocket; n = length, k = frame for flicker."""
    for j in range(n):
        half = max(0, 3 - j // 3) + (1 if (j + k) % 3 == 0 else 0)
        c = (255, 245, 200) if j < 2 else (255, 190, 40) if j < n * 0.6 else (230, 80, 20)
        d.line((x + 4 - half, y + j, x + 4 + half, y + j), fill=c)


def _rocket_side(d, x, y, col, k, flame=True):
    """Rocket flying right: tail at x, nose at x+29, centered on y."""
    d.rectangle((x + 4, y - 4, x + 22, y + 4), fill=(225, 228, 235))
    d.polygon([(x + 22, y - 4), (x + 29, y), (x + 22, y + 4)], fill=(220, 60, 50))
    d.rectangle((x + 10, y - 4, x + 11, y + 4), fill=col)
    d.ellipse((x + 15, y - 2, x + 19, y + 2), fill=(40, 90, 160), outline=(120, 125, 140))
    d.polygon([(x + 4, y - 4), (x, y - 9), (x + 9, y - 4)], fill=(220, 60, 50))
    d.polygon([(x + 4, y + 4), (x, y + 9), (x + 9, y + 4)], fill=(220, 60, 50))
    d.rectangle((x + 1, y - 2, x + 3, y + 2), fill=(90, 90, 100))
    if flame:
        n = 5 + (k % 3)
        for j in range(n):
            half = max(0, 2 - j // 2)
            c = (255, 245, 200) if j < 2 else (255, 190, 40) if j < 4 else (230, 80, 20)
            d.line((x - j, y - half, x - j, y + half), fill=c)


def anim_score_rocket(w, text):
    """A game on a ticket scored, launchpad style: countdown, ignition, liftoff, then the rocket
    comes back across the night sky towing a banner with the play and the score.
    text: 'GAMEID|side|PLAY|away score|home score'."""
    try:
        gid, side, play, as_, hs = text.split('|')
    except ValueError:
        return
    teams = CONTEXT['teams'].get(gid)
    if not teams:
        return
    away, home, sport = teams
    me = away if side == 'a' else home
    col = _team_col(me)
    word = {'TOUCHDOWN': 'TD', 'FIELD GOAL': 'FG'}.get(play, play)
    rng = random.Random(gid + play + as_ + hs)
    stars = [(rng.randrange(w), rng.randrange(0, 27), rng.random() * 6) for _ in range(w // 6)]
    banner = [_score_sign(w - 44, me, away, home, sport, word, as_, hs, side, col, f) for f in (False, True)]
    bw, bh = banner[0].size
    ROPE, RK = 6, 30
    total = bw + ROPE + RK
    stop = max(2, (w - total) // 2)
    pad_x = max(14, w // 5)
    n_count, n_ign, n_lift, n_gap = int(1.05 * FPS), int(0.5 * FPS), int(0.7 * FPS), int(0.25 * FPS)
    n_in, n_hold, n_out = int(1.2 * FPS), int(2.3 * FPS), int(0.9 * FPS)
    smoke, trail = Particles(), Particles()
    marks = [n_count, n_count + n_ign, n_count + n_ign + n_lift, n_count + n_ign + n_lift + n_gap]
    end = marks[3] + n_in + n_hold + n_out
    for i in range(end):
        img, d = canvas(w, (2, 3, 14))
        for sxp, syp, ph in stars:                                    # twinkling stars
            b = 0.35 + 0.65 * abs(math.sin(i * 0.12 + ph))
            d.point((sxp, syp), fill=dim(WHITE, b))
        d.line((0, 31, w, 31), fill=(60, 60, 70))
        if i < marks[2] + n_gap:                                      # the launchpad scene
            # gantry tower and pad
            gx = pad_x - 9
            for yy in range(6, 30, 4):
                d.line((gx, yy, gx + 4, yy + 4), fill=(150, 150, 160))
                d.line((gx + 4, yy, gx, yy + 4), fill=(150, 150, 160))
            d.line((gx, 6, gx, 30), fill=(150, 150, 160))
            d.line((gx + 4, 6, gx + 4, 30), fill=(150, 150, 160))
            d.rectangle((pad_x - 12, 30, pad_x + 20, 31), fill=(110, 110, 120))
            if (i // 6) % 2 == 0:
                d.point((gx + 2, 5), fill=(255, 40, 40))             # red light on the tower
            ry, shake = 4, 0
            if i < marks[0]:
                num = 3 - i * 3 // n_count
                t = str(num)
                tw = R.text_w(R.F_FLASH, t)
                cx = pad_x + 20 + (w - pad_x - 20 - tw) // 2
                top, bot = R.caps(R.F_FLASH)
                d.text((cx, 15 - (top + bot) // 2), t, font=R.F_FLASH, fill=GOLD)
            elif i < marks[1]:
                q = (i - marks[0]) / n_ign
                shake = (i % 2) * 2 - 1
                lab = 'IGNITION'
                d.text((pad_x + 20 + (w - pad_x - 20 - R.text_w(R.F_BIG, lab)) // 2, 9), lab, font=R.F_BIG, fill=(255, 150, 30))
                if i % 2 == 0:
                    smoke.burst(pad_x + 4, 30, int(3 + 6 * q), speed=(0.4, 1.6), cols=[(170, 170, 180), (120, 120, 130), (210, 210, 215)], up=0.2, life=(18, 34))
            elif i < marks[2]:
                q = (i - marks[1]) / n_lift
                ry = 4 - int(48 * q * q)
                lab = 'LIFTOFF!'
                d.text((pad_x + 20 + (w - pad_x - 20 - R.text_w(R.F_BIG, lab)) // 2, 9), lab, font=R.F_BIG, fill=GOLD)
                if i % 2 == 0:
                    smoke.burst(pad_x + 4, 30, 4, speed=(0.5, 1.8), cols=[(170, 170, 180), (120, 120, 130)], up=0.2, life=(18, 34))
            if i < marks[2] and ry > -30:
                rx = pad_x + shake
                if i >= marks[0]:
                    _flame_down(d, rx, ry + 25, 4 if i < marks[1] else 9, i)
                _rocket_up(d, rx, ry, col)
        else:                                                         # flying back with the banner
            j = i - marks[3]
            if j < n_in:
                x = int(-total + (stop + total) * ease_out(j / n_in))
            elif j < n_in + n_hold:
                x = stop
            else:
                q = ((j - n_in - n_hold) / n_out) ** 2
                x = int(stop + (w + 10 - stop) * q)
            hold = n_in <= j < n_in + n_hold
            flash = hold and (j // 5) % 2 == 0
            bn = banner[1 if flash else 0]
            by = 15 - bh // 2
            for c in range(bw):                                       # the banner ripples
                off = int(round(1.4 * math.sin(i * 0.35 - c * 0.18)))
                col_img = bn.crop((c, 0, c + 1, bh))
                if 0 <= x + c < w:
                    img.paste(col_img, (x + c, by + off))
            rx = x + bw + ROPE
            d.line((x + bw, by + 2 + int(round(1.4 * math.sin(i * 0.35 - bw * 0.18))), rx + 1, 15), fill=(160, 160, 170))
            d.line((x + bw, by + bh - 3 + int(round(1.4 * math.sin(i * 0.35 - bw * 0.18))), rx + 1, 15), fill=(160, 160, 170))
            _rocket_side(d, rx, 15, col, i)
            if i % 2 == 0 and -5 < rx < w:
                trail.p.append([rx - 6, 15 + random.uniform(-1, 1), -random.uniform(0.2, 0.6), random.uniform(-0.15, 0.15), (130, 130, 145), 14])
        smoke.step(d, gravity=-0.015, drag=0.95)
        trail.step(d, gravity=0, drag=0.97)
        yield img, DT

def _glow_sign(me, away, home, sport, word, as_, hs, side, col, flash, w_max):
    """Play + score on a dark plate with a team-color edge -> RGB image."""
    logos = CONTEXT.get('logos')
    F, LG, H = R.F_BIG, 16, 21
    top_c, bot_c = R.caps(F)

    def mk(t):
        lg = logos.get(t, sport, LG) if logos else None
        ab = R.ascii_safe(R._ab(t))[:3]
        return lg, (LG if lg is not None else R.text_w(R.F_SMALL, ab)), ab

    pm, pa, ph = mk(me), mk(away), mk(home)
    show_me = True
    sw = 5 + pm[1] + 3 + R.text_w(F, word) + 11 + pa[1] + 3 + R.text_w(F, as_) + 7 + R.text_w(F, hs) + 3 + ph[1] + 5
    if sw > w_max:
        show_me = False
        sw -= pm[1] + 3
    img = Image.new('RGB', (sw, H), (8, 10, 22))
    d = ImageDraw.Draw(img)
    d.fontmode = '1'
    d.rectangle((0, 0, sw - 1, H - 1), outline=col)
    d.rectangle((1, 1, sw - 2, H - 2), outline=dim(col, 0.35))
    cy, ty = H // 2, H // 2 - (top_c + bot_c) // 2

    def put(pt, x):
        lg, wd, ab = pt
        if lg is not None:
            R._paste_logo(img, lg, x, cy - LG // 2, LG)
        else:
            d.text((x, cy - 5), ab, font=R.F_SMALL, fill=WHITE)
        return wd

    x = 5
    if show_me:
        x += put(pm, x) + 3
    d.text((x, ty), word, font=F, fill=col)
    x += R.text_w(F, word) + 5
    d.line((x, 4, x, H - 5), fill=(70, 75, 95))
    x += 6
    x += put(pa, x) + 3
    d.text((x, ty), as_, font=F, fill=(GOLD if flash else WHITE) if side == 'a' else R.DIM)
    x += R.text_w(F, as_) + 2
    d.line((x, cy, x + 2, cy), fill=R.DIM)
    x += 5
    d.text((x, ty), hs, font=F, fill=(GOLD if flash else WHITE) if side == 'h' else R.DIM)
    x += R.text_w(F, hs) + 3
    put(ph, x)
    return img


def _bomber(d, cx, cy, k):
    """Stealth flying wing seen from above, flying right: nose at cx+9, wingtips at cy-11 / cy+11."""
    body, edge = (58, 62, 74), (120, 126, 142)
    pts = [(cx + 9, cy), (cx - 6, cy - 11), (cx - 9, cy - 8), (cx - 5, cy - 4), (cx - 8, cy),
           (cx - 5, cy + 4), (cx - 9, cy + 8), (cx - 6, cy + 11)]
    d.polygon(pts, fill=body)
    d.line((cx + 9, cy, cx - 6, cy - 11), fill=edge)                       # sharp leading edges
    d.line((cx + 9, cy, cx - 6, cy + 11), fill=edge)
    d.polygon([(cx + 7, cy), (cx + 1, cy - 2), (cx + 1, cy + 2)], fill=(80, 86, 100))   # raised center body
    d.line((cx + 4, cy - 1, cx + 5, cy - 1), fill=(40, 70, 120))           # cockpit windows
    d.line((cx + 4, cy + 1, cx + 5, cy + 1), fill=(40, 70, 120))
    if (k // 8) % 2 == 0:                                                   # nav lights
        d.point((cx - 6, cy - 11), fill=(255, 40, 40))
        d.point((cx - 6, cy + 11), fill=(40, 255, 80))


def _sleigh(d, cx, cy, k):
    """Santa's sleigh flying right, pulled by two reindeer (the front one with a red nose)."""
    BROWN, ANT = (140, 85, 40), (200, 170, 120)
    gallop = (k // 4) % 2
    for n, rx in enumerate((cx + 14, cx + 25)):          # reindeer
        d.ellipse((rx - 4, cy - 2, rx + 3, cy + 2), fill=BROWN)
        d.line((rx + 2, cy - 1, rx + 4, cy - 4), fill=BROWN, width=2)       # neck
        d.rectangle((rx + 4, cy - 5, rx + 6, cy - 3), fill=BROWN)           # head
        d.line((rx + 4, cy - 6, rx + 3, cy - 8), fill=ANT)                  # antlers
        d.line((rx + 5, cy - 6, rx + 7, cy - 8), fill=ANT)
        for lx in (rx - 3, rx + 2):                                         # legs, galloping
            d.line((lx, cy + 2, lx + (2 if gallop else -2), cy + 4), fill=BROWN)
        if n == 1:
            d.point((rx + 7, cy - 4), fill=(255, 40, 40) if (k // 6) % 3 else (255, 150, 150))
    d.line((cx + 2, cy, cx + 10, cy), fill=GOLD)                             # reins
    d.line((cx + 17, cy - 1, cx + 21, cy - 1), fill=GOLD)
    d.polygon([(cx - 12, cy - 3), (cx + 1, cy - 3), (cx + 2, cy + 3), (cx - 10, cy + 3)], fill=(200, 25, 35))   # sleigh
    d.line((cx - 13, cy + 5, cx + 3, cy + 5), fill=GOLD)                    # runner, curled at the front
    d.point((cx + 4, cy + 4), fill=GOLD)
    d.point((cx + 4, cy + 3), fill=GOLD)
    d.ellipse((cx - 12, cy - 8, cx - 6, cy - 2), fill=(150, 100, 50))       # sack of presents
    d.rectangle((cx - 5, cy - 7, cx - 1, cy - 3), fill=XRED)                # Santa
    d.rectangle((cx - 4, cy - 10, cx - 1, cy - 8), fill=(240, 200, 170))
    d.line((cx - 4, cy - 7, cx - 1, cy - 7), fill=XWHITE)                   # beard
    d.line((cx - 5, cy - 11, cx - 1, cy - 11), fill=XRED)                   # hat
    d.point((cx - 6, cy - 11), fill=XWHITE)


def anim_score_sleigh(w, text):
    """Christmas week's version of the bomber: Santa's sleigh drops a present, it bursts open in
    sparkles and the score glows out of it."""
    return anim_score_bomber(w, text, sleigh=True)


def anim_score_bomber(w, text, sleigh=False):
    """A game on a ticket scored: a stealth bomber glides over the night sky, drops one, a big blast
    lights up the sky and the play and the score are left glowing in the smoke.
    text: 'GAMEID|side|PLAY|away score|home score'."""
    try:
        gid, side, play, as_, hs = text.split('|')
    except ValueError:
        return
    teams = CONTEXT['teams'].get(gid)
    if not teams:
        return
    away, home, sport = teams
    me = away if side == 'a' else home
    col = _team_col(me)
    word = {'TOUCHDOWN': 'TD', 'FIELD GOAL': 'FG'}.get(play, play)
    signs = [_glow_sign(me, away, home, sport, word, as_, hs, side, col, f, w - 8) for f in (False, True)]
    sw, sh = signs[0].size
    sx, sy = (w - sw) // 2, 15 - sh // 2
    drop_x = w // 2
    rng = random.Random(gid + as_ + hs)
    stars = [(rng.randrange(w), rng.randrange(0, 28), rng.random() * 6) for _ in range(w // 6)]
    speed = (w + 60) / (2.6 * FPS)                      # crosses the screen in about 2.6s
    t_drop = int((drop_x + 30) / speed)                 # frame the bomber is over the middle
    n_fall, n_boom, n_hold, n_fade = int(0.45 * FPS), int(0.7 * FPS), int(2.4 * FPS), int(0.6 * FPS)
    drift = int(speed * n_fall * 0.6)               # the bomb keeps some of the plane's speed
    end = t_drop + n_fall + n_boom + n_hold + n_fade
    fire, smoke, embers = Particles(), Particles(), Particles()
    black = Image.new('RGB', (sw, sh), (2, 3, 14))
    for i in range(end):
        img, d = canvas(w, (2, 3, 14))
        for px_, py_, ph in stars:
            d.point((px_, py_), fill=dim(WHITE, 0.3 + 0.6 * abs(math.sin(i * 0.1 + ph))))
        d.ellipse((w - 16, 2, w - 9, 9), fill=(230, 230, 210))           # moon
        d.ellipse((w - 14, 1, w - 8, 7), fill=(2, 3, 14))
        d.line((0, 31, w, 31), fill=(40, 45, 55))
        boom_at = t_drop + n_fall
        j = i - boom_at
        # the bomb
        if t_drop <= i < boom_at:
            q = (i - t_drop) / n_fall
            bx = int(drop_x + drift * q)
            by = int(12 + 17 * q * q)
            if sleigh:   # a present instead
                d.rectangle((bx - 2, by - 2, bx + 2, by + 2), fill=XGREEN)
                d.line((bx, by - 2, bx, by + 2), fill=XRED)
                d.line((bx - 2, by, bx + 2, by), fill=XRED)
                d.point((bx - 1, by - 3), fill=XRED)
                d.point((bx + 1, by - 3), fill=XRED)
            else:
                d.rectangle((bx - 1, by - 2, bx + 1, by + 2), fill=(90, 95, 105))
                d.line((bx - 2, by - 3, bx + 2, by - 3), fill=(130, 135, 145))
        if sleigh and j == 0:   # the present bursts open: sparkles, no fire
            for _ in range(90):
                a = random.uniform(math.pi, 2 * math.pi)
                v = random.uniform(1.0, 4.5)
                fire.p.append([drop_x + drift, 29, math.cos(a) * v, math.sin(a) * v, random.choice([XRED, XGREEN, GOLD, XWHITE, XWHITE]), random.randint(14, 30)])
        elif sleigh and 0 <= j < 3:
            img, d = canvas(w, (60, 70, 90) if j == 0 else (20, 26, 40) if j == 1 else (6, 8, 20))
            d.line((0, 31, w, 31), fill=(200, 205, 215))
        if sleigh and 0 <= j < n_boom:
            q = j / n_boom
            r = int(2 + 12 * ease_out(q))
            cx_, cy_ = drop_x + drift, 31 - r // 2
            for a in range(0, 360, 45):   # a star of light
                rr = r if a % 90 == 0 else r * 0.6
                d.line((cx_, cy_, cx_ + math.cos(math.radians(a)) * rr, cy_ - abs(math.sin(math.radians(a))) * rr * 0.8), fill=dim(GOLD, 1 - 0.7 * q))
        # the blast
        if sleigh:
            pass
        elif j == 0:
            for _ in range(70):
                a = random.uniform(math.pi, 2 * math.pi)
                v = random.uniform(1.0, 4.0)
                fire.p.append([drop_x + drift, 29, math.cos(a) * v, math.sin(a) * v, random.choice([(255, 240, 180), (255, 180, 40), (255, 110, 20), (220, 50, 20)]), random.randint(10, 24)])
        if not sleigh and 0 <= j < 3:                     # the flash lights up the whole sky
            img, d = canvas(w, (255, 230, 170) if j == 0 else (120, 70, 30) if j == 1 else (40, 20, 12))
            d.line((0, 31, w, 31), fill=(90, 60, 40))
        if not sleigh and 0 <= j < n_boom:
            q = j / n_boom
            r = int(3 + 13 * ease_out(q))
            cx_, cy_ = drop_x + drift, 31 - r // 2
            for rr, c in ((r, (200, 50, 20)), (int(r * 0.75), (255, 120, 20)), (int(r * 0.5), (255, 200, 60)), (int(r * 0.25), (255, 245, 210))):
                c = dim(c, 1 - 0.7 * q)
                d.ellipse((cx_ - rr, cy_ - rr // 1.3, cx_ + rr, cy_ + rr // 1.3), fill=c)
            if j % 2 == 0:
                smoke.burst(cx_, cy_ - r // 2, 5, speed=(0.3, 1.0), cols=[(90, 85, 85), (60, 58, 60), (120, 110, 100)], up=0.6, life=(20, 40))
        # the score, glowing out of the smoke
        if j >= n_boom // 2:
            k = j - n_boom // 2
            if j < n_boom + n_hold:
                a = min(1.0, k / (0.4 * FPS))
            else:
                a = max(0.0, 1 - (j - n_boom - n_hold) / n_fade)
            flash = n_boom <= j < n_boom + n_hold and (j // 5) % 2 == 0
            img.paste(Image.blend(black, signs[1 if flash else 0], a), (sx, sy))
            d = ImageDraw.Draw(img)
            d.fontmode = '1'
            if n_boom <= j < n_boom + n_hold and i % 4 == 0:
                embers.p.append([random.uniform(sx, sx + sw), sy + sh, random.uniform(-0.2, 0.2), -random.uniform(0.3, 0.8), random.choice([XRED, XGREEN, GOLD] if sleigh else [(255, 170, 40), (255, 110, 20), GOLD]), random.randint(10, 22)])
        # the bomber glides over, drawn above everything
        bxp = int(-30 + speed * i)
        if -30 < bxp < w + 30:
            if sleigh:
                _sleigh(d, bxp - 16, 13, i)
                if i % 2 == 0:   # a trail of sparkles behind the sleigh
                    embers.p.append([bxp - 30, 15 + random.uniform(-2, 2), -0.4, 0.05, random.choice([GOLD, XWHITE]), random.randint(8, 16)])
            else:
                _bomber(d, bxp, 12, i)
        fire.step(d, gravity=0.12, drag=0.95)
        smoke.step(d, gravity=-0.02, drag=0.96)
        embers.step(d, gravity=-0.01, drag=0.98)
        yield img, DT

def _xmas_setup(w, text):
    try:
        gid, side, play, as_, hs = text.split('|')
    except ValueError:
        return None
    teams = CONTEXT['teams'].get(gid)
    if not teams:
        return None
    away, home, sport = teams
    me = away if side == 'a' else home
    col = _team_col(me)
    word = {'TOUCHDOWN': 'TD', 'FIELD GOAL': 'FG'}.get(play, play)
    return lambda w_max: [_glow_sign(me, away, home, sport, word, as_, hs, side, col, f, w_max) for f in (False, True)]


def _tree(d, tx, lit, star, i):
    """Christmas tree, 24px wide, standing on the ground. lit = how many of its lights are on."""
    d.rectangle((tx + 10, 27, tx + 13, 30), fill=(110, 70, 35))
    for (a, b, top) in ((2, 22, 14), (4, 20, 8), (6, 18, 3)):
        d.polygon([(tx + a, top + 12 if top < 8 else top + 12), (tx + b, top + 12), (tx + 12, top)], fill=(20, 110, 50))
    for n, (lx, ly) in enumerate(TREE_LIGHTS[:lit]):
        c = (XRED, GOLD, (80, 150, 255), XWHITE)[(n + i // 8) % 4]
        d.point((tx + lx, ly), fill=c)
    if star:
        c = GOLD if (i // 5) % 2 else (255, 240, 170)
        d.line((tx + 12, 0, tx + 12, 4), fill=c)
        d.line((tx + 10, 2, tx + 14, 2), fill=c)


TREE_LIGHTS = [(12, 6), (10, 10), (14, 11), (8, 14), (15, 15), (11, 17), (6, 20), (13, 21), (17, 19), (9, 23), (5, 25), (15, 24), (19, 25), (12, 25)]


def anim_score_tree(w, text):
    """Christmas week: a tree lights up bulb by bulb, the star catches, a string of lights swags out
    across the strip and the score glows underneath it."""
    mk = _xmas_setup(w, text)
    if not mk:
        return
    tx = 3
    signs = mk(w - 36)
    sw, sh = signs[0].size
    room = sx = max(tx + 28, (w - sw) // 2 + 8)
    if sx + sw > w - 2:
        sx = max(1, w - sw - 2)
    sy = 31 - sh
    n_lit, n_star, n_str, n_hold, n_fade = int(1.0 * FPS), int(0.3 * FPS), int(0.6 * FPS), int(2.6 * FPS), int(0.5 * FPS)
    sp = Particles()
    black = Image.new('RGB', (sw, sh), (3, 6, 18))
    end = n_lit + n_star + n_str + n_hold + n_fade
    for i in range(end):
        img, d = canvas(w, (3, 6, 18))
        d.line((0, 31, w, 31), fill=(200, 210, 225))
        lit = min(len(TREE_LIGHTS), int(len(TREE_LIGHTS) * i / n_lit))
        star = i >= n_lit
        if i == n_lit:
            sp.burst(tx + 12, 2, 30, speed=(0.8, 2.5), cols=[GOLD, XWHITE, (255, 240, 170)])
        _tree(d, tx, lit, star, i)
        # the string of lights, from the treetop out to the right edge
        k = i - n_lit - n_star
        if k >= 0:
            u_max = min(1.0, k / n_str)
            x0, x1 = tx + 18, w - 1
            for n, bx in enumerate(range(x0, x1, 7)):
                u = (bx - x0) / max(1, x1 - x0)
                if u > u_max:
                    break
                by = 3 + int(5 * abs(math.sin(math.pi * u * 2)))
                if n:
                    d.line((prev[0], prev[1], bx, by), fill=(40, 70, 40))
                on = (n + i // 6) % 4 != 0
                d.rectangle((bx, by + 1, bx + 1, by + 2), fill=(XRED, XGREEN, GOLD, (80, 150, 255))[n % 4] if on else (40, 40, 50))
                prev = (bx, by)
        # the score fades in under the lights
        j = k - n_str
        if j >= 0:
            a = min(1.0, j / (0.4 * FPS)) if j < n_hold else max(0.0, 1 - (j - n_hold) / n_fade)
            flash = j < n_hold and (j // 5) % 2 == 0
            img.paste(Image.blend(black, signs[1 if flash else 0], a), (sx, sy))
            d = ImageDraw.Draw(img)
            if sx < tx + 26:   # a long sign on a short strip covers the tree: put the tree back in front
                _tree(d, tx, lit, star, i)
        sp.step(d, gravity=0.05)
        yield img, DT


def _present(d, cx, y, lid_dy, wob):
    """A wrapped present 30x16, bottom at y. lid_dy lifts the lid off."""
    x0 = cx - 15 + wob
    d.rectangle((x0, y - 15, x0 + 30, y), fill=XGREEN)
    d.rectangle((x0 + 13, y - 15, x0 + 17, y), fill=XRED)
    ly = y - 19 - lid_dy
    d.rectangle((x0 - 2, ly, x0 + 32, ly + 4), fill=(25, 150, 60))
    d.rectangle((x0 + 13, ly, x0 + 17, ly + 4), fill=XRED)
    d.ellipse((x0 + 6, ly - 5, x0 + 15, ly + 1), outline=GOLD)     # bow
    d.ellipse((x0 + 15, ly - 5, x0 + 24, ly + 1), outline=GOLD)
    d.rectangle((x0 + 14, ly - 2, x0 + 16, ly), fill=GOLD)


def anim_score_present(w, text):
    """Christmas week: a present drops in and bounces, shakes, the lid pops off in a burst of
    sparkles and the score rises out of the box."""
    mk = _xmas_setup(w, text)
    if not mk:
        return
    signs = mk(w - 8)
    sw, sh = signs[0].size
    sx, sy = (w - sw) // 2, (H - sh) // 2
    cx = w // 2
    n_drop, n_shake, n_pop, n_rise, n_hold, n_fade = int(0.8 * FPS), int(0.5 * FPS), int(0.25 * FPS), int(0.5 * FPS), int(2.4 * FPS), int(0.5 * FPS)
    sp = Particles()
    black = Image.new('RGB', (sw, sh), (3, 6, 18))
    t1 = n_drop + n_shake
    t2 = t1 + n_pop
    end = t2 + n_rise + n_hold + n_fade
    for i in range(end):
        img, d = canvas(w, (3, 6, 18))
        d.line((0, 31, w, 31), fill=(200, 210, 225))
        if i < n_drop:
            y = int(-2 + 33 * bounce(i / n_drop))
            _present(d, cx, y, 0, 0)
        elif i < t1:
            _present(d, cx, 31, (i % 4 == 0) * 1, [0, 1, 0, -1][i % 4])
        else:
            k = i - t1
            if k == 0:
                sp.burst(cx, 12, 70, speed=(1.0, 4.0), cols=XMAS_CONFETTI + [XWHITE], up=1.2)
            j = k - n_pop
            # the score rises out of the open box
            if j >= 0:
                q = ease_out(min(1.0, j / n_rise))
                yy = int(31 + (sy - 31) * q)
                a = 1.0 if j < n_rise + n_hold else max(0.0, 1 - (j - n_rise - n_hold) / n_fade)
                flash = n_rise <= j < n_rise + n_hold and (j // 5) % 2 == 0
                img.paste(Image.blend(black, signs[1 if flash else 0], a), (sx, yy))
                d = ImageDraw.Draw(img)
            # the box sinks away once the score is out; the lid flies off the top
            box_y = 31 + max(0, (j - n_rise // 2)) * 3 if j >= 0 else 31
            if box_y < 31 + 22:
                _present(d, cx, box_y, 6 + k * 5, 0)
            if j >= n_rise and i % 4 == 0 and a > 0.5:
                sp.burst(random.uniform(sx, sx + sw), random.choice([sy - 1, sy + sh]), 3, speed=(0.2, 0.9), cols=[GOLD, XWHITE], life=(8, 14))
        sp.step(d, gravity=0.1)
        yield img, DT


def anim_score_sleigh_train(w, text):
    return anim_score(w, text, sleigh=True)


_score_turn = [0]


def anim_score_any(w, text):
    """Scoring plays take turns, newest first: bomber, rocket, train, crane, then the bomber again..."""
    order = (anim_score_bomber, anim_score_rocket, anim_score, anim_score_crane)
    if xmas():   # the sleigh every other score
        order = (anim_score_sleigh, anim_score_tree, anim_score_sleigh_train, anim_score_present)
    fn = order[_score_turn[0] % len(order)]
    _score_turn[0] += 1
    return fn(w, text)

# ---------------------------------------------------------------- more leg animations (previews; not picked live yet)
LINE_RED = (190, 40, 45)


def _say(d, w, word, col, x, font=None):
    """Big word starting at x (left-aligned), Christmas swap applied, shrunk if it would run off the strip."""
    if xmas():
        word = XMAS_WORDS.get(word, word)
    f = R.smaller(font or R.F_FLASH, word, w - x - 2)
    asc, desc = f.getmetrics()
    y = (H - asc - desc) // 2 + 1
    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
        d.text((x + ox, y + oy), word, font=f, fill=(0, 0, 0))
    d.text((x, y), word, font=f, fill=col)


def _gift(d, x, y, col, rib):
    """A wrapped present, 11x7 with a bow, bottom-left at (x, y)."""
    d.rectangle((x, y - 6, x + 10, y), fill=col)
    d.line((x + 5, y - 6, x + 5, y), fill=rib)
    d.line((x, y - 3, x + 10, y - 3), fill=rib)
    d.line((x + 3, y - 8, x + 4, y - 7), fill=rib)
    d.line((x + 7, y - 8, x + 6, y - 7), fill=rib)


def anim_tdpass(w, text):
    """Throws a TD: the QB fires into the end zone, the receiver catches it and spikes it."""
    ez = w - 40
    qb, rec = 22, w - 20
    drop, flight, spike = int(0.5 * FPS), int(1.0 * FPS), int(0.5 * FPS)
    fw = Particles()
    for i in range(drop + flight + spike + int(1.4 * FPS)):
        img, d = canvas(w, TURF)
        d.rectangle((ez, 0, w, H), fill=ENDZONE)
        for k in range(ez - 24, -1, -24):
            d.line((k, 0, k, H), fill=TURF_LINE)
        d.line((ez, 0, ez, H), fill=WHITE)
        if i < drop:
            _player(d, qb, 30, 'throw_back' if i < drop - 4 else 'throw')
            football(d, qb - 5, 6, 0, 0.6)
            _player(d, rec - 30 + i, 30, 'run', i)
        elif i < drop + flight:
            t = (i - drop) / flight
            _player(d, qb, 30, 'throw')
            _player(d, rec - 30 + drop + t * (30 - drop), 30, 'catch' if t > 0.75 else 'run', i)
            football(d, qb + 6 + (rec - qb - 6) * t, 8 - 16 * math.sin(math.pi * t) * 0.6 + 2 * t, i, 0.9)
        else:
            k = i - drop - flight
            if k < spike:
                _player(d, qb, 30, 'arms_up', i)   # the spike: ball slams down and bounces off
                _player(d, rec, 30, 'throw', i)
                q = k / spike
                by = 10 + 20 * min(1, q * 3) - (10 * math.sin(math.pi * (q * 3 - 1) / 2) if q > 1 / 3 else 0)
                football(d, rec + 6 + q * 14, by, i, 0.7)
                if k == int(spike / 3):
                    fw.burst(rec + 8, 29, 25, speed=(1, 3), cols=[WHITE, GOLD], up=1)
            else:
                _player(d, rec, 30, 'arms_up', i)
                if k % 6 == 0:
                    fw.burst(random.randint(ez - 60, w - 10), random.randint(4, 12), 24, speed=(1, 2.6), cols=[random.choice(CONFETTI)], life=(12, 22))
                _say(d, ez - 4, 'TD PASS!', [GOLD, WHITE][(k // 4) % 2], 8)
        fw.step(d, gravity=0.05, drag=0.93)
        yield img, DT


def anim_housecall(w, text):
    """Longest rush / catch: the runner breaks free and the yard counter climbs as he goes."""
    try:
        yards = max(10, min(99, int(float(re.sub(r'[^\d.]', '', text or '') or 60))))
    except ValueError:
        yards = 60
    n = int(2.2 * FPS)
    dust = Particles()
    for i in range(n):
        t = i / n
        img, d = canvas(w, TURF)
        off = int(i * 8)
        for k in range(-1, w // 30 + 2):
            x = k * 30 - off % 30
            d.line((x, 0, x, H), fill=TURF_LINE)
        x = 30 + math.sin(t * math.pi) * 14
        if i % 2 == 0:
            dust.p.append([x - 6, 27, -random.uniform(2, 4), -random.uniform(0, 0.6), (110, 140, 90), 10])
        dust.step(d, gravity=0.02)
        for s in range(3):
            d.line((x - 24 - s * 7, 10 + s * 6, x - 12 - s * 7, 10 + s * 6), fill=dim(WHITE, 0.55))
        _runner(d, x, 29, i)
        yd = int(yards * ease_out(t))
        lab = '%d YDS' % yd
        tw = R.text_w(R.F_FLASH, lab)
        outline_text(d, w, lab, GOLD if yd < yards else WHITE, x=w - tw - 8)
        yield img, DT
    for f in slam(w, 'HOUSE CALL!', [GOLD, WHITE], bg=TURF, under=lambda im, d, i: _field_static(d, w)):
        yield f


def anim_count(w, text):
    """Receptions / completions / carries: one ball drops onto the pile for each, and the count ticks up.
    text: 'N|WORD', e.g. '7|CATCHES'."""
    n_s, _, word = (text or '').partition('|')
    try:
        n = max(1, min(15, int(n_s)))
    except ValueError:
        n = 6
    word = (word or 'CATCHES').upper()
    gift = xmas()
    each = int(0.22 * FPS)
    spots = []   # pile: rows of 5, 4, 3, 2, 1
    for row, cnt in enumerate((5, 4, 3, 2, 1)):
        for c in range(cnt):
            spots.append((10 + row * 7 + c * 14, 29 - row * 7))
    sp = Particles()
    for i in range(n * each + int(1.6 * FPS)):
        img, d = canvas(w)
        landed = min(n, i // each)
        for k in range(landed):
            sx, sy = spots[k]
            if gift:
                _gift(d, sx - 5, sy, (XRED, XGREEN, GOLD)[k % 3], XWHITE if k % 3 != 2 else XRED)
            else:
                football(d, sx, sy - 3, 0, 1.0)
        if landed < n:   # the next one falling in
            q = (i % each) / each
            sx, sy = spots[landed]
            fy = -6 + (sy + 6) * q * q
            if gift:
                _gift(d, sx - 5, fy, (XRED, XGREEN, GOLD)[landed % 3], XWHITE)
            else:
                football(d, sx, fy - 3, i, 1.0)
            if i % each == each - 1:
                sp.burst(sx, sy - 3, 8, speed=(0.5, 1.5), cols=[GOLD, WHITE], life=(6, 12))
        sp.step(d)
        lab = '%d %s' % (landed, word)
        _say(d, w, lab, WHITE if landed < n else [GOLD, WHITE][(i // 5) % 2], 80)
        yield img, DT


def anim_dual(w, text):
    """Rush + rec yards: split screen, a runner on the left and a catch on the right. DUAL THREAT!"""
    half = w // 2
    n = int(1.6 * FPS)
    sp = Particles()
    for i in range(n):
        t = i / n
        img, d = canvas(w)
        d.rectangle((0, 0, half - 2, H), fill=TURF)
        off = i * 7
        for k in range(-1, half // 20 + 2):
            x = k * 20 - off % 20
            if x < half - 2:
                d.line((x, 0, x, H), fill=TURF_LINE)
        _runner(d, 18 + ease_out(t) * (half - 46), 29, i)
        # right: the ball arcs in to the receiver
        rx = w - 22
        if t < 0.8:
            q = t / 0.8
            football(d, half + 6 + (rx - half - 6) * q, 22 - 18 * math.sin(math.pi * q), i, 0.8)
            _player(d, rx, 30, 'run', i)
        else:
            _player(d, rx, 30, 'catch', i)
            football(d, rx, 3, 0, 0.7)
            if int(t * n) == int(0.8 * n):
                sp.burst(rx, 4, 20, cols=[GOLD, WHITE])
        sp.step(d)
        for y in range(0, H, 2):   # the split
            d.point((half - 1, y), fill=GOLD)
        yield img, DT
    for f in slam(w, 'DUAL THREAT!', [GOLD, WHITE]):
        yield f


def _lineman(d, x, ground, col, lean=0):
    d.ellipse((x - 3, ground - 22, x + 3, ground - 16), fill=dim(col, 0.8))
    d.rectangle((x - 4, ground - 16, x + 4, ground - 8), fill=col)
    d.line((x - 4, ground - 14, x - 7 - lean, ground - 12), fill=col, width=2)
    d.line((x - 2, ground - 8, x - 4, ground), fill=WHITE, width=2)
    d.line((x + 2, ground - 8, x + 3, ground), fill=WHITE, width=2)


def anim_locked(w, text):
    """Under prop held: the runner hits a wall of linemen and goes nowhere. LOCKED DOWN!"""
    wall = w - 48
    n_run, n_hit = int(0.8 * FPS), int(0.9 * FPS)
    sp = Particles()
    for i in range(n_run + n_hit + int(1.4 * FPS)):
        img, d = canvas(w, TURF)
        for k in range(0, w, 30):
            d.line((k, 0, k, H), fill=TURF_LINE)
        shake = 1 if n_run <= i < n_run + 6 and i % 2 else 0
        for k in range(4):
            _lineman(d, wall + k * 11 + shake, 30, LINE_RED, lean=2 if i >= n_run else 0)
        if i < n_run:
            _runner(d, 10 + (wall - 18) * ease_out(i / n_run), 29, i)
        else:
            k = i - n_run
            if k == 0:
                sp.burst(wall - 6, 16, 26, cols=[WHITE, GOLD, (200, 200, 200)])
            x = wall - 8 - min(k, 10) * 1.6
            if k < 8:
                _runner(d, x, 29, 0)
            else:   # knocked down flat
                d.ellipse((x - 18, 24, x - 12, 30), fill=GOLD)
                d.line((x - 12, 27, x + 2, 28), fill=BLUE, width=3)
                d.line((x + 2, 28, x + 8, 30), fill=WHITE, width=2)
                football(d, x + 12, 28, i, 0.6)
            if k >= n_hit:
                _say(d, wall - 8, 'LOCKED DOWN!', [(120, 180, 255), WHITE][(k // 5) % 2], 4)
        sp.step(d)
        yield img, DT


def anim_upset(w, text):
    """Underdog moneyline: the whole strip shakes like an earthquake. UPSET! with the odds."""
    odds = (text or '').strip()[:6]
    n = int(2.6 * FPS)
    rocks = Particles()
    cracks = []
    for i in range(n):
        base, d = canvas(w)
        amp = max(0, 3 - i // 18) if i < 50 else (1 if i % 7 == 0 else 0)
        if i % 6 == 0 and len(cracks) < 6:   # cracks spread across the ground
            x = random.randint(10, w - 10)
            pts = [(x, 31)]
            for _ in range(4):
                pts.append((pts[-1][0] + random.randint(-5, 5), pts[-1][1] - random.randint(2, 4)))
            cracks.append(pts)
        for pts in cracks:
            d.line(pts, fill=(120, 90, 60))
        if i % 3 == 0 and i < 50:
            rocks.burst(random.randint(0, w), 31, 4, speed=(0.8, 2.2), cols=[(140, 110, 80), (100, 80, 60)], up=1.5, life=(10, 18))
        rocks.step(d, gravity=0.15)
        word = XMAS_WORDS['UPSET!'] if xmas() else 'UPSET!'
        tw = R.text_w(R.F_FLASH, word)
        ow = R.text_w(R.F_FLASH, odds) if odds else 0
        x = (w - tw - (ow + 10 if odds else 0)) // 2
        _say(d, w, word, [RED, GOLD, WHITE][(i // 4) % 3], x)
        if odds:
            outline_text(d, w, odds, GREEN, x=x + tw + 10)
        img = Image.new('RGB', (w, H))
        img.paste(base, (random.randint(-amp, amp), random.randint(-amp, amp)))
        yield img, DT


def anim_clutch(w, text):
    """A leg hits in the last two minutes: the game clock runs down, the buzzer goes. CLUTCH!"""
    m = re.match(r'(\d+):(\d\d)', (text or '').strip())
    secs = int(m.group(1)) * 60 + int(m.group(2)) if m else 47
    secs = max(5, min(120, secs))
    n_tick = int(1.6 * FPS)
    for i in range(n_tick + int(1.8 * FPS)):
        if i < n_tick:
            left = int(secs * (1 - i / n_tick) + 0.999)
            img, d = canvas(w)
            clock = '%d:%02d' % (left // 60, left % 60)
            d.rectangle((w // 2 - 34, 3, w // 2 + 34, 28), outline=(70, 70, 80), fill=(12, 10, 8))
            col = (255, 60, 50) if left <= 10 else (255, 170, 40)
            big_text(d, w, clock, col if (i // 3) % 2 or left > 10 else dim(col, 0.4))
        else:
            k = i - n_tick
            img, d = canvas(w, (255, 255, 255) if k < 2 else (160, 20, 20) if k < 4 else (0, 0, 0))
            if k >= 4:
                d.rectangle((4, 3, 58, 28), outline=(70, 70, 80), fill=(12, 10, 8))
                big_text(d, 62, '0:00', (255, 60, 50) if (k // 4) % 2 else (90, 20, 20), x=8)
                _say(d, w, 'CLUTCH!', [GOLD, WHITE][(k // 4) % 2], 66)
        yield img, DT


def anim_comeback(w, text):
    """A comeback win: the scoreboard flips from behind to ahead. text: 'TEAM|us before|them before|us after|them after'."""
    try:
        team, a0, b0, a1, b1 = (text or '').split('|')
        a0, b0, a1, b1 = int(a0), int(b0), int(a1), int(b1)
    except ValueError:
        team, a0, b0, a1, b1 = 'JAX', 10, 24, 27, 24
    team = R.ascii_safe(team).upper()[:4]
    n_show, n_roll = int(0.6 * FPS), int(1.4 * FPS)
    sp = Particles()
    for i in range(n_show + n_roll + int(1.6 * FPS)):
        img, d = canvas(w)
        q = 0 if i < n_show else min(1.0, (i - n_show) / n_roll)
        a = int(round(a0 + (a1 - a0) * ease_out(q)))
        b = int(round(b0 + (b1 - b0) * ease_out(q)))
        ahead = a > b
        d.text((6, 9), team, font=R.F_BIG, fill=WHITE)
        sc = '%d-%d' % (a, b)
        d.text((44, (H - sum(R.caps(R.F_FLASH))) // 2 - 1), sc, font=R.F_FLASH, fill=GREEN if ahead else RED)
        ax = 44 + R.text_w(R.F_FLASH, sc) + 6   # the arrow: down while behind, up once ahead
        if ahead:
            d.polygon([(ax, 20), (ax + 8, 20), (ax + 4, 12)], fill=GREEN)
        else:
            d.polygon([(ax, 12), (ax + 8, 12), (ax + 4, 20)], fill=RED)
        if q >= 1:
            k = i - n_show - n_roll
            if k == 0:
                sp.burst(ax + 4, 16, 30, cols=[GREEN, GOLD, WHITE])
            _say(d, w, 'COMEBACK!', [GOLD, WHITE][(k // 4) % 2], ax + 14)
        sp.step(d)
        yield img, DT


def anim_oneaway(w, text):
    """One leg left on a parlay: a heartbeat line pulses across, ONE AWAY... and the last leg's name."""
    leg = R.ascii_safe(text or '').upper()
    n = int(3.0 * FPS)
    beat = [0, 0, 0, -2, 3, -11, 9, -2, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    trace = []
    for i in range(n):
        img, d = canvas(w)
        trace.append(16 + beat[i % len(beat)])
        pts = [(w - 2 * (len(trace) - k), y) for k, y in enumerate(trace) if w - 2 * (len(trace) - k) > -2]
        trace = trace[-(w // 2 + 2):]
        if len(pts) > 1:
            for k in range(1, len(pts)):
                fade = k / len(pts)
                d.line((pts[k - 1], pts[k]), fill=dim(RED, (0.25 + 0.75 * fade) * (0.55 if i > 20 else 1)))
        if i > 20:
            pulse = 1.0 if (i % len(beat)) in (5, 6) else 0.65
            for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                d.text((4 + ox, 1 + oy), 'ONE AWAY...', font=R.F_BIG, fill=(0, 0, 0))
            d.text((4, 1), 'ONE AWAY...', font=R.F_BIG, fill=dim(GOLD, pulse))
            if leg:   # a long leg name scrolls
                font = R.F_SMALL
                lw = R.text_w(font, leg)
                lx = 4 if lw <= w - 8 else 4 - int(max(0, i - 35) * 1.5) % (lw + 40)
                for gx in ((lx,) if lw <= w - 8 else (lx, lx + lw + 40)):
                    for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                        d.text((gx + ox, 18 + oy), leg, font=font, fill=(0, 0, 0))
                    d.text((gx, 18), leg, font=font, fill=WHITE)
        yield img, DT


# ---------------------------------------------------------------- Christmas week versions of the new leg animations
NIGHT = (3, 6, 18)
SNOWG = (205, 215, 230)
BROWN = (140, 85, 40)


def _night(w):
    img, d = canvas(w, NIGHT)
    return img, d


def _roof(d, x0, x1, top, col=(90, 40, 35)):
    """A snowy rooftop from x0 to x1, eaves at y=31, ridge at top."""
    mid = (x0 + x1) // 2
    d.polygon([(x0, 31), (mid, top), (x1, 31)], fill=col)
    d.line((x0, 31, mid, top), fill=SNOWG)
    d.line((mid, top, x1, 31), fill=SNOWG)


def _chimney(d, x, top):
    d.rectangle((x, top, x + 9, 31), fill=(150, 60, 45))
    for y in range(top + 3, 31, 4):
        d.line((x, y, x + 9, y), fill=(110, 40, 30))
    d.rectangle((x - 1, top - 2, x + 10, top), fill=SNOWG)


def _santa(d, x, ground, arms=0.0):
    """Santa standing, about 14px tall. arms 0..1 raises the right arm (throwing / waving)."""
    d.rectangle((x - 3, ground - 9, x + 3, ground - 2), fill=XRED)
    d.line((x - 3, ground - 5, x + 3, ground - 5), fill=(20, 20, 20))
    d.point((x, ground - 5), fill=GOLD)
    d.line((x - 2, ground - 1, x - 2, ground), fill=(20, 20, 20))
    d.line((x + 2, ground - 1, x + 2, ground), fill=(20, 20, 20))
    d.rectangle((x - 2, ground - 13, x + 2, ground - 10), fill=(240, 200, 170))
    d.line((x - 2, ground - 10, x + 2, ground - 10), fill=XWHITE)
    d.line((x - 2, ground - 14, x + 2, ground - 14), fill=XRED)
    d.point((x - 3, ground - 15), fill=XWHITE)
    d.line((x - 3, ground - 8, x - 5, ground - 4), fill=XRED, width=2)
    ay = ground - 8 - int(6 * arms)
    d.line((x + 3, ground - 8, x + 6, ay), fill=XRED, width=2)
    d.point((x + 6, ay - 1), fill=XWHITE)


def _xword(d, w, word, col, x):
    _say(d, w, word, col, x)


def x_tdpass(w, text):
    """Throws a TD, Christmas: Santa on one rooftop lobs a present over the street and it drops
    straight down a chimney. Sparkles puff out the top."""
    sx, cx = 18, w - 34
    n_wind, n_fly, n_drop = int(0.5 * FPS), int(1.1 * FPS), int(0.3 * FPS)
    sp = Particles()
    for i in range(n_wind + n_fly + n_drop + int(1.5 * FPS)):
        img, d = _night(w)
        _roof(d, -6, 48, 20)
        _roof(d, cx - 26, w + 6, 16, (60, 50, 90))
        _chimney(d, cx, 12)
        for k, wx in enumerate(range(8, w, 23)):   # a string of lights along the bottom
            d.point((wx, 30), fill=(XRED, XGREEN, GOLD)[(k + i // 8) % 3])
        _santa(d, sx, 22 if sx < 40 else 31, 1.0 if n_wind - 4 <= i < n_wind + 4 else 0.3)
        if i < n_wind:
            _gift(d, sx + 3, 10, XGREEN, XRED)
        elif i < n_wind + n_fly:
            t = (i - n_wind) / n_fly
            gx = sx + 4 + (cx + 4 - sx - 4) * t
            gy = 10 - 14 * math.sin(math.pi * t) + 2 * t
            _gift(d, gx - 5, gy, XGREEN, XRED)
        elif i < n_wind + n_fly + n_drop:
            q = (i - n_wind - n_fly) / n_drop
            _gift(d, cx - 1, 2 + 12 * q, XGREEN, XRED)
            _chimney(d, cx, 12)
        else:
            k = i - n_wind - n_fly - n_drop
            if k == 0:
                sp.burst(cx + 4, 10, 40, speed=(0.8, 2.8), cols=XMAS_CONFETTI + [XWHITE], up=1.5)
            if k % 9 == 0:
                sp.burst(cx + 4, 9, 6, speed=(0.2, 0.7), cols=[GOLD, XWHITE], up=0.8, life=(10, 18))
            _xword(d, cx - 30, 'GIFT TD!', [GOLD, XWHITE][(k // 4) % 2], 54)
        sp.step(d, gravity=0.06)
        yield img, DT


def x_housecall(w, text):
    """Longest rush / catch, Christmas: a sledder rockets down a snowy hill, kicking up powder,
    while the yard counter climbs. SLED RUN!"""
    try:
        yards = max(10, min(99, int(float(re.sub(r'[^\d.]', '', text or '') or 60))))
    except ValueError:
        yards = 60
    n = int(2.2 * FPS)
    spray = Particles()
    trees = [(k * 37 + 11) for k in range(w // 37 + 3)]
    for i in range(n):
        t = i / n
        img, d = _night(w)
        off = i * 6
        for k, tx0 in enumerate(trees):   # pines whizzing by on the hill
            tx = (tx0 - off) % (w + 40) - 20
            ty = 22 - tx * 0.06
            d.polygon([(tx - 4, ty + 6), (tx + 4, ty + 6), (tx, ty - 4)], fill=(20, 90, 45))
        d.polygon([(0, 22), (w, 30), (w, 31), (0, 31)], fill=SNOWG)   # the slope
        x = 18 + 40 * ease_out(min(1, t * 1.4))
        y = 22 + (x / w) * 8
        # sled + rider
        d.line((x - 7, y - 1, x + 5, y - 1), fill=XRED, width=2)
        d.line((x - 8, y + 1, x + 6, y + 1), fill=GOLD)
        d.point((x + 7, y), fill=GOLD)
        d.rectangle((x - 3, y - 7, x + 1, y - 2), fill=XGREEN)
        d.rectangle((x - 2, y - 10, x + 1, y - 8), fill=(240, 200, 170))
        d.line((x - 3, y - 11, x + 1, y - 11), fill=XRED)
        d.line((x - 1, y - 12, x - 4, y - 13), fill=XRED)
        d.point((x - 5, y - 13), fill=XWHITE)
        for s in range(2):   # scarf flapping
            d.point((x - 5 - s, y - 7 + (i // 2 + s) % 2), fill=XRED)
        if i % 1 == 0:
            spray.p.append([x - 8, y, -random.uniform(1.5, 3.5), -random.uniform(0.3, 1.2), random.choice([XWHITE, SNOWG]), 14])
        spray.step(d, gravity=0.06)
        yd = int(yards * ease_out(t))
        lab = '%d YDS' % yd
        _xword(d, w, lab, GOLD if yd < yards else XWHITE, w - R.text_w(R.F_FLASH, lab) - 8)
        yield img, DT
    for k in range(int(1.3 * FPS)):
        img, d = _night(w)
        d.polygon([(0, 22), (w, 30), (w, 31), (0, 31)], fill=SNOWG)
        _xword(d, w, 'SLED RUN!', [GOLD, XWHITE, XRED][(k // 4) % 3], (w - R.text_w(R.F_FLASH, 'SLED RUN!')) // 2)
        yield img, DT


def x_count(w, text):
    """Counts, Christmas: one present per catch lands under a lit tree and the pile grows."""
    n_s, _, word = (text or '').partition('|')
    try:
        n = max(1, min(15, int(n_s)))
    except ValueError:
        n = 6
    word = (word or 'CATCHES').upper()
    each = int(0.22 * FPS)
    spots = []
    for row, cnt in enumerate((4, 3, 2)):
        for c in range(cnt):
            spots.append((30 + row * 6 + c * 12, 31 - row * 7))
    spots += [(78, 31), (78, 24), (90, 31), (6, 31), (90, 24), (84, 17)][:max(0, 15 - len(spots))]
    sp = Particles()
    for i in range(n * each + int(1.6 * FPS)):
        img, d = _night(w)
        _tree(d, 2, len(TREE_LIGHTS), True, i)
        landed = min(n, i // each)
        for k in range(landed):
            gx, gy = spots[k]
            _gift(d, gx - 5, gy, (XRED, XGREEN, GOLD, (80, 150, 255))[k % 4], XWHITE if k % 4 != 1 else XRED)
        if landed < n:
            q = (i % each) / each
            gx, gy = spots[landed]
            _gift(d, gx - 5, -8 + (gy + 8) * q * q, (XRED, XGREEN, GOLD, (80, 150, 255))[landed % 4], XWHITE)
            if i % each == each - 1:
                sp.burst(gx, gy - 4, 8, speed=(0.5, 1.5), cols=[GOLD, XWHITE], life=(6, 12))
        sp.step(d)
        _xword(d, w, '%d %s' % (landed, word), XWHITE if landed < n else [GOLD, XWHITE][(i // 5) % 2], 104)
        yield img, DT


def _stocking(d, x, top, col, fill_k):
    """A stocking hanging from the mantel, 12px wide. fill_k 0..1 how full (gifts poking out)."""
    d.rectangle((x, top, x + 8, top + 3), fill=XWHITE)              # cuff
    d.rectangle((x + 1, top + 4, x + 7, top + 13), fill=col)
    d.rectangle((x + 1, top + 11, x + 12, top + 16), fill=col)       # foot
    if fill_k > 0.3:
        d.line((x + 2, top - 1, x + 2, top - 5), fill=XRED)          # candy cane
        d.point((x + 3, top - 6), fill=XWHITE)
        d.point((x + 4, top - 5), fill=XRED)
    if fill_k > 0.7:
        d.rectangle((x + 5, top - 4, x + 8, top - 1), fill=GOLD)     # a little gift


def x_dual(w, text):
    """Rush + rec yards, Christmas: two stockings hang on the mantel and both fill up.
    DOUBLE GIFT!"""
    n = int(1.8 * FPS)
    sp = Particles()
    s1, s2 = 26, 66
    for i in range(n + int(1.4 * FPS)):
        img, d = _night(w)
        d.rectangle((0, 8, 92, 31), fill=(110, 45, 35))                # fireplace wall
        for y in range(10, 31, 4):
            d.line((0, y, 92, y), fill=(85, 32, 25))
        d.rectangle((34, 16, 62, 31), fill=(10, 6, 4))                 # firebox
        for f in range(6):
            fx = 38 + f * 4
            fh = 4 + int(5 * abs(math.sin(i * 0.4 + f)))
            d.line((fx, 30, fx, 30 - fh), fill=(255, 140 + 15 * f, 30))
        d.rectangle((0, 7, 92, 9), fill=(70, 40, 25))                  # mantel
        t = min(1.0, i / n)
        for k, (sx_, col) in enumerate(((s1, XRED), (s2, XGREEN))):
            q = max(0.0, min(1.0, t * 2 - k * 0.6))
            _stocking(d, sx_, 10, col, q)
            if 0 < q < 1 and i % 5 == 0:   # something drops in
                sp.burst(sx_ + 4, 9, 6, speed=(0.3, 1.2), cols=[GOLD, XWHITE], life=(6, 12))
        sp.step(d, gravity=0.05)
        if i >= n:
            _xword(d, w, 'DOUBLE GIFT!', [GOLD, XWHITE][((i - n) // 4) % 2], 96)
        yield img, DT


def _snowman(d, x, ground, hat=True):
    d.ellipse((x - 5, ground - 10, x + 5, ground), fill=SNOWG)
    d.ellipse((x - 4, ground - 17, x + 4, ground - 9), fill=XWHITE)
    d.ellipse((x - 3, ground - 23, x + 3, ground - 16), fill=XWHITE)
    d.point((x - 1, ground - 20), fill=(20, 20, 20))
    d.point((x + 1, ground - 20), fill=(20, 20, 20))
    d.line((x + 1, ground - 19, x + 4, ground - 19), fill=(255, 140, 30))
    d.line((x - 4, ground - 16, x + 4, ground - 16), fill=XRED)
    if hat:
        d.rectangle((x - 3, ground - 27, x + 2, ground - 23), fill=(20, 20, 25))
        d.line((x - 4, ground - 23, x + 3, ground - 23), fill=(20, 20, 25))


def x_locked(w, text):
    """Under prop held, Christmas: the runner hits a wall of snowmen and freezes solid in an ice block.
    FROZEN!"""
    wall = w - 48
    n_run, n_freeze = int(0.8 * FPS), int(0.6 * FPS)
    sp = Particles()
    for i in range(n_run + n_freeze + int(1.4 * FPS)):
        img, d = _night(w)
        d.rectangle((0, 30, w, 31), fill=SNOWG)
        for k in range(4):
            _snowman(d, wall + 4 + k * 11, 30, hat=k % 2 == 0)
        if i < n_run:
            _runner(d, 10 + (wall - 18) * ease_out(i / n_run), 29, i)
        else:
            k = i - n_run
            x = wall - 10
            if k == 0:
                sp.burst(wall - 2, 16, 30, cols=[XWHITE, SNOWG, (160, 210, 255)])
            _runner(d, x, 29, 0)
            ice = min(1.0, k / n_freeze)
            top = int(30 - 28 * ice)
            for y in range(top, 31):   # ice climbs up over him
                for xx in range(x - 8, x + 9):
                    if (xx + y) % 2 == 0:
                        d.point((xx, y), fill=(150, 200, 255))
            d.rectangle((x - 9, top - 1, x + 9, 30), outline=(200, 235, 255))
            if ice >= 1 and k % 5 == 0:
                sp.burst(x + random.randint(-8, 8), random.randint(4, 28), 2, speed=(0.1, 0.4), cols=[XWHITE], life=(6, 10))
            if k >= n_freeze:
                _xword(d, x - 12, 'FROZEN!', [(150, 210, 255), XWHITE][(k // 5) % 2], 6)
        sp.step(d, gravity=0.06)
        yield img, DT


def x_upset(w, text):
    """Underdog moneyline, Christmas: a snow globe gets shaken hard, snow whirls inside it.
    SNOWED IN! with the odds."""
    odds = (text or '').strip()[:6]
    n = int(2.6 * FPS)
    gx, gy, r = 20, 14, 13
    flakes = [[random.uniform(-r + 2, r - 2), random.uniform(-r + 2, r - 2), 0.0, 0.0] for _ in range(30)]
    for i in range(n):
        img, d = _night(w)
        shake = int(4 * math.sin(i * 1.3)) if i < 40 else 0
        cx = gx + shake
        d.ellipse((cx - r, gy - r, cx + r, gy + r), fill=(18, 30, 60), outline=(170, 200, 235))
        d.rectangle((cx - 4, gy + 3, cx + 4, gy + 9), fill=(120, 60, 40))      # tiny house inside
        d.polygon([(cx - 6, gy + 3), (cx + 6, gy + 3), (cx, gy - 3)], fill=XRED)
        d.point((cx, gy + 6), fill=GOLD)
        d.polygon([(cx - 11, 31), (cx + 11, 31), (cx + 9, gy + r - 1), (cx - 9, gy + r - 1)], fill=(110, 70, 40))  # base
        for f in flakes:   # snow whirls while it's shaken, then settles
            if i < 40:
                f[2] += random.uniform(-0.6, 0.6) + shake * 0.05
                f[3] += random.uniform(-0.6, 0.4)
            else:
                f[3] += 0.03
            f[2] *= 0.9
            f[3] *= 0.92
            f[0] += f[2]
            f[1] += f[3]
            if f[0] ** 2 + f[1] ** 2 > (r - 2) ** 2:
                k = (r - 2) / math.hypot(f[0], f[1])
                f[0] *= k
                f[1] *= k
                f[2] = -f[2] * 0.5
                f[3] = -f[3] * 0.5
            d.point((cx + f[0], gy + f[1]), fill=XWHITE)
        word = XMAS_WORDS['UPSET!']
        tw = R.text_w(R.F_FLASH, word)
        _xword(d, w, word, [XRED, GOLD, XWHITE][(i // 4) % 3], 44)
        if odds:
            _xword(d, w, odds, XGREEN, 44 + tw + 8)
        yield img, DT


def _bell(d, x, y, swing):
    """A gold bell hanging from (x, y), swinging by swing pixels."""
    bx = x + swing
    d.line((x, y, bx, y + 3), fill=XRED)
    d.polygon([(bx - 2, y + 3), (bx + 2, y + 3), (bx + 5, y + 11), (bx - 5, y + 11)], fill=GOLD)
    d.ellipse((bx - 1, y + 10, bx + 1, y + 13), fill=(200, 150, 30))


def x_clutch(w, text):
    """Hit in the last two minutes, Christmas: the clock counts down inside a wreath, then the
    bells ring. JINGLE BELL!"""
    m = re.match(r'(\d+):(\d\d)', (text or '').strip())
    secs = int(m.group(1)) * 60 + int(m.group(2)) if m else 47
    secs = max(5, min(120, secs))
    n_tick = int(1.6 * FPS)
    sp = Particles()

    def wreath(d, cx):
        for a in range(0, 360, 20):
            px = cx + 37 * math.cos(math.radians(a))
            py = 15 + 13 * math.sin(math.radians(a))
            d.ellipse((px - 3, py - 3, px + 3, py + 3), fill=(25, 120, 55))
            if a % 60 == 0:
                d.point((px, py), fill=XRED)
        d.polygon([(cx - 5, 27), (cx + 5, 27), (cx, 31)], fill=XRED)   # bow
        d.line((cx - 6, 25, cx + 6, 29), fill=XRED)
        d.line((cx + 6, 25, cx - 6, 29), fill=XRED)

    for i in range(n_tick + int(1.8 * FPS)):
        img, d = _night(w)
        if i < n_tick:
            left = int(secs * (1 - i / n_tick) + 0.999)
            wreath(d, w // 2)
            col = (255, 60, 50) if left <= 10 else GOLD
            big_text(d, w, '%d:%02d' % (left // 60, left % 60), col if (i // 3) % 2 or left > 10 else dim(col, 0.4))
        else:
            k = i - n_tick
            if k < 2:
                img, d = canvas(w, (255, 240, 200))
            sw = int(5 * math.sin(k * 0.5)) if k < 40 else 0
            _bell(d, 12, 2, sw)
            _bell(d, 26, 2, -sw)
            if k % 8 == 0:
                sp.burst(18, 14, 10, speed=(0.6, 1.8), cols=[GOLD, XWHITE], life=(8, 14))
            _xword(d, w, 'CLUTCH!', [GOLD, XWHITE, XRED][(k // 4) % 3], 44)
        sp.step(d, gravity=0.03)
        yield img, DT


def x_comeback(w, text):
    """Comeback win, Christmas: the score rolls from behind to ahead and a shooting star streaks over
    as it flips. MIRACLE!"""
    try:
        team, a0, b0, a1, b1 = (text or '').split('|')
        a0, b0, a1, b1 = int(a0), int(b0), int(a1), int(b1)
    except ValueError:
        team, a0, b0, a1, b1 = 'JAX', 10, 24, 27, 24
    team = R.ascii_safe(team).upper()[:4]
    n_show, n_roll = int(0.6 * FPS), int(1.4 * FPS)
    sp = Particles()
    star_x = None
    for i in range(n_show + n_roll + int(1.8 * FPS)):
        img, d = _night(w)
        q = 0 if i < n_show else min(1.0, (i - n_show) / n_roll)
        a = int(round(a0 + (a1 - a0) * ease_out(q)))
        b = int(round(b0 + (b1 - b0) * ease_out(q)))
        ahead = a > b
        if ahead and star_x is None:
            star_x = -10
        if star_x is not None and star_x < w + 20:   # the shooting star
            star_x += 9
            sy = 2 + star_x * 0.05
            for k in range(14):
                d.point((star_x - k * 2, sy - k * 0.1), fill=dim(GOLD, 1 - k / 14))
            d.line((star_x - 1, sy, star_x + 1, sy), fill=XWHITE)
            d.line((star_x, sy - 1, star_x, sy + 1), fill=XWHITE)
            if random.random() < 0.5:
                sp.p.append([star_x - 4, sy, -0.5, 0.3, GOLD, 12])
        d.text((6, 9), team, font=R.F_BIG, fill=XWHITE)
        sc = '%d-%d' % (a, b)
        x0 = 44
        d.text((x0, (H - sum(R.caps(R.F_FLASH))) // 2 - 1), sc, font=R.F_FLASH, fill=XGREEN if ahead else XRED)
        ax = x0 + R.text_w(R.F_FLASH, sc) + 6
        if ahead:
            d.polygon([(ax, 20), (ax + 8, 20), (ax + 4, 12)], fill=XGREEN)
        else:
            d.polygon([(ax, 12), (ax + 8, 12), (ax + 4, 20)], fill=XRED)
        if q >= 1:
            k = i - n_show - n_roll
            if k == 0:
                sp.burst(ax + 4, 16, 30, cols=XMAS_CONFETTI)
            _xword(d, w, 'COMEBACK!', [GOLD, XWHITE][(k // 4) % 2], ax + 14)
        sp.step(d, gravity=0.04)
        yield img, DT


def x_oneaway(w, text):
    """One leg left, Christmas: a row of opened boxes and one present still wrapped, glowing with
    each heartbeat. ONE GIFT LEFT... and the last leg's name."""
    leg = R.ascii_safe(text or '').upper()
    n = int(3.2 * FPS)
    beat = [0, 0, 1, 0, 0, 1, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    for i in range(n):
        img, d = _night(w)
        for k in range(4):   # opened boxes, lids off to the side
            bx = 3 + k * 13
            d.rectangle((bx, 24, bx + 10, 30), outline=dim((XRED, XGREEN, GOLD, (80, 150, 255))[k], 0.5))
            d.line((bx + 1, 31, bx + 9, 31), fill=dim(SNOWG, 0.4))
        glow = beat[i % len(beat)]
        gx = 56
        if glow:
            for rr in (9, 7):
                d.ellipse((gx - rr + 5, 22 - rr, gx + rr + 5, 22 + rr), outline=dim(GOLD, 0.5 if rr == 9 else 0.8))
        d.rectangle((gx, 18, gx + 11, 30), fill=XRED)
        d.line((gx + 5, 18, gx + 5, 30), fill=GOLD)
        d.line((gx, 23, gx + 11, 23), fill=GOLD)
        d.ellipse((gx + 1, 14, gx + 5, 18), outline=GOLD)
        d.ellipse((gx + 6, 14, gx + 10, 18), outline=GOLD)
        tx = 74
        f = R.F_BIG
        msg = 'LAST GIFT...'
        f = R.smaller(f, msg, w - tx - 2)
        d.text((tx, 1), msg, font=f, fill=GOLD if glow else dim(GOLD, 0.75))
        if leg:
            fs = R.F_SMALL
            lw = R.text_w(fs, leg)
            room = w - tx - 2
            lx = tx if lw <= room else tx - int(max(0, i - 30) * 1.2) % (lw + 30)
            band = Image.new('RGB', (room, 13), NIGHT)
            bd = ImageDraw.Draw(band)
            bd.fontmode = '1'
            for gx2 in ((lx - tx,) if lw <= room else (lx - tx, lx - tx + lw + 30)):
                bd.text((gx2, 0), leg, font=fs, fill=XWHITE)
            img.paste(band, (tx, 18))
        yield img, DT


XMAS_LEGS = {'tdpass': x_tdpass, 'housecall': x_housecall, 'count': x_count, 'dual': x_dual, 'locked': x_locked,
             'upset': x_upset, 'clutch': x_clutch, 'comeback': x_comeback, 'oneaway': x_oneaway}


ANIMS = {
    'breakaway': anim_breakaway, 'catch': anim_catch, 'dime': anim_dime, 'touchdown': anim_touchdown,
    'winner': anim_winner, 'covered': anim_covered, 'over': anim_over, 'under': anim_under, 'hit': anim_hit,
    'fieldgoal': anim_fieldgoal, 'nogood': anim_nogood, 'short': anim_short, 'injury': anim_injury, 'score': anim_score_any,
    'train': anim_score, 'crane': anim_score_crane, 'rocket': anim_score_rocket, 'bomber': anim_score_bomber, 'sleigh': anim_score_sleigh,
    'tdpass': anim_tdpass, 'housecall': anim_housecall, 'count': anim_count, 'dual': anim_dual, 'locked': anim_locked,
    'upset': anim_upset, 'clutch': anim_clutch, 'comeback': anim_comeback, 'oneaway': anim_oneaway,
    'sleightrain': anim_score_sleigh_train, 'tree': anim_score_tree, 'present': anim_score_present,
}


def play(name, width, text=''):
    name, _, arg = (name or '').partition(':')   # e.g. 'short:64:69.5'
    if xmas():   # Christmas week: every score animation has a holiday version
        name = {'bomber': 'sleigh', 'train': 'sleightrain', 'rocket': 'tree', 'crane': 'present'}.get(name, name)
    fn = ANIMS.get(name)
    if xmas() and name in XMAS_LEGS:   # these have their own Christmas scenes this week
        fn = XMAS_LEGS[name]
    if not fn:
        return iter(())
    if xmas():
        CONFETTI[:] = XMAS_CONFETTI
        return _snow(fn(width, arg or text), width)
    CONFETTI[:] = _NORMAL_CONFETTI
    return fn(width, arg or text)
