"""NPCs montados sobre a folha do personagem principal (docs/referencia-personagem.jpg).

Rosto, braços, pernas e boné são os da folha, recoloridos sem perder a sombra
pintada. Cabelo, chapéus e roupas são desenhados com o mesmo traço. Assim todos
têm o corpo, a escala e a animação do principal. As cores e peças vêm de cast.py.

Coordenadas dos desenhos: x da folha e y da vista de frente (pés em 553). Nas
outras vistas o y é deslocado para os pés coincidirem.
"""
from math import cos, pi, sin
import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, label
import hero
from hero import dark, flip, move, over

SKIN = (247, 206, 168)
OX = dict(down=160, up=160, left=172)
OY = 53
H, W = 560, 400


def warp(im, ax=0, ay=0, turn=0, sx=1, sy=1, dx=0, dy=0):
    """hero.move para camadas já pré-multiplicadas."""
    t = turn * pi / 180
    M = np.array([[cos(t) * sx, -sin(t) * sy], [sin(t) * sx, cos(t) * sy]])
    off = np.array([ax + dx, ay + dy]) - M @ np.array([ax, ay])
    return cv2.warpAffine(im, np.column_stack([M, off]).astype(np.float32), (W, H), flags=cv2.INTER_LINEAR)


def lum(a):
    return a[..., :3] @ np.array([.3, .59, .11], np.float32)


# ---------------------------------------------------------------- pincel
def curve(pts, close=True, n=10):
    """Pontos (x, y[, b]): b curva o trecho até o ponto seguinte (fração do comprimento)."""
    out = []
    m = len(pts)
    turn = 1                     # em forma fechada, b positivo sempre arredonda para fora
    if close and sum(pts[i - 1][0] * pts[i][1] - pts[i][0] * pts[i - 1][1] for i in range(m)) < 0:
        turn = -1
    for i in range(m if close else m - 1):
        x0, y0, *b = pts[i]
        x1, y1 = pts[(i + 1) % m][:2]
        b = b[0] * turn if b else 0
        cx, cy = (x0 + x1) / 2 + (y1 - y0) * b * 2, (y0 + y1) / 2 - (x1 - x0) * b * 2
        for k in range(n):
            t = k / n
            out.append(((1 - t) ** 2 * x0 + 2 * t * (1 - t) * cx + t * t * x1, (1 - t) ** 2 * y0 + 2 * t * (1 - t) * cy + t * t * y1))
    if not close:
        out.append(pts[-1][:2])
    return np.array(out, np.float32)


def smooth(pts, n=8):
    """Curva fechada suave pelos pontos."""
    p = np.array(pts, np.float32)
    out = []
    for i in range(len(p)):
        a, b, c, d = p[i - 1], p[i], p[(i + 1) % len(p)], p[(i + 2) % len(p)]
        for k in range(n):
            t = k / n
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    return np.array(out, np.float32)


def mirror(pts, cx=360):
    return [(2 * cx - x, y, b) for x, y, b in pts]


class Brush:
    """Camada pré-multiplicada de uma vista."""
    def __init__(self, view):
        self.view, self.o = view, np.array([OX[view], OY], np.float32)
        self.a = np.zeros((H, W, 4), np.float32)

    def raster(self, p, line=0):
        m = np.zeros((H, W), np.uint8)
        q = np.round((np.asarray(p, np.float32) - self.o) * 16).astype(np.int32)
        if line:
            cv2.polylines(m, [q], line > 0, 255, int(abs(line)), cv2.LINE_AA, 4)
        else:
            cv2.fillPoly(m, [q], 255, cv2.LINE_AA, 4)
        return m.astype(np.float32) / 255

    def put(self, mask, rgb):
        rgb = np.broadcast_to(np.asarray(rgb, np.float32), (H, W, 3))
        m = mask[..., None]
        self.a = np.dstack([rgb * m, m * 255]) + self.a * (1 - m)

    def add(self, layer):
        self.a = layer + self.a * (1 - layer[..., 3:] / 255)

    def shape(self, p, color, line=4.2, vol=1., pen=None, clip=None, glow=0.):
        """Forma com volume: luz em cima à esquerda, sombra embaixo à direita."""
        m = self.raster(p)
        if clip is not None:
            m = m * clip
        c = np.array(color, np.float32)
        x0, y0 = (p.min(0) - self.o)
        x1, y1 = (p.max(0) - self.o)
        r = max(6, min(x1 - x0, y1 - y0) * .16)
        soft = gaussian_filter(m, r)
        gx, gy = np.roll(soft, -int(r), 1), np.roll(soft, -int(r), 0)
        shade = 1.07 - .30 * vol * np.clip(1 - gx * 1.15, 0, 1) - .22 * vol * np.clip(1 - gy * 1.15, 0, 1)
        y, x = np.mgrid[:H, :W]
        if glow:
            u = ((x - x0 - (x1 - x0) * .38) / max(1, (x1 - x0) * .42)) ** 2 + ((y - y0 - (y1 - y0) * .2) / max(1, (y1 - y0) * .2)) ** 2
            shade = shade + glow * np.exp(-u * 1.6)
        rgb = c * shade[..., None]
        rgb = np.where(shade[..., None] > 1.04, c + (255 - c) * (shade[..., None] - 1.0) * .8, rgb)
        self.put(m, rgb.clip(0, 255))
        if line:
            k = self.raster(p, line)
            self.put(k if clip is None else k * clip, pen or ink(color))
        return m

    def line(self, pts, color, w=3, taper=True, close=False):
        """Traço que afina nas pontas."""
        p = np.asarray(pts, np.float32)
        m = np.zeros((H, W), np.float32)
        n = len(p)
        for i in range(n - 1):
            t = (i + .5) / (n - 1)
            k = w * (1 - t * .8 if taper == 'end' else max(.25, sin(pi * t) ** .6) if taper else 1)
            m = np.maximum(m, self.raster(p[i:i + 2], -max(1, round(k))) * min(1, k))
        self.put(m, color)

    def dot(self, x, y, rx, ry, color, line=0):
        t = np.linspace(0, 2 * pi, 28, endpoint=False)
        return self.shape(np.stack([x + np.cos(t) * rx, y + np.sin(t) * ry], 1).astype(np.float32), color, line, .6)


def ink(color, k=.30):
    c = np.array(color, np.float32)
    return tuple(c * k * .75 + np.array([34, 16, 18]) * .7)


def tone(c, k):
    c = np.array(c, np.float32)
    return tuple((c * k if k <= 1 else c + (255 - c) * (k - 1)).clip(0, 255))


# ---------------------------------------------------------------- recolorir a folha
def classes(im):
    r, g, b = im[..., 0], im[..., 1], im[..., 2]
    hi, lo = im[..., :3].max(-1), im[..., :3].min(-1)
    s = (hi - lo) / (hi + 1)
    return r, g, b, hi, s


def mix(im, parts):
    """parts: (máscara, cor, luminância de referência, contraste)."""
    L = lum(im)
    rgb = im[..., :3].copy()
    for m, color, ref, con in parts:
        if color is None:
            continue
        w = gaussian_filter(m.astype(np.float32), 1.0)[..., None].clip(0, 1)
        k = (1 + (L / ref - 1) * con).clip(.25, 1.5)[..., None]
        c = np.array(color, np.float32)
        new = np.where(k <= 1, c * k, c + (255 - c) * (k - 1) * .7)
        rgb = rgb * (1 - w) + new * w
    out = im.copy()
    out[..., :3] = rgb.clip(0, 255)
    return out


def tint_leg(im, c, view):
    r, g, b, hi, s = classes(im)
    y = np.mgrid[:H, :W][0] + OY
    on = im[..., 3] > 20
    blue = on & (b > r + 14) & (hi > 70) & (s > .14)
    cuff = blue & (s < .37) & (hi > 125)
    cuff |= on & (hi > 120) & (b > r) & (s < .37) & (y < 524)
    cuff = cv2.morphologyEx(cuff.astype(np.uint8), cv2.MORPH_OPEN, np.ones((7, 7), np.uint8)) > 0
    jean = blue & ~cuff
    shoe = on & (r > g * 1.45) & (r - b > 45) & (hi > 90)
    pants, skin, sock = c.get('pants', (90, 90, 110)), c.get('skin', SKIN), c.get('sock')
    shoes = c.get('shoe', (70, 60, 66))
    if c.get('barelegs') and c.get('skirt'):
        legs, hem, top = skin, sock or skin, None
    elif c.get('shorts'):
        legs, hem, top = skin, sock or skin, pants
    else:
        legs, hem, top = pants, c.get('hem') or tone(pants, .9), None
    parts = [(jean, legs, 122, .95), (cuff, hem, 178, .9), (shoe, shoes, 105, .9)]
    if top is not None:
        parts.insert(1, (jean & (y < 489), top, 122, .95))
    return mix(im, parts)


