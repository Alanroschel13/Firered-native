"""Formas 3D básicas dos móveis (Blender/bpy). 1 unidade = 1 pixel do GBA."""
import bpy, math
from mathutils import Matrix, Vector
from math import sin, cos, pi, radians

PITCH = radians(45)


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = 'CYCLES'
    c = s.cycles
    c.device, c.samples, c.use_denoising, c.max_bounces = 'CPU', 20, True, 3
    c.use_adaptive_sampling = False
    s.render.film_transparent = True
    s.render.use_persistent_data = True
    s.render.threads_mode, s.render.threads = 'FIXED', 1
    s.view_settings.view_transform = 'Standard'
    s.render.image_settings.color_mode = 'RGBA'
    w = bpy.data.worlds.new('w')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (.80, .88, 1, 1)
    w.node_tree.nodes['Background'].inputs[1].default_value = .58
    s.world = w
    for direction, power, angle, color in (((.55, .75, -1), 2.5, 14, (1, .95, .86)),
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
