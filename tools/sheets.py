"""Cortes das folhas docs/folha-*.jpg (Gary, Leaf, Misty e Professor Carvalho).

O esqueleto é o mesmo da folha do principal; muda onde a roupa termina e o que
cobre braços e pernas. Coordenadas da pose parada, em pixels da folha.
"""
import cv2
import numpy as np
from PIL import Image, ImageDraw
import hero
from hero import Front, Side, VIEW, flip, over, piece, rel

WHO = dict(Blue='gary', Green='leaf', Misty='misty', ProfOak='oak')
SKIN = (240, 200, 166)

CORE = dict(
    gary=dict(
        down=[(150, 60), (570, 60), (570, 345), (440, 347), (434, 360), (434, 380), (430, 400), (431, 420), (433, 440), (438, 455), (434, 465), (400, 468), (340, 472), (336, 479), (276, 479), (276, 424), (286, 420), (292, 395), (290, 380), (288, 360), (280, 347), (150, 345)],
        up=[(150, 760), (570, 760), (570, 1018), (440, 1030), (430, 1042), (424, 1062), (430, 1095), (428, 1105), (437, 1108), (439, 1143), (432, 1151), (352, 1157), (346, 1159), (283, 1159), (281, 1140), (281, 1102), (290, 1098), (296, 1060), (294, 1044), (286, 1034), (150, 1018)],
        left=[(190, 1440), (520, 1440), (520, 1722), (408, 1726), (414, 1828), (396, 1832), (350, 1832), (300, 1828), (276, 1825), (276, 1780), (296, 1760), (304, 1716), (190, 1716)]),
    leaf=dict(
        down=[(313, 345), (407, 345), (413, 380), (416, 405), (424, 418), (440, 422), (452, 440), (464, 456), (467, 470), (460, 489), (440, 492), (430, 487), (380, 497), (340, 497), (272, 477), (273, 466), (288, 440), (296, 420), (304, 395), (311, 372)],
        up=[(150, 760), (570, 760), (570, 1080), (468, 1080), (463, 1090), (452, 1102), (437, 1104), (433, 1095), (424, 1098), (430, 1118), (447, 1147), (440, 1161), (400, 1172), (360, 1175), (310, 1172), (304, 1167), (285, 1173), (262, 1165), (254, 1150), (262, 1128), (270, 1105), (266, 1095), (256, 1090), (250, 1080), (150, 1080)],
        left=[(190, 1440), (560, 1440), (560, 1800), (452, 1800), (458, 1840), (440, 1858), (400, 1858), (384, 1852), (340, 1857), (300, 1853), (271, 1843), (286, 1800), (292, 1765), (298, 1735), (296, 1725), (190, 1718)]),
    misty=dict(
        down=[(150, 60), (600, 60), (600, 345), (424, 345), (409, 352), (414, 385), (421, 405), (419, 418), (425, 432), (437, 470), (435, 480), (420, 489), (380, 488), (366, 483), (354, 483), (340, 488), (300, 489), (280, 476), (280, 466), (295, 430), (301, 418), (299, 405), (306, 385), (311, 352), (296, 345), (150, 345)],
        up=[(120, 760), (575, 760), (575, 1018), (420, 1024), (414, 1036), (407, 1040), (411, 1060), (420, 1085), (419, 1100), (425, 1118), (438, 1160), (435, 1168), (420, 1178), (380, 1179), (366, 1171), (352, 1171), (340, 1179), (300, 1179), (280, 1165), (280, 1158), (295, 1118), (299, 1100), (299, 1085), (308, 1060), (312, 1040), (302, 1036), (298, 1024), (120, 1018)],
        left=[(190, 1440), (560, 1440), (560, 1716), (420, 1726), (408, 1770), (416, 1810), (410, 1842), (396, 1851), (350, 1855), (318, 1851), (300, 1810), (304, 1790), (300, 1780), (300, 1745), (320, 1728), (334, 1716), (190, 1716)]),
    oak=dict(
        down=[(150, 60), (570, 60), (570, 345), (432, 347), (427, 362), (430, 395), (434, 420), (441, 445), (447, 492), (402, 506), (396, 480), (366, 486), (354, 486), (326, 480), (318, 506), (269, 493), (277, 445), (284, 420), (289, 395), (290, 362), (284, 347), (150, 345)],
        up=[(150, 760), (570, 760), (570, 1016), (436, 1020), (424, 1036), (424, 1062), (430, 1085), (436, 1118), (449, 1172), (440, 1187), (366, 1193), (360, 1164), (350, 1193), (275, 1182), (269, 1172), (284, 1118), (290, 1085), (294, 1062), (294, 1036), (282, 1020), (150, 1016)],
        left=[(190, 1440), (520, 1440), (520, 1712), (400, 1712), (410, 1740), (427, 1850), (418, 1862), (380, 1869), (314, 1868), (304, 1862), (288, 1856), (288, 1810), (298, 1740), (306, 1716), (190, 1716)]))

