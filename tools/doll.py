"""Boneco 3D articulado dos personagens (Blender/bpy). 1 unidade = 1 pixel do GBA.

O corpo olha para -Y, com os pés em z=0. Cada personagem é um dicionário de
cores e peças (tools/cast.py).
"""
import bpy, math
from mathutils import Matrix, Vector
from math import sin, cos, pi, radians

PITCH = radians(9)     # a folha de referência é vista quase de frente
BODY = .86
INK = (30, 24, 34)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    c = s.cycles
    c.device, c.samples, c.use_denoising, c.max_bounces = 'CPU', 8, False, 3
    c.use_adaptive_sampling = False
    s.render.film_transparent = True
    s.render.use_persistent_data = True
    s.render.threads_mode, s.render.threads = 'FIXED', 1
    s.view_settings.view_transform = 'Standard'
    s.render.image_settings.color_mode = 'RGBA'
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.80, .88, 1, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = .86
    s.world = w
    for direction, power, angle, color in (((.5, .95, -.95), 2.0, 16, (1, .96, .89)),
                                           ((-.7, .5, -.35), .6, 60, (.8, .9, 1))):
        sun = bpy.data.lights.new('sun', 'SUN')
        sun.energy, sun.angle, sun.color = power, radians(angle), color
        o = bpy.data.objects.new('sun', sun)
        o.rotation_euler = Vector(direction).to_track_quat('-Z', 'Y').to_euler()
        s.collection.objects.link(o)
    cam = bpy.data.cameras.new('cam')
    cam.type = 'ORTHO'
    o = bpy.data.objects.new('cam', cam)
    s.collection.objects.link(o)
    s.camera = o


def lines():
    """Material que grava peça, profundidade e inclinação para desenhar os contornos."""
    m = bpy.data.materials.new('lines')
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    new = t.nodes.new
    out, emit, mix = new('ShaderNodeOutputMaterial'), new('ShaderNodeEmission'), new('ShaderNodeCombineColor')
    info, cam = new('ShaderNodeObjectInfo'), new('ShaderNodeCameraData')
    a, b = new('ShaderNodeMath'), new('ShaderNodeMath')
    a.operation, a.inputs[1].default_value = 'DIVIDE', 255
    b.operation, b.inputs[1].default_value = 'DIVIDE', 160
    t.links.new(info.outputs['Object Index'], a.inputs[0])
    t.links.new(cam.outputs['View Z Depth'], b.inputs[0])
    t.links.new(a.outputs[0], mix.inputs[0])
    t.links.new(b.outputs[0], mix.inputs[1])
    t.links.new(mix.outputs[0], emit.inputs[0])
    t.links.new(emit.outputs[0], out.inputs[0])
    return m


def frame(w, h, foot, scale=4):
    """Tela de w x h pixels do GBA, com os pés a `foot` pixels da base."""
    s = bpy.context.scene
    s.render.resolution_x, s.render.resolution_y = w * scale, h * scale
    cam = s.camera
    cam.data.ortho_scale = max(w, h)
    up = h / 2 - foot
    cam.rotation_euler = (pi / 2 - PITCH, 0, 0)
    cam.location = Vector((0, -cos(PITCH) * 80, sin(PITCH) * 80)) + Vector((0, sin(PITCH), cos(PITCH))) * up


MATS = {}
PART = {}        # cor -> número da peça


def mat(rgb, rough=.62):
    key = (*rgb, rough)
    if key not in MATS:
        m = bpy.data.materials.new('m')
        m.use_nodes = True
        b = m.node_tree.nodes['Principled BSDF']
        lin = [((v / 255 + .055) / 1.055) ** 2.4 if v > 10 else v / 255 / 12.92 for v in rgb]
        b.inputs['Base Color'].default_value = (*lin, 1)
        b.inputs['Roughness'].default_value = rough
        b.inputs['Specular IOR Level'].default_value = .25
        MATS[key] = m
    return MATS[key]


def joint(parent, at=(0, 0, 0)):
    o = bpy.data.objects.new('j', None)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    o.location = at
    return o


def mesh(parent, verts, faces, color, rough=.62):
    me = bpy.data.meshes.new('m')
    me.from_pydata(verts, [], faces)
    me.update()
    me.shade_smooth()
    me.materials.append(mat(color, rough))
    o = bpy.data.objects.new('m', me)
    bpy.context.scene.collection.objects.link(o)
    o.parent = parent
    o.pass_index = PART.get(tuple(color)) or PART.setdefault(tuple(color), 1 + len(PART) % 250)
    return o


def lathe(parent, rings, color, n=28, power=2.0, rough=.62, at=(0, 0, 0)):
    """Anéis (z, rx, ry[, dy]) ligados de baixo para cima e fechados nas pontas."""
    v, f = [], []
    for r in rings:
        z, rx, ry = r[:3]
        dy = r[3] if len(r) > 3 else 0
        for i in range(n):
            a = 2 * pi * i / n
            c, s = cos(a), sin(a)
            c = math.copysign(abs(c) ** (2 / power), c)
            s = math.copysign(abs(s) ** (2 / power), s)
            v.append((at[0] + rx * c, at[1] + ry * s + dy, at[2] + z))
    for j in range(len(rings) - 1):
        for i in range(n):
            f.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
    f.append(tuple(range(n))[::-1])
    f.append(tuple((len(rings) - 1) * n + i for i in range(n)))
    return mesh(parent, v, f, color, rough)