def tint_arm(im, c, kind='arm'):
    """kind: arm (manga, antebraço, pulseira e mão), upper, fore ou fist."""
    r, g, b, hi, s = classes(im)
    on = im[..., 3] > 20
    skin = on & (r > g) & (g > b) & (hi > 125)
    coal = on & (hi < 105) & (s < .36) & (hi > 22)
    coal = cv2.morphologyEx(coal.astype(np.uint8), cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    l, n = label(coal)
    y, x = np.mgrid[:H, :W]
    blobs = sorted(((l == i) for i in range(1, n + 1) if (l == i).sum() > 120), key=lambda m: y[m].mean())
    sleeve = band = np.zeros_like(on)
    if kind == 'arm' and blobs:
        sleeve = blobs[0]
        for m in blobs[1:]:
            band = band | m
    elif kind == 'upper':
        for m in blobs:
            sleeve = sleeve | m
    elif kind == 'fore':
        for m in blobs:
            band = band | m
    hand = skin if kind == 'fist' else np.zeros_like(on)
    if band.any():
        bx, by = x[band].mean(), y[band].mean()
        sx, sy = (x[sleeve].mean(), y[sleeve].mean()) if sleeve.any() else (bx, by - 30)
        hand = skin & ((x - bx) * (bx - sx) + (y - by) * (by - sy) > 0)
    fore = skin & ~hand
    yellow = on & (s > .47) & (r > 105) & (g > r * .6) & (b < 130)
    tone_skin = c.get('skin', SKIN)
    top = c.get('sleeve') or c['top']
    if c.get('coat'):
        top = c['coat']
    bare = c.get('bare')
    if bare and band.any():           # tira a pulseira
        a = im.copy()
        hole = cv2.dilate(band.astype(np.uint8), np.ones((9, 9), np.uint8)) * (im[..., 3] > 200)
        edge = cv2.erode((im[..., 3] > 128).astype(np.uint8), np.ones((9, 9), np.uint8))
        hole = (hole & edge).astype(bool)
        a[hole, :3] = np.array([238, 190, 150])
        sm = np.stack([gaussian_filter(a[..., k], 3) for k in range(3)], -1)
        a[hole, :3] = sm[hole] * .5 + np.array([238, 190, 150]) * .5
        im = a
        fore = fore | hole
        band = np.zeros_like(on)
    return mix(im, [(sleeve, top, 52, .45), (yellow, top, 180, .9), (fore, tone_skin if bare else top, 200, 1),
                    (band, c.get('cuff') or tone(top, .86), 52, .45), (hand, c.get('glove') or tone_skin, 200, 1)])


# ---------------------------------------------------------------- rosto
EYES = dict(down=((313, 299, 21, 27), (406, 299, 21, 27)), left=((308, 286, 16, 24),))
FACE = {}


def raw(view):
    poly = dict(down=[(240, 268), (480, 268), (480, 330), (452, 345), (420, 366), (360, 372), (300, 366), (268, 345), (240, 330)],
                left=[(255, 1625), (410, 1625), (410, 1696), (388, 1702), (372, 1708), (352, 1716), (330, 1721), (275, 1721), (255, 1690)])
    return hero.piece(view, poly[view])


def base_face(view):
    """Rosto da folha sem boné, franja e sobrancelhas, sobre um crânio completo."""
    if view in FACE:
        return FACE[view]
    im = raw(view)
    b = Brush(view)
    y, x = np.mgrid[:H, :W].astype(np.float32)
    y, x = y + OY, x + OX[view]
    r, g, bl, hi, s = classes(im)
    keep = np.zeros((H, W), bool)
    for ex, ey, rx, ry in EYES[view]:
        keep |= ((x - ex) / rx) ** 2 + ((y - ey) / ry) ** 2 < 1
    hair = (hi < 160) & ~keep
    if view == 'down':
        skull = smooth([(262, 300), (258, 240), (278, 178), (322, 142), (360, 135), (398, 142), (442, 178), (462, 240), (458, 300), (440, 345), (360, 366), (280, 345)])
        zone = (y < 278) | ((x > 322) & (x < 380) & (y < 302)) | (((x < 284) | (x > 436)) & (y < 312) & (x > 262) & (x < 458))
        gone = zone & (hair | (y < 276)) & ~keep
        gone |= ((x < 262) | (x > 458)) & (y < 280)
        out = ((x < 250) | (x > 470)) | (((x < 264) | (x > 456)) & (y > 324))
    else:
        skull = smooth([(270, 292), (268, 250), (276, 200), (318, 152), (380, 134), (440, 150), (476, 200), (478, 262), (452, 312), (404, 332), (350, 345), (290, 342)])
        zone = (y < 262) | ((x < 290) & (y < 290)) | ((x > 338) & (x < 374) & (y < 318)) | ((x > 360) & (y < 276))
        gone = zone & (hair | (y < 262)) & ~keep
        out = (x > 404) | ((x > 384) & (y > 324)) | (x < 262)
    b.shape(skull, SKIN, 4.2, .55, pen=(104, 52, 36))
    m = im[..., 3] / 255 * ~cv2.dilate(gone.astype(np.uint8), np.ones((5, 5), np.uint8)).astype(bool) * ~out
    m = gaussian_filter(m, 1.2)
    b.put(np.minimum(m, im[..., 3] / 255), im[..., :3])
    FACE[view] = b.a
    return b.a


def face(view, c):
    im = base_face(view).copy()
    skin = c.get('skin', SKIN)
    if skin != SKIN:
        a = im[..., 3:] / 255 + 1e-4
        rgb = im[..., :3] / a
        r, g, bl, hi, s = classes(rgb)
        m = (r > g + 6) & (g > bl) & (hi > 130)
        rgb = mix(np.dstack([rgb, im[..., 3]]), [(m, skin, 212, 1)])[..., :3]
        im[..., :3] = rgb * a
    b = Brush(view)
    b.a = im
    brow = ink(c.get('brow') or c.get('hair_color') or (90, 60, 50), .62)
    lash = (44, 26, 30)
    side = view == 'left'
    for i, (ex, ey, rx, ry) in enumerate(EYES[view]):
        s = -1 if (i == 0) else 1
        if c.get('closed'):
            b.dot(ex, ey, rx + 5, ry + 4, tone(skin, 1.02))
            b.line(curve([(ex - rx + 3, ey + 4, .22 if not side else .2), (ex + rx - 3, ey + 4)], False), lash, 5)
        elif c.get('lashes'):
            if side:
                b.line(curve([(ex - 13, ey - 20, .15), (ex + 14, ey - 16), (ex + 20, ey - 20)], False), lash, 6, 'end')
            else:
                b.line(curve([(ex - s * 14, ey - 21, .16 * s), (ex + s * 17, ey - 17), (ex + s * 25, ey - 23)], False), lash, 6, 'end')
                b.line(curve([(ex + s * 18, ey - 10), (ex + s * 26, ey - 13)], False), lash, 4, 'end')
        if c.get('angry'):
            p = [(ex - 15, ey - 22), (ex + 15, ey - 32)] if side else [(ex - s * 17, ey - 23), (ex + s * 18, ey - 36)]
            b.line(curve([(*p[0], 0), p[1]], False), brow, 7, 'end')
        else:
            p = [(ex - 12, ey - 33, .12), (ex + 14, ey - 32)] if side else [(ex - s * 13, ey - 34, .12 * s), (ex + s * 16, ey - 32)]
            b.line(curve(p, False), brow, 5 if not c.get('lashes') else 3.5)
    if c.get('shades'):
        if side:
            b.shape(smooth([(286, 268), (326, 268), (326, 298), (304, 306), (288, 298)]), (38, 38, 50), 4, glow=.35)
            b.line([(324, 276), (380, 280)], (30, 28, 36), 5, False)
        else:
            for s in (-1, 1):
                b.shape(smooth([(360 + s * 12, 278), (360 + s * 74, 276), (360 + s * 74, 304), (360 + s * 46, 320), (360 + s * 16, 306)]), (38, 38, 50), 4, glow=.35)
            b.line([(346, 284), (374, 284)], (30, 28, 36), 6, False)
    elif c.get('glasses'):
        g = c['glasses']
        t = np.linspace(0, 2 * pi, 30)
        for ex, ey, rx, ry in EYES[view]:
            b.line(np.stack([ex + np.cos(t) * (rx + 7), ey + 2 + np.sin(t) * (ry + 2)], 1), g, 5, False)
        b.line([(328, 290), (378, 290)] if side else [(340, 296), (380, 296)], g, 5, False)
    if c.get('smile') and not side:
        b.dot(360, 342, 21, 11, skin)
        b.line([(345, 338), (352, 344), (363, 345), (375, 338)], (119, 53, 45), 5)
        for x in (291, 429):
            b.dot(x, 321, 12, 5, tone(skin, .94))
    if c.get('beard'):
        k = c['beard']
        if side:
            b.shape(curve([(270, 322, .1), (300, 318, 0), (345, 306, 0), (372, 300, .1), (374, 342, .1), (340, 372, .1), (300, 384, .12), (274, 360, .12)]), k)
        else:
            b.shape(curve([(276, 308, -.1), (312, 332, .1), (360, 326, .1), (408, 332, -.1), (444, 308, .12), (430, 356, .1), (396, 380, .1), (360, 392, .1), (324, 380, .1), (290, 356, .12)]), k)
            b.line(curve([(346, 345, -.15), (374, 345)], False), ink(k), 4)
    if c.get('mustache'):
        k = c['mustache']
        if side:
            b.shape(curve([(264, 318, .15), (292, 314, .2), (312, 332, .1), (284, 332, .1)]), k, 3.6)
        else:
            b.shape(curve([(360, 320, .12), (394, 322, .15), (408, 340, .12), (360, 334, .12), (312, 340, .15), (326, 322, .12)]), k, 3.6)
    return b.a


# ---------------------------------------------------------------- cabelo
def hair(b, pts, color, crown, strands=0, glow=.28, depth=.55):
    """Massa de cabelo: o contorno tem pontas; de cada reentrância nasce um vinco rumo ao topo."""
    p = curve(pts)
    m = b.shape(p, color, 0, .8, glow=glow)
    n = len(pts)
    v = np.array([q[:2] for q in pts], np.float32)
    area = sum(v[i - 1][0] * v[i][1] - v[i][0] * v[i - 1][1] for i in range(n))
    cr = np.array(crown, np.float32)
    shade, light = np.zeros((H, W), np.float32), np.zeros((H, W), np.float32)
    creases = []
    for i in range(n):
        a, q, d = v[i - 1], v[i], v[(i + 1) % n]
        z = (q[0] - a[0]) * (d[1] - q[1]) - (q[1] - a[1]) * (d[0] - q[0])
        if z * area < 0:                      # reentrância
            e = q + (cr - q) * depth * (.75 + .25 * ((i * 7) % 3) / 2)
            creases.append((q, e))
            tip = d
            shade = np.maximum(shade, b.raster(np.array([q, tip, tip + (q - tip) * .35 + (cr - tip) * .3, e])))
            light = np.maximum(light, b.raster(np.array([a + (q - a) * .15, q + (a - q) * .25, e + (a - q) * .18, a + (cr - a) * .62])))
    if strands:                               # mechas da nuca
        y1, xs = p[:, 1].max(), np.linspace(p[:, 0].min(), p[:, 0].max(), strands + 2)[1:-1]
        for i, x in enumerate(xs):
            e = cr + (np.array([x, y1]) - cr) * (.22 + .1 * (i % 2))
            q = cr + (np.array([x, y1]) - cr) * (.86 + .1 * (i % 2))
            side = np.array([(xs[1] - xs[0]) * (.45 if x < cr[0] else -.45), 0])
            shade = np.maximum(shade, .8 * b.raster(np.array([e, q, q + side * .9])))
            light = np.maximum(light, .8 * b.raster(np.array([e, q - side * .2, q - side])))
            creases.append((q, e))
    b.put(gaussian_filter(light, 1.5) * m * .30, tone(color, 1.35))
    b.put(gaussian_filter(shade, 1.5) * m * .34, tone(color, .42))
    for q, e in creases:
        mid = (q + e) / 2 + np.array([(q[1] - e[1]), (e[0] - q[0])]) * (.06 if q[0] < cr[0] else -.06)
        b.line(curve([(*q, 0), (*mid, 0), tuple(e)], False, 6), ink(color, .55), 4, 'end')
    b.put(b.raster(p, 4.2), ink(color))


# contornos: topo (esquerda para a direita) e franja (direita para a esquerda)
TOP = [(256, 292, .05), (250, 226, .09), (276, 166, .08), (318, 136, .05), (362, 128, .05), (406, 138, .08), (446, 170, .09), (470, 228, .05), (464, 292, 0)]
SPIKES = [(256, 292, .05), (228, 276, .08), (246, 246, 0), (216, 222, .08), (248, 204, 0), (232, 164, .08), (272, 168, 0), (272, 124, .08), (312, 144, 0),
          (330, 98, .08), (362, 130, 0), (396, 96, .08), (410, 144, 0), (452, 120, .08), (450, 168, 0), (490, 160, .08), (472, 204, 0), (504, 220, .08), (474, 246, 0), (492, 274, .08), (464, 292, 0)]
MESSY = [(258, 300, .05), (236, 296, .08), (246, 268, 0), (222, 250, .1), (248, 222, .06), (252, 186, .08), (288, 150, .02), (306, 122, .1), (340, 134, 0), (372, 110, .1), (398, 134, .05), (440, 158, .08),
         (466, 200, .06), (474, 224, 0), (500, 252, .08), (474, 268, 0), (486, 296, .08), (462, 300, 0)]
FRINGE = dict(
    short=[(452, 262, 0), (438, 284, .08), (424, 252, 0), (400, 274, .08), (386, 248, 0), (358, 284, .08), (342, 250, 0), (316, 274, .08), (300, 250, 0), (280, 284, .08), (268, 262, 0)],
    neat=[(452, 250, .1), (428, 222, .04), (360, 226, .05), (306, 262, .06), (288, 236, .05), (272, 254, 0)],
    part=[(450, 270, .08), (424, 232, .06), (376, 196, .03), (352, 232, .06), (306, 262, .06), (272, 278, 0)],
    full=[(446, 274, .03), (424, 262, 0), (412, 274, .04), (392, 260, 0), (378, 276, .04), (360, 261, 0), (342, 276, .04), (328, 260, 0), (308, 274, .04), (296, 262, 0), (274, 274, 0)],
    swept=[(452, 268, 0), (436, 282, .1), (414, 246, 0), (388, 272, .1), (366, 238, 0), (330, 290, .12), (322, 246, 0), (290, 278, .1), (270, 258, 0)])
# de costas: contorno inteiro
NAPE = [(464, 296, 0), (454, 326, .08), (436, 312, 0), (418, 340, .08), (403, 320, 0), (383, 346, .08), (364, 323, 0), (342, 346, .08), (322, 320, 0), (302, 340, .08), (285, 312, 0), (266, 326, .08)]
# de perfil (rosto à esquerda)
STOP = [(266, 262, .05), (264, 214, .08), (288, 166, .07), (336, 136, .05), (392, 126, .06), (446, 144, .08), (482, 186, .08), (494, 244, .06)]
SSPIKES = [(266, 262, .05), (246, 218, .08), (274, 208, 0), (262, 160, .08), (304, 160, 0), (312, 108, .08), (350, 136, 0), (384, 92, .08), (406, 130, 0), (454, 108, .08), (454, 152, 0),
           (504, 152, .08), (484, 196, 0), (524, 214, .08), (492, 242, 0)]
SMESSY = [(266, 262, .05), (258, 222, .08), (284, 168, .05), (318, 128, .1), (348, 136, 0), (384, 106, .1), (412, 130, .05), (458, 152, .08), (484, 196, .04)]
SNAPE = [(500, 262, .08), (484, 272, 0), (504, 298, .08), (474, 298, 0), (482, 326, .08), (450, 318, 0), (444, 346, .08), (422, 326, 0), (408, 340, .08), (404, 308, .1), (400, 276, .1), (378, 268, 0)]
SBURN = [(366, 302, .06), (352, 268, 0)]
SFRINGE = dict(
    short=[(334, 284, .08), (324, 252, 0), (306, 268, .08), (296, 246, 0), (276, 274, .08)],
    neat=[(340, 250, .06), (318, 226, .05), (284, 242, .05)],
    part=[(338, 262, .06), (312, 230, .05), (280, 262, .05)],
    full=[(334, 276, .03), (322, 260, 0), (306, 274, .03), (294, 260, 0), (276, 274, .03)],
    swept=[(338, 288, .08), (328, 250, 0), (300, 276, .08), (292, 246, 0), (272, 282, .08)])
CROWN = dict(down=(366, 176), up=(360, 190), left=(392, 176))


# Silhuetas das três vistas em graphics/object_events/pics/people.
# As curvas terminam nas têmporas para encaixar na mesma cabeça animada.
CUTS = {
    'round': (TOP, STOP),
    'quiff': (
        [(256,292,.05),(248,209,.09),(269,170,.06),(327,146,.08),(394,121,.11),(448,151,.09),(471,211,.06),(464,292,0)],
        [(266,262,.06),(246,191,.12),(293,175,.05),(348,128,.09),(422,132,.1),(479,178,.1),(494,244,.07)]),
    'waves': (
        [(256,292,.06),(242,223,.12),(271,178,.06),(308,158,.07),(337,126,.12),(397,124,.1),(444,164,.09),(476,217,.1),(464,292,0)],
        [(266,262,.06),(252,218,.1),(299,167,.05),(316,137,.12),(390,126,.09),(462,157,.1),(494,244,.09)]),
    'bill': (
        [(256,292,.05),(254,247,.05),(225,225,.09),(260,202,.04),(277,166,.1),(318,159,.04),(342,129,.1),(401,130,.08),(446,171,.07),(457,205,.03),(490,222,.1),(465,248,.03),(464,292,0)],
        [(266,262,.06),(247,215,.09),(294,181,.05),(329,137,.1),(394,131,.08),(460,164,.09),(487,209,.05),(510,230,.07),(491,248,.06)]),
    'crest': (
        [(256,292,.06),(245,216,.08),(279,163,.06),(302,136,.06),(327,148,.02),(363,110,.06),(382,136,.02),(422,122,.06),(416,150,.01),(453,160,.05),(473,220,.08),(464,292,0)],
        [(266,262,.06),(264,202,.08),(301,152,.07),(357,116,.05),(362,134,.02),(421,110,.06),(414,137,.02),(476,140,.08),(462,159,0),(498,189,.06),(494,244,.06)]),
}
CLEAN_BACK = [(464,290,.08),(440,320,.07),(382,338,.04),(320,335,.06),(278,318,.05)]
CLEAN_SIDE = [(486,290,.08),(454,321,.05),(414,334,.05),(402,292,.06),(390,267,.04),(378,268,0)]
FRINGE['drape'] = [(446,265,.05),(421,276,.08),(373,222,.04),(353,215,.04),(309,270,.1),(278,267,.05)]
SFRINGE['drape'] = [(339,270,.05),(309,234,.06),(270,269,.08)]
FRINGE['wave'] = [(450,262,.05),(426,244,.04),(387,267,.08),(362,242,.04),(308,281,.11),(282,260,.04)]
SFRINGE['wave'] = [(334,265,.06),(317,243,.04),(274,278,.1)]


def mane(b, c, top, fringe):
    """Cabelo curto nas três vistas."""
    k = c['hair_color']
    cut = c.get('cut')
    T, S = CUTS[cut] if cut else dict(round=(TOP, STOP), spiky=(SPIKES, SSPIKES), messy=(MESSY, SMESSY))[top]
    fringe = c.get('fringe', fringe)
    if b.view == 'down':
        hair(b, T + FRINGE[fringe], k, CROWN['down'])
    elif b.view == 'up':
        hair(b, T[:-1] + (CLEAN_BACK if cut else NAPE), k, CROWN['up'], 3 if cut else 6, depth=.45)
    else:
        hair(b, S + (CLEAN_SIDE if cut else SNAPE) + SBURN + SFRINGE[fringe], k, CROWN['left'])


def long_back(c, view, low=440, wave=0):
    """Cabelo comprido que desce atrás do corpo (frente) ou sobre as costas."""
    k = c['hair_color']
    b = Brush(view)
    if view == 'left':
        w = wave * 12
        hair(b, [(392, 200, .1), (470, 190, .1), (500, 250, .03), (506 + w, 330, .03), (500 + w, low - 40, .05), (486, low, .06), (468, low - 24, 0), (452, low + 4, .06), (436, low - 26, 0), (420, low - 10, .05), (418, 340, .02)], k, (430, 190), depth=.5, glow=.1)
    else:
        w = wave * 14
        L = [(252, 250, -.03), (244 - w, 330, .03), (250 - w, low - 46, .05), (262, low - 6, 0)]
        mid = [(282, low - 28, 0), (302, low + 2, .06), (322, low - 24, 0), (344, low + 8, .06), (360, low - 20, 0), (378, low + 8, .06), (398, low - 24, 0), (418, low + 2, .06), (438, low - 28, 0), (458, low - 6, .05)]
        pts = [(360, 190, .1), (462, 250, .03), (476 + w, 330, .05), (470 + w, low - 46, .05)] + [(x, y, q) for x, y, q in mid[::-1]] + L[::-1]
        hair(b, pts, k, (360, 190), depth=.55, glow=.1)
    return b.a


def tail(b, pts, k, tie, at):
    hair(b, pts, k, pts[0][:2], depth=.6, glow=.15)
    if tie is not None:
        b.dot(*at, 9, 8, tie, 3.5)


def style(c, view):
    """Devolve (camada atrás do corpo, cabelo atrás da cabeça, cabelo da frente)."""
    s, k = c.get('hair', 'short'), c.get('hair_color')
    under, rear, b = None, Brush(view), Brush(view)
    tie = c.get('tie_color') or (222, 72, 66)
    if s == 'bald':
        return None, rear.a, b.a
    if s == 'balding':
        if view == 'left':
            hair(b, [(404, 252, .1), (440, 226, .1), (478, 236, .08), (486, 280, .05), (470, 320, .05), (440, 334, .05), (408, 320, .05), (404, 290, 0)], k, (440, 240))
        elif view == 'up':
            hair(b, [(252, 262, -.14), (468, 262, .08), (462, 318, .08), (420, 344, .05), (360, 348, .05), (300, 344, .08), (258, 318, .08)], k, (360, 250))
        else:
            for p in ([(262, 290, .1), (246, 262, .1), (256, 228, .12), (276, 244, -.1), (274, 278, 0)],):
                hair(b, p, k, (262, 230)), hair(b, mirror(p), k, (458, 230))
        return None, rear.a, b.a
    if s == 'mohawk':
        q = dict(down=[(336, 206, .1), (326, 130, .05), (346, 92, .05), (360, 62, .05), (376, 92, .05), (394, 130, .1), (384, 206, .1)],
                 up=[(334, 290, .05), (326, 130, .05), (346, 92, .05), (360, 62, .05), (376, 92, .05), (394, 130, .05), (386, 290, .1)],
                 left=[(296, 182, .05), (282, 128, .08), (322, 128, 0), (338, 78, .08), (368, 112, 0), (400, 66, .08), (418, 114, 0), (466, 92, .08), (462, 146, 0), (510, 156, .08), (482, 200, 0), (508, 246, .08), (474, 250, -.12), (420, 156, -.1), (360, 150, -.05)])[view]
        hair(b, q, k, dict(down=(360, 190), up=(360, 250), left=(390, 150))[view])
        return None, rear.a, b.a
    top = {'spiky': 'spiky', 'messy': 'messy'}.get(s, 'round')
    fringe = {'neat': 'neat', 'spiky': 'swept', 'messy': 'swept', 'short': 'short', 'bun': 'part', 'long': 'full', 'bob': 'full', 'wavy': 'part', 'loops': 'full', 'buns': 'full', 'sidetail': 'swept'}.get(s, 'short')
    girlish = s in ('pigtails', 'ponytail', 'buns', 'bun', 'loops', 'sidetail', 'long', 'bob', 'wavy')
    if s in ('long', 'wavy', 'bob'):
        low = dict(long=444, wavy=424, bob=386)[s]
        lay = long_back(c, view, low, s == 'wavy')
        if view == 'down':
            under = lay
            # mechas que emolduram o rosto
            p = [(262, 250, .05), (246, 300, .05), (252, 356 if s != 'bob' else 340, .08), (266, 384 if s != 'bob' else 362, .1), (276, 350, .05), (276, 300, .05), (282, 262, 0)]
            hair(b, p, k, (268, 240), glow=0), hair(b, mirror(p), k, (452, 240), glow=0)
            hair(b, TOP + FRINGE[fringe], k, CROWN['down'])
        elif view == 'up':
            g = Brush(view)
            g.add(lay)
            p = curve(TOP[:-1] + [(470, 330, 0), (250, 330, 0)])
            g.shape(p, k, 0, .5, glow=.28)
            full = gaussian_filter(((np.mgrid[:H, :W][0] + OY) < 300).astype(np.float32), 14)[..., None]
            g.a = g.a * full + lay * (1 - full)
            g.put(g.raster(curve(TOP, False), -4.6), ink(k))
            for x in (300, 330, 362, 394, 424):
                g.line(curve([(360 + (x - 360) * .3, 176, 0), (x, 250, 0), (x + (x - 360) * .1, 350)], False), ink(k, .6), 3.4)
            b.a = g.a
        else:
            w = 10 if s == 'wavy' else 0
            f = 0 if s != 'bob' else 20
            hair(b, STOP + [(504 + w, 320, .03), (502 + w, low - 40, .05), (486, low, .06), (468, low - 24, 0), (450, low + 4, .06), (434, low - 26, 0), (420, low - 8, .05), (416, 336, 0),
                            (396, 372 - f, .08), (376, 378 - f, .1), (358, 350 - f, .05), (356, 306, .03), (366, 262, 0)] + SFRINGE[fringe], k, CROWN['left'], 3)
        return under, rear.a, b.a
    if view == 'left' and girlish:
        hair(b, STOP + [(490, 284, .06), (462, 322, .05), (424, 326, .05), (404, 306, .1), (400, 276, .1), (378, 268, 0), (366, 312, .06), (352, 268, 0)] + SFRINGE[fringe], k, CROWN['left'])
    elif view == 'up' and girlish:
        hair(b, TOP[:-1] + [(464, 290, .06), (438, 330, .04), (400, 342, 0), (360, 334, 0), (320, 342, .04), (282, 330, .06)], k, CROWN['up'], 7)
    else:
        mane(b, c, top, fringe)
    if s == 'pigtails':
        L = [(262, 262, .1), (232, 246, .12), (206, 290, .08), (208, 346, .06), (222, 384, .06), (232, 350, 0), (246, 364, .06), (254, 316, .05)]
        if view == 'left':
            tail(b, [(428, 262, .1), (462, 250, .12), (486, 300, .06), (482, 356, .06), (466, 392, .06), (454, 356, 0), (438, 370, .06), (428, 316, .05)], k, tie, (440, 262))
        else:
            t = b if view == 'up' else rear
            tail(t, L, k, tie, (254, 262)), tail(t, mirror(L), k, tie, (466, 262))
    elif s == 'buns':
        if view == 'left':
            tail(b, [(404, 150, .2), (420, 108, .22), (464, 108, .22), (478, 150, .2), (442, 176, .2)], k, tie, (432, 168))
        else:
            L = [(246, 176, .2), (236, 134, .22), (272, 112, .22), (304, 138, .2), (290, 172, .2)]
            t = b if view == 'up' else rear
            tail(t, L, k, None, (0, 0)), tail(t, mirror(L), k, None, (0, 0))
    elif s == 'bun':
        p = dict(down=[(322, 138, .2), (322, 96, .22), (360, 76, .22), (398, 96, .2), (398, 138, .1)], up=[(318, 190, .2), (316, 138, .22), (360, 112, .22), (404, 138, .22), (402, 190, .2), (360, 212, .15)],
                 left=[(430, 140, .2), (446, 100, .22), (494, 104, .22), (506, 148, .22), (478, 176, .2)])[view]
        tail(rear if view == 'down' else b, p, k, None, (0, 0))
    elif s == 'ponytail':
        if view == 'left':
            tail(b, [(478, 196, .1), (516, 186, .12), (544, 236, .08), (538, 306, .06), (520, 346, .08), (512, 306, 0), (498, 322, .08), (500, 250, .05)], k, tie, (486, 206))
        elif view == 'up':
            tail(b, [(336, 210, .15), (384, 210, .12), (400, 290, .06), (388, 372, .06), (368, 404, .05), (358, 372, 0), (340, 388, .06), (322, 300, .1)], k, tie, (360, 212))
        else:
            tail(rear, [(404, 150, .1), (470, 128, .12), (498, 180, .08), (494, 236, .06), (478, 210, 0), (460, 220, .05)], k, None, (0, 0))
    elif s == 'sidetail':
        R = [(446, 160, .1), (486, 128, .12), (524, 150, .08), (534, 206, .05), (512, 190, 0), (506, 222, .06), (484, 190, .05)]
        if view == 'left':
            tail(b, [(424, 138, .1), (456, 98, .12), (498, 106, .08), (520, 156, .05), (494, 146, 0), (490, 178, .06), (460, 160, .05)], k, (90, 150, 230), (436, 146))
        else:
            tail(b if view == 'up' else rear, R if view == 'down' else mirror(R), k, (90, 150, 230), (458, 158) if view == 'down' else (262, 158))
    elif s == 'loops':
        if view == 'left':
            tail(b, [(420, 262, .2), (440, 228, .2), (484, 236, .2), (504, 284, .2), (480, 330, .2), (436, 318, .2)], k, None, (0, 0))
        else:
            L = [(258, 250, .2), (224, 244, .22), (206, 288, .22), (226, 332, .2), (262, 322, .15)]
            t = b if view == 'up' else rear
            tail(t, L, k, None, (0, 0)), tail(t, mirror(L), k, None, (0, 0))
    return under, rear.a, b.a


# ---------------------------------------------------------------- chapéus
def cap_head(c, view, back=False):
    """Cabeça da folha com o boné recolorido."""
    im = hero.heads()[view][0].copy()
    r, g, b, hi, s = classes(im)
    y, x = np.mgrid[:H, :W].astype(np.float32)
    y, x = y + OY, x + OX[view]
    _, dome, brim, badge, *_ = (*c['hat'], None, None)
    limit = dict(down=272, up=296, left=266)[view]
    eye = np.zeros((H, W), bool)
    for ex, ey, rx, ry in EYES.get(view, ()):
        eye |= ((x - ex) / (rx + 2)) ** 2 + ((y - ey) / (ry + 2)) ** 2 < 1
    k = np.where(y < 236, 1.25, 1.75)
    red = (r > g * k) & (r > b * k) & (hi > 80) & (y < limit)
    white = (s < .2) & (hi > 120) & (y < limit + 4) & ~eye
    if view == 'down':
        disc = ((x - 359) / 54) ** 2 + ((y - 226) / 56) ** 2 < 1
        bill = y > 222 + 12 * ((x - 360) / 100) ** 2
        mark = disc & ~bill
    elif view == 'left':
        bill = (y > 207 + (x - 262) * .33 - (x < 262) * (x - 262) * .6) & (x < 348) & white
        mark = (x < 300) & (y > 160) & (y < 226) & ~bill & (white | red) & (x > 258)
    else:
        bill = mark = np.zeros((H, W), bool)
    if badge is None and mark.any():
        hole = (cv2.dilate(mark.astype(np.uint8), np.ones((15, 15), np.uint8)) > 0) & ~bill & (im[..., 3] > 240)
        v = (216 - 26 * ((y - 190) / 60)) if view == 'down' else 208
        im[hole] = np.dstack([np.broadcast_to(v, x.shape), np.broadcast_to(v * .35, x.shape), np.broadcast_to(v * .31, x.shape), np.full(x.shape, 255)])[hole]
        red, white = red | hole, white & ~hole
    brown = (r > g * 1.12) & (g > b) & (hi < 158) & (hi > 40) & (s > .25) & ~eye & ~red & (y > 232)
    skin = (r > g) & (g > b) & (hi >= 158) & (s < .55) & (y > 250)
    parts = [(red, dome, 108, .95), (white & bill, brim or dome, 212, 1), (brown, c.get('hair_color', (90, 60, 40)), 84, .9)]
    if badge is not None:
        parts.append((mark & white, badge, 232, 1))
    if c.get('skin'):
        parts.append((skin, c['skin'], 212, 1))
    b2 = Brush(view)
    im = mix(im, parts)
    im[..., :3] *= im[..., 3:] / 255
    b2.a = im
    if c.get('lashes') and view != 'up':
        for i, (ex, ey, rx, ry) in enumerate(EYES[view]):
            q = -1 if i == 0 and view == 'down' else 1
            b2.line(curve([(ex - q * 12, ey - 21, .16 * q), (ex + q * 17, ey - 17), (ex + q * 25, ey - 23)], False), (44, 26, 30), 6, 'end')
            b2.line(curve([(ex + q * 18, ey - 10), (ex + q * 26, ey - 13)], False), (44, 26, 30), 4, 'end')
    if c.get('mustache') and view != 'up':
        k = c['mustache']
        b2.shape(curve([(360, 320, .12), (394, 322, .15), (408, 340, .12), (360, 334, .12), (312, 340, .15), (326, 322, .12)] if view == 'down' else [(264, 318, .15), (292, 314, .2), (312, 332, .1), (284, 332, .1)]), k, 3.6)
    return b2.a


DOME = [(254, 250, .04), (250, 206, .09), (276, 154, .08), (318, 124, .05), (360, 116, .05), (402, 124, .08), (444, 154, .09), (470, 206, .04), (466, 250, .06)]
SDOME = [(262, 246, .04), (260, 204, .09), (286, 152, .07), (336, 122, .05), (392, 114, .06), (448, 132, .08), (484, 176, .08), (494, 244, .03)]


def hat(c, view, b):
    kind, a, *rest = c['hat']
    two = rest[0] if rest else a
    side = view == 'left'
    dome = SDOME if side else DOME
    if kind == 'brendan':
        b.shape(curve(dome + ([(389,241,.04)] if side else [(360,249,.04)])), a, 4.2)
        if view != 'up':
            x = 271 if side else 360
            b.dot(x, 232, 16, 12, (213, 68, 55), 3)
    elif kind == 'band':
        if side:
            b.shape(curve([(264, 226, .03), (380, 222, .03), (492, 216, 0), (494, 240, -.03), (380, 246, -.03), (264, 250, 0)]), a, 4)
            b.shape(curve([(486, 222, .1), (524, 236, .05), (540, 268, 0), (518, 262, 0), (490, 242, 0)]), a, 4)
        else:
            b.shape(curve([(250, 222, -.05), (470, 222, 0), (469, 248, .05), (252, 248, 0)]), a, 4)
            if view == 'up':
                for s in (-1, 1):
                    b.shape(curve([(360, 244, 0), (360 + s * 16, 240, .05), (360 + s * 40, 296, 0), (360 + s * 20, 300, 0)]), a, 4)
                b.dot(360, 242, 12, 11, a, 4)
    elif kind == 'bandana':
        p = dome + ([(380, 252, .03)] if side else [(360, 262 if view == 'down' else 276, .06)])
        b.shape(curve(p), a, 4.2, glow=.3)
        if view != 'down':
            x = 490 if side else 360
            for s in ((1, .4) if side else (-1, 1)):
                b.shape(curve([(x, 240, 0), (x + s * 34, 262, .1), (x + s * 26, 292, 0), (x + s * 6, 268, 0)]), a, 4)
    elif kind == 'swim':
        b.shape(curve(dome + ([(380, 250, .03)] if side else [(360, 262, .06)])), a, 4.2, glow=.35)
        if side:
            b.shape(curve([(264, 222, 0), (490, 216, 0), (492, 228, 0), (264, 236, 0)]), tone(two, .7), 0)
            b.dot(280, 226, 15, 15, two, 4.5)
        else:
            b.shape(curve([(252, 218, -.03), (468, 218, 0), (468, 232, .03), (252, 232, 0)]), tone(two, .7), 0)
            if view == 'down':
                b.dot(328, 226, 24, 16, two, 4.5), b.dot(392, 226, 24, 16, two, 4.5)
    elif kind == 'round':
        wide = 1 if (len(rest) < 2 or rest[1] > 7.7) else .9
        p = [(276, 232, .03), (280, 170, .1), (310, 126, .08), (360, 112, .08), (410, 126, .1), (440, 170, .03), (444, 232, .04)]
        if side:
            p = [(x + 16, y, *q) for x, y, *q in p]
        cx = 376 if side else 360
        b.shape(smooth([(cx - 148 * wide, 246), (cx - 110 * wide, 226), (cx, 218), (cx + 110 * wide, 226), (cx + 148 * wide, 246), (cx + 100 * wide, 264), (cx, 270), (cx - 100 * wide, 264)]), a, 4.2)
        b.shape(curve(p), a, 4.2, glow=.25)
        q = curve([(cx - 85, 206, -.07), (cx + 85, 206, 0), (cx + 85, 236, .07), (cx - 85, 236, 0)])
        b.shape(q, two, 3.6)
    elif kind == 'sailor':
        cx = 378 if side else 360
        b.shape(curve([(cx - 108, 214, .1), (cx - 120, 168, .1), (cx - 66, 136, .05), (cx, 129, .05), (cx + 66, 136, .1), (cx + 120, 168, .1), (cx + 108, 214, .03)]), a, 4.2, glow=.2)
        b.shape(curve([(cx - 112, 204, -.05), (cx + 112, 204, 0), (cx + 112, 240, .06), (cx - 112, 240, 0)]), two, 4)
    elif kind == 'chef':
        cx = 378 if side else 360
        for x, y, r in ((-66, 138, 48), (66, 138, 48), (0, 118, 60)):
            b.dot(cx + x, y, r, r * .86, a, 4.2)
        b.shape(curve([(cx - 104, 128, 0), (cx + 104, 128, 0), (cx + 104, 190, 0), (cx - 104, 190, 0)]), a, 0, .3)
        b.shape(curve([(cx - 108, 176, -.05), (cx + 108, 176, 0), (cx + 110, 244, .06), (cx - 110, 244, 0)]), tone(a, .97), 4.2)
    elif kind == 'police':
        gold = rest[1] if len(rest) > 1 else (246, 200, 64)
        cx = 382 if side else 360
        if view != 'up':
            b.shape(curve([(268, 236, .02), (376, 240, .1), (330, 262, .05), (244, 272, .12)] if side else [(262, 236, -.05), (458, 236, .1), (440, 268, .08), (280, 268, .1)]), two, 4.2, glow=.3)
        b.shape(curve([(cx - 108, 196, .05), (cx - 138, 150, .12), (cx - 60, 118, .05), (cx, 110, .05), (cx + 60, 118, .12), (cx + 138, 150, .05), (cx + 108, 196, .03)]), a, 4.2, glow=.2)
        b.shape(curve([(cx - 108, 192, -.05), (cx + 108, 192, 0), (cx + 110, 240, .06), (cx - 110, 240, 0)]), tone(a, .78), 4.2)
        if view != 'up':
            b.dot(282 if side else 360, 190, 15, 17, gold, 4)
    elif kind == 'nurse':
        cx = 372 if side else 360
        b.shape(curve([(cx - 62, 186, .05), (cx - 74, 134, .08), (cx, 120, .08), (cx + 74, 134, .05), (cx + 62, 186, .06)]), a, 4.2)
        if view == 'down':
            b.shape(curve([(354, 136, 0), (366, 136, 0), (366, 172, 0), (354, 172, 0)]), two, 0), b.shape(curve([(342, 148, 0), (378, 148, 0), (378, 160, 0), (342, 160, 0)]), two, 0)
    elif kind == 'bow':
        cx, y = (420, 142) if side else (360, 138)
        for s in (-1, 1):
            b.shape(curve([(cx, y, .1), (cx + s * 44, y - 28, .1), (cx + s * 48, y + 16, .1)]), a, 4.2)
        b.dot(cx, y, 11, 12, a, 4)
    elif kind == 'backcap':
        b.shape(curve(dome + ([(380, 250, .03)] if side else [(360, 262, .06)])), a, 4.2, glow=.3)
        b.dot(392 if side else 360, 116, 15, 8, a, 4)
        if side:
            b.shape(curve([(478, 226, .1), (540, 246, .15), (536, 262, .05), (488, 254, 0)]), two, 4.2)
            b.line(curve([(392, 118, .06), (382, 246)], False), ink(a, .6), 3.4, False)
        else:
            for s in (-1, 1):
                b.line(curve([(360 + s * 14, 120, .12 * s), (360 + s * 70, 244)], False), ink(a, .6), 3.4, False)
            if view == 'up':
                b.shape(curve([(276, 244, -.05), (444, 244, .12), (426, 282, .06), (294, 282, .12)]), two, 4.2)


# ---------------------------------------------------------------- roupa
def scarf(b, view, k, tails=False):
    """Lenço no pescoço, com as pontas ao vento."""
    side = view == 'left'
    if side and tails:                 # pontas ao vento
        b.shape(curve([(390, 352, .08), (440, 336, -.08), (488, 342, 0), (474, 360, 0), (484, 374, .08), (436, 366, -.08), (392, 368, 0)]), k, 4)
        b.shape(curve([(388, 362, .06), (428, 380, -.1), (468, 392, 0), (452, 404, 0), (454, 420, .1), (412, 404, -.05), (384, 374, 0)]), k, 4)
    elif view == 'up' and tails:
        b.shape(curve([(352, 360, -.05), (322, 420, 0), (340, 418, 0), (352, 432, -.05), (372, 364, 0)]), k, 4)
        b.shape(curve([(350, 364, -.05), (376, 444, 0), (386, 430, 0), (402, 432, -.05), (372, 360, 0)]), k, 4)
    b.shape(curve([(302, 344, -.1), (400, 344, .1), (396, 368, .1), (306, 368, .1)] if side else [(302, 342, -.12), (418, 342, .1), (408, 372, .12), (312, 372, .1)]), k, 4)


def torso(c, view, b):
    """Tronco de y=345 a y=466, da largura do colete da folha."""
    top, skin = c['top'], c.get('skin', SKIN)
    coat, inner = c.get('coat'), c.get('inner')
    side, front = view == 'left', view == 'down'
    belly = c.get('belly', 0)
    if side:
        p = curve([(306, 346, 0), (396, 346, .05), (404, 400, .03), (402, 462, .03), (300 - belly * 10, 462, .08), (298 - belly * 14, 420, .05)])
        b.shape(curve([(318, 326, 0), (378, 326, 0), (384, 356, 0), (316, 356, 0)]), tone(skin, .88), 3.6)
    else:
        p = curve([(292, 348, .05), (428, 348, .05), (437, 400, .02), (439 + belly * 5, 440, .03), (436, 462, .04), (284, 462, .03), (281 - belly * 5, 440, .02), (283, 400, .05)])
        b.shape(curve([(330, 336, 0), (390, 336, 0), (394, 360, 0), (326, 360, 0)]), tone(skin, .86), 3.6)
    body = coat or top
    b.shape(p, body, 4.2)
    clip = b.raster(p)
    d = ink(body, .5)
    if belly and front and top != skin:
        b.line(curve([(300, 444, -.1), (420, 444)], False), d, 3)
    if inner is not None or coat:          # aberto: mostra a camisa
        k = inner or top
        q = [(330, 346, 0), (390, 346, 0), (380, 400, 0), (388, 464, 0), (332, 464, 0), (340, 400, 0)] if front else [(296, 346, 0), (322, 346, 0), (316, 400, 0), (318, 464, 0), (284, 464, 0), (284, 400, 0)] if side else None
        if q:
            b.shape(curve(q), k, 3.6, .5, clip=clip, pen=d)
            w = tone(body, .9)
            for s in (-1, 1) if front else (1,):
                x = 360 if front else 290
                b.shape(curve([(x + s * 30, 346, 0), (x + s * 48, 350, 0), (x + s * 46, 384, 0), (x + s * 20, 402, 0)]), w, 3.4, .4, clip=clip, pen=d)
    if c.get('yoke'):                      # ombros de outra cor
        b.shape(curve([(270, 340, 0), (450, 340, 0), (450, 388, .03), (270, 388, 0)]), c['yoke'], 3.4, .5, clip=clip, pen=d)
    if c.get('stripe'):
        b.shape(curve([(270, 408, -.03), (450, 408, 0), (450, 426, .03), (270, 426, 0)]), c['stripe'], 3, .6, clip=clip)
    if top == skin:                        # sem camisa
        if front:
            b.line(curve([(308, 394, -.14), (352, 396)], False), tone(skin, .72), 3), b.line(curve([(368, 396, -.14), (412, 394)], False), tone(skin, .72), 3)
            b.line([(360, 436), (360, 441)], tone(skin, .6), 4, False)
        elif not side:
            b.line([(360, 372), (360, 440)], tone(skin, .76), 3)
    elif not coat and inner is None and not side and not c.get('apron'):
        b.line(curve([(302, 430, .1), (316, 446)], False), d, 2.6), b.line(curve([(418, 430, -.1), (404, 446)], False), d, 2.6)
    if c.get('apron'):
        k = c['apron']
        if front:
            b.shape(curve([(322, 372, .04), (398, 372, 0), (404, 420, 0), (414, 466, 0), (306, 466, 0), (316, 420, 0)]), k, 3.6, .5, clip=clip, pen=ink(k, .6))
            b.line([(322, 374), (312, 346)], ink(k, .7), 4, False), b.line([(398, 374), (408, 346)], ink(k, .7), 4, False)
        elif view == 'up':
            b.shape(curve([(280, 436, 0), (440, 436, 0), (440, 450, 0), (280, 450, 0)]), k, 3, .3, clip=clip)
            for s in (-1, 1):
                b.shape(curve([(360, 442, .1), (360 + s * 28, 428, .1), (360 + s * 28, 458, .1)]), k, 3.4, .4)
        else:
            b.shape(curve([(290, 376, 0), (316, 376, 0), (330, 420, 0), (334, 464, 0), (284, 464, 0)]), k, 3.6, .4, clip=clip, pen=ink(k, .6))
    if c.get('logo') and front:
        b.line(curve([(346, 434, 0), (346, 388, 0), (370, 388, .35), (370, 410, 0), (348, 411, 0), (374, 434)], False), (224, 58, 58), 8, False)
    if c.get('belt'):
        b.shape(curve([(270, 442, -.02), (450, 442, 0), (450, 462, .02), (270, 462, 0)]), c['belt'], 3.4, .6, clip=clip)
        if front and sum(c['belt']) < 400:
            b.shape(curve([(348, 441, 0), (372, 441, 0), (372, 463, 0), (348, 463, 0)]), (226, 190, 90), 3, .3)
    if front and c.get('pocket'):
        edge = ink(body, .62)
        b.line([(392,395),(421,395),(420,417),(405,424),(392,417),(392,395)],edge,3)
        b.line([(393,399),(420,399)],tone(body,1.15),4)
        b.dot(405,409,3,3,(255,213,115))
    if c.get('zip') and front:
        b.shape(curve([(351, 356, 0), (369, 356, 0), (369, 462, 0), (351, 462, 0)]), c['zip'], 3, .3)
    if c.get('tie') and not view == 'up':
        k = c['tie']
        x = 360 if front else 302
        b.shape(curve([(x - 9, 358, 0), (x + 9, 358, 0), (x + 6, 372, 0), (x + 12, 424, 0), (x, 440, 0), (x - 12, 424, 0), (x - 6, 372, 0)]), k, 3.4, .6, clip=clip)
    if c.get('collar'):
        k = c['collar']
        if front:
            for s in (-1, 1):
                b.shape(curve([(360, 366, 0), (360 + s * 42, 344, .05), (360 + s * 56, 362, 0), (360 + s * 26, 392, 0)]), k, 3.6, .5)
        elif view == 'up':
            b.shape(curve([(306, 346, 0), (414, 346, 0), (414, 386, .04), (306, 386, 0)]), k, 3.6, .5)
        else:
            b.shape(curve([(306, 344, 0), (398, 344, 0), (400, 376, 0), (340, 372, 0), (306, 388, 0)]), k, 3.6, .5)
    if c.get('scarf'):
        scarf(b, view, c['scarf'])
    if c.get('bow') and view != 'up':
        x = 360 if front else 304
        for s in (-1, 1):
            b.shape(curve([(x, 372, .08), (x + s * (28 if front else 18), 356, .1), (x + s * (28 if front else 18), 390, .08)]), c['bow'], 3.6)
        b.dot(x, 372, 8, 8, c['bow'], 3)
    if c.get('pack'):
        k = c['pack']
        if front:
            for s in (-1, 1):
                b.shape(curve([(360 + s * 52, 346, .1), (360 + s * 72, 348, .04), (360 + s * 74, 430, 0), (360 + s * 60, 420, -.06)]), k, 3.6, .6)
        elif side:
            b.shape(curve([(396, 352, .12), (444, 362, .1), (462, 420, .1), (444, 456, .05), (398, 458, 0)]), k, 4.2, glow=.2)
            b.shape(curve([(420, 404, .05), (456, 406, .08), (452, 444, .05), (420, 446, 0)]), tone(k, 1.1), 3.6)
        else:
            b.shape(curve([(302, 360, .12), (418, 360, .08), (430, 440, .08), (400, 466, 0), (320, 466, .08), (290, 440, .08)]), k, 4.2, glow=.2)
            b.shape(curve([(310, 364, 0), (410, 364, .05), (402, 404, .05), (318, 404, .05)]), tone(k, 1.12), 3.6)
            b.shape(curve([(320, 420, 0), (400, 420, .05), (396, 454, 0), (324, 454, .05)]), tone(k, .94), 3.6)
    if c.get('bag'):
        k = c['bag']
        if side:
            b.line([(312, 350), (392, 442)], tone(k, .8), 8, False)
        else:
            s = 1 if front else -1
            b.line([(360 - s * 58, 348), (360 + s * 68, 446)], ink(k), 13, False), b.line([(360 - s * 58, 348), (360 + s * 68, 446)], tone(k, .9), 8, False)
            b.shape(curve([(360 + s * 46, 432, 0), (360 + s * 92, 432, 0), (360 + s * 90, 480, 0), (360 + s * 50, 480, 0)]), k, 4.2)
    if c.get('camera') and view != 'up':
        x = 360 if front else 292
        b.shape(curve([(x - 30, 384, 0), (x + 30, 384, 0), (x + 30, 424, 0), (x - 30, 424, 0)]), (62, 62, 76), 4.2, glow=.3)
        b.dot(x - (0 if front else 16), 404, 14, 14, (110, 170, 220), 4)
    if c.get('gba') and view != 'up':
        x = 360 if front else 292
        b.shape(curve([(x - 30, 412, .05), (x + 30, 412, .1), (x + 28, 440, .03), (x - 28, 440, .1)]), (120, 100, 200), 4.2)
        b.shape(curve([(x - 13, 416, 0), (x + 13, 416, 0), (x + 13, 434, 0), (x - 13, 434, 0)]), (190, 226, 200), 2.6, .3)


def skirt(c, view):
    """Saia, túnica, barra do jaleco ou capa: fica sobre as pernas."""
    b = Brush(view)
    side, front = view == 'left', view == 'down'
    k = None
    if c.get('robe'):
        k, low, out = c['robe'], 540, 24
    elif c.get('skirt') and c.get('skirt_len'):
        k, low, out = c['skirt'], 452 + c['skirt_len'] * 15, 12 + c['skirt_len'] * 4
    elif c.get('coat'):
        k, low, out = c['coat'], 506, 10
    if k is None:
        return None
    if side:
        p = [(298, 446, 0), (402, 446, -.03), (408 + out * .7, low, .06), (292 - out * .7, low, -.03)]
        cx, hw = 350, 58 + out * .7
    else:
        p = [(284, 446, 0), (436, 446, -.03), (440 + out, low, .05), (280 - out, low, -.03)]
        cx, hw = 360, 80 + out
    if c.get('coat') and not c.get('robe'):
        if front:
            b.shape(curve([(283, 446, 0), (334, 446, 0), (326, low, .05), (274, low - 6, 0)]), k), b.shape(curve([(386, 446, 0), (437, 446, 0), (446, low - 6, .05), (394, low, 0)]), k)
        elif side:
            b.shape(curve([(322, 446, 0), (403, 446, 0), (414, low, .05), (318, low, 0)]), k)
        else:
            b.shape(curve(p), k), b.line([(360, 466), (360, low)], ink(k, .6), 3.6, False)
        return b.a
    b.shape(curve(p), k, 4.2)
    for t in (-.55, -.18, .2, .58):
        b.line(curve([(cx + t * hw * .72, 462, 0), (cx + t * hw, low - 4)], False), ink(k, .62), 3.4)
    if c.get('apron') and view != 'up':
        x = cx if front else cx - 32
        w = 50 if front else 26
        b.shape(curve([(x - w + 4, 446, 0), (x + w - 4, 446, 0), (x + w + 4, low - 14, .08), (x - w - 4, low - 14, 0)]), c['apron'], 3.6, .5, pen=ink(c['apron'], .6))
    return b.a


def cape(c, view):
    b = Brush(view)
    k = c['cape']
    if view == 'left':
        b.shape(curve([(372, 346, .05), (412, 352, .03), (452, 440, .03), (462, 524, .06), (384, 520, 0), (388, 430, 0)]), k)
    else:
        b.shape(curve([(296, 346, 0), (424, 346, .02), (462, 440, .02), (474, 526, .06), (246, 526, .02), (258, 440, .02)]), k)
        if view == 'up':
            for x in (306, 342, 378, 414):
                b.line(curve([(360 + (x - 360) * .7, 380, 0), (x + (x - 360) * .5, 518)], False), ink(k, .6), 3.6)
    return b.a


# ---------------------------------------------------------------- montagem
def head(c, view):
    """Camada atrás do corpo e cabeça pronta."""
    h = c.get('hat')
    under = None
    b = Brush(view)
    if h and h[0] == 'cap':
        k = c.get('hair')
        if k == 'long':
            lay = long_back(c, view, 444)
            if view == 'down':
                under = lay
            else:
                b.add(lay)
        if k == 'pigtails':
            L = [(252, 282, .1), (226, 272, .12), (204, 310, .08), (208, 356, .06), (222, 390, .06), (232, 356, 0), (246, 370, .06), (254, 330, .05)]
            if view != 'left':
                tail(b, L, c['hair_color'], c.get('tie_color'), (250, 284)), tail(b, mirror(L), c['hair_color'], c.get('tie_color'), (470, 284))
        b.add(cap_head(c, view))
        if k == 'long' and view == 'up':
            b.a = np.where(((np.mgrid[:H, :W][0] + OY) > 292)[..., None], lay, b.a)
        if k == 'pigtails' and view == 'left':
            tail(b, [(436, 282, .1), (470, 272, .12), (494, 316, .06), (488, 366, .06), (472, 398, .06), (460, 364, 0), (444, 378, .06), (436, 330, .05)], c['hair_color'], c.get('tie_color'), (448, 282))
        return under, b.a
    under, rear, front = style(c, view)
    b.add(rear)
    if view == 'up':
        s = smooth([(262, 300), (258, 240), (278, 178), (322, 142), (360, 135), (398, 142), (442, 178), (462, 240), (458, 300), (430, 340), (360, 352), (290, 340)])
        b.shape(s, c.get('skin', SKIN), 4.2, .6, pen=(104, 52, 36))
    else:
        b.add(face(view, c))
    if h and h[0] in ('round', 'sailor', 'chef', 'police'):
        b.a = b.a * np.clip((np.mgrid[:H, :W][0] + OY - 226) / 6, 0, 1)[..., None]
    if h and h[0] in ('round', 'swim', 'sailor', 'chef', 'police', 'backcap', 'bandana') and c.get('hair') != 'bald':
        # o chapéu achata o topo do cabelo
        y = np.mgrid[:H, :W][0] + OY
        front = front * np.clip((y - 222) / 6, 0, 1)[..., None]
    b.add(front)
    if h:
        hat(c, view, b)
    return under, b.a


def shear(im, k, y0=446):
    """Balança a barra da saia."""
    M = np.array([[1, k, -k * (y0 - OY)], [0, 1, 0]], np.float32)
    return cv2.warpAffine(im, M, (W, H), flags=cv2.INTER_LINEAR)


class Walker:
    """Um personagem numa vista, com a mesma animação do principal."""
    def __init__(self, c, view):
        self.c, self.view = c, view
        self.p = p = hero.Side() if view == 'left' else hero.Front(view)
        p.leg = tuple(tint_leg(l, c, view) for l in p.leg)
        if view == 'left':
            p.upper, p.fore, p.fist = tint_arm(p.upper, c, 'upper'), tint_arm(p.fore, c, 'fore'), tint_arm(p.fist, c, 'fist')
        else:
            p.arm = tuple(tint_arm(a, c) for a in p.arm)
        under, self.head = head(c, view)
        if c.get('cape') and view != 'up':
            under = over(under, cape(c, view))
        # Anchor at the chin. Keep the silhouette of children, narrow adult heads.
        child = c.get('scale',1) <= .92
        self.shape = (.99,1) if child else (.93,.965)
        self.head = warp(self.head,200,306,sx=self.shape[0],sy=self.shape[1])
        self.under = None if under is None else warp(under,200,306,sx=self.shape[0],sy=self.shape[1])
        b = Brush(view)
        torso(c, view, b)
        self.torso = b.a
        if c.get('cape') and view == 'up':
            self.torso = over(self.torso, cape(c, view))
        self.skirt = skirt(c, view)
        b = Brush(view)
        pants = c.get('skirt') or c.get('pants') or (90, 90, 110)
        if view == 'left':
            b.shape(curve([(304, 444, 0), (402, 444, 0), (402, 474, 0), (306, 474, 0)]), pants, 0, .5)
        else:
            b.shape(curve([(284, 444, 0), (436, 444, 0), (436, 476, 0), (366, 486, 0), (354, 486, 0), (284, 476, 0)]), pants, 0, .5)
        self.hips = b.a
        self.wide = c.get('wide', 1)
        self.short = .55 if c.get('robe') else .8 if c.get('skirt_len', 0) > 3.3 else 1

    def draw(self, f=0, bob=0, arm=None, bow=0, sit=False):
        p, view = self.p, self.view
        g = f * self.short
        b = lambda im: warp(im, dy=bob)
        sk = None if self.skirt is None else shear(warp(self.skirt, dy=bob * .6), -.07 * f if view == 'left' else 0)
        behind = None if self.under is None else shear(b(self.under), -.03 * f, 300)
        if view == 'left':
            A, B = 33, 30
            bend = lambda q: 26 * max(0, q) + 6
            if sit:
                near, far = warp(p.limb(36), *p.at[0], turn=38, dy=bob - 6), None
                na, fa = p.reach(34, 34), None
            else:
                near, far = p.limb(A * g), dark(p.limb(-A * g))
                na, fa = p.reach(-B * g, bend(-g)), b(dark(p.reach(B * g, bend(g)), .86))
            body = over(fa, behind, far, near, b(self.hips), sk, b(self.torso))
            top = b(na)
            cx = 352 - OX[view]
        else:
            l, la, lg = p.side(g, False)
            r, ra, rg = p.side(-g, False)
            r, ra = flip(r), flip(ra)
            first, last = ((l, r) if (g < 0) == (view == 'down') else (r, l))
            if sit:
                first, last = (warp(q, 200, 500, sy=.72) for q in (l, r))
            hold = [(a, q) for a, q in ((la, lg), (ra, rg))]
            ahead = [b(a) for a, q in hold if view == 'down' and q >= .42]
            rest = [b(a) for a, q in hold if not (view == 'down' and q >= .42)]
            if arm:
                rest, ahead = [flip(b(move(p.arm[0], *PIVOT, turn=arm))) if view == 'up' else rest[1]], [b(move(p.arm[0], *PIVOT, turn=arm))]
            body = over(behind, first, last, b(self.hips), sk, *rest, b(self.torso), *ahead)
            top = None
            cx = 200
        if self.wide != 1:
            body = warp(body, cx, 500, sx=self.wide)
            top = None if top is None else warp(top, cx, 500, sx=self.wide)
        if bow:
            body = warp(body, 200, 500, sy=.97)
        if not hasattr(self, "shape"):
            return over(body, warp(self.head, 200, 300, dy=bob + bow*22, sy=1-bow*.05), top)
        # Lengthen the torso and legs about the foot contact line.
        stretch = 1.035 if self.shape[0] < .98 else 1
        layers = over(body, warp(self.head, 200, 300, dx=f*3, dy=bob + bow*22, sy=1-bow*.05), top)
        return warp(layers,200,500,sx=.96,sy=stretch)

    # ---------------------------------------------------------- poses especiais
    def parts(self, lean=0, bob=0):
        """Tronco, cabeça e quadril inclinados em torno do quadril."""
        hx, hy = (356 - OX[self.view], 463 - OY)
        t = lambda im: None if im is None else warp(im, hx, hy, turn=-lean, dy=bob)
        return t, t(self.hips), t(self.torso), warp(self.head, hx, hy, turn=-lean * .3, dx=-lean * 1.6, dy=bob + abs(lean) * .3), t(self.under), t(self.skirt)

    def ride(self, phase=None, arm=None, color=(222, 62, 54), item=None):
        p, view, up = self.p, self.view, -34
        a = 2 * pi * (phase or 0)
        b = Brush(view)
        if view == 'left':
            t, hips, body, top, under, sk = self.parts(10, up)
            for x in (262, 442):
                wheel(b, x, 492, 58, 58, a)
            for q in (((262, 492), (286, 398)), ((280, 424), (352, 498)), ((352, 498), (392, 428)), ((284, 414), (384, 434)), ((352, 498), (442, 492)), ((388, 434), (442, 492))):
                b.line(q, ink(color), 15, False)
                b.line(q, color, 9, False)
            b.line([(284, 404), (262, 392)], (52, 50, 60), 13, False)
            b.shape(curve([(362, 420, .15), (424, 416, .1), (428, 432, .1), (366, 434, .1)]), (56, 54, 64), 4)
            legs = []
            hx, hy = p.at[0][0] + 16, p.at[0][1] + up
            for s in (0, pi):
                q = a + s
                fx, fy = 352 - OX[view] - cos(q) * 20, 528 - OY + sin(q) * 20
                dx, dy = fx - hx, fy - hy
                legs.append(move(p.leg[0], *p.at[0], turn=-np.degrees(np.arctan2(dx, dy)) * .9, sy=np.hypot(dx, dy) / 92, dx=16, dy=up))
            arms = t(p.reach(66, 6))
            return over(under, dark(t(p.reach(58, 6)), .86), dark(legs[1]), b.a, hips, legs[0], sk, body, top, arms)
        t, hips, body, top, under, sk = self.parts(0, up)
        k = sin(a) * .13 if phase is not None else .06
        l = move(p.leg[0], 160, 395, sy=.78 + k, dy=up, dx=6)
        r = flip(move(p.leg[0], 160, 395, sy=.78 - k, dy=up, dx=6))
        wheel(b, 360, 494, 15, 58, a, False)
        if view == 'down':
            b.line([(360, 490), (360, 418)], ink(color), 19, False), b.line([(360, 490), (360, 418)], color, 12, False)
            b.line([(296, 418), (424, 418)], (40, 38, 46), 14, False), b.line([(312, 418), (408, 418)], (190, 196, 208), 7, False)
            la = move(p.arm[1], dy=up, dx=12)
            ra = flip(la)
            if arm:
                la = move(p.arm[0], *PIVOT, turn=arm, dy=up)
            return over(under, l, r, hips, sk, body, b.a, ra, la, top) if not arm else over(under, l, r, hips, sk, body, b.a, ra, top, la)
        b.shape(curve([(330, 436, .1), (390, 436, .1), (380, 452, .05), (340, 452, .1)]), (56, 54, 64), 4)
        la = move(p.arm[0], dy=up, dx=8)
        return over(la, flip(la), l, r, b.a, hips, sk, under, body, top)

    def hold(self, kind, bike=False):
        """Mostra o que tem na mão: ball, device; com 'up' o braço vai para o alto."""
        p = self.p
        what, high = kind
        dy = -34 if bike else 0
        base = self.ride(arm=None) if bike else None
        b = Brush('down')
        x, y = (498, 306 + dy) if high else (404, 412 + dy)
        if what == 'ball':
            ball(b, x, y)
        elif what == 'device':
            b.shape(curve([(x - 24, y - 17, 0), (x + 24, y - 17, .03), (x + 24, y + 17, 0), (x - 24, y + 17, .03)]), (236, 238, 246), 4.2)
            b.shape(curve([(x - 15, y - 10, 0), (x + 15, y - 10, 0), (x + 15, y + 4, 0), (x - 15, y + 4, 0)]), (82, 160, 222), 2.6, .3)
        q = flip(move(p.arm[0], *PIVOT, turn=114, dy=dy)) if high else flip(move(p.arm[1], dy=dy - 8, dx=24))
        if what == 'bag':
            q = flip(move(p.arm[1], dy=dy, dx=6))
            b = Brush('down')
        if bike:
            return over(base, q, b.a) if not high else over(self.ride_one(), q, b.a)
        t, hips, body, top, under, sk = self.parts()
        l = move(p.leg[0])
        la = move(p.arm[0] if what == 'bag' else p.arm[1], dy=0, dx=0)
        return over(under, l, flip(l), hips, sk, body, la, top, q, b.a) if high else over(under, l, flip(l), hips, sk, body, la, q, b.a, top)

    def ride_one(self):
        """De bicicleta com uma mão só no guidão (a outra está erguida)."""
        keep = self.p.arm
        none = np.zeros_like(keep[0])
        full = self.ride()
        self.p.arm = (none, none, none)
        bare = self.ride()
        self.p.arm = keep
        m = np.mgrid[:H, :W][1] < 200
        return np.where(m[..., None], full, bare)

    def fish(self, lift):
        p = self.p
        t, hips, body, top, under, sk = self.parts(6 if self.view == 'left' else 0)
        if self.view == 'left':
            legs = over(dark(p.limb(-20)), p.limb(20))
            return over(under, legs, hips, sk, dark(t(p.reach(lift - 6, 14)), .86), body, top, t(p.reach(lift, 14)))
        l = move(p.leg[0])
        if self.view == 'down':
            la = move(p.arm[1], dy=-10, dx=28)
            return over(under, l, flip(l), hips, sk, body, la, flip(la), top)
        la = move(p.arm[0], *PIVOT, turn=-20, dx=14, dy=-6)
        return over(la, flip(la), l, flip(l), hips, sk, under, body, top)


PIVOT = (272 - 160, 362 - OY)


class Hero(Walker):
    """O principal com as peças originais da folha, para as poses especiais."""
    def __init__(self, view, who=None, c=None):
        self.c, self.view = c or {}, view
        if who:
            return self.sheet(who)
        self.p = p = hero.Side() if view == 'left' else hero.Front(view)
        none = np.zeros((H, W, 4), np.float32)
        self.under, self.skirt, self.wide, self.short = None, None, 1, 1
        poly = hero.heads()[view][0]
        self.head = move(poly)
        self.torso = move(p.core) * (1 - self.head[..., 3:] / 255)
        # sem a costura entre cabeça e tronco
        self.torso = over(self.torso, self.head)
        self.head = none
        if view == 'left':
            b = Brush(view)
            b.shape(curve([(304, 444, 0), (402, 444, 0), (402, 474, 0), (306, 474, 0)]), (92, 138, 192), 0, .5)
            self.hips = b.a
        else:
            self.hips = move(p.hips)

    def sheet(self, who):
        """Personagem com folha própria (sheets.py)."""
        import sheets
        view = self.view
        self.p = p = sheets.SheetSide(who) if view == 'left' else sheets.SheetFront(view, who)
        none = np.zeros((H, W, 4), np.float32)
        self.under, self.skirt, self.wide, self.short = None, None, 1, 1
        self.head, self.torso = none, move(p.core)
        self.hips = none if view == 'left' else move(p.hips)


def wheel(b, x, y, rx, ry, a, spokes=True):
    t = np.linspace(0, 2 * pi, 44)
    ring = lambda k: np.stack([x + np.cos(t) * (rx - k), y + np.sin(t) * (ry - k)], 1)
    if spokes:
        for i in range(4):
            c, s = cos(a + i * pi / 4) * (rx - 10), sin(a + i * pi / 4) * (ry - 10)
            b.line([(x - c, y - s), (x + c, y + s)], (196, 202, 214), 3, False)
        b.line(ring(5), (44, 42, 52), 13, False)
        b.line(ring(13), (184, 190, 204), 4, False)
        b.dot(x, y, 8, 8, (196, 202, 214), 3)
    else:
        b.shape(ring(0), (58, 56, 68), 4.2, glow=.3)


def ball(b, x, y, r=19):
    b.dot(x, y, r, r, (246, 246, 250), 4.2)
    t = np.linspace(pi, 2 * pi, 20)
    b.shape(np.stack([x + np.cos(t) * r, y + np.sin(t) * r], 1).astype(np.float32), (224, 62, 54), 3.4)
    b.line([(x - r, y), (x + r, y)], (40, 34, 42), 5, False)
    b.dot(x, y, 6, 6, (246, 246, 250), 3.4)


def rod(im, view, k, foot):
    """Vara de pesca desenhada na célula, em pixels."""
    o = np.array(im).astype(np.float32)
    h, w = o.shape[:2]
    c, g = w / 2, h - foot
    hand, tip, behind = dict(
        left=[((c - 19, g - 40), (c - 34, g - 62), 0), ((c - 17, g - 46), (c - 20, g - 104), 0), ((c - 22, g - 38), (c - 72, g - 74), 0), ((c - 21, g - 34), (c - 76, g - 42), 0)],
        up=[((c, g - 40), (c, g - 92), 1), ((c + 4, g - 40), (c + 12, g - 112), 1), ((c - 4, g - 44), (c - 10, g - 116), 1), ((c, g - 44), (c, g - 122), 1)],
        down=[((c, g - 30), (c, g - 62), 1), ((c + 4, g - 30), (c + 22, g - 104), 1), ((c, g - 30), (c + 2, g + 22), 0), ((c, g - 30), (c, g + 32), 0)])[view][k]
    z = 4
    m = np.zeros((h * z, w * z, 4), np.uint8)
    P = lambda q: (int(q[0] * z), int(q[1] * z))
    hand, tip = np.array(hand), np.array(tip)
    grip = hand + (tip - hand) / (np.hypot(*(tip - hand)) + 1e-3) * 11
    cv2.line(m, P(hand), P(tip), (34, 26, 40, 255), 13, cv2.LINE_AA)
    cv2.line(m, P(hand), P(grip), (34, 26, 40, 255), 19, cv2.LINE_AA)
    cv2.line(m, P(hand), P(tip), (88, 112, 214, 255), 6, cv2.LINE_AA)
    cv2.line(m, P(hand), P(grip), (126, 84, 56, 255), 11, cv2.LINE_AA)
    cv2.circle(m, P(tip), 12, (34, 26, 40, 255), -1, cv2.LINE_AA), cv2.circle(m, P(tip), 8, (232, 70, 60, 255), -1, cv2.LINE_AA)
    r = Image.fromarray(m).resize((w, h), Image.BOX)
    out = Image.new('RGBA', (w, h))
    for q in ((r, im) if behind else (im, r)):
        out.alpha_composite(q)
    return out


def tube(c, im, view):
    b = Brush(view)
    cx = 350 if view == 'left' else 360
    t = np.linspace(0, 2 * pi, 40, endpoint=False)
    hw = 84 if view == 'left' else 104
    b.shape(np.stack([cx + np.cos(t) * hw, 446 + np.sin(t) * 30], 1).astype(np.float32), c['tube'], 4.2, glow=.3)
    for a in (-.62, 0, .62):
        x = cx + sin(a) * hw * 1.05
        b.shape(curve([(x - 13, 446 + 22 * cos(a) - 18, 0), (x + 13, 446 + 22 * cos(a) - 18, 0), (x + 13, 446 + 24 * cos(a) + 4, 0), (x - 13, 446 + 24 * cos(a) + 4, 0)]), (246, 246, 250), 0, .4)
    return over(im, b.a)


def cell(im, scale=1, w=96, h=144, foot=16, turn=0):
    if turn:
        im = warp(im, 200, 300, turn=turn)
    if scale != 1:
        im = warp(im, 200, 500, sx=scale, sy=scale)
    return hero.cell(im, w, h, foot)


ITEMS = [('bag', 0), ('bag', 0), ('ball', 0), ('ball', 0), ('ball', 1), ('device', 0), ('device', 0), ('device', 1), ('device', 1)]
CAST_AT = ((1, 0), (8, 0), (5, 0), (7, 0), (-1, -5), (-1, 0), (0, -1), (0, -1), (1, -2), (1, -9), (1, -8), (0, -9))


LIE = 130


def frame(walkers, c, task, big=False):
    """Uma célula da folha. Ver people.tasks."""
    kind, a, ph = task
    s = c.get('scale', 1)
    # criança: corpo menor, mas legível
    s = .80 if s < .8 else 1 - (1 - s) * .8
    size = (192, 192, 56) if big else (96, 144, 16)
    view = a if a in ('down', 'up', 'left') else 'down'
    if kind == 'fish':
        view, k = ('left', 'up', 'down')[a // 4], a % 4
        im = cell(walkers[view].fish((58, 74, 62, 48)[k]), s, *size)
        im = rod(im, view, k, size[2])
        out = Image.new('RGBA', im.size)
        out.paste(im, tuple(4 * v for v in CAST_AT[a]))
        return out
    w = walkers[view]
    c = w.c or c
    t = 2 * pi * (ph or 0)
    if kind == 'walk':
        if hasattr(w, 'shape'):
            im = w.draw(sin(t) * .80, 3 * sin(t) ** 2)
        else:
            im = w.draw(sin(t) * .9, 5 * sin(t) ** 2)
    elif kind == 'run':
        im = w.draw(max(-1, min(1, sin(t) * 1.15)), -16 * abs(sin(t)) + 7)
    elif kind == 'raise':
        im = w.draw(arm=112)
    elif kind == 'bow':
        im = w.draw(bow=1)
    elif kind in ('bike', 'bikeraise'):
        im = w.ride(ph, arm=112 if kind == 'bikeraise' else None, color=c.get('bike', (222, 62, 54)))
    elif kind in ('item', 'seek'):
        im = w.hold(ITEMS[a if kind == 'item' else (0, 1, 5, 6, 7, 8)[a]], kind == 'seek')
    elif kind == 'surf':
        im = w.draw(sit=True, bob=24)
    elif kind == 'lie':
        im = warp(warp(w.draw(), 200, 294, sx=.86, sy=.86), 200, 294, turn=90, dy=LIE)
    else:
        im = w.draw(sit=bool(c.get('seat')), bob=24 if c.get('seat') else 0)
    if kind == 'lie':
        im = cell(im, s, *size)
        out = Image.new('RGBA', im.size)
        out.paste(im, (-14, -4))
        return out
    if c.get('tube'):
        im = tube(c, im, view)
    if c.get('swim'):
        im = warp(im, dy=44 if not c.get('tube') else 22)
    return cell(im, s, *size)


def walkers(name):
    from cast import CAST
    views = ('down', 'up', 'left')
    if name == 'Red':
        return {v: Hero(v) for v in views}
    import sheets
    if name in sheets.WHO:
        return {v: Hero(v, sheets.WHO[name], {'scale': 1}) for v in views}
    if name in sheets.LEADERS:
        return dict({v: sheets.rear(name, CAST[name], v) for v in ('up', 'left')}, down=sheets.Leader(name, CAST[name]))
    return {v: Walker(CAST[name] if name != 'SittingBoy' else dict(CAST[name], seat=True), v) for v in views}