# mangas e ombros: cortes mais largos que os do colete do principal
ARMS = dict(
    bare=dict(
        down=([(222, 345), (300, 343), (313, 352), (306, 385), (299, 404), (284, 422), (274, 424), (274, 456), (222, 460)],
              [(215, 345), (298, 345), (313, 352), (306, 385), (296, 402), (284, 408), (284, 436), (268, 446), (215, 446)],
              [(407, 352), (422, 343), (510, 350), (510, 450), (456, 446), (438, 410), (421, 402), (414, 385)]),
        up=([(222, 1022), (298, 1024), (304, 1036), (312, 1038), (308, 1062), (299, 1085), (290, 1096), (276, 1104), (276, 1142), (222, 1146)],
            [(408, 1038), (420, 1022), (510, 1024), (510, 1130), (450, 1126), (431, 1098), (419, 1085), (411, 1060)],
            [(215, 1022), (298, 1024), (312, 1038), (306, 1062), (298, 1082), (284, 1100), (284, 1130), (215, 1130)])),
    sleeve=dict(
        down=([(222, 345), (280, 343), (292, 356), (293, 395), (284, 422), (276, 424), (276, 456), (222, 460)],
              [(215, 345), (280, 345), (291, 356), (292, 395), (285, 404), (284, 436), (268, 446), (215, 446)],
              [(428, 356), (440, 345), (510, 350), (510, 450), (456, 448), (438, 412), (428, 395)]),
        up=([(222, 1022), (286, 1028), (297, 1040), (297, 1062), (290, 1096), (277, 1104), (277, 1142), (222, 1146)],
            [(423, 1040), (434, 1028), (510, 1028), (510, 1130), (450, 1126), (430, 1096), (423, 1062)],
            [(215, 1022), (286, 1028), (297, 1040), (297, 1062), (288, 1092), (284, 1130), (215, 1130)])))

# altura da barra (frente, costas, perfil): acima dela a perna é prolongada
HEM = dict(leaf=(492, 1177, 1860), misty=(493, 1183, 1859), oak=(511, 1197, 1872))
THIGH = dict(leaf=SKIN, misty=SKIN, oak=(140, 128, 84))
# perfil: cores do tronco no lugar que o braço escondia, por altura
BEHIND = dict(
    gary=((0, (62, 58, 56)), (1795, (36, 34, 35)), (1808, (60, 57, 55)), (1823, (22, 20, 24)), (1828, (150, 120, 184))),
    leaf=((0, (128, 198, 202)), (1801, (48, 46, 50)), (1815, (198, 84, 82))),
    misty=((0, (58, 122, 190)), (1779, (24, 34, 60)), (1783, (232, 186, 152)), (1797, (24, 34, 60)), (1800, (58, 122, 190))),
    oak=((0, (232, 232, 238)),))
ARM_SIDE = [(343, 1738), (352, 1726), (380, 1723), (397, 1738), (397, 1776), (392, 1784), (392, 1836), (376, 1847), (340, 1846), (338, 1812), (343, 1790), (342, 1776)]


def other(view, pts, step, who):
    """A perna ou o braço do outro lado, espelhado para a esquerda."""
    return flip(piece(view, [(720 - x, y) for x, y in pts], (0, 2, 1)[step], who=who))