def ball(parent, at, r, color, rough=.62, cut=None, rot=None, n=28):
    """Elipsoide. cut(x,y,z unitários) devolve False para descartar o vértice."""
    r = (r, r, r) if isinstance(r, (int, float)) else r
    v, f, keep = [], [], {}
    m = n // 2
    R = Matrix.Identity(3) if rot is None else Matrix.Rotation(rot[0], 3, 'X') @ Matrix.Rotation(rot[1], 3, 'Y') @ Matrix.Rotation(rot[2], 3, 'Z')
    for j in range(m + 1):
        for i in range(n):
            p, a = pi * j / m, 2 * pi * i / n
            u = (sin(p) * cos(a), sin(p) * sin(a), cos(p))
            if cut is None or cut(*u):
                keep[j, i] = len(v)
                q = R @ Vector((u[0] * r[0], u[1] * r[1], u[2] * r[2]))
                v.append((q.x + at[0], q.y + at[1], q.z + at[2]))
    for j in range(m):
        for i in range(n):
            q = [(j, i), (j + 1, i), (j + 1, (i + 1) % n), (j, (i + 1) % n)]
            if all(k in keep for k in q):
                f.append([keep[k] for k in q])
    return mesh(parent, v, f, color, rough)


def limb(parent, a, b, ra, rb, color, rough=.62, n=14):
    """Cápsula afilada de a até b."""
    a, b = Vector(a), Vector(b)
    d = b - a
    L = d.length
    q = d.to_track_quat('Z', 'Y').to_matrix()
    prof = [(-ra * cos(t), ra * sin(t)) for t in (0.05, .5, 1.0, 1.4)]
    prof += [(L * k, ra + (rb - ra) * k) for k in (.25, .5, .75)]
    prof += [(L + rb * sin(t), rb * cos(t)) for t in (0.1, .5, 1.0, 1.5)]
    v, f = [], []
    for z, r in prof:
        for i in range(n):
            p = a + q @ Vector((r * cos(2 * pi * i / n), r * sin(2 * pi * i / n), z))
            v.append(p[:])
    for j in range(len(prof) - 1):
        for i in range(n):
            f.append((j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i))
    f.append(tuple(range(n))[::-1])
    f.append(tuple((len(prof) - 1) * n + i for i in range(n)))
    return mesh(parent, v, f, color, rough)


def shade(c, k):
    return tuple(int(max(0, min(255, v * k))) for v in c)


SKIN = (250, 205, 168)


