"""Ciclo de corrida dos protagonistas, com joelhos, cotovelos, voo e apoio.

O tronco, a cabeça, as mãos e os tênis são os recortes da folha (hero.py e
sheets.py). Coxa, canela e, de frente e costas, os braços são desenhados entre
as juntas. Distâncias em pixels do quadro de 400x560, com o chão em y = 500.
"""
from math import cos, sin, pi, radians
import cv2
import numpy as np
from scipy.interpolate import CubicSpline
from scipy.ndimage import label
from hero import dark, flip, move, over

FRAMES = 24
GROUND = 500
# Uma perna ao longo do ciclo: fase, coxa (à frente > 0), flexão do joelho, ponta do pé (para cima > 0).
GAIT = np.array([
    (.00,  36,  22,  14),    # contato
    (.10,  16,  38,   0),    # amortece
    (.22, -14,  24,  -6),    # empurra
    (.34, -40,  18, -38),    # sai do chão
    (.46, -32,  74, -40),    # calcanhar sobe
    (.58,   4, 104, -22),    # passa por baixo do corpo
    (.72,  48,  92,  -4),    # joelho alto
    (.86,  56,  48,   8),    # abre a passada
    (1.0,  36,  22,  14)])
CURVE = CubicSpline(GAIT[:, 0], GAIT[:, 1:], bc_type='periodic')
LOOK = dict(
    Red=dict(thigh=(84, 134, 184), shin=(84, 134, 184), upper=(56, 54, 58), fore=(244, 204, 168), line=(38, 40, 58)),
    Green=dict(thigh=(242, 204, 172), shin=(242, 204, 172), upper=(242, 204, 172), fore=(242, 204, 172), line=(84, 44, 36)))
BAND = (40, 38, 44)


def limb(points, widths, colors, line, edge=4):
    """Segmentos grossos com contorno, luz em cima à esquerda e sombra embaixo."""
    q = lambda p: (int(round(p[0] * 16)), int(round(p[1] * 16)))
    full, rgb = np.zeros((560, 400), np.uint8), np.zeros((560, 400, 3), np.float32)
    for a, b, w in zip(points, points[1:], widths):
        cv2.line(full, q(a), q(b), 255, int(w + 2 * edge), cv2.LINE_AA, 4)
    rgb[:] = line
    for a, b, w, c in zip(points, points[1:], widths, colors):
        m = np.zeros((560, 400), np.uint8)
        cv2.line(m, q(a), q(b), 255, int(w), cv2.LINE_AA, 4)
        near = cv2.distanceTransform((m > 127).astype(np.uint8), cv2.DIST_L2, 5) / (w / 2)
        y, x = np.mgrid[:560, :400].astype(np.float32)
        side = ((x - (a[0] + b[0]) / 2) + (y - (a[1] + b[1]) / 2) * .5) / w
        k = np.clip(1.04 - .20 * np.clip(side + .1, -.3, 1) - .16 * np.clip(.5 - near, 0, .5), .7, 1.12)
        m = m[..., None] / 255.
        rgb = rgb * (1 - m) + np.array(c, np.float32) * k[..., None] * m
    a = full[..., None] / 255.
    return np.dstack([rgb * a, a * 255]).astype(np.float32).clip(0, 255)


def lower(im, tall):
    """Tênis e barra da calça: a parte de baixo de um recorte de perna, e o tornozelo."""
    a = im[..., 3]
    foot = np.flatnonzero((a > 128).sum(1) > 6).max()
    im = im.copy()
    top = foot - tall
    im[..., 3] *= np.clip(np.arange(560) - top, 0, 1)[:, None]
    # sem os restos do outro pé que entram no recorte
    solid = cv2.morphologyEx((im[..., 3] > 90).astype(np.uint8), cv2.MORPH_OPEN, np.ones((15, 15), np.uint8))
    parts, n = label(solid)
    main = (parts == np.bincount(parts.ravel())[1:].argmax() + 1).astype(np.uint8)
    im[..., 3] *= cv2.GaussianBlur(cv2.dilate(main, np.ones((5, 5), np.uint8)).astype(np.float32), (0, 0), .8)
    row = np.flatnonzero((im[top + 2:top + 12, :, 3] > 128).any(0))
    return im, ((row.min() + row.max()) / 2, top + 9.), foot


def set_at(part, at, turn=0, size=1):
    im, (x, y), _ = part
    return move(im, x, y, turn=turn, sx=size, sy=size, dx=at[0] - x, dy=at[1] - y)