def extend(im, view, y, up=14):
    """Prolonga a perna para cima por baixo da barra da roupa."""
    k = int(y - VIEW[view][1] + 500)
    im = im.copy()
    row = im[k:k + 3].mean(0)
    im[k - up:k] = row
    im[:k - up] = 0
    return im


def thigh(im, hip, knee, width, color):
    """Coxa desenhada por trás de um recorte de perna em passada."""
    m = np.zeros((560, 400), np.uint8)
    q = lambda p: (int(p[0]), int(p[1]))
    cv2.line(m, q(hip), q(knee), 255, width, cv2.LINE_AA)
    e = np.zeros_like(m)
    cv2.line(e, q(hip), q(knee), 255, width + 8, cv2.LINE_AA)
    m, e = m[..., None] / 255., e[..., None] / 255.
    back = np.dstack([np.array(color) * .94 * m + np.array([74, 34, 26]) * (1 - m), e * 255]).astype(np.float32)
    a = im[..., 3:] / 255
    out = im[..., :3] * a + back[..., :3] * (1 - a) * (e > 0)
    return np.dstack([out, (a + e * (1 - a)) * 255]).astype(np.float32)


def black_band(im):
    """A pulseira azul da folha da Misty na cor da Leaf."""
    r, b = im[..., 0], im[..., 2]
    m = cv2.GaussianBlur(((b > r + 24) & (im[..., 3] > 0)).astype(np.float32), (0, 0), .8)[..., None]
    lum = im[..., :3].mean(-1, keepdims=True)
    out = im.copy()
    out[..., :3] = im[..., :3] * (1 - m) + (lum * .40 + 6) * m
    return out


class SheetFront(Front):
    def __init__(self, view, who):
        super().__init__(view)
        down = view == 'down'
        self.core = piece(view, CORE[who][view], who=who)
        if who == 'leaf' and down:
            self.core = self.leaf_hair()
        # bolsa na cintura ou a mão aberta do professor: usa o lado livre
        get = lambda pts, step=0, swap=False: other(view, pts, step, who) if swap else piece(view, pts, step, who=who)
        if down:
            leg = [(283, 440), (360, 455), (354, 484), (350, 492), (347, 555), (338, 570), (258, 570), (258, 500), (272, 495), (272, 440)]
            near = [(270, 440), (362, 455), (360, 484), (357, 512), (357, 540), (354, 562), (344, 574), (294, 574), (272, 545), (270, 505)]
            far = [(283, 440), (360, 455), (358, 486), (354, 508), (328, 537), (280, 537), (272, 500), (272, 440)]
            bag = who == 'gary'
            self.leg = (get(leg, 0, bag), get(near, 1, bag), other(view, far, 2, who) if bag else piece(view, far, 2, who=who))
        else:
            leg = [(272, 1140), (360, 1150), (354, 1176), (350, 1190), (348, 1236), (340, 1254), (262, 1254), (262, 1194), (272, 1188)]
            far = [(270, 1140), (360, 1150), (356, 1174), (346, 1192), (342, 1222), (322, 1228), (262, 1220), (262, 1160)]
            near = [(270, 1140), (360, 1150), (359, 1180), (368, 1212), (366, 1246), (342, 1263), (292, 1263), (284, 1250), (284, 1206), (272, 1188)]
            bag = who in ('gary', 'leaf')
            # de costas a sola aparece na perna que fica para trás, sempre a da direita na folha
            self.leg = (get(leg, 0, bag), piece(view, far, 1, who=who), other(view, near, 2, who))
        if who in HEM:
            y = HEM[who][0 if down else 1]
            self.leg = tuple(extend(l, view, y) for l in self.leg)
            self.hips = np.zeros((560, 400, 4), np.float32)
        else:
            half = [(360, 455), (440, 450), (439, 476), (366, 487), (360, 487)] if down else [(360, 1145), (440, 1140), (438, 1166), (366, 1177), (360, 1177)]
            h = piece(view, half, who=who)
            self.hips = np.maximum(h, flip(h))
        src = 'misty' if who == 'leaf' else who
        arm, fore, back = ARMS['bare' if src == 'misty' else 'sleeve'][view]
        self.arm = [other(view, arm, 0, src) if who == 'oak' else piece(view, arm, 0, who=src),
                    piece(view, fore, 1, who=src) if down else flip(piece(view, fore, 1, who=src)),
                    flip(piece(view, back, 1, who=src)) if down else piece(view, back, 1, who=src)]
        if who == 'leaf':
            self.arm = [black_band(a) for a in self.arm]

    def leaf_hair(self):
        """Chapéu, rosto e tronco, mais as mechas que passam na frente dos ombros."""
        v, who = 'down', 'leaf'
        top = piece(v, [(150, 60), (570, 60), (570, 345), (426, 345), (409, 360), (311, 360), (294, 345), (150, 345)], who=who)
        locks = np.maximum(*(piece(v, p, who=who) for p in ([(216, 345), (314, 345), (312, 366), (297, 388), (262, 400), (216, 400)], [(406, 345), (504, 345), (504, 400), (458, 400), (423, 388), (408, 366)])))
        dark = ((locks[..., :3].max(-1) < 150) & (locks[..., 3] > 40)).astype(np.uint8)
        dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
        locks[..., 3] *= cv2.GaussianBlur(dark.astype(np.float32), (0, 0), .7)
        out = self.core
        for l in (locks, top):
            out = np.where(l[..., 3:] >= out[..., 3:], l, out)
        return out


