"""Procedural pixel-art sprites for the desktop cat.

Everything is drawn at a low "grid" resolution with hard-edged PIL shapes
(so it reads as pixel art) and then scaled up with nearest-neighbour.
Every pixel is either fully opaque or fully transparent, which keeps the
edges clean against the window's transparent colour key.
"""
from functools import lru_cache
import math
import os

from PIL import Image, ImageDraw, ImageFont

W, H = 48, 44          # sprite grid size
SCALE = 3              # on-screen pixel size (bigger = bigger cat)

OUT = (14, 10, 20, 255)
FUR = (60, 55, 79, 255)
FUR_HI = (92, 86, 118, 255)
FUR_DK = (42, 38, 56, 255)
EAR_IN = (255, 170, 192, 255)
IRIS = (255, 210, 70, 255)
IRIS_DK = (240, 150, 40, 255)
PUPIL = (24, 18, 34, 255)
WHITE = (255, 255, 255, 255)
NOSE = (255, 135, 170, 255)
BLUSH_SOFT = (150, 78, 112, 255)
BLUSH = (255, 125, 160, 255)
MOUTH_IN = (190, 60, 96, 255)
TONGUE = (255, 125, 155, 255)
WHISKER = (200, 196, 215, 255)
BEAN = (255, 160, 185, 255)
HEART = (255, 78, 118, 255)
CLEAR = (0, 0, 0, 0)

PAL = {
    '#': OUT, 'f': FUR, 'h': FUR_HI, 'd': FUR_DK, 'n': NOSE, 'm': MOUTH_IN,
    't': TONGUE, 'w': WHITE, 'r': HEART, 'b': BLUSH, 'p': BEAN, 'k': PUPIL,
}

# ---------------------------------------------------------------- patterns
EYE_HAPPY = ["..####..", ".#....#.", "#......#"]
EYE_CLOSED = ["#......#", ".#....#.", "..####.."]
EYE_SQUEEZE_L = ["##......", "..##....", "....##..", "..##....", "##......"]
EYE_SQUEEZE_R = [r[::-1] for r in EYE_SQUEEZE_L]
EYE_HEART = [".rr..rr.", "rrrrrrrr", "rwrrrrrr", ".rrrrrr.", "..rrrr..", "...rr..."]

MOUTHS = {
    'w':     ["#..#..#", ".##.##."],
    'smile': ["#.....#", ".#mmm#.", "..###.."],
    'open':  ["..###..", ".#mmm#.", ".#mtt#.", "..###.."],
    'yawn':  [".#####.", "#mmmmm#", "#mmmmm#", "#mmttm#", ".#####."],
    'blep':  ["#..#..#", ".##.##.", "...tt..", "...tt.."],
    'o':     ["..###..", "..#m#..", "..###.."],
    'flat':  ["..###.."],
}

HEART_PX = [".rr.rr.", "rwrrrrr", "rrrrrrr", ".rrrrr.", "..rrr..", "...r..."]
SPARK_PX = ["...w...", "...w...", ".wwwww.", "...w...", "...w..."]
Z_PX = ["#####", "...#.", "..#..", ".#...", "#####"]
NOTE_PX = ["..###", "..#.#", "..#.#", "###..", "###.."]
BANG_PX = ["##", "##", "##", "##", "..", "##"]
QUESTION_PX = [".###.", "#...#", "...#.", "..#..", ".....", "..#.."]

YARN_PX = [
    "...#####...",
    "..#ppppp#..",
    ".#pPPpppP#.",
    "#ppppPPppp#",
    "#pPPppppPp#",
    "#ppppPPppp#",
    "#PpppppPPp#",
    "#ppPPppppp#",
    ".#ppppPPp#.",
    "..#ppppp#..",
    "...#####...",
]
FISH_PX = [
    "....####......",
    "..##oooo#...##",
    ".#ooowooo#.#o#",
    "#ookoooooo#oo#",
    "#oooooooooooo#",
    ".#ooOOOoo#.#o#",
    "..##oooo#...##",
    "....####......",
]


def _stamp(img, x0, y0, pattern, pal=PAL, only_on=None):
    px = img.load()
    w, h = img.size
    for j, row in enumerate(pattern):
        for i, ch in enumerate(row):
            if ch == '.':
                continue
            x, y = x0 + i, y0 + j
            if 0 <= x < w and 0 <= y < h:
                if only_on is not None and px[x, y] not in only_on:
                    continue
                px[x, y] = pal[ch]