def leg_pose(p):
    return CURVE(p % 1)


def stance(p):
    """Altura do corpo: baixo no apoio, alto no voo. Repete a cada passo."""
    return -15 * (.5 - .5 * cos(2 * pi * (2 * p - .22)))


def swing(p):
    """Braço do mesmo lado da perna com fase p: contrário a ela."""
    s = -cos(2 * pi * (p - .93))
    return (40 * s - 12), 88 + 20 * s


class RunSide:
    def __init__(self, v, who):
        self.v, self.c = v, LOOK[who]
        self.shoe = lower(v.leg[0], 46 if who == 'Red' else 52)
        self.wide = (52, 46) if who == 'Red' else (42, 40)
        fist = v.fist.copy()
        y, x = np.nonzero(fist[..., 3] > 128)
        self.fist = fist, (x.mean(), y.mean()), y.max()

    def joints(self, p):
        t, k, toe = leg_pose(p)
        a, b = radians(t), radians(t - k)
        knee = np.array([-sin(a), cos(a)]) * 43
        ankle = knee + np.array([-sin(b), cos(b)]) * 42
        return knee, ankle, (t - k) * .55 + toe

    def leg(self, p, hip):
        knee, ankle, turn = self.joints(p)
        bone = limb([hip, hip + knee, hip + ankle], self.wide, (self.c['thigh'], self.c['shin']), self.c['line'])
        return over(bone, set_at(self.shoe, hip + ankle, turn))

    def low(self, p):
        """Ponto mais baixo do tênis em relação ao quadril."""
        _, ankle, turn = self.joints(p)
        _, (x, y), foot = self.shoe
        t = radians(turn)
        return max(ankle[1] + sin(t) * u + cos(t) * (foot - y) for u in (-44, 24))

    def arm(self, p, s):
        a, b = swing(p)
        t, f = radians(a * 1.25 - 4), radians(a * 1.25 - 4 + b)
        elbow = s + np.array([-sin(t), cos(t)]) * 44
        hand = elbow + np.array([-sin(f), cos(f)]) * 47
        at = lambda k: elbow + (hand - elbow) * k
        bone = limb([s, elbow, hand], (38, 29), (self.c['upper'], self.c['fore']), self.c['line'])
        band = limb([at(.38), at(.52)], (30,), (BAND,), BAND, 1)
        return over(bone, band, set_at(self.fist, hand, turn=-20 + (f - t) * 10))

    def draw(self, p):
        lean = 9
        drop = max(self.low(p), self.low(p + .5))
        plant = [GROUND - max(self.low(q), self.low(q + .5)) for q in np.linspace(0, .5, 13)[:-1]]
        hip = np.array([198., np.mean(plant) + 4 + stance(p)])
        # quem apoia não afunda
        hip[1] = min(hip[1], GROUND + 3 - drop)
        bob = hip[1] - (self.v.at[0][1] - 8)
        up = lambda im: move(im, 196, 400, turn=-lean, dy=bob)
        return over(up(dark(self.arm(p + .5, np.array([172., 322.])), .84)), dark(self.leg(p + .5, hip + (4, 0)), .76),
                    self.leg(p, hip), up(move(self.v.core)), up(self.arm(p, np.array([206., 322.]))))


