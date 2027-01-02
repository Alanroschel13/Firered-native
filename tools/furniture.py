"""Móveis 3D dos interiores (Blender/bpy).

As medidas são os pixels do desenho original: x para a direita, y para baixo.
A câmera olha a 45 graus, então o topo de um móvel ocupa `yt..ym` na tela e a
frente ocupa `ym..yb`.

python3 tools/furniture.py SAIDA [peça ...]
"""
import bpy, bmesh, math, sys
from pathlib import Path
from math import pi, sin, cos, radians
from mathutils import Vector
import doll
from doll import mat, ball, lathe

K = 2 ** .5
OAK, PINE, WALNUT = (196, 140, 84), (232, 190, 128), (128, 82, 54)
STEEL, WHITE, GREY, DARK = (176, 184, 194), (244, 243, 238), (132, 138, 150), (52, 54, 66)
RED, BLUE, GREEN, YELLOW = (214, 74, 62), (74, 142, 206), (82, 170, 104), (246, 204, 88)
BOOKS = [(206, 70, 62), (70, 120, 190), (82, 158, 96), (236, 190, 82), (236, 232, 222), (150, 92, 160), (222, 132, 66)]
WOODS = {}


def wood(rgb, axis='x'):
    key = rgb, axis
    if key not in WOODS:
        m = mat(rgb, .48).copy()
        t = m.node_tree
        b = t.nodes['Principled BSDF']
        col = b.inputs['Base Color'].default_value[:]
        co, mp = t.nodes.new('ShaderNodeTexCoord'), t.nodes.new('ShaderNodeMapping')
        s = {'x': (.05, .5, .5), 'z': (.5, .5, .05), 'y': (.5, .05, .5)}[axis]
        mp.inputs['Scale'].default_value = s
        n, r = t.nodes.new('ShaderNodeTexNoise'), t.nodes.new('ShaderNodeValToRGB')
        n.inputs['Scale'].default_value, n.inputs['Detail'].default_value = 2.2, 5
        r.color_ramp.elements[0].position, r.color_ramp.elements[1].position = .3, .7
        r.color_ramp.elements[0].color = (*[c * .58 for c in col[:3]], 1)
        r.color_ramp.elements[1].color = (*[min(1, c * 1.22) for c in col[:3]], 1)
        t.links.new(co.outputs['Object'], mp.inputs[0])
        t.links.new(mp.outputs[0], n.inputs['Vector'])
        t.links.new(n.outputs[0], r.inputs[0])
        t.links.new(r.outputs[0], b.inputs['Base Color'])
        WOODS[key] = m
    return WOODS[key]


def glow(rgb, k=1.0):
    m = mat(rgb, .3).copy()
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Emission Color'].default_value = b.inputs['Base Color'].default_value
    b.inputs['Emission Strength'].default_value = k
    return m


def mtl(c, rough=.5):
    return c if isinstance(c, bpy.types.Material) else mat(c, rough)


H = 0   # altura da peça em pixels


def solid(x0, x1, Y0, Y1, Z0, Z1, color, r=.8, rough=.5):
    me = bpy.data.meshes.new('b')
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts:
        v.co = ((x0 + x1) / 2 + v.co.x * (x1 - x0), (Y0 + Y1) / 2 + v.co.y * (Y1 - Y0), (Z0 + Z1) / 2 + v.co.z * (Z1 - Z0))
    r = min(r, .45 * min(x1 - x0, Y1 - Y0, Z1 - Z0))
    if r > .05:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=r, segments=3, profile=.6, affect='EDGES')
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mtl(color, rough))
    me.shade_smooth()
    o = bpy.data.objects.new('b', me)
    bpy.context.scene.collection.objects.link(o)
    return o


def box(x0, x1, yt, ym, yb, color, lift=0, r=.8, rough=.5):
    """Caixa: topo em yt..ym, frente em ym..yb, `lift` pixels acima do chão."""
    Y = (H - yb - lift) * K
    return solid(x0, x1, Y, Y + (ym - yt) * K, lift * K, (lift + yb - ym) * K, color, r, rough)


def face(x0, x1, y0, y1, foot, color, out=.5, r=.25, rough=.5):
    """Placa na frente de um móvel cuja base está em y=foot."""
    Y = (H - foot) * K
    return solid(x0, x1, Y - out, Y + .3, (foot - y1) * K, (foot - y0) * K, color, r, rough)


def plate(x0, x1, y0, y1, lift, color, thick=.5, r=.25, rough=.5):
    """Placa deitada sobre um tampo a `lift` pixels do chão."""
    return solid(x0, x1, (H - y1 - lift) * K, (H - y0 - lift) * K, lift * K - .3, lift * K + thick, color, r, rough)


def at(x, y, lift=0):
    return x, (H - y - lift) * K, lift * K


def sphere(x, y, r, color, lift=0, rough=.5):
    """Bola cujo centro aparece em (x, y)."""
    return ball(None, at(x, y, lift), r, color if not isinstance(color, bpy.types.Material) else WHITE, rough)


def tube(x, y, r, h, color, lift=0, r2=None, rough=.5):
    """Cilindro em pé com a base centrada em (x, y)."""
    r2 = r2 or r
    b = .18 * min(r, r2)
    hh = h * K
    return lathe(None, [(0, r - b, r - b), (b, r, r), (hh - b, r2, r2), (hh, r2 - b, r2 - b)], color, 32, 2, rough, at(x, y, lift))


def column(x, y, r, h, color, lift=0, r2=None, rough=.5):
    """Cilindro empilhado: a base do conjunto está no chão em (x, y)."""
    return tube(x, y - lift, r, h, color, lift, r2, rough)


def books(x0, x1, y0, y1, foot, seed=0, out=.2):
    x, i = x0, seed
    while x < x1 - .9:
        w = 1.25 + (i * 7 % 5) * .22
        h = (i * 5 % 4) * .55
        face(x, min(x + w - .12, x1), y0 + h, y1, foot, BOOKS[i * 3 % 7], out + (i % 3) * .2, .15, .6)
        x += w
        i += 1


def leaf(base, direction, length, width, droop, color, lean=.25):
    """Folha larga e curva que sai de um vaso."""
    d = Vector(direction).normalized()
    side = d.cross(Vector((0, 0, 1))).normalized()
    v, f = [], []
    n = 9
    for i in range(n + 1):
        t = i / n
        p = Vector(base) + d * length * t * (.55 + .45 * t) + Vector((0, 0, length * (lean * 4 * t * (1 - t * droop))))
        w = width * sin(pi * min(1, t * .93 + .07)) ** .75
        v += [p - side * w + Vector((0, 0, .3 * w)), p, p + side * w + Vector((0, 0, .3 * w))]
    for i in range(n):
        for j in (0, 1):
            a = i * 3 + j
            f.append((a, a + 1, a + 4, a + 3))
    o = doll.mesh(None, v, f, color, .42)
    s = o.modifiers.new('s', 'SOLIDIFY')
    s.thickness = .25
    return o