class Doll:
    def __init__(self, c):
        self.c = c
        g = c.get
        self.scale = g('scale', 1)
        wide = self.wide = g('wide', 1)
        skin = self.skin = g('skin', SKIN)
        top, sleeve = c['top'], g('sleeve', c['top'])
        pants, shoe = g('pants', (70, 84, 130)), g('shoe', (74, 56, 50))
        self.root = joint(None)
        self.body = joint(self.root, (0, 0, 5.4))        # quadril
        self.chest = joint(self.body)
        self.head = joint(self.chest, (0, 0, 6.2))
        b = self.chest
        # tronco
        w = 4.15 * wide
        belly = g('belly', 0)
        lathe(b, [(-1.0, w * .72, 2.2), (-.3, w * .92 + belly * .6, 2.6 + belly), (1.2, w * .96 + belly, 2.75 + belly * 1.2),
                  (3.0, w * .98 + belly * .5, 2.7 + belly * .6), (4.6, w * .95, 2.5), (5.8, w * .72, 2.1), (6.6, 1.7, 1.5)], top, power=2.5)
        if not g('skirt') and not g('robe'):
            lathe(b, [(-1.5, w * .70, 2.2), (-.9, w * .93 + belly * .5, 2.65 + belly * .8), (.25, w * .96 + belly * .6, 2.78 + belly)], pants, power=2.5)
        if g('belt'):
            lathe(b, [(0, w * .98 + belly, 2.9 + belly * 1.15), (.8, w * .99 + belly, 2.95 + belly * 1.15)], g('belt'), power=2.5)
        if g('inner'):       # camisa por baixo de jaqueta ou jaleco aberto
            lathe(b, [(-.2, w * .42, 1.0, -2.0 - belly), (2.5, w * .40, 1.0, -2.0 - belly * .8), (5.0, w * .34, .9, -1.75), (6.2, .9, .8, -1.2)], g('inner'), power=3)
        if g('zip'):
            lathe(b, [(-.1, .62, 1.0, -2.1), (2.5, .62, 1.0, -2.05), (4.8, .6, .9, -1.85)], g('zip'), power=4)
        if g('stripe'):
            lathe(b, [(2.0, w * 1.0 + belly * .9, 2.82 + belly), (3.3, w * 1.0 + belly * .6, 2.8 + belly * .7)], g('stripe'), power=2.5)
        if g('apron'):
            lathe(b, [(-2.6, w * .72, 1.0, -2.1), (1, w * .74, 1.0, -2.25), (4.2, w * .5, .9, -1.9)], g('apron'), power=3.2)
        if g('tie'):
            limb(b, (0, -2.75, 5.0), (0, -3.15, 2.0), .45, .7, g('tie'))
        if g('bow'):
            for s in (-1, 1):
                ball(b, (s * 1.1, -2.6, 5.3), (1.2, .6, .9), g('bow'), rot=(0, s * .3, 0))
            ball(b, (0, -2.9, 5.3), .55, shade(g('bow'), .8))
        if g('collar'):
            lathe(b, [(4.9, w * .78, 2.3), (6.0, w * .66, 2.15), (6.9, 2.3, 2.0)], g('collar'), power=2.3)
        if g('scarf'):
            lathe(b, [(5.3, 2.9, 2.6), (6.0, 3.3, 3.0), (6.9, 2.9, 2.6)], g('scarf'))
        if g('skirt'):
            L = g('skirt_len', 3.4)
            lathe(b, [(-L, w * 1.30, 3.5), (-L * .5, w * 1.16, 3.2), (.4, w * .97, 2.75), (.9, w * .9, 2.6)], g('skirt'), power=2.2)
        if g('robe'):
            lathe(b, [(-5.0, w * 1.18, 3.2), (-3, w * 1.10, 3.1), (0, w * .99, 2.85), (1.5, w * .95, 2.7)], g('robe'), power=2.4)
        if g('coat'):        # abas do jaleco
            L = g('coat_len', 3.4)
            o = lathe(b, [(-L, w * 1.16, 3.2), (-1, w * 1.05, 3.0), (1, w * 1.0, 2.9)], g('coat'), power=2.4, n=40)
            self._open(o)
        if g('cape'):
            lathe(b, [(-4.4, w * 1.30, 1.0, 2.9), (0, w * 1.15, .9, 2.5), (4, w * 1.0, .9, 2.0), (6.0, w * .7, 1.2, .9)], g('cape'), power=2.6)
            lathe(b, [(5.2, 3.3, 2.7), (6.4, 3.4, 2.8), (7.6, 2.9, 2.5, .5)], g('cape'))
        if g('pack'):
            p = g('pack')
            lathe(b, [(-.2, 2.2, 1.0), (.4, 2.7, 1.7), (3.4, 2.7, 1.8), (4.8, 2.2, 1.4), (5.3, 1.2, .8)], p, power=3.2, at=(0, 3.5, 0))
            lathe(b, [(.3, 1.7, .6), (1.0, 1.9, .8), (2.0, 1.8, .7)], shade(p, .82), power=3.2, at=(0, 5.0, 0))
            for s in (-1, 1):
                limb(b, (s * 2.3, -2.5, 2.0), (s * 2.1, -2.2, 5.4), .5, .5, p)
                limb(b, (s * 2.1, -2.2, 5.4), (s * 2.0, 1.8, 5.6), .5, .5, p)
        if g('bag'):
            limb(b, (-2.6, -2.4, 5.2), (3.0, -2.6, .6), .38, .38, shade(g('bag'), .8))
            limb(b, (-2.6, 2.2, 5.2), (3.0, 2.4, .6), .38, .38, shade(g('bag'), .8))
            lathe(b, [(-2.0, .9, 1.6), (-1.5, 1.2, 2.0), (.6, 1.2, 2.0), (1.1, .8, 1.5)], g('bag'), power=3, at=(3.9 * wide, 0, 0))
        # membros: 1 é o lado +X da tela quando olha para a câmera
        self.arm, self.elbow, self.leg, self.knee = {}, {}, {}, {}
        for s in (-1, 1):
            a = self.arm[s] = joint(b, (s * (w * .92), 0, 5.0))
            bare = g('bare')     # manga curta
            ball(a, (0, 0, 0), 1.7, sleeve)
            limb(a, (0, 0, 0), (s * .35, 0, -2.3), 1.62, 1.5, sleeve)
            e = self.elbow[s] = joint(a, (s * .35, 0, -2.4))
            limb(e, (0, 0, 0), (0, 0, -1.9), 1.2 if bare else 1.4, 1.1 if bare else 1.42, skin if bare else sleeve)
            ball(e, (0, -.1, -2.7), (1.42, 1.5, 1.45), g('glove', skin))
            if g('cuff'):
                lathe(e, [(-2.1, 1.45, 1.45), (-1.3, 1.5, 1.5)], g('cuff'))
            l = self.leg[s] = joint(self.body, (s * 2.05 * wide, 0, -.6))
            legc = skin if g('barelegs') else pants
            limb(l, (0, 0, 0), (0, 0, -2.0), 1.9, 1.75, pants if g('shorts') else legc)
            k = self.knee[s] = joint(l, (0, 0, -2.2))
            limb(k, (0, 0, 0), (0, 0, -1.3), 1.5 if g('shorts') or g('barelegs') else 1.72, 1.4 if g('shorts') or g('barelegs') else 1.75, skin if g('shorts') else g('sock', legc))
            if g('hem'):
                lathe(k, [(-1.35, 1.85, 1.85), (-.35, 1.9, 1.9)], g('hem'))
            ball(k, (0, -.6, -1.85), (1.75, 2.45, 1.15), shoe)
            lathe(k, [(-2.62, 1.68, 2.35, -.6), (-2.15, 1.78, 2.5, -.6)], g('sole', shade(shoe, .6)))
        if g('logo'):        # emblema no peito
            self.ring(b, (-.2, -2.95, 3.6), .8, .3, (222, 50, 46))
            limb(b, (.1, -3.05, 3.0), (.8, -3.0, 2.0), .3, .3, (222, 50, 46))
        if g('tube'):        # boia
            self.hoop(self.body, 4.7, 1.55, g('tube'))
        if g('camera'):
            lathe(b, [(0, .9, 2.0), (.3, 1.3, 2.5), (2.2, 1.3, 2.5), (2.5, .9, 2.0)], (70, 66, 82), power=4, at=(3.6, -2.6, 5.6))
            ball(b, (3.6, -5.4, 6.8), (1.0, .7, 1.0), (40, 60, 110), .2)
        self.build_head()

    def hoop(self, parent, R, r, color):
        v, f, n, m = [], [], 32, 12
        for i in range(n):
            for j in range(m):
                a, b = 2 * pi * i / n, 2 * pi * j / m
                v.append(((R + r * cos(b)) * cos(a), (R + r * cos(b)) * sin(a), r * sin(b)))
                f.append((i * m + j, (i + 1) % n * m + j, (i + 1) % n * m + (j + 1) % m, i * m + (j + 1) % m))
        o = mesh(parent, v, f, color, .35)
        o.data.materials.append(mat((246, 246, 250), .35))
        for p in o.data.polygons:
            p.material_index = (p.index // m // 4) % 2
        return o

    def _open(self, o):
        """Abre a frente de uma peça em anel."""
        import bmesh
        bm = bmesh.new()
        bm.from_mesh(o.data)
        gone = [f for f in bm.faces if len(f.verts) > 4 or (f.calc_center_median().y < 0 and abs(f.calc_center_median().x) < 1.3)]
        bmesh.ops.delete(bm, geom=gone, context='FACES')
        bm.to_mesh(o.data)
        bm.free()
        m = o.modifiers.new('s', 'SOLIDIFY')
        m.thickness = .5

    SKULL = [(0, 1.5, 2.0), (.35, 2.7, 3.1), (1.0, 3.75, 4.0), (2.0, 4.4, 4.6), (3.2, 4.68, 4.85), (5.0, 4.72, 4.95), (6.8, 4.45, 4.75), (8.2, 3.5, 3.8), (9.2, 2.0, 2.2), (9.6, .5, .6)]

    def skull(self, z):
        k = self.SKULL
        for a, b in zip(k, k[1:]):
            if z <= b[0]:
                t = (z - a[0]) / (b[0] - a[0])
                return a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t
        return k[-1][1:]

    def paint(self, side, at, r, color, out=.05, tilt=0, rough=.5, shape=None):
        """Mancha colada no rosto: side 0 de frente, 1 no perfil. at = (posição, altura)."""
        v, f, n, m = [], [], 28, 4
        def put(u, z):
            rx, ry = self.skull(z)
            a = ry if side else rx
            d = (rx if side else ry) * max(0, 1 - abs(u / a) ** 2.3) ** (1 / 2.3) + out
            return [(-d, u, z), (d, u, z)] if side else [(u, -d, z)]
        for s in range(2 if side else 1):
            base = len(v)
            for j in range(m + 1):
                for i in range(n):
                    t = 2 * pi * i / n
                    x, z = (shape(t) if shape else (cos(t), sin(t)))
                    x, z = x * r[0] * j / m, z * r[1] * j / m
                    x, z = x * cos(tilt) - z * sin(tilt), x * sin(tilt) + z * cos(tilt)
                    v.append(put(at[0] + x, at[1] + z)[s])
            for j in range(m):
                for i in range(n):
                    q = (base + j * n + i, base + j * n + (i + 1) % n, base + (j + 1) * n + (i + 1) % n, base + (j + 1) * n + i)
                    f.append(q)
        o = mesh(self.faces[side], v, f, color, rough)
        o.visible_shadow = False
        o.pass_index = PART[tuple(self.skin)]
        return o

    def stroke(self, side, pts, r, color):
        """Traço fino no rosto (sobrancelha, boca, cílio)."""
        for (x0, z0), (x1, z1) in zip(pts, pts[1:]):
            L = math.hypot(x1 - x0, z1 - z0)
            self.paint(side, ((x0 + x1) / 2, (z0 + z1) / 2), (L / 2 + r * .6, r), color, .1, math.atan2(z1 - z0, x1 - x0))

    def eye(self, side, x, s):
        """Olho da folha de referência: branco, íris alta, pupila, brilho e cílio."""
        g, z = self.c.get, 2.8
        k = .72 if side else 1
        iris = g('eyes', (104, 72, 54))
        if g('shades'):
            self.paint(side, (x, z + .2), (1.75 * k, 1.1), (26, 26, 34), .3, rough=.15)
            self.paint(side, (x - .5 * k, z + .6), (.5 * k, .22), (150, 160, 190), .36)
            return
        if g('closed'):
            self.stroke(side, [(x - .95 * k, z - .1), (x - .4 * k, z + .3), (x + .4 * k, z + .3), (x + .95 * k, z - .1)], .17, INK)
        else:
            tall = 1.12 if g('angry') else 1.3
            self.paint(side, (x, z), (.98 * k, tall), (250, 250, 253))
            i = x - s * .06 * (0 if side else 1) - (.18 if side else 0)
            self.paint(side, (i, z - .05), (.70 * k, tall * .88), shade(iris, .62), .08)
            self.paint(side, (i, z - .42), (.55 * k, tall * .46), shade(iris, 1.35), .10)
            self.paint(side, (i, z + .08), (.38 * k, tall * .52), (28, 20, 24), .12)
            self.paint(side, (i - .16 * k, z + .58), (.26 * k, .30), (255, 255, 255), .16)
            arc = [(x + cos(t) * 1.02 * k, z + sin(t) * (tall + .04)) for t in (radians(v) for v in (20, 50, 90, 130, 160))]
            self.stroke(side, arc, .17, INK)
            if g('lashes'):
                for d in ((-1,) if side else (s,)):
                    self.stroke(side, [(x + d * .85 * k, z + .75), (x + d * 1.45 * k, z + 1.15)], .15, INK)
        hc = g('hair_color', (92, 62, 44))
        slope = .32 if g('angry') else -.06
        if side:
            self.stroke(1, [(x - .8, z + 1.75 - slope), (x + .5, z + 1.9)], .18, g('brow', shade(hc, .6)))
        else:
            self.stroke(0, [(x - s * .8, z + 1.72 - slope), (x + s * .8, z + 1.78 + slope)], .18, g('brow', shade(hc, .6)))

    C = (0, 0, 4.7)

    def build_head(self):
        h, g, skin = self.head, self.c.get, self.skin
        hc = g('hair_color', (92, 62, 44))
        self.faces = [joint(h), joint(h)]
        lathe(h, self.SKULL, skin, 40, 2.3)
        for s in (-1, 1):
            ball(h, (s * 4.75, .5, 2.9), (.75, 1.05, 1.3), skin)
            ball(h, (s * 5.1, .3, 2.9), (.45, .6, .8), shade(skin, .86)).pass_index = PART[tuple(skin)]
            self.eye(0, s * 2.15, s)
            if g('blush', True):
                self.paint(0, (s * 3.1, 1.55), (.72, .36), tuple(int(a * .74 + b * .26) for a, b in zip(skin, (255, 120, 110))), .03)
            if g('glasses'):
                self.ring(h, (s * 2.1, -5.15, 3.05), 1.6, .2, g('glasses'))
                limb(h, (s * 3.6, -4.6, 3.3), (s * 4.9, 0, 3.5), .16, .16, g('glasses'))
            if g('earring'):
                ball(h, (s * 5.2, 0, 1.5), .5, g('earring'), .2)
        self.eye(1, -3.05, 1)
        if g('blush', True):
            self.paint(1, (-2.3, 1.5), (.7, .36), tuple(int(a * .74 + b * .26) for a, b in zip(skin, (255, 120, 110))), .03)
        lip = shade(skin, .48)
        if not g('mustache'):
            self.stroke(0, [(-.85, 1.05), (-.4, .86), (.4, .86), (.85, 1.05)] if not g('angry') else [(-.7, .9), (.7, .9)], .13, lip)
            self.stroke(1, [(-4.05, .98), (-3.3, 1.04)], .13, lip)
        self.paint(0, (0, 1.95), (.16, .12), shade(skin, .8))
        o = ball(self.faces[1], (0, -4.75, 2.05), (.5, .75, .55), skin)
        if g('beard'):
            ball(h, (0, -.9, .9), (4.35, 4.5, 2.5), g('beard'), cut=lambda x, y, z: y < .45 and z < .35)
            ball(h, (0, -3.9, .0), (2.3, 1.5, 2.0), g('beard'))
        if g('mustache'):
            for s in (-1, 1):
                limb(h, (s * .3, -5.1, 1.5), (s * 2.3, -4.6, 1.0), .66, .28, g('mustache'))
        # Cabelos e chapéus foram desenhados para uma cabeça mais larga e baixa.
        self.head = joint(h, (0, .15, 0))
        self.head.scale = (.925, .98, 1.07)
        getattr(self, 'hair_' + g('hair', 'short'))(hc)
        if g('hat'):
            kind, *cols = g('hat')
            getattr(self, 'hat_' + kind)(*cols)
        for o in self.head.children_recursive:
            o.visible_shadow = False
        self.head = h

    def ring(self, parent, at, R, r, color):
        v, f, n, m = [], [], 20, 6
        for i in range(n):
            for j in range(m):
                a, b = 2 * pi * i / n, 2 * pi * j / m
                v.append((at[0] + (R + r * cos(b)) * cos(a), at[1] + r * sin(b), at[2] + (R + r * cos(b)) * sin(a) * .9))
                f.append((i * m + j, (i + 1) % n * m + j, (i + 1) % n * m + (j + 1) % m, i * m + (j + 1) % m))
        mesh(parent, v, f, color, .3)

    # cabelos ---------------------------------------------------------------
    def shell(self, color, grow=1.12, front=.42, back=-.55, side=-.05):
        """Calota que deixa o rosto livre."""
        def cut(x, y, z):
            if y < -.15:
                return z > front + (abs(x) ** 2) * (side - front) * .9
            t = min(1, max(0, (y + .15) / .8))
            return z > side + (back - side) * t
        o = ball(self.head, self.C, (5.25 * grow, 5.05 * grow, 4.75 * grow), color, .5, cut, n=48)
        m = o.modifiers.new('s', 'SOLIDIFY')
        m.thickness = .7
        m.offset = -1
        dark = shade(color, .74)      # mechas
        for a in (-62, -34, -11, 11, 34, 62):
            t = radians(a)
            pts = []
            for k in range(6):
                e = radians(66 - k * 19 + abs(a) * .1)
                q = (sin(t) * cos(e), cos(t) * cos(e), sin(e))
                if q[2] < back + .08:
                    break
                pts.append(tuple(self.C[i] + q[i] * r * grow * 1.005 for i, r in enumerate((5.25, 5.05, 4.75))))
            for p, q in zip(pts, pts[1:]):
                limb(self.head, p, q, .13, .13, dark).pass_index = PART[tuple(color)]

    def tuft(self, a, b, r, color, tip=.18):
        limb(self.head, a, b, r, tip, color, .5)

    def fringe(self, color, n=5, drop=2.2, sweep=.5):
        for i in range(n):
            t = (i - (n - 1) / 2) / ((n - 1) / 2)
            x = t * 4.1
            y = -4.9 * math.sqrt(max(0, 1 - (x / 6.1) ** 2))
            self.tuft((x * .8, y * .86, 8.1 - abs(t)), (x + sweep, y - .55, 8.1 - drop + abs(t) * -.6), 1.35, color, .3)

    def nape(self, color, n=6, z=.9, r=1.3, out=.5):
        for i in range(n):
            a = pi * (i + .5) / n
            x, y = cos(a), sin(a)
            self.tuft((x * 5.1, y * 4.7, 3.6), (x * (5.0 + out), y * (4.7 + out), z), r, color)

    def hair_short(self, c):
        self.shell(c)
        if not self.c.get('hat') or self.c['hat'][0] == 'band':
            self.fringe(c)
        self.nape(c)
        for s in (-1, 1):
            self.tuft((s * 5.0, -1.0, 5.8), (s * 5.3, -1.5, 3.2), 1.1, c)

    def hair_neat(self, c):
        self.shell(c, 1.10, .5)
        if not self.c.get('hat'):
            for i in range(4):
                self.tuft((3.6 - i * 1.7, -3.0, 8.6), (.8 - i * 1.9, -4.9, 7.2 - i * .15), 1.25, c, .5)
        self.nape(c, 6, 1.6, 1.2, .1)

    def hair_messy(self, c):
        self.hair_short(c)
        for s in (-1, 1):
            for z, d in ((4.6, 1.9), (3.2, 2.1), (2.0, 1.7)):
                self.tuft((s * 4.7, .8, z + .6), (s * (5.1 + d), 1.0, z - .5), 1.25, c)

    def hair_spiky(self, c):
        self.shell(c)
        for i in range(7):
            a = pi * i / 6
            x, z = cos(a), sin(a)
            self.tuft((x * 3.3, .4 if i in (0, 6) else -.9, 4.8 + z * 3.2), (x * 7.4, 1.0 if i in (0, 6) else -2.0, 5.6 + z * 6.6), 1.9, c)
        for i in range(7):
            a = pi * i / 6
            x, z = cos(a), sin(a)
            self.tuft((x * 3.4, 2.2, 4.4 + z * 3.0), (x * 7.0, 4.6, 5.0 + z * 5.4), 2.0, c)
        self.fringe(c, 5, 2.4)
        self.nape(c, 6, .9, 1.4, 1.2)

    def hair_bald(self, c):
        pass

    def hair_balding(self, c):
        ball(self.head, self.C, (5.75, 5.5, 5.0), c, .5, lambda x, y, z: -.62 < z < .12 + .25 * y and y > -.1)
        self.nape(c, 7, 1.0, 1.0, .1)
        for s in (-1, 1):
            ball(self.head, (s * 4.9, .6, 4.3), (1.1, 2.0, 1.7), c, .5)

    def hair_long(self, c, length=6.5):
        self.shell(c, 1.13)
        if not self.c.get('hat'):
            self.fringe(c, 5, 2.1, .35)
        lathe(self.head, [(-length + 1.6, 3.4, 1.0, 2.9), (-length + 2.8, 4.6, 1.7, 2.9), (0, 5.3, 2.4, 2.6), (4, 5.7, 3.2, 1.9), (6, 5.2, 3.0, 1.6)], c, power=2.4, rough=.5)
        for s in (-1, 1):
            self.tuft((s * 4.9, -1.2, 5.8), (s * 4.9, -1.5, -.2), 1.15, c, .55)

    def hair_bob(self, c):
        self.hair_long(c, 2.8)

    def hair_ponytail(self, c):
        self.shell(c, 1.11)
        self.nape(c, 6, 1.7, 1.2, 0)
        self.fringe(c, 5, 2.1, .6)
        for s in (-1, 1):
            self.tuft((s * 5.0, -1.1, 5.4), (s * 5.1, -1.5, 1.8), .9, c)
        ball(self.head, (0, 5.4, 7.0), 1.3, self.c.get('tie_color', (230, 80, 80)))
        self.tuft((0, 6.2, 7.0), (0, 8.4, 3.4), 2.0, c, 1.6)
        self.tuft((0, 8.4, 3.4), (0, 8.0, .2), 1.6, c, .3)

    def hair_sidetail(self, c):
        self.shell(c, 1.11)
        self.nape(c, 6, 1.5, 1.2, 0)
        self.fringe(c, 5, 2.3, -.5)
        for s in (-1, 1):
            self.tuft((s * 5.0, -1.1, 5.4), (s * 5.2, -1.4, 2.2), .9, c)
        ball(self.head, (4.2, 2.0, 8.4), 1.1, self.c.get('tie_color', (80, 150, 220)))
        for d in (-1, 0, 1):
            self.tuft((4.6, 2.2, 8.7), (8.2, 2.4 + d, 9.2 - abs(d) + d * .9), 1.3, c)

    def hair_pigtails(self, c):
        self.shell(c, 1.11)
        self.nape(c, 6, 1.5, 1.2, 0)
        if not self.c.get('hat'):
            self.fringe(c, 5, 2.1, .2)
        for s in (-1, 1):
            ball(self.head, (s * 5.7, 1.4, 5.0), .95, self.c.get('tie_color', (230, 80, 80)))
            self.tuft((s * 6.1, 1.5, 4.9), (s * 7.5, 1.6, 2.6), 1.5, c, 1.5)
            self.tuft((s * 7.5, 1.6, 2.6), (s * 7.2, 1.5, -.2), 1.5, c, .3)

    def hair_bun(self, c):
        self.shell(c, 1.10)
        self.fringe(c, 4, 1.7, .9)
        ball(self.head, (0, 2.6, 10.2), (2.5, 2.4, 2.2), c, .5)
        self.nape(c, 6, 2.0, 1.1, 0)

    def hair_buns(self, c):
        self.shell(c, 1.10)
        self.fringe(c, 5, 2.0, .2)
        for s in (-1, 1):
            ball(self.head, (s * 4.9, 1.0, 8.4), 2.3, c, .5)
        self.nape(c, 6, 1.6, 1.1, 0)

    def hair_loops(self, c):     # cabelo volumoso da enfermeira
        self.shell(c, 1.13)
        self.fringe(c, 5, 2.0, .2)
        for s in (-1, 1):
            ball(self.head, (s * 5.9, 1.2, 1.8), (2.1, 2.1, 2.7), c, .5)
        self.nape(c, 6, .8, 1.3, .2)

    def hair_mohawk(self, c):
        ball(self.head, self.C, (5.4, 5.15, 4.9), shade(self.skin, .88), cut=lambda x, y, z: z > .45 and y > -.55)
        for i in range(6):
            a = radians(35 + i * 27)
            y, z = -cos(a), sin(a)
            self.tuft((0, y * 4.0, 4.6 + z * 4.0), (0, y * 6.2 + .6, 4.8 + z * 8.2), 1.5, c, .5)

    def hair_afro(self, c):
        ball(self.head, (0, .9, 5.6), (6.9, 6.2, 6.0), c, .8, lambda x, y, z: y > -.42 or z > .42)
        self.fringe(c, 5, 1.2, 0)

    def hair_wavy(self, c):
        self.hair_long(c, 5.5)
        for s in (-1, 1):
            for z, r in ((3.2, 1.9), (.8, 1.9), (-1.4, 1.5)):
                ball(self.head, (s * 5.6, 1.4, z), r, c, .5)

    # chapéus ---------------------------------------------------------------
    def dome(self, color, z=6.2, grow=1.16, high=1.0, rough=.6):
        r = 5.25 * grow
        lathe(self.head, [(z + t * high, r * k, r * k * 1.0, .2) for t, k in ((0, .98), (1.2, 1.01), (2.6, .985), (3.9, .90), (4.9, .74), (5.6, .48), (5.95, .22), (6.0, .03))], color, 40, 2.25, rough=rough)

    def brim(self, color, z=5.5, out=2.9, wide=5.7, tilt=.05):
        """Aba de boné para a frente, curvada para baixo dos lados."""
        v, f, n = [], [], 20
        for k in range(2):
            for j in range(5):
                for i in range(n + 1):
                    a = pi * i / n
                    t = j / 4
                    x = cos(a) * (6.1 * (1 - t) + wide * t)
                    y = -sin(a) ** .8 * (6.0 + out * t) + .2
                    zz = z + .9 - k * .7 - .036 * x * x - 1.5 * t * sin(a)
                    v.append((x, y, zz))
        R = n + 1
        for k in range(2):
            for j in range(4):
                for i in range(n):
                    q = [k * 5 * R + j * R + i, k * 5 * R + j * R + i + 1, k * 5 * R + (j + 1) * R + i + 1, k * 5 * R + (j + 1) * R + i]
                    f.append(q if k else q[::-1])
        for i in range(n):
            f.append((4 * R + i, 4 * R + i + 1, 9 * R + i + 1, 9 * R + i))
        mesh(self.head, v, f, color)

    def hat_cap(self, color, brim, front=None, logo=None):
        self.dome(color, 5.3, 1.17, 1.13)
        if logo or front:        # arco claro na frente
            self.badge(front or (246, 246, 250), 2.9, 3.2)
            self.badge(logo or color, 1.35, 1.5, .12)
        self.brim(brim)
        ball(self.head, (0, .2, 12.05), (.85, .85, .4), shade(color, .85))

    def badge(self, color, rx, rz, out=.06):
        """Meio círculo colado na frente do boné, apoiado na aba."""
        v, f, n, m = [], [], 24, 5
        for j in range(m + 1):
            for i in range(n + 1):
                a = pi * i / n
                x, z = cos(a) * rx * j / m, 5.9 + sin(a) * rz * j / m
                k = max(.5, 1.01 - max(0, (z - 8.2) / 5) ** 2 * .5) * 6.14
                v.append((x, .2 - k * (1 - abs(x / k) ** 2.25) ** (1 / 2.25) - out, z))
        for j in range(m):
            for i in range(n):
                f.append((j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i))
        mesh(self.head, v, f, color)

    def hat_backcap(self, color, brim):
        self.dome(color)
        o = joint(self.head)
        keep, self.head = self.head, o
        self.brim(brim, out=2.8)
        self.head = keep
        o.rotation_euler = (0, 0, pi)

    def hat_band(self, color):
        lathe(self.head, [(5.6, 6.05, 5.85), (6.3, 6.1, 5.9), (7.1, 5.85, 5.65)], color, 36)
        for s in (-1, 1):
            self.tuft((s * .4, 5.6, 6.3), (s * 1.8, 7.2, 3.6), .7, color, .5)

    def hat_bandana(self, color):
        self.dome(color, 5.0, 1.14, .92)
        for s in (-1, 1):
            self.tuft((0, 5.6, 5.4), (s * 2.0, 7.4, 3.4), .9, color, .5)

    def hat_round(self, color, band, width=8.6, high=.95):
        """Chapéu de aba inteira."""
        self.dome(color, 5.9, 1.06, high)
        lathe(self.head, [(5.75, 5.0, 5.0), (5.5, width, width * .92), (5.95, width + .1, width * .92 + .1), (6.5, 5.6, 5.5)], color, 40)
        lathe(self.head, [(6.35, 5.72, 5.6, .2), (7.3, 5.68, 5.55, .2)], band, 36)

    def hat_sailor(self, color, band):
        lathe(self.head, [(5.7, 5.9, 5.8, .2), (7.3, 6.0, 5.9, .2)], band, 36)
        lathe(self.head, [(7.2, 6.0, 5.9, .2), (8.4, 7.0, 6.8, .3), (9.6, 6.9, 6.7, .3), (10.6, 5.2, 5.0, .3), (10.9, 1, 1, .3)], color, 36)

    def hat_police(self, color, brim, badge):
        lathe(self.head, [(5.6, 5.95, 5.85, .2), (7.2, 6.0, 5.9, .2)], shade(color, .75), 36)
        lathe(self.head, [(7.1, 6.0, 5.9, .2), (9.0, 7.0, 6.7, 0), (10.4, 6.7, 6.3, .2), (11.0, 4.0, 3.8, .4), (11.1, .8, .8, .4)], color, 36)
        self.brim(brim, 5.0, 2.6)
        ball(self.head, (0, -6.2, 8.3), (1.0, .5, 1.0), badge, .3)

    def hat_chef(self, color):
        lathe(self.head, [(5.8, 5.9, 5.8, .2), (8.6, 5.7, 5.6, .2)], color, 36)
        for i in range(7):
            a = 2 * pi * i / 7
            ball(self.head, (cos(a) * 3.6, sin(a) * 3.4 + .2, 10.4), (2.8, 2.8, 2.2), color)
        ball(self.head, (0, .2, 11.2), (3.6, 3.5, 2.0), color)

    def hat_nurse(self, color, cross):
        lathe(self.head, [(8.0, 4.3, 3.4, -.6), (8.6, 4.6, 3.4, -.5), (10.3, 4.9, 2.9, .2), (10.7, 4.2, 2.2, .4)], color, 28, 3)
        for a, b in (((-1, -4.0, 9.4), (1, -4.0, 9.4)), ((0, -4.1, 8.5), (0, -3.8, 10.3))):
            limb(self.head, a, b, .42, .42, cross)

    def hat_bow(self, color):
        for s in (-1, 1):
            ball(self.head, (s * 1.9, 3.4, 9.0), (2.1, .9, 1.5), color, rot=(0, s * .35, 0))
        ball(self.head, (0, 3.2, 9.0), .8, shade(color, .8))

    def hat_visor(self, color, brim):
        lathe(self.head, [(5.6, 6.0, 5.85, .1), (7.2, 5.95, 5.8, .1)], color, 36)
        self.brim(brim)

    def hat_swim(self, color, goggles):
        self.dome(color, 5.2, 1.13, .95, .35)
        lathe(self.head, [(6.3, 6.1, 5.95, .2), (6.9, 6.1, 5.95, .2)], goggles, 36)
        for s in (-1, 1):
            ball(self.head, (s * 2.0, -5.7, 6.8), (1.5, .7, 1.0), (60, 110, 190), .15)

    # poses -----------------------------------------------------------------
    def neutral(self):
        for o in (self.root, self.body, self.chest, self.head, *self.arm.values(), *self.elbow.values(), *self.leg.values(), *self.knee.values()):
            o.rotation_euler = (0, 0, 0)
        self.head.rotation_euler = (0, 0, 0)
        self.head.scale = (1 / BODY,) * 3
        self.root.location = (0, 0, 0)
        self.root.scale = (self.scale * BODY,) * 3
        self.body.location = (0, 0, 5.4)
        for s in (-1, 1):
            self.arm[s].rotation_euler = (0, -s * radians(self.c.get('arms', 11)), 0)
            self.elbow[s].rotation_euler = (radians(-10), 0, 0)

    def face(self, d):
        for k, o in enumerate(self.faces):
            for c in o.children:
                c.hide_render = k != (d in ('left', 'right'))
        self.root.rotation_euler[2] = {'down': 0, 'up': pi, 'left': -pi / 2, 'right': pi / 2}[d]

    def stride(self, phase, run=False):
        """Ciclo com duas passadas. phase de 0 a 1, com os pés juntos em 0 e em 0,5."""
        self.neutral()
        a = 2 * pi * phase
        A, K, S, E = (radians(v) for v in ((50, 82, 52, 88) if run else (33, 46, 30, 22)))
        small = self.c.get('skirt_len', 0) > 4 or self.c.get('robe')
        if small:
            A *= .6
        for s in (-1, 1):
            w = sin(a) * s
            lift = max(0, cos(a) * s)
            self.leg[s].rotation_euler = (-A * w - lift * K * .42, 0, 0)
            self.knee[s].rotation_euler = (lift * K + (max(0, -w) * .45 if run else max(0, -w) * .2), 0, 0)
            self.arm[s].rotation_euler = (S * w, -s * radians(16 if run else 11), 0)
            self.elbow[s].rotation_euler = (-E - (max(0, -w) * .35), 0, 0)
        c = cos(A * sin(a))
        bob = (.9 * abs(sin(a)) - .35) if run else -.55 * sin(a) ** 2
        self.body.location = (0, 0, 5.4 + bob)
        self.chest.rotation_euler = (radians(15) if run else radians(3), 0, sin(a) * radians(9 if run else 5))
        self.head.rotation_euler = (radians(-12) if run else radians(-3), 0, -sin(a) * radians(8 if run else 4))

    def reach(self, s, pitch, elbow=0, out=0):
        """Ergue o braço s. pitch 90 aponta para a frente e 180 para cima."""
        self.arm[s].rotation_euler = (-radians(pitch), -s * radians(out), 0)
        self.elbow[s].rotation_euler = (-radians(elbow), 0, 0)

    def sit(self, hip=82, knee=78, drop=0):
        for s in (-1, 1):
            self.leg[s].rotation_euler = (-radians(hip), 0, s * radians(8))
            self.knee[s].rotation_euler = (radians(knee), 0, 0)
        self.body.location = (0, 0, 5.4 - drop)