class SheetSide(Side):
    def __init__(self, who):
        super().__init__()
        v = 'left'
        core = piece(v, CORE[who][v], who=who)
        hole = Image.new('L', (400, 560))
        ImageDraw.Draw(hole).polygon(rel(v, ARM_SIDE), fill=255)
        hole = cv2.dilate(np.array(hole), np.ones((5, 5), np.uint8)) > 0
        y, x = np.mgrid[:560, :400]
        y, x = y - 500 + VIEW[v][1], x - 200 + VIEW[v][0]
        for top, color in BEHIND[who]:
            core[hole & (y >= top), :3] = color
        if who == 'gary':
            core[hole & (y >= 1832), 3] = 0
        if who == 'leaf':
            core[hole & (x > 384) & (y > 1797), :3] = (214, 176, 78)
            core[hole & (x > 388) & (y < 1797), 3] = 0
            hollow = (x > 394) & (x < 444) & (y > 1730) & (y < 1800) & (core[..., :3].min(-1) > 168)
            core[cv2.dilate(hollow.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0, 3] = 0
        self.core = core
        src = 'misty' if who == 'leaf' else who
        self.upper = piece(v, [(343, 1738), (352, 1726), (380, 1723), (396, 1738), (396, 1776), (391, 1784), (343, 1784), (342, 1776)], who=src)
        self.fore = piece(v, [(342, 1774), (394, 1774), (395, 1812), (391, 1832), (380, 1843), (354, 1845), (342, 1836), (338, 1814), (343, 1790)], who=src)
        self.fist = piece(v, [(250, 1740), (300, 1740), (303, 1790), (250, 1800)], 1, who=who)
        if who == 'leaf':
            self.upper, self.fore, = black_band(self.upper), black_band(self.fore)
        if who not in HEM:
            self.leg = (piece(v, [(312, 1822), (404, 1822), (404, 1926), (306, 1928), (306, 1897), (326, 1893)], who=who),
                        piece(v, [(300, 1822), (372, 1822), (372, 1840), (344, 1888), (328, 1924), (240, 1890), (240, 1850), (276, 1846)], 1, who=who),
                        piece(v, [(340, 1822), (392, 1832), (450, 1860), (452, 1890), (420, 1918), (380, 1918), (382, 1896), (352, 1872), (338, 1856)], 1, who=who))
            return
        h = HEM[who][2]
        leg = extend(piece(v, [(326, h), (404, h), (404, 1926), (306, 1928), (306, 1897), (326, 1893)], who=who), v, h, 50)
        fore = piece(v, [(300, h), (350, h), (344, 1888), (328, 1924), (240, 1890), (240, 1850), (276, 1846)], 1, who=who)
        back = piece(v, [(362, h + 4), (400, h), (452, h), (452, 1890), (420, 1918), (380, 1918), (382, 1896)], 1, who=who)
        hip, c = self.at[0], THIGH[who]
        self.leg = (leg, thigh(fore, hip, rel(v, [(328, 1872)])[0], 48, c), thigh(back, hip, rel(v, [(394, 1874)])[0], 44, c))


def views(name):
    w = WHO[name]
    return dict(down=SheetFront('down', w), up=SheetFront('up', w), left=SheetSide(w))


# ---------------------------------------------------------------- líderes de ginásio
# docs/folha-lideres.jpg: só a frente. célula, centro x, topo, queixo, cintura, pés
# e pontos de fundo cercados pela figura.
LEADERS = dict(
    Brock=(0, 322, 62, 308, 470, 666, [(247, 415), (393, 405)]),
    LtSurge=(2, 323, 62, 298, 478, 666, []),
    Erika=(3, 322, 96, 312, 430, 662, []),
    Koga=(4, 300, 80, 332, 500, 662, [(388, 410)]),
    Sabrina=(5, 328, 82, 298, 500, 662, [(265, 325)]),
    Blaine=(6, 324, 95, 302, 485, 660, []),
    Giovanni=(7, 322, 75, 294, 495, 665, [(400, 410)]))
BOARD = None


def board():
    global BOARD
    if BOARD is None:
        a = np.array(Image.open(hero.DOCS / 'folha-lideres.jpg').convert('RGB')).astype(np.float32)
        lo, hi = a.min(-1), a.max(-1)
        bg = np.zeros(lo.shape, bool)
        # cada quadro tem o próprio fundo e a sombra no chão
        light = (lo > 150) & (hi - lo < 34)
        shade = np.zeros_like(bg)
        for y in (0, 725):
            shade[y + 560:y + 720] = True
        l, _ = hero.label(light | (shade & (lo > 112) & (hi - lo < 40)))
        for i in range(8):
            bg |= l == l[i // 4 * 725 + 8, i % 4 * 644 + 8]
        for cell_, *_, seeds in LEADERS.values():
            l, _ = hero.label(lo > 200)
            for x, y in seeds:
                v = l[cell_ // 4 * 725 + y, cell_ % 4 * 644 + x]
                if v:
                    bg |= l == v
        BOARD = a, ~bg
    return BOARD


def leader(name):
    """Frente do líder nas proporções do elenco: cabeça maior, corpo mais curto."""
    i, cx, top, chin, waist, foot, _ = LEADERS[name]
    a, fg = board()
    x0, y0 = i % 4 * 644, i // 4 * 725
    box = (slice(y0, y0 + 720), slice(x0 + 2, x0 + 642))
    a, fg = a[box], fg[box]
    l, n = hero.label(fg)
    size = np.bincount(l.ravel())
    fg = np.isin(l, [k for k in range(1, n + 1) if size[k] > 1500])
    al = hero.gaussian_filter(hero.binary_erosion(fg).astype(np.float32), .9)[..., None]
    src = np.dstack([a * al, al * 255]).astype(np.float32)
    head = 1.12
    neck, hip = 500 - 212, 500 - 98
    y = np.arange(560, dtype=np.float32)
    up = chin + (y - neck) / head
    from scipy.interpolate import PchipInterpolator
    ys = PchipInterpolator([neck - (chin - top) * head, neck - 12, neck, hip, 500, 560], [top, chin - 12 / head, chin, waist, foot, foot + 90])(y)
    sy = np.where(y < neck - 12, up, ys).astype(np.float32)
    t = np.clip((y - neck + 6) / 40, 0, 1)
    wide = head + (.90 - head) * t * t * (3 - 2 * t)
    d = np.arange(400, dtype=np.float32) - 200
    d = np.sign(d) * (np.abs(d) + np.clip(np.abs(d) - 170, 0, None) * .7)
    mx = (cx - 2 + d[None] / wide[:, None]).astype(np.float32)
    return cv2.remap(src, mx, np.repeat(sy[:, None], 400, 1), cv2.INTER_LINEAR, borderValue=(0, 0, 0, 0))


class Leader:
    """Frente de um líder, com passos simples a partir da mesma figura."""
    def __init__(self, name, c):
        self.im, self.c = leader(name), c

    def draw(self, f=0, bob=0, arm=None, bow=0, sit=False):
        im = self.im
        if not f and not bob:
            return im
        M = np.array([[1, 0, 0], [0, 1, bob]], np.float32)
        y, x = np.mgrid[:560, :400]
        out = np.zeros_like(im)
        legs = []
        for side, g in ((x < 200, f), (x >= 200, -f)):
            k = 1 + (.10 if g > 0 else .20) * g
            leg = im * (side & (y > 380))[..., None]
            legs.append((g, cv2.warpAffine(leg, np.array([[1, 0, 0], [0, k, 400 * (1 - k)]], np.float32), (400, 560))))
        for g, leg in sorted(legs, key=lambda q: q[0]):
            out = leg + out * (1 - leg[..., 3:] / 255)
        t = cv2.warpAffine(im * (y < 410)[..., None].astype(np.float32), M, (400, 560))
        return t + out * (1 - t[..., 3:] / 255)


# costas e perfil não estão na folha dos líderes: usam as folhas do Blue e do
# professor, recoloridas; Erika e Sabrina têm roupa desenhada por npc.Walker.
LOOKS = dict(Brock='gary', LtSurge='gary', Koga='gary', Blaine='oak', Giovanni='oak')


def rear(name, c, view):
    import npc
    if name not in LOOKS:
        w = npc.Walker(c, view)
        if view == 'up':
            w.under, w.head = None, long_hair(c, 1066 if name == 'Erika' else 1140)
        return w
    w = npc.Hero(view, LOOKS[name], c)
    p = w.p
    paint = paint_blue if LOOKS[name] == 'gary' else paint_oak
    w.torso = paint(p.core, c, view, 'core')
    p.leg = tuple(paint(l, c, view, 'leg') for l in p.leg)
    if view == 'left':
        p.upper, p.fore, p.fist = (paint(getattr(p, k), c, view, k) for k in ('upper', 'fore', 'fist'))
    else:
        w.hips = hero.move(paint(p.hips, c, view, 'leg'))
        p.arm = [trim(paint(a, c, view, 'arm')) for a in p.arm]
    b = npc.Brush(view)
    if c.get('scarf'):
        npc.scarf(b, view, c['scarf'], True)
    w.torso = over(hero.move(trim(w.torso)), b.a, face_bits(c, view))
    return w


def trim(im):
    """Tira a borda clara que sobra do fundo da folha."""
    m = cv2.erode((im[..., 3] > 128).astype(np.uint8), np.ones((5, 5), np.uint8))
    im = im.copy()
    im[..., 3] = np.minimum(im[..., 3], cv2.GaussianBlur(m.astype(np.float32), (0, 0), .9) * 255)
    return im


def fill(m, n=17):
    """Inclui na máscara do cabelo os brilhos cercados por ela."""
    return cv2.morphologyEx(m.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((n, n), np.uint8)) > 0


def sheet_y(view):
    """Altura em coordenadas da vista de frente."""
    return np.mgrid[:560, :400][0] + 53


def face_bits(c, view):
    """Olho fechado, óculos e bigode de perfil."""
    import npc
    b = npc.Brush(view)
    if view != 'left':
        return b.a
    ex, ey = 308, 288
    if c.get('closed'):
        b.dot(ex + 1, ey, 20, 27, npc.tone(c['skin'], 1.02))
        b.line(npc.curve([(ex - 15, ey + 3, .05), (ex + 16, ey + 3)], False), (60, 34, 30), 5)
    if c.get('glasses'):
        t = np.linspace(0, 2 * np.pi, 30)
        b.line(np.stack([ex + np.cos(t) * 23, ey + 2 + np.sin(t) * 27], 1), c['glasses'], 6, False)
        b.line([(ex + 22, ey - 2), (378, ey + 2)], c['glasses'], 6, False)
    if c.get('mustache'):
        b.shape(npc.curve([(266, 322, .15), (296, 316, .2), (322, 342, .1), (288, 338, .1)]), c['mustache'], 3.6, pen=(110, 100, 104))
    return b.a


def paint_blue(im, c, view, kind):
    """Blue: cabelo laranja, camisa grafite, bolsa cinza e calça roxa."""
    import npc
    r, g, b, hi, s = npc.classes(im)
    on = im[..., 3] > 20
    y = sheet_y(view)
    head = (y < 350) if kind == 'core' else np.zeros_like(on)
    hair = on & head & (r > g) & (((s > .46) & (r - b > 50)) | ((s > .42) & (hi < 190)))
    if view == 'left':
        x = np.mgrid[:560, :400][1] + 172
        hair &= ~((x < 334) & (y > 262) & (((x - 308) / 20.) ** 2 + ((y - 288) / 26.) ** 2 < 1))
    hair = on & (hair | (fill(hair) & (y < (300 if view == 'up' else 262))))
    purple = on & (b > g + 14) & (r > g) & (hi > 60)
    skin = on & ~hair & (r > g + 8) & (g > b) & (hi > 120)
    grey = on & ~head & (s < .24)
    bag = grey & (hi > 112)
    coal = grey & ~bag & (hi > 24)
    tone_skin = c['skin'] if 'skin' in c else npc.SKIN
    parts = [(skin, tone_skin if 'skin' in c else None, 205, 1)]
    if kind == 'core':
        parts += [(hair, c['hair_color'], 118, 1.15), (coal, c['top'], 54, 1.0), (bag, c.get('belt') or npc.tone(c['top'], .8), 175, 1), (purple, c['pants'], 138, 1)]
        if c.get('yoke'):
            parts.append((coal & (y < 388), c['yoke'], 54, 1.0))
    elif kind == 'leg':
        shoe = on & ~purple & (y > 480) & (s < .5) & (hi > 20)
        parts += [(purple, c['pants'], 138, 1), (shoe, c['shoe'], 62, .9), (coal & (y < 470), c['pants'], 54, .6)]
    else:
        glove = c.get('glove')
        band = cv2.dilate(purple.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        parts += [(coal, c['top'], 54, 1.0), (band, glove or c.get('wrap') or tone_skin, 138, .8)]
        if glove:
            at = np.argwhere(purple)
            hand = skin if kind == 'fist' else skin & (y - 53 > at[:, 0].mean()) if len(at) else skin & False
            parts.append((hand, glove, 200, 1))
    return npc.mix(im, parts)


def paint_oak(im, c, view, kind):
    """Professor: cabelo bege, jaleco branco, camisa lilás e calça oliva."""
    import npc
    r, g, b, hi, s = npc.classes(im)
    on = im[..., 3] > 20
    y = sheet_y(view)
    x = np.mgrid[:560, :400][1] + (172 if view == 'left' else 160)
    head = (y < (344 if view == 'up' else 336)) if kind == 'core' else np.zeros_like(on)
    hair = on & head & (b > r * .60) & (hi < 226) & (hi > 40)
    if view == 'left':
        brow = ((x < 344) & (y > 232) & (y < 320)) | ((x < 340) & (y > 250))
        hair &= ~brow
    hair |= on & fill(hair) & (y < 235)
    if c.get('hair') == 'balding' and kind == 'core':
        im, done = bald(im, hair, c, view)
        on, hair = (im[..., 3] > 20) & ~done, hair & False
    skin = on & ~hair & (r > g + 8) & (g > b) & (hi > 130) & (b < r * .86) & (kind != 'leg')
    white = on & ~head & (s < .16) & (hi > 100)
    lilac = on & ~head & (b > g + 14) & (r > g + 4) & (hi > 80) & ~white
    parts = [(skin, c.get('skin'), 205, 1)]
    if kind == 'leg':
        olive = on & (g > r * .80) & (hi > 50)
        parts = [(olive, c['pants'], 122, 1), (on & ~olive & (hi > 30), c['shoe'], 74, .9)]
    elif kind == 'core':
        olive = on & ~head & ~white & ~lilac & ~skin & (g > r * .80) & (hi > 60)
        parts += [(hair, c['hair_color'], 158, 1.1), (white, c.get('coat') or c['top'], 226, 1), (lilac, c['inner'], 160, 1), (olive, c['pants'], 122, 1)]
    else:
        parts += [(white, c.get('coat') or c['top'], 226, 1)]
    return npc.mix(im, parts)


def bald(im, hair, c, view):
    """Careca sem as pontas do cabelo, com a coroa branca dos lados e atrás."""
    import npc
    x = np.mgrid[:560, :400][1] + (172 if view == 'left' else 160)
    y = sheet_y(view)
    im = im.copy()
    if view == 'up':                       # o lado esquerdo da nuca não tem pontas
        half = np.where((x >= 360)[..., None], flip(im), im)
        im = np.where((y < 320)[..., None], half, im)
        hair = np.where(y < 320, np.where(x >= 360, hair[:, ::-1], hair), hair)
    else:
        pts = [(266, 258, .03), (268, 216, .07), (298, 158, .05), (352, 127, 0)]
        b = npc.Brush(view)
        inside = b.raster(npc.curve(pts + [(520, 90, 0), (520, 380, 0), (262, 380, 0)]))
        im[..., 3] *= np.where(y < 262, inside, 1)
        front = (x < 356) & (y < 234) & (inside > 0)
        im[front, :3] = npc.tone(c['skin'], .99)
        hair = hair & ~front
        pen = npc.Brush(view)
        pen.line(npc.curve(pts, False), (104, 52, 36), 5, False)
        a = pen.a[..., 3:] / 255
        im[..., :3] = im[..., :3] * (1 - a) + pen.a[..., :3]
        im[..., 3] = np.maximum(im[..., 3], pen.a[..., 3])
    line = 262 if view == 'up' else 272 - np.clip((x - 380) * .12, 0, 12)
    crown = hair & (y > line) & ((x > 372) | (view == 'up'))
    im = npc.mix(im, [(hair & ~crown, c['skin'], 166, .5), (crown, c['hair_color'], 150, .8)])
    edge = (np.abs(y - line) < 2.2) & hair & ((x > 372) | (view == 'up'))
    im[edge, :3] = (128, 112, 110)
    return im, crown | edge


def long_hair(c, end):
    """Cabelo liso de costas: topo da folha do professor e mechas da folha da Leaf."""
    import npc
    v, color = 'up', c['hair_color']
    dome = piece(v, [(200, 760), (360, 760), (360, 1000), (200, 1000)], who='oak')
    dome = np.where((np.mgrid[:560, :400][1] >= 200)[..., None], flip(dome), dome)
    dome[:, 199:202] = dome[:, 197:198]
    dome = npc.mix(dome, [(dome[..., 3] > 10, color, 168, 1.25)])
    locks = piece(v, [(200, 1002), (520, 1002), (520, 1078), (468, 1078), (452, 1102), (436, 1104), (424, 1098), (400, 1114), (360, 1128), (330, 1114), (308, 1110), (290, 1104), (268, 1102), (250, 1078), (200, 1078)], who='leaf')
    r, g, b, hi, s = npc.classes(locks)
    locks[(s > .26) & (hi > 90), 3] = 0                 # alça e blusa entre as mechas
    locks = npc.mix(locks, [(locks[..., 3] > 10, color, 92, 1.15)])
    k0, a, z = 1004 - 1242 + 500, 940 - 1242 + 500, end - 1242 + 500
    k = (z - a) / (1126. - 1004)
    locks = npc.warp(npc.move(locks), 200, k0, sy=k, dy=a - k0)
    y = np.mgrid[:560, :400][0]
    w = np.clip((y - a - 2) / 22., 0, 1)[..., None]
    out = npc.move(dome) * (1 - w) * (y < a + 26)[..., None] + locks * np.maximum(w, 0)
    b = npc.Brush(v)
    b.a = out.astype(np.float32)
    if c.get('hat'):
        npc.hat(c, v, b)
    return b.a