# ---- peças -----------------------------------------------------------------

def plant(d=0):
    column(8, 29.5 + d, 4.3, 6, WHITE, r2=5)
    column(8, 29.5 + d, 5.2, 1.4, (226, 224, 216), 5.4)
    column(8, 29.5 + d, 4.2, .6, (92, 64, 46), 6.4)
    top = at(8, 22.5 + d, 7)
    greens = [(66, 158, 84), (84, 182, 96), (52, 138, 78), (104, 200, 110)]
    for ring, (n, L, w, lean, dr) in enumerate(((7, 9, 2.1, .32, 1.15), (6, 8, 2.0, .55, .95), (5, 5.5, 1.7, .85, .75))):
        for i in range(n):
            a = 2 * pi * (i + ring * .5) / n + .3
            leaf((top[0], top[1], top[2] + ring * 1.6), (cos(a), sin(a) * .9, 0), L, w, dr, greens[(i + ring) % 4], lean)


def sink():
    box(1, 31, 4, 17, 24, (232, 234, 234), r=.8)
    for x0, x1 in ((2.2, 11), (11.6, 20.4), (21, 29.8)):
        face(x0, x1, 18.6, 23.2, 24, (86, 138, 190), .5, .35)
        face(x0 + 3, x1 - 3, 19.3, 20, 24, STEEL, 1.1, .2, .25)
    plate(3.5, 19.5, 6, 15.6, 7, STEEL, .5, .4, .25)
    plate(4.8, 18.2, 7.2, 14.6, 7, (104, 116, 130), .7, .3, .2)
    plate(6, 17, 8.4, 13.6, 7, (150, 162, 176), .8, .3, .2)
    tube(11.5, 6.4, .9, 4.6, STEEL, 7, rough=.2)
    box(10.7, 12.3, 1.2, 4.6, 6.2, STEEL, 10.4, .4, .2)
    for x in (8.6, 14.4):
        tube(x, 6, .8, 1.4, (206, 80, 70) if x < 10 else (70, 120, 200), 7)
    plate(21.2, 29.6, 5.6, 15.2, 7, (58, 60, 70), .4, .4, .25)
    for y in (8.2, 12.8):
        tube(25.4, y, 2.5, .3, (34, 34, 42), 7.3)
        tube(25.4, y, 1.3, .35, (170, 74, 54), 7.3)


def bottle(x, y):
    column(x, y, 2.7, 7.5, (210, 214, 218), rough=.25)
    column(x, y, 2.75, 2.2, RED, 2.5)
    column(x, y, 1.9, 2.2, (84, 92, 110), 8.2)


def cupboard():
    w = wood(OAK, 'z')
    box(1, 24, 11.5, 17, 40, w, r=.7)
    box(.4, 24.6, 10.4, 16.4, 17.8, wood(OAK), 22.6, .5)
    face(2.6, 22.4, 19.6, 30.4, 40, WALNUT, .2)
    for x in (3.4, 13):
        face(x, x + 8.6, 20.4, 29.8, 40, (148, 200, 226), .5, .2, .12)
        face(x + .6, x + 8, 25, 25.5, 40, WHITE, .7, .1)
        for i in range(3):
            face(x + 1 + i * 2.4, x + 2.7 + i * 2.4, 22.6 + i % 2, 24.9, 40, (244, 240, 230) if i != 1 else (222, 120, 96), .75, .2)
            face(x + 1.2 + i * 2.4, x + 2.6 + i * 2.4, 27.2, 29.6, 40, (236, 226, 206) if i else (110, 160, 196), .75, .2)
    for x in (2.6, 12.9):
        face(x, x + 9.5, 31.8, 39, 40, wood((212, 156, 96), 'z'), .6, .4)
    face(11.1, 11.8, 34, 36.6, 40, YELLOW, 1.2)
    face(13.2, 13.9, 34, 36.6, 40, YELLOW, 1.2)
    bottle(28.2, 38.5)


def chair(back, seat=(92, 152, 210), dx=0):
    """Cadeira de lado. back=-1: encosto à esquerda."""
    w = wood(WALNUT)
    m = (lambda a, b: (a + dx, b + dx)) if back < 0 else (lambda a, b: (16 - b + dx, 16 - a + dx))
    for a, y in ((3.2, 15.4), (11.4, 15.4), (3.2, 11), (11.4, 11)):
        x0, x1 = m(a, a + 1.5)
        box(x0, x1, y - 3.6, y - 2.6, y, w, r=.3)
    x0, x1 = m(2.6, 13.4)
    box(x0, x1, 3.6, 10.4, 11.8, w, 3.4, .6)
    x0, x1 = m(3.4, 13)
    box(x0, x1, 3.4, 9.2, 10.4, seat, 4.8, .9, .8)
    x0, x1 = m(2.4, 4.6)
    box(x0, x1, -4.4, 2.4, 11.8, w, 3.4, .7)
    x0, x1 = m(4.2, 5.4)
    box(x0, x1, -3.2, 2.6, 8.4, seat, 5.6, .5, .8)


def chair_up():
    w = wood(WALNUT)
    for x in (2.8, 11.8):
        box(x, x + 1.5, 11.6, 12.6, 15.4, w, r=.3)
    box(2.4, 13.6, 3.6, 11, 12.4, w, 3, .6)
    box(3, 13, 3.6, 10, 11.2, (92, 152, 210), 4.4, .9, .8)
    box(2.4, 13.6, -4, -2, 4.4, w, 3.4, .7)
    box(3.4, 12.6, -2.4, -1.2, 3.8, (92, 152, 210), 4.6, .5, .8)


def table(cloth, x0=1, x1=31, yt=1, ym=26.5, yb=31):
    w = wood(OAK)
    for x in (x0 + 1, x1 - 3.4):
        box(x, x + 2.4, ym - 1, ym + 1, yb, wood(WALNUT, 'z'), r=.4)
    box(x0, x1, yt, ym - .5, ym + 1.4, w, yb - ym - 1.4, .8)
    cloth(yb - ym + .5)