def _bezier(p0, p1, p2, n=24):
    pts = []
    for i in range(n + 1):
        t = i / n
        x = (1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0]
        y = (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]
        pts.append((round(x), round(y)))
    return pts


def _tail(d, p0, p1, p2):
    pts = _bezier(p0, p1, p2)
    for x, y in pts:
        d.ellipse((x - 2, y - 2, x + 2, y + 2), fill=OUT)
    for x, y in pts:
        d.ellipse((x - 1, y - 1, x + 1, y + 1), fill=FUR)
    # a lighter tip
    x, y = pts[-1]
    d.point((x, y), fill=FUR_HI)


def _blob(d, box, fill=FUR):
    d.ellipse(box, fill=fill, outline=OUT)


# ---------------------------------------------------------------- the head
def _head(img, d, cx, cy, eyes, gaze, mouth, ears, blush):
    # ears (drawn first so the head overlaps their base)
    tips = {
        'up': (11, -16), 'perk': (10, -18), 'back': (15, -12),
        'droop': (15, -13),
    }
    for side in (-1, 1):
        mode = ears
        if ears == 'twitch':
            mode = 'up' if side < 0 else 'droop'
        tx, ty = tips.get(mode, tips['up'])
        outer = (cx + side * 13, cy - 3)
        inner = (cx + side * 3, cy - 10)
        tip = (cx + side * tx, cy + ty)
        d.polygon([outer, tip, inner], fill=FUR, outline=OUT)
        gx_ = (outer[0] + tip[0] + inner[0]) / 3
        gy_ = (outer[1] + tip[1] + inner[1]) / 3
        shrink = [(round(gx_ + (p[0] - gx_) * 0.5), round(gy_ + (p[1] - gy_) * 0.5) + 1)
                  for p in (outer, tip, inner)]
        d.polygon(shrink, fill=EAR_IN)

    d.ellipse((cx - 14, cy - 11, cx + 14, cy + 11), fill=FUR, outline=OUT)
    d.arc((cx - 11, cy - 9, cx + 11, cy + 6), 215, 325, fill=FUR_HI)

    # cheeks
    bc = BLUSH if blush else BLUSH_SOFT
    d.ellipse((cx - 12, cy + 5, cx - 8, cy + 7), fill=bc)
    d.ellipse((cx + 8, cy + 5, cx + 12, cy + 7), fill=bc)

    # eyes
    gx, gy = gaze
    for side in (-1, 1):
        ex0 = cx - 11 if side < 0 else cx + 4
        ey0 = cy - 3
        ex1, ey1 = ex0 + 7, ey0 + 8
        ecy = (ey0 + ey1) // 2
        if eyes in ('open', 'wide', 'small', 'half'):
            d.ellipse((ex0, ey0, ex1, ey1), fill=IRIS, outline=OUT)
            px = img.load()
            for y in range(ey1 - 3, ey1):
                for x in range(ex0, ex1 + 1):
                    if px[x, y] == IRIS:
                        px[x, y] = IRIS_DK
            iris = (IRIS, IRIS_DK)
            if eyes == 'small':
                pw, ph = 2, 3
            elif eyes == 'wide':
                pw, ph = 5, 7
            else:
                pw, ph = 4, 6
            pcx = (ex0 + ex1) / 2 + gx
            pcy = (ey0 + ey1) / 2 + gy
            p0x, p0y = round(pcx - pw / 2), round(pcy - ph / 2)
            layer = Image.new('RGBA', img.size, CLEAR)
            ImageDraw.Draw(layer).ellipse((p0x, p0y, p0x + pw - 1, p0y + ph - 1), fill=PUPIL)
            lp = layer.load()
            for y in range(ey0, ey1 + 1):
                for x in range(ex0, ex1 + 1):
                    if lp[x, y][3] and px[x, y] in iris:
                        px[x, y] = PUPIL
            ok = iris + (PUPIL,)
            # sparkles: big one top-left of the pupil, tiny one bottom-right
            if eyes != 'small':
                _stamp(img, p0x, p0y, ["ww", "ww"], only_on=ok)
                _stamp(img, p0x + pw - 1, p0y + ph - 2, ["w"], only_on=ok)
            else:
                _stamp(img, p0x, p0y, ["w"], only_on=ok)
            if eyes == 'half':
                for y in range(ey0, ecy):
                    for x in range(ex0, ex1 + 1):
                        if px[x, y] in ok or px[x, y] == WHITE:
                            px[x, y] = FUR
                d.line((ex0, ecy, ex1, ecy), fill=OUT)
        elif eyes == 'happy':
            _stamp(img, ex0, ecy - 1, EYE_HAPPY)
        elif eyes == 'closed':
            _stamp(img, ex0, ecy - 1, EYE_CLOSED)
        elif eyes == 'squeeze':
            _stamp(img, ex0, ecy - 2, EYE_SQUEEZE_L if side < 0 else EYE_SQUEEZE_R)
        elif eyes == 'heart':
            _stamp(img, ex0, ey0 + 1, EYE_HEART)

    # nose + mouth
    d.line((cx - 1, cy + 6, cx + 1, cy + 6), fill=NOSE)
    d.point((cx, cy + 7), fill=NOSE)
    _stamp(img, cx - 3, cy + 8, MOUTHS[mouth])