class RunFront:
    """Frente (sinal 1) e costas (-1). z cresce para onde o personagem corre."""
    def __init__(self, v, who):
        self.v, self.c, self.who = v, LOOK[who], who
        self.sign = 1 if v.front else -1
        sole, stand, away = (62, 50, 42) if who == 'Red' else (70, 58, 44)
        ahead, behind = (sole, away) if v.front else (away, sole)
        self.shoe = (lower(v.leg[0], stand), lower(v.leg[1], ahead), lower(v.leg[2], behind))
        self.wide = (54, 50) if who == 'Red' else (44, 42)
        self.fist = self.hand()

    def hand(self):
        """Mão fechada da passada, sem o braço."""
        im = self.v.arm[1].copy()
        a = im[..., 3] > 128
        skin = a & (im[..., 0] > 190) & (im[..., 2] > 110)
        y, x = np.nonzero(skin)
        low = np.flatnonzero((skin).sum(1) > 8).max()
        keep = (y > low - 44)
        cx, cy = np.median(x[keep]), low - 22
        yy, xx = np.mgrid[:560, :400]
        im[..., 3] *= np.clip(27 - np.hypot((xx - cx), (yy - cy)), 0, 1)
        return im, (cx, cy), low

    def see(self, x, up, z):
        """Ponto do corpo (lado, altura, avanço) no quadro."""
        return np.array([x, -up + z * .34 * self.sign])

    def leg(self, p, hip):
        t, k, toe = leg_pose(p)
        a, b = radians(t), radians(t - k)
        T, S = 40, 36
        knee = self.see(0, -T * cos(a), T * sin(a))
        ankle = self.see(3, -T * cos(a) - S * cos(b), T * sin(a) + S * sin(b))
        z = T * sin(a) + S * sin(b)
        bone = limb([hip, hip + knee, hip + ankle], self.wide, (self.c['thigh'], self.c['shin']), self.c['line'])
        pitch = (t - k) * .6 + toe
        kind = 1 if pitch > 13 else 2 if pitch < -24 else 0
        shoe = set_at(self.shoe[kind], hip + ankle, size=1 + .0016 * z * self.sign)
        # de costas a sola cobre a canela; de frente o joelho cobre o pé que ficou atrás
        return (over(shoe, bone) if kind == 2 and self.sign > 0 else over(bone, shoe)), z, ankle

    def arm(self, p):
        a, b = swing(p)
        t, f = radians(a), radians(a + b)
        U, F = 40, 40
        s = np.array([116., 312.])
        out = 14 * max(0, -sin(t)) + 7
        elbow = s + self.see(-out, -U * cos(t), U * sin(t))
        inward = 20 * max(0, sin(t) + .25)
        hand = s + self.see(-out + 4 + inward, -U * cos(t) - F * cos(f), U * sin(t) + F * sin(f))
        z = U * sin(t) + F * sin(f)
        wrist = elbow + (hand - elbow) * .55
        bone = limb([s, elbow, hand], (30, 25), (self.c['upper'], self.c['fore']), self.c['line'])
        cuff = limb([elbow + (hand - elbow) * .42, wrist], (26,), (BAND,), BAND, 1)
        fist = set_at(self.fist, hand, size=1 + .003 * z * self.sign)
        return over(bone, cuff, fist), z

    def draw(self, p):
        v = self.v
        y = 393 + stance(p)
        hips = np.array([168., y])
        # apoio no chão: nenhum pé passa da linha
        low = 0
        for q in (p, p + .5):
            _, _, ankle = self.leg(q, hips)
            low = max(low, hips[1] + ankle[1] + 30)
        y -= max(0, low - GROUND - 8)
        hips[1] = y
        l, lz, _ = self.leg(p, hips)
        r, rz, _ = self.leg(p + .5, hips)
        r = flip(r)
        bob = y - 393
        sway = 5 * sin(2 * pi * (p - .05))
        body = lambda im: move(im, 200, 380, turn=sway * .5 * self.sign, dx=-sway * .5, dy=bob)
        la, az = self.arm(p)
        ra, bz = self.arm(p + .5)
        ra = flip(ra)
        legs = [im for _, im in sorted(((lz * self.sign, l), (rz * self.sign, r)), key=lambda i: i[0])]
        arms = ((az, body(la)), (bz, body(ra)))
        front = self.sign > 0
        behind = [im for z, im in arms if not (front and z > 22)]
        before = [im for z, im in arms if front and z > 22]
        pelvis = limb([hips, (400 - hips[0], y)], (self.wide[0],), (self.c['thigh'],), self.c['line'])
        return over(pelvis, *legs, *behind, body(v.core), *before)


def frames(views, who):
    """Um ciclo por vista, na ordem frente, costas e perfil."""
    out = []
    for v, kind in zip(views, (RunFront, RunFront, RunSide)):
        r = kind(v, who)
        out += [r.draw(i / FRAMES) for i in range(FRAMES)]
    return out


if __name__ == '__main__':
    import sys
    from PIL import Image
    import hero
    who = sys.argv[1]
    if who == 'Red':
        views = [hero.Front('down'), hero.Front('up'), hero.Side()]
    else:
        import sheets
        views = list(sheets.views(who).values())
    o = Image.new('RGBA', (8 * 200, 3 * 280), (120, 170, 90, 255))
    for n, im in enumerate(frames(views, who)):
        if n % 3 == 0:
            a = im.copy()
            a[..., :3] = im[..., :3] / (im[..., 3:] / 255 + 1e-4)
            o.alpha_composite(Image.fromarray(a.clip(0, 255).astype(np.uint8), 'RGBA').resize((200, 280)), (n % 24 // 3 * 200, n // 24 * 280))
    o.convert('RGB').save(sys.argv[2])