def table_check():
    def cloth(l):
        plate(4, 28, 3.6, 24, l, (240, 246, 250), .35, .2, .85)
        for i in range(4):
            plate(5.4 + i * 5.8, 8.4 + i * 5.8, 3.6, 24, l, (150, 196, 232), .42, .05, .85)
        for j in range(4):
            plate(4, 28, 5 + j * 5, 7.6 + j * 5, l, (122, 176, 222), .46, .05, .85)
            for i in range(4):
                plate(5.4 + i * 5.8, 8.4 + i * 5.8, 5 + j * 5, 7.6 + j * 5, l, (62, 124, 190), .5, .05, .85)
        tube(16, 15.5, 2.2, 2.6, WHITE, l + .4, 2.6)
        for a in range(6):
            sphere(16 + 1.7 * cos(a * 1.05), 11.2 + 1.2 * sin(a * 1.05), 1.25, (236, 96, 96) if a % 2 else (252, 214, 110), l + 3.6, .7)
    table(cloth)


def table_blue():
    def cloth(l):
        plate(6, 26, 4.6, 21, l, (70, 134, 200), .35, .2, .85)
        plate(7.4, 24.6, 6, 19.6, l, (236, 242, 246), .42, .1, .85)
        plate(8.6, 23.4, 7.2, 18.4, l, (150, 202, 236), .5, .1, .85)
        tube(13, 13.4, 1.5, 2, WHITE, l + .5, 1.7)
        tube(13, 13.4, 1.2, .2, (120, 74, 46), l + 2.4)
        tube(19, 12, 2.6, .5, WHITE, l + .5)
        for a in range(3):
            sphere(19 + 1.1 * cos(a * 2.1), 11 + .9 * sin(a * 2.1), 1, (206, 150, 84), l + 1.1, .7)
    table(cloth)


def bed():
    w = wood(WALNUT)
    box(14, 35, 13.5, 16, 24, w, r=1, lift=0)
    box(14, 35, 15, 44, 47, w, r=.8)
    box(14.8, 34.2, 15.5, 43, 46, (238, 240, 244), 3, 1.6, .9)
    box(18.6, 30.6, 16.5, 21.6, 24, (252, 252, 252), 7, 1.7, .9)
    box(13.8, 35.2, 23, 42.6, 46.4, (120, 206, 150), 3.3, 1.9, .9)
    box(13.9, 35.1, 22.4, 25.4, 29, (240, 246, 240), 6, 1, .9)
    for i in range(3):
        plate(14.6, 34.4, 30.4 + i * 4.2, 31.6 + i * 4.2, 6.9, (92, 184, 128), .5, .2, .9)


def shelf(x0, x1, yt, ym, rows, yb, color, axis='z'):
    """Estante: topo yt..ym e prateleiras `rows` = [(y0, y1)]."""
    c = wood(color, axis) if axis else color
    box(x0, x1, yt, ym, yb, c, r=.7)
    for i, (a, b) in enumerate(rows):
        face(x0 + 1.6, x1 - 1.6, a, b, yb, (64, 50, 46), .15, .1)
        books(x0 + 2, x1 - 2, a + .8, b, yb, int(x0) + i * 5)
        face(x0 + 1.2, x1 - 1.2, b, b + .9, yb, c, 1.3, .2)


def shelf_green():
    shelf(1, 31, 11, 21, [(22.5, 28.5), (30, 36.6)], 39, (76, 160, 96), None)
    sphere(7, 15, 2.6, (84, 150, 206), 20, .4)
    tube(7, 17, 1.6, .6, WALNUT, 18)
    for i in range(3):
        plate(20 - i * .3, 27 + i * .2, 13.5, 18.5, 18 + i * .8, BOOKS[i + 1], 1, .2)


def shelf_lab():
    shelf(0, 32, 11.5, 18, [(19.4, 25.4), (27, 32.6)], 39, (226, 226, 234), None)
    for x in (1.6, 16.4):
        face(x, x + 14, 34.2, 38.2, 39, (206, 206, 220), .6, .3)
        face(x + 5.5, x + 8.5, 35.4, 36.1, 39, GREY, 1.2, .2)


def bookcase():
    shelf(1, 15, 13.5, 20, [(21.4, 27.4), (29, 34.8)], 40, (74, 138, 196), None)
    face(2.4, 13.6, 36.4, 39.2, 40, (106, 168, 220), .6, .3)
    plate(4, 11, 15, 18.4, 20, BOOKS[0], 1.2, .2)


def closet():
    box(1, 15, 13, 19, 40, wood((206, 112, 70), 'z'), r=.9)
    for a, b in ((20.4, 30), (31, 39)):
        face(2, 14, a, b, 40, wood((224, 130, 82), 'z'), .7, .5)
        face(3, 4, (a + b) / 2 - 1.4, (a + b) / 2 + 1.4, 40, YELLOW, 1.5, .3, .2)


def pc_bedroom():
    w = wood(PINE)
    box(0, 16, 19, 31, 33.4, w, 4.6, .4)
    for x in (.6, 13.6):
        box(x, x + 1.8, 31, 32.4, 38, wood(OAK, 'z'), r=.3)
    box(2, 14, 10, 17, 27.4, WHITE, 7.6, 1.2)
    face(3.4, 12.6, 18.6, 25.6, 35, DARK, .5, .5)
    face(4.2, 11.8, 19.3, 24.9, 35, glow((60, 150, 170), .5), .8, .4)
    box(2.6, 13.4, 28, 30.4, 31.2, (222, 222, 216), 7.4, .4)
    for i in range(5):
        plate(3.6 + i * 1.9, 5 + i * 1.9, 28.5, 29.8, 8, (150, 156, 166), .5, .1)
    tube(8, 45, .9, 4, GREY)
    tube(8, 45, 3.6, .7, DARK)
    box(3.8, 12.2, 36.6, 42, 43.8, (78, 146, 212), 2.8, 1, .8)


def desk():
    w = wood(PINE)
    box(0, 16, 5, 16, 18, w, 6, .4)
    for x in (.3, 11.8):
        box(x, x + 2.2, 15.4, 17, 24, wood(OAK, 'z'), r=.3)
    plate(2, 7, 8, 14, 8, WHITE, .4, .1)
    plate(8.4, 13, 8.4, 13, 8, (92, 150, 206), 1, .2)
    box(17, 31, 2, 8, 24, wood(OAK, 'z'), r=.7)
    for i in range(3):
        face(18.4, 29.6, 9.2 + i * 4.9, 13.4 + i * 4.9, 24, wood((214, 160, 100)), .7, .4)
        sphere(24, 11.2 + i * 4.9, .6, YELLOW, 24 - 11.2 - i * 4.9, .25)


def television():
    box(1, 15, 24, 34, 39, wood(OAK), r=.6)
    box(1, 15, 13, 20, 33, (70, 74, 88), 6, 1.3, .35)
    face(2.4, 13.6, 21.2, 31.6, 39, glow((86, 158, 190), .45), .6, 1)
    face(2.2, 7.4, 35, 38.2, 39, (150, 196, 224), .5, .3, .2)
    face(8.6, 13.8, 35, 38.2, 39, (150, 196, 224), .5, .3, .2)


