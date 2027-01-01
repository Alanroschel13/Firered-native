"""Personagens animados a partir das folhas em docs/.

red: referencia-personagem.jpg; os demais (gary, leaf, misty, oak): folha-*.jpg,
com a mesma diagramação e cortes em sheets.py.

A folha tem três vistas (frente, costas, perfil) com uma pose parada e duas
passadas. Braços, pernas e tronco são recortados e movidos como um boneco.
Coordenadas em pixels da folha.
"""
from math import cos, sin, pi, radians
from pathlib import Path
import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import binary_erosion, gaussian_filter, label

DOCS = Path(__file__).resolve().parent.parent / 'docs'
SCALE = .2077            # folha -> célula (4 pixels por pixel do GBA)
# vista: centro x, linha dos pés, deslocamento x da folha da passada
VIEW = dict(down=(360, 553, 662), up=(360, 1242, 662), left=(372, 1924, 660))


def load(who='red'):
    a = np.array(Image.open(DOCS / ('referencia-personagem.jpg' if who == 'red' else f'folha-{who}.jpg')).convert('RGB')).astype(np.float32)
    lo, hi = a.min(-1), a.max(-1)
    l, _ = label((lo > 150) & (hi - lo < 34))
    bg = l == l[0, 0]
    # sombra do chão, só perto dos pés
    near = np.zeros_like(bg)
    for y0, y1 in ((474, 640), (1176, 1290), (1850, 1970)):
        near[y0:y1] = True
    l, _ = label(bg | (near & (lo > 112) & (hi - lo < 40)))
    bg = l == l[0, 0]
    l, n = label(~bg)
    size = np.bincount(l.ravel())
    fg = np.isin(l, [i for i in range(1, n + 1) if size[i] > 20000])
    alpha = gaussian_filter(binary_erosion(fg).astype(np.float32), .9)
    return np.dstack([a, alpha * 255])


ART = {}
STEP = (0, None, 1325)     # segunda passada; a primeira vem de VIEW


def art(who):
    if who not in ART:
        ART[who] = load(who)
    return ART[who]


def piece(view, pts, step=0, cut=(), who='red'):
    """Recorte (em coordenadas da pose parada) num quadro de 400x560."""
    src = art(who)
    cx, foot, dx = VIEW[view]
    dx = dx if step == 1 else STEP[step]
    m = Image.new('L', (src.shape[1], src.shape[0]))
    d = ImageDraw.Draw(m)
    d.polygon([(x + dx, y) for x, y in pts], fill=255)
    for c in cut:
        d.polygon([(x + dx, y) for x, y in c], fill=0)
    x0, y0 = cx - 200 + dx, foot - 500
    box = (slice(y0, y0 + 560), slice(x0, x0 + 400))
    out = src[box].copy()
    out[..., 3] *= np.array(m)[box] / 255
    return out


def move(im, ax=0, ay=0, turn=0, sx=1, sy=1, dx=0, dy=0):
    """Gira (graus, horário) e estica em torno de (ax, ay), depois desloca."""
    t = radians(turn)
    M = np.array([[cos(t) * sx, -sin(t) * sy], [sin(t) * sx, cos(t) * sy]])
    off = np.array([ax + dx, ay + dy]) - M @ np.array([ax, ay])
    p = im.copy()
    p[..., :3] *= p[..., 3:] / 255
    return np.clip(cv2.warpAffine(p, np.column_stack([M, off]).astype(np.float32), (400, 560), flags=cv2.INTER_LINEAR), 0, 255)


def over(*layers):
    """Junta camadas pré-multiplicadas, de trás para a frente."""
    out = np.zeros((560, 400, 4), np.float32)
    for l in layers:
        if l is not None:
            out = l + out * (1 - l[..., 3:] / 255)
    return out


def dark(im, k=.78):
    im = im.copy()
    im[..., :3] *= k
    return im


def flip(im):
    return im[:, ::-1].copy()


def rel(view, pts):
    cx, foot, _ = VIEW[view]
    return [(x - cx + 200, y - foot + 500) for x, y in pts]