def _whiskers(img, cx, cy):
    layer = Image.new('RGBA', img.size, CLEAR)
    ld = ImageDraw.Draw(layer)
    for side in (-1, 1):
        ld.line((cx + side * 12, cy + 5, cx + side * 19, cy + 3), fill=WHISKER)
        ld.line((cx + side * 12, cy + 7, cx + side * 19, cy + 8), fill=WHISKER)
    lp, px = layer.load(), img.load()
    w, h = img.size
    for y in range(h):
        for x in range(w):
            if lp[x, y][3] and px[x, y][3] == 0:
                px[x, y] = WHISKER


def _paw(d, img, box, beans=False):
    _blob(d, box)
    x0, y0, x1, y1 = box
    if beans:
        mx = (x0 + x1) // 2
        _stamp(img, mx - 1, (y0 + y1) // 2, ["pp", "pp"])
    else:
        # toe lines
        d.point((x0 + 2, y1 - 1), fill=OUT)
        d.point((x1 - 2, y1 - 1), fill=OUT)


# ---------------------------------------------------------------- poses
def _pose_sit(img, d, p):
    s = p['tail']
    hd = p['head_dy']
    _tail(d, (31, 40), (45, 41), (42 + s, 25 - abs(s) // 2))
    _blob(d, (14, 24, 34, 43))
    d.ellipse((20, 31, 28, 37), fill=FUR_HI)
    paw = p['paw']
    if paw != 'left':
        _paw(d, img, (15, 38, 22, 43))
    if paw != 'right':
        _paw(d, img, (26, 38, 33, 43))
    cx, cy = 24, 18 + hd
    _head(img, d, cx, cy, p['eyes'], p['gaze'], p['mouth'], p['ears'], p['blush'])
    if paw == 'left':        # raised paw near the face (groom / wave)
        _paw(d, img, (13, 25 + hd, 19, 31 + hd), beans=True)
    elif paw == 'right':     # swipe out to the side
        _paw(d, img, (34, 26, 40, 32), beans=True)
    _whiskers(img, cx, cy)
    return cx, cy


def _pose_walk(img, d, p):
    ph = p['phase'] % 4
    crouch = p['crouch']
    by = (1 if ph in (1, 3) else 0) + (4 if crouch else 0)
    s = p['tail']
    if crouch:
        _tail(d, (8, 30), (0, 30), (2 + s, 20))
    else:
        _tail(d, (8, 28 + by), (0, 22 + by), (4 + s, 10 + by))
    # leg x offsets per phase: (far-back, far-front, near-back, near-front)
    offs = [(1, -1, -1, 1), (0, 0, 0, 0), (-1, 1, 1, -1), (0, 0, 0, 0)][ph]
    lifts = [(0, 2, 2, 0), (0, 0, 0, 0), (2, 0, 0, 2), (0, 0, 0, 0)][ph]
    top = 32 + by
    for (lx, o, lift, col) in ((12, offs[0], lifts[0], FUR_DK), (27, offs[1], lifts[1], FUR_DK)):
        d.rectangle((lx + o, top, lx + o + 3, 43 - lift), fill=col, outline=OUT)
    _blob(d, (5, 23 + by, 35, 38 + by))
    d.arc((8, 25 + by, 32, 36 + by), 200, 340, fill=FUR_HI)
    for (lx, o, lift) in ((8, offs[2], lifts[2]), (23, offs[3], lifts[3])):
        d.rectangle((lx + o, top + 2, lx + o + 3, 43 - lift), fill=FUR, outline=OUT)
        d.point((lx + o + 1, 42 - lift), fill=OUT)
    cx, cy = 33, 17 + by
    _head(img, d, cx, cy, p['eyes'], p['gaze'], p['mouth'], p['ears'], p['blush'])
    _whiskers(img, cx, cy)
    return cx, cy


def _pose_sleep(img, d, p):
    b = p['phase'] % 2
    _blob(d, (6, 27 - b, 42, 43))
    d.arc((9, 29 - b, 39, 40), 200, 340, fill=FUR_HI)
    _tail(d, (40, 39), (45, 46), (25, 42))
    cx, cy = 18, 31
    _head(img, d, cx, cy, p['eyes'], (0, 0), p['mouth'], 'droop', p['blush'])
    _paw(d, img, (17, 38, 23, 43))
    _paw(d, img, (23, 38, 29, 43))
    _whiskers(img, cx, cy)
    return cx, cy


def _pose_dangle(img, d, p):
    s = p['tail']
    _tail(d, (26, 37), (30 + s, 44), (35 + s * 2, 36))
    _paw(d, img, (17, 34, 22, 43))
    _paw(d, img, (26, 34, 31, 43))
    _blob(d, (16, 20, 32, 40))
    d.ellipse((20, 26, 28, 34), fill=FUR_HI)
    _paw(d, img, (10, 22, 16, 29), beans=True)
    _paw(d, img, (32, 22, 38, 29), beans=True)
    cx, cy = 24, 16
    _head(img, d, cx, cy, p['eyes'], p['gaze'], p['mouth'], p['ears'], p['blush'])
    _whiskers(img, cx, cy)
    return cx, cy


POSES = {'sit': _pose_sit, 'walk': _pose_walk, 'sleep': _pose_sleep, 'dangle': _pose_dangle}


@lru_cache(maxsize=1024)
def render(pose='sit', eyes='open', gaze=(0, 0), mouth='w', ears='up', blush=False,
           tail=0, phase=0, paw=None, head_dy=0, crouch=False, facing=1, squash=0):
    """Return (scaled RGBA image, head centre in screen px)."""
    img = Image.new('RGBA', (W, H), CLEAR)
    d = ImageDraw.Draw(img)
    # gaze is given in screen space; flip it if the sprite will be mirrored
    g = (gaze[0] * facing, gaze[1])
    params = dict(eyes=eyes, gaze=g, mouth=mouth, ears=ears, blush=blush, tail=tail,
                  phase=phase, paw=paw, head_dy=head_dy, crouch=crouch)
    cx, cy = POSES[pose](img, d, params)
    if facing < 0:
        img = img.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        cx = W - 1 - cx
    img = img.resize((W * SCALE, H * SCALE), Image.Resampling.NEAREST)
    if squash:
        sx, sy = (1.14, 0.86) if squash > 0 else (0.9, 1.1)
        nw, nh = round(W * SCALE * sx), round(H * SCALE * sy)
        sq = img.resize((nw, nh), Image.Resampling.NEAREST)
        img = Image.new('RGBA', (W * SCALE, H * SCALE), CLEAR)
        ox = (W * SCALE - nw) // 2
        if nh > H * SCALE:
            sq = sq.crop((0, nh - H * SCALE, nw, nh)); nh = H * SCALE
        if nw > W * SCALE:
            sq = sq.crop((-ox, 0, -ox + W * SCALE, nh)); ox = 0
        img.paste(sq, (ox, H * SCALE - nh))
        cy = H - (H - cy) * sy
    return img, (cx * SCALE + SCALE // 2, round(cy * SCALE))


# ---------------------------------------------------------------- extras
def pixel_sprite(pattern, scale=3, pal=None):
    pal = dict(PAL, **(pal or {}))
    img = Image.new('RGBA', (len(pattern[0]), len(pattern)), CLEAR)
    _stamp(img, 0, 0, pattern, pal)
    return img.resize((img.width * scale, img.height * scale), Image.Resampling.NEAREST)


def particle(kind):
    if kind == 'heart':
        return pixel_sprite(HEART_PX, 3)
    if kind == 'bigheart':
        return pixel_sprite(HEART_PX, 4)
    if kind == 'spark':
        return pixel_sprite(SPARK_PX, 3, {'w': (255, 240, 150, 255)})
    if kind == 'z':
        return pixel_sprite(Z_PX, 3, {'#': (190, 200, 255, 255)})
    if kind == 'note':
        return pixel_sprite(NOTE_PX, 3, {'#': (255, 150, 200, 255)})
    if kind == 'bang':
        return pixel_sprite(BANG_PX, 4, {'#': (255, 90, 90, 255)})
    if kind == 'question':
        return pixel_sprite(QUESTION_PX, 3, {'#': (140, 200, 255, 255)})
    raise KeyError(kind)


def yarn(rotation=0):
    pal = {'p': (255, 130, 170, 255), 'P': (200, 70, 120, 255), '#': (120, 40, 80, 255)}
    img = pixel_sprite(YARN_PX, 3, pal)
    return img.rotate(-90 * rotation)


def fish():
    pal = {'o': (255, 165, 90, 255), 'O': (230, 110, 60, 255), '#': (120, 60, 40, 255),
           'k': (30, 20, 30, 255), 'w': (255, 255, 255, 255)}
    return pixel_sprite(FISH_PX, 3, pal)


_FONT = None


def _font():
    global _FONT
    if _FONT is None:
        windir = os.environ.get('WINDIR', 'C:\\Windows')
        for name in ('seguibl.ttf', 'segoeuib.ttf', 'arialbd.ttf'):
            try:
                _FONT = ImageFont.truetype(os.path.join(windir, 'Fonts', name), 15)
                break
            except OSError:
                continue
        else:
            _FONT = ImageFont.load_default()
    return _FONT


@lru_cache(maxsize=128)
def bubble(text):
    """A pixel-styled speech bubble with a little tail pointing down."""
    f = _font()
    l, t, r, b = f.getbbox(text)
    tw, th = r - l, b - t
    pad_x, pad_y, tail = 12, 8, 8
    bw, bh = tw + pad_x * 2, th + pad_y * 2
    img = Image.new('RGBA', (bw, bh + tail), CLEAR)
    d = ImageDraw.Draw(img)
    d.rounded_rectangle((0, 0, bw - 1, bh - 1), radius=9, fill=WHITE, outline=OUT, width=3)
    mx = bw // 2
    d.polygon([(mx - 7, bh - 3), (mx + 7, bh - 3), (mx, bh + tail - 1)], fill=OUT)
    d.polygon([(mx - 3, bh - 4), (mx + 3, bh - 4), (mx, bh + tail - 6)], fill=WHITE)
    d.text((pad_x - l, pad_y - t), text, font=f, fill=(60, 40, 70, 255))
    return img


if __name__ == '__main__':
    # Contact sheet for eyeballing the art: python sprites.py
    looks = [
        dict(), dict(gaze=(1, -1)), dict(eyes='happy', mouth='smile', blush=True, ears='back'),
        dict(eyes='heart', mouth='smile', blush=True), dict(eyes='squeeze', mouth='o', blush=True),
        dict(mouth='open', ears='perk'), dict(eyes='closed', mouth='yawn', ears='back'),
        dict(mouth='blep', eyes='wide', gaze=(-1, 0)), dict(paw='left', eyes='closed', mouth='blep'),
        dict(paw='right', eyes='wide', ears='perk', tail=2), dict(head_dy=4, eyes='happy', mouth='open'),
        dict(eyes='half', ears='twitch', tail=-2),
        dict(pose='walk', phase=0), dict(pose='walk', phase=1, gaze=(1, 0)),
        dict(pose='walk', phase=2, facing=-1), dict(pose='walk', crouch=True, eyes='wide', ears='perk'),
        dict(pose='sleep', eyes='closed'), dict(pose='sleep', eyes='closed', phase=1, blush=True, mouth='smile'),
        dict(pose='dangle', eyes='small', mouth='o'), dict(pose='dangle', eyes='half', mouth='flat', tail=2),
        dict(squash=1), dict(squash=-1, eyes='happy', mouth='smile'),
    ]
    cols = 6
    cw, ch = W * SCALE, H * SCALE
    rows = math.ceil(len(looks) / cols)
    sheet = Image.new('RGBA', (cols * cw, rows * ch), (120, 150, 190, 255))
    for i, kw in enumerate(looks):
        im, _ = render(**kw)
        sheet.alpha_composite(im, ((i % cols) * cw, (i // cols) * ch))
    sheet.alpha_composite(bubble('mrrp? ♥'), (10, 10))
    out = os.environ.get('SHEET_OUT', 'sprite_sheet.png')
    sheet.save(out)
    print('saved', out)