def game():
    box(2, 13, 10, 16, 18.4, (226, 226, 232), r=.7)
    plate(4, 11, 11.4, 14, 2.4, (150, 150, 166), .5, .3)
    face(3.4, 5.6, 16.6, 17.6, 18.4, RED, .7, .2)
    box(1.4, 8, 20.2, 22, 22.8, (196, 196, 206), r=.4)
    plate(5.4, 6.8, 20.6, 21.6, .8, RED, .6, .3)


def window():
    face(9.6, 30.4, 10.6, 24, 30, (244, 240, 230), .4, .3)
    for x in (11, 20.7):
        face(x, x + 8.6, 11.8, 22.8, 30, glow((170, 214, 244), .25), .6, .2, .1)
        face(x, x + 8.6, 17, 17.6, 30, WHITE, .9, .1)
    face(8.2, 31.8, 9.4, 10.8, 30, wood(WALNUT), 1.8, .5)
    for s in (0, 1):
        for i in range(4):
            x = 9 + i * 1.5 if s == 0 else 29.6 - i * 1.5
            face(x, x + 1.5, 10.6, 24.2 - i * 1.7, 30, (246, 206, 110) if i % 2 else (236, 190, 90), 1.5, .6, .9)
    face(8.8, 31.2, 23.8, 25, 30, WHITE, 1.6, .3)


def picture():
    face(1.4, 14.6, 9.6, 23, 30, wood(OAK), .8, .5)
    face(3, 13, 11.2, 21.4, 30, (150, 206, 236), 1, .1)
    face(3, 13, 17.4, 21.4, 30, (104, 180, 96), 1.1, .1)
    face(7.4, 12, 15, 18.6, 30, (74, 150, 84), 1.2, .8)
    sphere(5.6, 13.8, 1.1, (252, 226, 120), 16.2, .7).location.y -= 1