class Front:
    """Frente e costas: cada lado troca entre três desenhos (à frente, junto, atrás)."""
    def __init__(self, view):
        self.view = view
        if view == 'down':
            legs = [(255, 440), (470, 440), (470, 570), (255, 570)]
            self.core = piece(view, [(150, 60), (570, 60), (570, 345), (446, 346), (434, 352), (432, 380), (436, 418), (437, 447), (400, 464), (360, 467), (320, 464), (282, 447), (284, 418), (288, 380), (286, 352), (274, 346), (150, 345)])
            self.hips = piece(view, [(283, 440), (437, 440), (437, 474), (366, 486), (354, 486), (283, 474)])
            leg = piece(view, [(283, 440), (360, 455), (354, 484), (346, 492), (345, 555), (338, 570), (262, 570), (262, 500), (280, 495)])
            far = flip(piece(view, [(360, 455), (437, 440), (440, 480), (436, 535), (392, 535), (366, 508), (362, 486)], 1))
            near = piece(view, [(280, 440), (362, 455), (358, 484), (355, 512), (355, 540), (352, 562), (342, 568), (296, 568), (276, 545), (276, 505)], 1)
            arm = piece(view, [(222, 345), (270, 343), (286, 352), (288, 380), (284, 422), (274, 424), (274, 456), (222, 460)])
            afore = piece(view, [(215, 345), (264, 346), (280, 352), (284, 372), (279, 392), (284, 402), (284, 436), (268, 446), (215, 446)], 1)
            aback = flip(piece(view, [(441, 346), (452, 343), (500, 350), (500, 446), (456, 446), (438, 400)], 1))
            self.y = (553, 566, 530)
        else:
            self.core = piece(view, [(150, 760), (570, 760), (570, 1018), (440, 1022), (426, 1036), (425, 1060), (438, 1100), (439, 1142), (400, 1160), (360, 1163), (320, 1160), (280, 1142), (281, 1100), (292, 1060), (291, 1036), (282, 1022), (150, 1018)])
            self.hips = piece(view, [(282, 1140), (438, 1140), (437, 1164), (366, 1176), (354, 1176), (283, 1164)])
            leg = piece(view, [(281, 1140), (360, 1155), (354, 1176), (346, 1190), (346, 1236), (340, 1250), (266, 1250), (266, 1194), (279, 1188)])
            far = piece(view, [(270, 1140), (360, 1155), (354, 1174), (344, 1190), (340, 1221), (322, 1224), (270, 1214)], 1)
            near = flip(piece(view, [(360, 1155), (438, 1140), (440, 1188), (432, 1206), (432, 1250), (424, 1259), (380, 1259), (354, 1246), (352, 1212), (362, 1180)], 1))
            # de costas a sola aparece na perna que fica para trás
            near, far = far, near
            arm = piece(view, [(222, 1022), (282, 1022), (291, 1036), (292, 1060), (286, 1096), (276, 1104), (276, 1142), (222, 1146)])
            afore = flip(piece(view, [(430, 1036), (442, 1022), (500, 1024), (500, 1130), (450, 1126), (431, 1092)], 1))
            aback = piece(view, [(215, 1022), (282, 1022), (291, 1036), (291, 1062), (284, 1090), (284, 1130), (215, 1130)], 1)
            self.y = (1242, 1223, 1257)
        foot = VIEW[view][1]
        self.y = [v - foot + 500 for v in self.y]
        self.hip = 395
        self.leg, self.arm = (leg, near, far), (arm, afore, aback)
        self.front = view == 'down'

    def side(self, f, run):
        """Perna e braço do lado esquerdo da tela; f vai de -1 (atrás) a 1 (à frente)."""
        k = 0 if abs(f) < .42 else 1 if f > 0 else 2
        y = self.y[0] + (self.y[1 if f > 0 else 2] - self.y[0]) * abs(f)
        leg = move(self.leg[k], 160, self.hip, sy=(y - self.hip) / (self.y[k] - self.hip))
        g = -f
        k = 0 if abs(g) < .42 else 1 if g > 0 else 2
        lift = (-22 if g > 0 else -16) * abs(g)
        base = {0: 0, 1: -22, 2: -16}[k]
        arm = move(self.arm[k], 130, 300, dy=lift - base, dx=(8 if g > 0 else 0) * (abs(g) - (k > 0)))
        return leg, arm, g

    def draw(self, f, bob=0, run=False, lean=0):
        l, la, lg = self.side(f, run)
        r, ra, rg = self.side(-f, run)
        r, ra = flip(r), flip(ra)
        core, hips = move(self.core, dy=bob), move(self.hips, dy=bob * .5)
        la, ra = move(la, dy=bob), move(ra, dy=bob)
        back, front = ((l, r) if (f < 0) == self.front else (r, l))
        arms_back = [a for a, g in ((la, lg), (ra, rg)) if not (self.front and g >= .42)]
        arms_front = [a for a, g in ((la, lg), (ra, rg)) if self.front and g >= .42]
        return over(back, front, hips, *arms_back, core, *arms_front)