def board():
    face(1, 15, 12.6, 23.6, 30, wood((206, 112, 70)), .7, .4)
    face(2.4, 13.6, 14, 22.4, 30, (250, 248, 240), .9, .1)
    for i, c in enumerate((GREY, GREY, GREY, GREY, RED, BLUE)):
        face(3.6 + i % 2 * 5, 7.4 + i % 2 * 5, 15.6 + i // 2 * 2.1, 16.4 + i // 2 * 2.1, 30, c, 1.05, .1)
    face(5.6, 10.4, 11.8, 13.6, 30, YELLOW, 1.4, .4, .3)


def rug():
    plate(2, 14, 2.2, 21.8, 0, (222, 120, 84), .6, .3, .95)
    for a, b in ((3.6, 4.8), (19.2, 20.4)):
        plate(2, 14, a, b, 0, (246, 226, 196), .7, .1, .95)
    plate(4, 12, 7, 17, 0, (204, 94, 66), .7, .2, .95)
    plate(5.6, 10.4, 9, 15, 0, (246, 206, 140), .78, .2, .95)
    for i in range(7):
        for y in (1, 21.4):
            plate(2.4 + i * 1.65, 3.2 + i * 1.65, y, y + 1.6, 0, (246, 226, 196), .4, .1, .95)


def mat_piece(a, b, c):
    def draw():
        plate(11, 37, 4, 20, 0, a, .7, .6, .95)
        plate(12.6, 35.4, 5.4, 18.6, 0, (246, 232, 208), .8, .3, .95)
        plate(13.8, 34.2, 6.5, 17.5, 0, b, .9, .3, .95)
        for i in range(8):
            plate(15 + i * 2.35, 16.3 + i * 2.35, 7.6, 16.4, 0, c, 1, .2, .95)
    return draw


def lab_machine():
    for s in (-1, 1):
        box(16 + s * 11 - 3.4, 16 + s * 11 + 3.4, 36, 41, 47, WHITE, r=1.6)
        box(16 + s * 10 - 2, 16 + s * 10 + 2, 30, 34, 42, (206, 212, 222), r=1)
    column(16, 38, 11.5, 5, (222, 226, 232), r2=12.6, rough=.3)
    column(16, 38, 11.2, 5, (96, 170, 226), 5, rough=.15)
    column(16, 38, 12.6, 3.4, WHITE, 10, r2=11, rough=.3)
    column(16, 38, 9.4, 1, (150, 156, 170), 13.2)
    ball(None, at(16, 24.4, 13.6), (8.6, 8.6, 8.6), (238, 92, 60), .12)
    face(11, 21, 41.4, 46.6, 47, (196, 202, 212), 2, .6)
    for i in range(6):
        face(12.4 + i % 3 * 2.7, 14 + i % 3 * 2.7, 42.6 + i // 3 * 2, 43.8 + i // 3 * 2, 47, (RED, YELLOW, GREEN, BLUE, WHITE, RED)[i], 2.6, .3)


def lab_table():
    box(0, 48, 3, 20, 23.4, WHITE, 3.6, .9)
    plate(2.4, 45.6, 5, 18.4, 7, (112, 190, 130), .5, .4, .85)
    for x in (2, 42.6):
        box(x, x + 3.4, 20.6, 22, 27, GREY, r=.6)


def console(x0, x1, yt, ym, yb, kind):
    box(x0, x1, yt, ym, yb, (228, 230, 234), r=.9)
    w = x1 - x0
    if kind == 0:
        face(x0 + 1.4, x0 + w * .55, ym + 1.6, ym + 8, yb, DARK, .5, .3)
        for i in range(3):
            face(x0 + 2.2, x0 + w * .5, ym + 2.6 + i * 1.8, ym + 3.4 + i * 1.8, yb, glow((RED, BLUE, GREEN)[i], .8), .8, .1)
        face(x0 + w * .62, x1 - 1.4, ym + 1.6, ym + 8, yb, (176, 182, 192), .5, .3)
        face(x0 + 1.4, x1 - 1.4, ym + 10, yb - 2, yb, (196, 200, 210), .5, .4)
        for i in range(9):
            face(x0 + w * .56 + i % 3 * 1.9, x0 + w * .56 + 1.2 + i % 3 * 1.9, ym + 11.4 + i // 3 * 2.2, ym + 12.6 + i // 3 * 2.2, yb, DARK, .9, .15)
    else:
        face(x0 + 1.2, x0 + 7, ym + 1.6, ym + 7.4, yb, glow((40, 92, 70), .4), .6, .4)
        for i in range(4):
            face(x0 + 2 + i * 1.1, x0 + 3 + i * 1.1, ym + 3 + i % 2 * 1.4, ym + 4.4 + i % 2 * 1.4, yb, glow((120, 240, 140), 1), .9, .1)
        face(x0 + 8.4, x1 - 1.2, ym + 1.6, ym + 7.4, yb, (150, 180, 224), .6, .4)
        for i in range(6):
            tube_x = x0 + 2.4 + i % 3 * 2.2
            face(tube_x, tube_x + 1.5, ym + 9.6 + i // 3 * 2.8, ym + 11.2 + i // 3 * 2.8, yb, (RED, YELLOW, BLUE, GREEN, RED, YELLOW)[i], .9, .5)
        face(x0 + 9.4, x1 - 1.4, ym + 9.4, yb - 2, yb, DARK, .5, .3)


def lab_consoles():
    console(0, 15.6, 12, 21, 39.5, 0)
    console(16, 31.6, 18, 24, 39.5, 1)


def monitor():
    box(0, 16, 15, 26, 28.4, wood(PINE), 7, .4)
    box(.6, 15, 3, 9, 20.6, (230, 230, 232), 13, 1.1)
    face(2, 13.4, 10.6, 19, 33.6, DARK, .5, .5)
    face(2.8, 12.6, 11.4, 18.2, 33.6, glow((66, 150, 176), .5), .8, .4)
    box(1.4, 13.6, 21.4, 24, 25, (222, 222, 226), 10, .4)


def heal():
    box(.5, 31.5, 8, 17, 28, (226, 230, 234), r=2, rough=.3)
    box(8, 24, .5, 5.4, 12, WHITE, 16, 1.6, .3)
    face(9.6, 22.4, 6.4, 9.6, 28.6, glow((130, 196, 240), .8), 4.4, .4)
    plate(8.6, 23.4, 9, 20, 9.6, (64, 70, 92), 3.2, .8, .3)
    for i in range(6):
        x, y = 12.6 + i % 2 * 6.8, 10.4 + i // 2 * 3.4
        sphere(x, y, 1.5, (226, 72, 64), 12.6, .25)
        plate(x - 2, x + 2, y - .6, y + 1.8, 11.6, (80, 190, 110), .5, .6)
    for s in (0, 1):
        x = 2 if s == 0 else 25.4
        box(x, x + 4.6, 9, 14, 20, (250, 250, 250), 8, 1.4, .3)
        face(x + 1, x + 3.6, 15.4, 18.4, 28, YELLOW, .9, .5)
    face(12, 20, 20.6, 22.8, 28, (232, 82, 70), .9, .3)
    face(14.9, 17.1, 18.8, 24.8, 28, (232, 82, 70), 1, .3)


def center_pc():
    box(0, 16, 30, 35, 40, (110, 116, 130), r=.8)
    box(.4, 15.6, 8.6, 17, 36, (232, 232, 230), 4, 1.6)
    face(1.6, 14.4, 18.4, 27, 40, DARK, .5, .7)
    face(2.6, 13.4, 19.3, 26, 40, glow((70, 170, 190), .6), .9, .5)
    box(1, 15, 28, 31.4, 33, (206, 210, 216), 6, .7)
    for i in range(10):
        plate(2.4 + i % 5 * 2.3, 4.2 + i % 5 * 2.3, 28.7 + i // 5 * 1.4, 29.7 + i // 5 * 1.4, 7.6, WHITE if i % 3 else RED, .5, .15)


def stool(color, dark):
    def draw():
        for x in (1.8, 12):
            box(x, x + 2.2, 11, 12.6, 15.4, DARK, r=.3)
        box(1, 15, .6, 11, 14, (238, 238, 236), 1.4, 1, .4)
        box(1.4, 14.6, .6, 10.2, 12, color, 3.4, 1.8, .75)
        sphere(8, 4.6, .8, dark, 5, .8)
    return draw


def glass_table():
    for x in (2.6, 26.8):
        box(x, x + 2.6, 24, 26.4, 31, GREY, r=.6)
    box(1, 31, 1, 24.6, 27.4, WHITE, 3.6, 3, .3)
    plate(3.8, 28.2, 3, 22, 6.4, (166, 212, 236), .5, 1.2, .08)
    for i in range(3):
        o = plate(9 + i * 5, 10.4 + i * 5 + i % 2, 4.4, 20.6, 6.4, (226, 242, 250), .55, .1, .08)
    for a, c in ((0, RED), (1, BLUE)):
        plate(7 + a * 8, 13 + a * 8, 8 + a * 3, 15 + a * 3, 6.5, c, .9, .2)
        plate(7.8 + a * 8, 12.2 + a * 8, 9.2 + a * 3, 11 + a * 3, 6.5, WHITE, 1, .1)


def wall_map():
    face(4, 28, 12.4, 23.6, 30, wood(WALNUT), .8, .4)
    face(5.6, 26.4, 13.8, 22.2, 30, (128, 196, 234), 1, .1)
    for x0, x1, y0, y1 in ((7, 11, 14.8, 17.6), (9.6, 12, 17.4, 21), (15, 18.4, 15, 17), (16, 18.4, 17, 20.6), (18, 24.6, 14.6, 18), (22.4, 25, 19, 21)):
        face(x0, x1, y0, y1, 30, (98, 182, 100), 1.2, .6)


def wall_screen():
    face(3, 28.6, 9, 23.8, 30, (74, 80, 98), 1.4, .9, .3)
    face(4.6, 27, 10.4, 22.4, 30, glow((52, 110, 140), .45), 1.6, .5, .1)
    for i in range(4):
        face(6.4, 14 + i * 2 % 5 * 2, 12.6 + i * 2.2, 13.3 + i * 2.2, 30, glow((150, 226, 236), .9), 1.75, .1)
    face(19.6, 25, 12.6, 20, 30, glow((232, 110, 96), .6), 1.75, .5)


def bouquet():
    column(7.6, 34.5, 3.2, 3.6, (226, 186, 92), 0, 4.2, .4)
    for a in range(7):
        t = a * .9
        ball(None, at(7.6 + 3.4 * cos(t), 30.4 + 2 * sin(t), 3.6), (1.7, 1.7, 1.1), (70, 158, 82), .7)
    for a in range(11):
        t, r = a * 2.4, 1.3 * a ** .5
        sphere(7.6 + r * cos(t), 26 + r * .8 * sin(t), 1.65, ((246, 120, 120), (252, 248, 244), (120, 176, 236), (250, 212, 110))[a % 4], 5, .8)


def mart_fridge():
    for s in (0, 24):
        box(s + .4, s + 23.6, 14.4, 21, 39.6, (232, 236, 238), r=.9, rough=.35)
        face(s + 1.2, s + 22.8, 21.4, 23.6, 39.6, (74, 176, 112), .7, .4)
        face(s + 2, s + 22, 24, 33, 39.6, (60, 76, 96), .2, .2)
        for j in range(2):
            for i in range(7):
                c = BOOKS[(i // 2 + j * 2 + s // 12) % 7]
                face(s + 2.8 + i * 2.7, s + 5 + i * 2.7, 25 + j * 4.2, 28 + j * 4.2, 39.6, c, .6, .6, .35)
            face(s + 2, s + 22, 28 + j * 4.2, 28.7 + j * 4.2, 39.6, WHITE, .9, .15)
        face(s + 1.2, s + 22.8, 34.2, 38.8, 39.6, (84, 158, 214), .9, .5, .3)
        face(s + 1.2, s + 22.8, 36, 36.8, 39.6, WHITE, 1, .1)


def mart_shelf():
    for s in (0, 1):
        m = (lambda a, b: (a, b)) if s == 0 else (lambda a, b: (32 - b, 32 - a))
        x0, x1 = m(.6, 15.6)
        box(x0, x1, 12, 55, 61, (226, 230, 232), r=.9, rough=.35)
        x0, x1 = m(11, 15.6)
        box(x0, x1, 9.6, 46, 55, WHITE, 6, .9, .35)
        x0, x1 = m(.6, 15.6)
        face(x0, x1, 57.4, 58.4, 61, RED, .5, .2)
        for j in range(9):
            for i in range(2):
                x0, x1 = m(2 + i * 4.4, 5.6 + i * 4.4)
                c = BOOKS[(j // 2 + i * 3 + s) % 7]
                box(x0, x1, 14 + j * 4.4, 16.2 + j * 4.4, 18.6 + j * 4.4, c, 6, .6, .35)
        for j in range(3):
            x0, x1 = m(1, 10.6)
            plate(x0, x1, 25.6 + j * 13, 26.4 + j * 13, 6, (110, 176, 224), 2.2, .2)


def glass_counter(x0, x1, yt, ym, yb):
    box(x0, x1, yt, ym, yb, wood(PINE), r=.6)
    plate(x0 + .8, x1 - .8, yt + .8, ym - .5, yb - ym, (176, 216, 236), .7, .4, .08)
    n = int((x1 - x0) // 7)
    for i in range(n):
        plate(x0 + 3 + i * 7, x0 + 4.2 + i * 7, yt + 1.4, ym - 1.2, yb - ym, (232, 246, 252), .75, .1, .08)
    face(x0 + .8, x1 - .8, ym + .6, yb - 1.8, yb, (150, 200, 230), .5, .3, .1)
    for i in range(int((x1 - x0 - 3) // 3.1)):
        x = x0 + 2.2 + i * 3.1
        face(x, x + 2.1, yb - 4.6, yb - 2.1, yb, ((226, 72, 64), (92, 110, 206), (246, 200, 90), (150, 96, 190), (240, 240, 240))[i % 5], .75, .7, .3)
    face(x0, x1, yb - 1.9, yb, yb, wood(OAK), .9, .3)


def mart_counter():
    glass_counter(0, 48, 12.4, 23, 31)
    box(1, 13, 1.4, 7.6, 13, (230, 186, 110), 4, .5, .8)
    plate(6, 8, 1.6, 7.4, 9.4, (246, 226, 170), .4, .1)
    plate(20.6, 27.4, 14.6, 21.6, 8, (250, 246, 232), 1, .2)
    for i in range(3):
        plate(21.8, 26.2, 16 + i * 1.7, 16.6 + i * 1.7, 9, GREY, .3, .05)


def mart_glass():
    glass_counter(0, 32, 12.4, 23, 31)


def mart_register():
    box(1, 15, 9, 54, 62.5, (236, 238, 236), r=.9, rough=.4)
    plate(2.2, 13.8, 27.4, 53, 8.5, (176, 220, 240), .5, .5, .1)
    plate(4.6, 11.4, 32.6, 39, 8.7, (250, 226, 190), .5, .2)
    box(4.6, 14.8, 11.6, 20, 27, (214, 218, 222), 8.5, 1, .4)
    face(5.6, 13.8, 21.6, 25.6, 35.6, (84, 96, 116), .5, .4)
    for i in range(6):
        plate(5.8 + i % 3 * 2.7, 7.8 + i % 3 * 2.7, 14.6 + i // 3 * 2.4, 16.2 + i // 3 * 2.4, 15.4, (RED, WHITE, WHITE, GREEN, WHITE, YELLOW)[i], .6, .2)
    box(5.4, 10.6, 8.6, 10, 15, (88, 176, 206), 15.6, .6, .3)


def statue():
    s = (150, 154, 160)
    box(1.4, 14.6, 17, 23, 31.4, (126, 130, 140), r=.8)
    box(.8, 15.2, 16.4, 23.6, 25, (164, 168, 176), 6.6, .6)
    face(4, 12, 26, 29.8, 31.4, (228, 198, 112), .6, .3, .25)
    c = at(8, 20.4, 8)
    def e(x, y, z, r, col=s, rot=None):
        ball(None, (c[0] + x, c[1] + y, c[2] + z), r, col, .45, None, rot)
    e(0, 0, 5, (4.9, 4, 5.6))
    e(0, -3, 4.6, (3.3, 1.8, 4), (180, 184, 188))
    e(0, -.6, 12, (4.3, 3.8, 3.6))
    e(0, -3.9, 11, (2, 1.7, 1.4), (176, 180, 184))
    for k in (-1, 1):
        e(k * 3.1, .2, 15.4, (1.2, 1, 2.3), s, (0, k * .35, 0))
        e(k * 1.7, -3.7, 12.9, .6, (60, 62, 72))
        e(k * 4.6, -1.6, 6.4, (1.4, 1.6, 3.2), s, (0, -k * .35, 0))
        e(k * 2.9, -2.4, .9, (1.9, 2.8, 1.3))


def trash():
    column(8, 11, 5.4, 9, (150, 156, 168), 0, 6.2, .3)
    column(8, 11, 6.5, 1.4, (206, 210, 218), 8.4, 6.5, .25)
    column(8, 11, 4.9, .4, (44, 44, 54), 9.6)
    for i in range(9):
        a = pi + i * pi / 8
        x, y, _ = at(8, 11)
        solid(x + 5.9 * cos(a) - .3, x + 5.9 * cos(a) + .3, y + 5.9 * sin(a) - .3, y + 5.9 * sin(a) + .3, 1, 11, (120, 126, 140), .1)


def bush():
    tube(8, 28, 1.5, 4, (116, 78, 52))
    c = at(8, 28, 3)
    import random
    q = random.Random(4)
    for i in range(70):
        t = i / 69
        z = t * 19
        r = 6.6 * (sin(pi * min(1, .16 + t * .84)) ** .6)
        a = i * 2.4
        g = .75 + .3 * t
        ball(None, (c[0] + r * cos(a), c[1] + r * sin(a) * .9, c[2] + z + 1), (2.5, 2.5, 2), tuple(int(v * g) for v in ((96, 190, 84), (78, 170, 78), (116, 206, 92))[i % 3]), .75, None, (q.random(), q.random(), 0), 12)
    ball(None, (c[0], c[1], c[2] + 10), (6.2, 5.8, 9.6), (44, 120, 62), .8)


def quiz():
    box(1, 23, 3, 9, 31.4, (196, 184, 226), r=1.2, rough=.35)
    box(8, 16.4, -1, 3, 12, (246, 246, 252), 18, .8, .3)
    for x in (2.4, 17):
        face(x, x + 4.8, 10.2, 12.6, 31.4, WHITE, .7, .4)
    c = at(12, 31.4)
    face(7.6, 16.6, 9.8, 18, 31.4, (74, 70, 96), .9, 2, .3)
    face(9.4, 14.8, 11.4, 16.4, 31.4, glow((150, 130, 240), .8), 1.5, 1.6)
    for x, k in ((6, (238, 84, 80)), (18, (96, 96, 236))):
        o = sphere(x, 19, 1.9, k, 12.4, .2)
        o.location.y -= .6
    face(10, 14, 18.8, 21, 31.4, DARK, .8, .3)
    face(3.6, 20.4, 23.4, 27.6, 31.4, DARK, .6, .4)
    for i in range(14):
        face(4.6 + i % 7 * 2.2, 6.2 + i % 7 * 2.2, 24 + i // 7 * 1.8, 25.2 + i // 7 * 1.8, 31.4, glow((110, 226, 180), .5), .9, .15)
    tube(27.6, 27, 2.6, 13, (190, 178, 222), 0, 2.4, .3)
    sphere(27.6, 13, 2.4, (226, 220, 244), 14, .3)


def merge(shadow, clean, path):
    """Junta a peça limpa com a sombra, sem o escurecido geral do chão."""
    import numpy as np
    from PIL import Image
    from scipy.ndimage import gaussian_filter, grey_dilation
    a = np.array(Image.open(clean).convert('RGBA')).astype(np.float32) / 255
    s = np.array(Image.open(shadow).convert('RGBA')).astype(np.float32)[..., 3] / 255
    solid_ = a[..., 3] > .02
    # O chão devolve luz para a peça: usa a luz da cena completa.
    lit = np.array(Image.open(shadow).convert('RGBA')).astype(np.float32)[..., :3] / 255
    core = (a[..., 3] > .99).astype(np.float32)[..., None]
    blur = lambda v: np.stack([gaussian_filter(v[..., k], 2.5) for k in range(v.shape[-1])], -1)
    a[..., :3] = np.where(core > 0, lit, np.clip(a[..., :3] * (blur(lit * core) + .01) / (blur(a[..., :3] * core) + .01), 0, 1))
    s = np.where(solid_, 0, s)
    s = np.where(solid_, grey_dilation(s, (7, 7)), s)
    s = np.clip((s - .2) * 1.1, 0, .47)
    h, w = s.shape
    y, x = np.mgrid[:h, :w]
    s = gaussian_filter(s, 1) * np.clip(np.minimum(np.minimum(x + 1, w - x), np.minimum(y + 1, h - y)) / 14, 0, 1)
    o = a[..., 3]
    out = o + s * (1 - o)
    rgb = (a[..., :3] * o[..., None] + np.array([.13, .08, .1]) * (s * (1 - o))[..., None]) / np.maximum(out, 1e-4)[..., None]
    Image.fromarray((np.dstack([rgb, out]).clip(0, 1) * 255 + .5).astype(np.uint8)).save(path, optimize=True)


# nome: (layout, x, y, largura e altura em blocos), retângulo que identifica o objeto
# [e o que apaga], parede em y, função
PIECES = {
    'window': ((1, 7, 0, 2, 2), [(8, 9, 32, 25)], 29, window),
    'sink': ([(1, 1, 1, 2, 2), (11, 8, 1, 2, 2)], [(0, 0, 32, 25)], 7, sink),
    'cupboard': ([(1, 3, 0, 2, 3), (11, 2, 0, 2, 3)], [(0, 11, 32, 42)], 29, cupboard),
    'rug': ((1, 10, 2, 1, 2), [(1, 0, 15, 24)], 0, rug),
    'plant': ((5, 0, 11, 1, 2), [(0, 3, 16, 32)], 0, plant),
    'plant_up': ((8, 1, 0, 1, 3), [(0, 11, 16, 40), (0, 7, 16, 40)], 0, lambda: plant(8)),
    'table': ((1, 6, 4, 2, 2), [(0, 0, 32, 32)], 0, table_check),
    'chair_l': ([(1, 5, 4, 1, 1), (190, 9, 3, 1, 1), (190, 9, 2, 1, 1)], [(0, 0, 16, 16)], 0, lambda: chair(-1)),
    'chair_r': ([(1, 8, 4, 1, 1), (190, 3, 3, 1, 1)], [(0, 0, 16, 16)], 0, lambda: chair(1)),
    'chair_up': ([(190, 1, 6, 1, 1), (190, 1, 2, 1, 1)], [(0, 0, 16, 16)], 0, chair_up),
    'mat': ((8, 6, 8, 3, 2), [(10, 3, 38, 21)], 0, mat_piece((176, 52, 50), (206, 74, 64), (222, 98, 80))),
    'mat_blue': ((12, 7, 18, 3, 2), [(10, 3, 38, 21)], 0, mat_piece((44, 92, 156), (70, 134, 200), (96, 162, 222))),
    'pc': ((2, 1, 0, 1, 3), [(0, 10, 16, 48)], 29, pc_bedroom),
    'desk': ((2, 2, 1, 2, 2), [(0, 2, 32, 25)], 13, desk),
    'shelf': ((2, 4, 0, 2, 3), [(0, 10, 32, 40)], 29, shelf_green),
    'bed': ((2, 1, 4, 3, 3), [(12, 13, 37, 48)], 0, bed),
    'tv': ([(2, 6, 3, 1, 3), (1, 6, 0, 1, 3)], [(0, 12, 16, 40)], 0, television),
    'game': ((2, 6, 5, 1, 2), [(0, 9, 16, 24)], 0, game),
    'board': ((2, 11, 0, 1, 2), [(0, 11, 16, 25)], 29, board),
    'table2': ((11, 5, 4, 2, 2), [(0, 0, 32, 32)], 0, table_blue),
    'chair2_l': ((11, 4, 4, 1, 1), [(0, 0, 16, 16)], 0, lambda: chair(-1, (226, 126, 88))),
    'chair2_r': ((11, 7, 4, 1, 1), [(0, 0, 16, 16)], 0, lambda: chair(1, (226, 126, 88))),
    'bookcase': ((11, 1, 0, 1, 3), [(0, 13, 16, 41)], 29, bookcase),
    'closet': ((11, 10, 0, 1, 3), [(0, 12, 16, 41)], 29, closet),
    'picture': ((11, 4, 0, 1, 2), [(0, 8, 16, 24)], 29, picture),
    'lab_shelf': ([(5, 9, 0, 2, 3), (5, 0, 7, 1, 3, 1)], [(0, 10, 32, 40)], 29, shelf_lab),
    'lab_machine': ((5, 1, 3, 2, 3), [(0, 8, 32, 48)], 0, lab_machine),
    'lab_table': ((5, 8, 4, 3, 2), [(0, 2, 48, 29)], 0, lab_table),
    'lab_console': ((5, 0, 0, 2, 3), [(0, 11, 32, 41)], 29, lab_consoles),
    'heal': ([(8, 5, 1, 2, 2), (297, 2, 8, 2, 2)], [(0, 0, 32, 29)], 13, heal),
    'center_pc': ((8, 11, 0, 1, 3), [(0, 8, 16, 41)], 29, center_pc),
    'stool_y': ((8, 11, 5, 1, 1), [(0, 0, 16, 16)], 0, stool((250, 212, 92), (222, 160, 60))),
    'stool_b': ((8, 12, 5, 1, 1), [(0, 0, 16, 16)], 0, stool((104, 180, 236), (60, 126, 190))),
    'glass': ((8, 11, 6, 2, 2), [(0, 0, 32, 32)], 0, glass_table),
    'map': ((8, 12, 0, 2, 2), [(3, 11, 29, 24)], 29, wall_map),
    'screen': ((8, 7, 0, 2, 2), [(2, 8, 29, 25)], 29, wall_screen),
    'bouquet': ((8, 4, 1, 1, 3), [(2, 21, 14, 37)], 0, bouquet),
    'mart_fridge': ((10, 7, 0, 3, 3), [(0, 14, 48, 41)], 29, mart_fridge),
    'mart_shelf': ((10, 7, 3, 2, 4), [(0, 9, 32, 64)], 0, mart_shelf),
    'mart_counter': ((10, 0, 3, 3, 2), [(0, 0, 48, 32)], 0, mart_counter),
    'mart_glass': ((10, 1, 5, 2, 2), [(0, 11, 32, 32)], 0, mart_glass),
    'lab_monitor': ((5, 2, 1, 1, 2), [(0, 0, 16, 29)], 13, monitor),
    'mart_register': ((10, 3, 1, 1, 4), [(0, 8, 16, 64)], 0, mart_register),
    'statue': ((15, 4, 15, 1, 2), [(0, 0, 16, 32)], 0, statue),
    'trash': ((25, 1, 10, 1, 1), [(0, 0, 16, 16)], 0, trash),
    'bush': ((15, 5, 2, 1, 2), [(0, 7, 16, 32)], 0, bush),
    'quiz': ((36, 1, 1, 2, 2), [(0, 0, 32, 32)], 13, quiz),
}


# Retângulo que identifica a peça, quando o contorno do desenho não a fecha.
CORE = {'mat': (13, 6, 35, 18), 'mat_blue': (13, 6, 35, 18), 'lab_monitor': (0, 1, 16, 28)}
# Fundo por baixo de cada bloco da peça, quando não dá para adivinhar pelo desenho.
UNDER = {
    'table': [69] * 4, 'chair_l': [69], 'chair_r': [69], 'tv': [1, 68, 69], 'game': [69, 69], 'bed': [1] * 9, 'rug': [9, 1],
    'lab_machine': [649] * 6, 'lab_table': [649] * 6, 'table2': [265] * 4, 'chair2_l': [265], 'chair2_r': [265],
    'glass': [641] * 4, 'stool_y': [641], 'stool_b': [641], 'mart_shelf': [641] * 8, 'mart_register': [645, 641, 641, 641],
    'mart_counter': [641] * 6, 'mart_glass': [641] * 4, 'heal': [684, 684, 656, 656],
    'quiz': [651, 651, 649, 649],
}


# Blocos que juntam o pé de uma árvore e a copa da próxima: conjunto -> bloco -> (fundo, partes).
MANUAL = {0x82d4dbc: {**{b: (648, [('bush', 0, 0)]) for b in (647, 663)}, **{b: (642, [('bush', 0, 0)]) for b in (645, 646)},
                      698: (650, [('bush', 0, 0)]), 699: (650, [('bush', 0, 0)]), 702: (649, [('bush', 1, 0)]), 661: (642, [('bush', 1, 0)]), 703: (649, [('bush', 1, 0)]),
                      653: (642, [('bush', 1, 0), ('bush', 0, 0)])}}


def render(name, out):
    global H
    shape, rects, wall, draw = PIECES[name]
    _, _, _, w, h = shape[0] if isinstance(shape, list) else shape
    H = h * 16
    doll.reset()
    doll.MATS.clear()
    WOODS.clear()
    doll.PITCH = radians(45)
    s = bpy.context.scene
    s.cycles.samples = 40
    doll.frame(w * 16, h * 16, 0)
    cam = s.camera
    cam.location = Vector((w * 8, 0, 0)) + Vector((0, 1, 1)) * (H / 2 / K) + Vector((0, -1, 1)) * 100
    cam.data.clip_end = 1000
    for lo, hi, Y in (((-60, -60, 0), (w * 16 + 60, (H - wall) * K if wall else 300, 0), None),) + \
            ((((-60, (H - wall) * K, 0), (w * 16 + 60, (H - wall) * K, 90), 1),) if wall else ()):
        v = [(lo[0], lo[1], lo[2]), (hi[0], lo[1] if Y else lo[1], lo[2]), (hi[0], hi[1], hi[2]), (lo[0], hi[1], hi[2])]
        o = doll.mesh(None, v, [(0, 1, 2, 3)], (210, 205, 200))
        o.is_shadow_catcher = True
    draw()
    files = [str(Path(out) / f'{name}.{k}.tmp.png') for k in range(2)]
    for path, hide in zip(files, (False, True)):
        for o in s.objects:
            if o.is_shadow_catcher:
                o.hide_render = hide
        s.render.filepath = path
        bpy.ops.render.render(write_still=True)
    merge(*files, Path(out) / f'{name}.png')
    for path in files:
        Path(path).unlink()


if __name__ == '__main__':
    import subprocess
    out = sys.argv[1]
    Path(out).mkdir(parents=True, exist_ok=True)
    todo = sys.argv[2:] or list(PIECES)
    if len(todo) > 8:
        # Um processo do Blender por núcleo.
        jobs = [subprocess.Popen([sys.executable, __file__, out, *part]) for part in (todo[i::8] for i in range(8)) if part]
        sys.exit(max(j.wait() for j in jobs))
    for name in todo:
        render(name, out)