class Side:
    def __init__(self):
        v = 'left'
        body = [(190, 1440), (520, 1440), (520, 1720), (466, 1840), (400, 1834), (398, 1830), (350, 1832), (300, 1822), (292, 1810), (296, 1740), (300, 1716), (190, 1712)]
        arm = [(345, 1738), (352, 1728), (380, 1726), (396, 1738), (396, 1776), (390, 1784), (390, 1836), (376, 1846), (342, 1845), (340, 1812), (345, 1790), (342, 1776)]
        core = piece(v, body)
        hole = Image.new('L', (400, 560))
        ImageDraw.Draw(hole).polygon(rel(v, arm), fill=255)
        hole = cv2.dilate(np.array(hole), np.ones((7, 7), np.uint8)) > 0
        # o que o braço escondia: alça, colete e barra
        y = np.mgrid[:560, :400][0] - 500 + VIEW[v][1]
        for top, color in ((0, (222, 168, 62)), (1786, (120, 62, 34)), (1789, (196, 62, 56)), (1811, (30, 26, 30)), (1814, (58, 56, 60))):
            core[hole & (y >= top), :3] = color
        core[hole & (y >= 1832), 3] = 0
        self.core = core
        self.upper = piece(v, [(345, 1738), (352, 1728), (380, 1726), (396, 1738), (396, 1776), (391, 1784), (343, 1784), (342, 1776)])
        self.fore = piece(v, [(343, 1774), (392, 1774), (392, 1802), (388, 1832), (378, 1842), (354, 1843), (344, 1834), (341, 1814), (345, 1790)])
        self.fist = piece(v, [(250, 1740), (300, 1740), (303, 1790), (250, 1800)], 1)
        self.leg = (piece(v, [(312, 1822), (402, 1822), (402, 1926), (306, 1928), (306, 1897), (326, 1893)]),
                    piece(v, [(300, 1822), (372, 1822), (372, 1840), (344, 1888), (328, 1924), (240, 1890), (240, 1850), (276, 1846)], 1),
                    piece(v, [(340, 1822), (392, 1832), (450, 1860), (452, 1890), (420, 1918), (380, 1918), (382, 1896), (352, 1872), (338, 1856)], 1))
        self.at = rel(v, [(356, 1834), (370, 1742), (368, 1780)])

    def limb(self, a):
        """Perna no ângulo a (graus, positivo = à frente)."""
        k = 0 if abs(a) < 17 else 1 if a > 0 else 2
        return move(self.leg[k], *self.at[0], turn=a - (0, 36, -38)[k])

    def reach(self, a, bend):
        sx, sy = self.at[1]
        ex, ey = self.at[2]
        low = move(self.fore, ex, ey, turn=bend)
        t = radians(a)
        # o antebraço já dobrado gira junto com o ombro
        return over(move(low, sx, sy, turn=a), move(self.upper, sx, sy, turn=a))

    def draw(self, f, bob=0, run=False, lean=0):
        A, B = (40, 42) if run else (33, 30)
        hx, hy = self.at[0]
        up = lambda im: move(im, hx, hy, turn=-lean, dy=bob)
        near, far = self.limb(A * f), dark(self.limb(-A * f))
        bend = lambda g: (62 if run else 26) * max(0, g) + (20 if run else 6)
        na = self.reach(-B * f, bend(-f))
        # à frente, o braço de trás aparece como na folha: punho diante do peito
        fa = move(self.fist, dx=14 * (1 - f), dy=10 * (1 - f)) if f > .3 else dark(self.reach(B * f, bend(f)), .86)
        return over(up(fa), far, near, up(move(self.core)), up(na))


def cell(im, w=96, h=144, foot=16):
    """Reduz o quadro para a célula, com reforço leve de nitidez."""
    k = SCALE
    M = np.array([[k, 0, w / 2 - 200 * k], [0, k, h - foot - 500 * k]], np.float32)
    soft = np.stack([gaussian_filter(im[..., c], .42 / k) for c in range(4)], -1)
    o = cv2.warpAffine(soft.astype(np.float32), M, (w, h), flags=cv2.INTER_LINEAR)
    a = o[..., 3:].clip(0, 255)
    rgb = o[..., :3] / (a / 255 + 1e-4)
    near = np.stack([gaussian_filter(rgb[..., c] * a[..., 0], .8) for c in range(3)], -1) / (gaussian_filter(a[..., 0], .8)[..., None] + 1e-3)
    rgb = rgb + (rgb - near) * .55
    return Image.fromarray(np.dstack([rgb, a]).clip(0, 255).astype(np.uint8), 'RGBA')


def frames(views=None):
    """Mesma ordem de people.tasks('Red')."""
    views = views or [Front('down'), Front('up'), Side()]
    out, run = [], []
    for v in views:
        out.append(v.draw(0))
        for i in range(16):
            a = 2 * pi * i / 16
            out.append(v.draw(sin(a) * .9, bob=5 * sin(a) ** 2))
        for i in range(16):
            a = 2 * pi * i / 16
            run.append(v.draw(max(-1, min(1, sin(a) * 1.15)), bob=-16 * abs(sin(a)) + 7, run=True, lean=7))
    still = views[0].draw(0)
    return [cell(f) for f in out + run + [still, still]]


def heads():
    """Cabeças da folha para as poses de bicicleta, pesca e surfe: imagem e ponto do pescoço."""
    cut = dict(down=([(150, 60), (570, 60), (570, 344), (436, 346), (420, 354), (400, 362), (360, 368), (320, 362), (300, 354), (284, 346), (150, 344)], (360, 362)),
               up=([(150, 760), (570, 760), (570, 1020), (434, 1022), (420, 1030), (380, 1046), (360, 1040), (340, 1046), (300, 1030), (286, 1022), (150, 1020)], (360, 1034)),
               left=([(190, 1440), (520, 1440), (520, 1700), (404, 1716), (392, 1710), (350, 1716), (320, 1717), (280, 1700), (190, 1690)], (364, 1712)))
    return {v: (piece(v, p), rel(v, [n])[0]) for v, (p, n) in cut.items()}
