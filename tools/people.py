"""Renderiza as folhas dos personagens em hd/people.

python3 tools/people.py [Nome ...]

Cada folha tem células de 96x144 (24x36 pixels do GBA, pés a 4 da base) com 8
por linha: 3 direções x (parado + ciclo de andar), ciclo de correr (jogador) e
quadros extras. As folhas *Gear têm células de 192x192 (pés a 14 da base).
"""
import multiprocessing, os, sys, tempfile
from math import radians, sin, cos, pi, sqrt
from pathlib import Path
import numpy as np
from PIL import Image

ZOOM = 3        # ampliação do desenho antes do contorno
OUT = Path(__file__).resolve().parent.parent / 'hd/people'
DIRS = ('down', 'up', 'left')
PLAYERS = ('Red', 'Green')
STEP = {'Red': 16, 'Green': 16}          # quadros do ciclo de andar; os demais usam 8
# Só têm três desenhos na ROM: ficam parados.
STILL = set('OldMan2 Nurse UnusedMaleReceptionist Bruno MGDeliveryman TrainerTowerDude CableClubReceptionist UnionRoomReceptionist Agatha Brock Misty '
            'LtSurge Erika Koga Blaine Sabrina Lance GBAKid Mom SittingBoy'.split())


def tasks(name):
    """Lista de (pose, célula larga?) de cada folha."""
    if name.endswith('Gear'):
        t = [('bike', d, None if i == 0 else (i - 1) / 8) for d in DIRS for i in range(9)]
        t += [('surf', d, 0) for d in DIRS] + [('item', i, 0) for i in range(9)] + [('seek', i, 0) for i in (0, 1, 2, 3, 4, 5)]
        return t + [('fish', i, 0) for i in range(12)]
    if name == 'Biker':
        return [('bike', d, None if i == 0 else (i - 1) / 8) for d in DIRS for i in range(9)] + [('bikeraise', 0, 0)]
    if name == 'OldManLyingDown':
        return [('lie', 0, 0)]
    if name in STILL:
        return [('idle', d, 0) for d in DIRS] + ([('bow', 0, 0)] if name == 'Nurse' else [])
    n = STEP.get(name, 8)
    t = []
    for d in DIRS:
        t += [('idle', d, 0)] + [('walk', d, i / n) for i in range(n)]
    if name in PLAYERS:
        t += [('run', d, i / 16) for d in DIRS for i in range(16)] + [('look', -1, 0), ('look', 1, 0)]
    else:
        t += [('raise', 0, 0)]
    return t


def wide(name):
    return name.endswith('Gear') or name in ('Biker', 'OldManLyingDown')


class Props:
    def __init__(self, d, c):
        import doll
        self.d, self.all = d, []
        self.bike = b = doll.joint(d.root)
        col, dark, metal = c.get('bike', (222, 54, 50)), (40, 40, 48), (196, 202, 214)
        for y in (-4.7, 4.7):
            r = doll.joint(b, (0, y, 3.1))
            r.rotation_euler = (0, 0, pi / 2)
            d.ring(r, (0, 0, 0), 2.75, .5, dark)
            d.ring(r, (0, 0, 0), 2.1, .18, metal)
            for a in range(3):
                x, z = cos(a * pi / 3) * 2.3, sin(a * pi / 3) * 2.1
                doll.limb(r, (-x, 0, -z), (x, 0, z), .14, .14, metal)
        for p, q in (((0, -4.7, 3.1), (0, -3.3, 8.6)), ((0, -3.7, 7.0), (0, .6, 2.9)), ((0, .6, 2.9), (0, 1.9, 7.0)), ((0, -3.7, 7.0), (0, 1.6, 6.3)), ((0, .6, 2.9), (0, 4.7, 3.1)), ((0, 1.7, 6.3), (0, 4.7, 3.1))):
            doll.limb(b, p, q, .5, .5, col)
        doll.limb(b, (-3.0, -3.0, 9.0), (3.0, -3.0, 9.0), .42, .42, metal)
        for s in (-1, 1):
            doll.limb(b, (s * 2.4, -3.0, 9.0), (s * 3.6, -2.6, 9.0), .6, .6, dark)
        doll.ball(b, (0, 2.0, 7.2), (1.4, 2.1, .7), dark)
        self.item = {}
        for s in (-1, 1):
            e = d.elbow[s]
            j = doll.joint(e, (0, -.4, -4.3))
            doll.ball(j, (0, 0, 0), 1.75, (232, 60, 54), .25, lambda x, y, z: y > -.05)
            doll.ball(j, (0, 0, 0), 1.75, (248, 248, 252), .25, lambda x, y, z: y < .05)
            d.ring(j, (0, 0, 0), 1.72, .2, (40, 40, 48))
            k = doll.joint(e, (0, -.4, -4.4))
            doll.lathe(k, [(-1.9, 1.5, .7), (-1.6, 1.8, .9), (1.6, 1.8, .9), (1.9, 1.5, .7)], (232, 236, 246), power=4)
            doll.lathe(k, [(-.4, 1.25, .3), (1.3, 1.25, .3)], (74, 158, 222), power=4, at=(0, -.85, 0), rough=.2)
            self.item[s] = (j, k)
        self.rod = doll.joint(d.root)
        doll.limb(self.rod, (0, 0, -1.5), (0, 0, 2.5), .5, .45, (70, 50, 40))
        doll.limb(self.rod, (0, 0, 2.5), (0, 0, 15), .36, .18, (70, 90, 210))
        doll.ball(self.rod, (0, 0, 15), .5, (240, 70, 60))

    def show(self, bike=False, ball=None, device=None, rod=False):
        def put(o, on):
            for c in (o, *o.children_recursive):
                c.hide_render = not on
        put(self.bike, bike)
        put(self.rod, rod)
        for s in (-1, 1):
            put(self.item[s][0], ball == s)
            put(self.item[s][1], device == s)


def ride(d, phase):
    d.neutral()
    d.body.location = (0, 1.4, 7.7)
    d.chest.rotation_euler = (radians(16), 0, 0)
    d.head.rotation_euler = (radians(-22), 0, 0)
    a = 2 * pi * (phase or 0)
    for s in (-1, 1):
        k = sin(a + (0 if s > 0 else pi)) if phase is not None else s * .6
        q = cos(a + (0 if s > 0 else pi)) if phase is not None else 0
        d.leg[s].rotation_euler = (-radians(52 + 24 * k), 0, 0)
        d.knee[s].rotation_euler = (radians(64 + 22 * k + 14 * q), 0, 0)
        d.reach(s, 62, 14, -4)


def act(d, p, c, task):
    """Aplica a pose. Devolve (dx, dy) em pixels do GBA para deslocar o desenho."""
    kind, a, ph = task
    at = (0, 0)
    d.neutral()
    d.face('down')
    if p:
        p.show(bike=kind in ('bike', 'bikeraise', 'seek'))
    if kind == 'idle':
        d.face(a)
        if c.get('seat'):
            d.sit(80, 76, 1.6)
            d.face(a)
    elif kind in ('walk', 'run'):
        d.stride(ph, kind == 'run')
        d.face(a)
    elif kind == 'look':
        d.head.rotation_euler[2] = a * radians(32)
    elif kind == 'raise':
        d.reach(-1, 158, 12, -46)
    elif kind == 'bow':
        d.chest.rotation_euler = (radians(26), 0, 0)
        d.head.rotation_euler = (radians(10), 0, 0)
        for s in (-1, 1):
            d.reach(s, 20, 30, -12)
    elif kind in ('bike', 'bikeraise'):
        ride(d, ph if kind == 'bike' else None)
        d.face(a or 'down')
        if kind == 'bikeraise':
            d.reach(-1, 158, 12, -46)
    elif kind == 'surf':
        d.sit(74, 84, 2.6)
        for s in (-1, 1):
            d.reach(s, 38, 22, 6)
        d.face(a)
    elif kind in ('item', 'seek'):
        if kind == 'seek':
            ride(d, None)
            a = (0, 1, 5, 6, 7, 8)[a]
        if a in (0, 1):
            d.head.rotation_euler = (radians(0 if a == 0 else 10), 0, radians(-26))
            d.reach(1, 14 + 10 * a, 50, 6)
            if a and kind == 'item':
                d.chest.rotation_euler[0] = radians(10)
        elif a in (2, 3, 5, 6):
            p.show(bike=kind == 'seek', **{'ball' if a < 4 else 'device': 1})
            d.reach(1, 52, 46, -14)
            d.reach(-1, 46, 52, -10)
        else:
            p.show(bike=kind == 'seek', **{'ball' if a == 4 else 'device': 1})
            d.reach(1, 140 if a != 8 else 152, 14, -38)
            d.chest.rotation_euler[2] = radians(8)
    elif kind == 'fish':
        p.show(rod=True)
        face = ('left', 'up', 'down')[a // 4]
        k = a % 4
        at = ((1, 0), (8, 0), (5, 0), (7, 0), (-1, -5), (-1, 0), (0, -1), (0, -1), (1, -2), (1, -9), (1, -8), (0, -9))[a]
        tilt = {'left': (48, 14, -52, -82), 'up': (115, 150, -18, -6), 'down': (8, 24, -118, -112)}[face][k]
        side = {'left': 0, 'up': (0, 12, 14, 0)[k], 'down': (0, 22, 24, 0)[k]}[face]
        lift = (70, 82, 74, 58)[k]
        for s in (-1, 1):
            d.reach(s, lift, 26, -16)
        d.chest.rotation_euler[0] = radians((-8, -4, 14, 8)[k])
        for s, w in ((1, 1), (-1, -1)):
            d.leg[s].rotation_euler = (-radians(16 * w), 0, 0)
        p.rod.location = (0, -5.4, 10.0)
        p.rod.rotation_euler = (-radians(tilt), radians(side), 0)
        d.face(face)
    elif kind == 'lie':
        d.root.rotation_euler = (radians(-28), radians(90), 0)
        d.root.location = (-11.5, 0, 4.2)
    return at


def cut(img, line, radius, scale=4):
    """Recorta o que fica abaixo da água e desenha a espuma."""
    h, w = img.shape[:2]
    y, x = np.mgrid[:h, :w]
    u = (x - w / 2 + .5) / (radius * scale)
    arc = np.sqrt(np.clip(1 - u * u, 0, 1)) * radius * scale * .42
    low = line + arc
    a = img[..., 3].astype(np.float32) * np.clip(low - y, 0, 1)
    img = img.copy()
    img[..., 3] = a
    d = np.abs(y - low)
    foam = np.clip(2.6 - d, 0, 1) * (np.abs(u) < 1)
    back = np.clip(2.0 - np.abs(y - (line - arc)), 0, 1) * (np.abs(u) < 1) * .8 * (a < 128)
    f = np.maximum(foam, back)[..., None]
    rgb = img[..., :3] * (1 - f) + np.array([240, 250, 255]) * f
    al = np.maximum(img[..., 3], f[..., 0] * 235)
    return np.concatenate([rgb, al[..., None]], -1).astype(np.uint8)


def shoot(pen, tmp):
    import bpy, cv2
    s, layer = bpy.context.scene, bpy.context.view_layer
    s.render.filepath = tmp
    bpy.ops.render.render(write_still=True)
    color = np.array(Image.open(tmp))
    c, keep = s.cycles, (s.cycles.samples, s.cycles.use_denoising)
    layer.material_override = pen
    c.samples, c.use_denoising, s.render.filter_size = 1, False, .01
    s.view_settings.view_transform, s.render.image_settings.color_depth = 'Raw', '16'
    bpy.ops.render.render(write_still=True)
    lines = cv2.imread(tmp, cv2.IMREAD_UNCHANGED)[..., [2, 1, 0, 3]].astype(np.float32)
    layer.material_override = None
    c.samples, c.use_denoising, s.render.filter_size = *keep, 1.5
    s.view_settings.view_transform, s.render.image_settings.color_depth = 'Standard', '8'
    return color, lines


def facing(task):
    kind, a, _ = task
    if kind == 'fish':
        return ('left', 'up', 'down')[a // 4]
    return a if a in DIRS else 'down'


def crown(a, d, head, task):
    """Cola a cabeça da folha no pescoço do modelo."""
    import bpy, hero
    from bpy_extras.object_utils import world_to_camera_view
    bpy.context.view_layer.update()
    m = d.head.matrix_world
    p = world_to_camera_view(bpy.context.scene, bpy.context.scene.camera, m.translation)
    h, w = a.shape[:2]
    im, (nx, ny) = head
    if task[0] == 'item' and task[1] == 1:
        im = hero.move(im, nx, ny, dy=8)
    else:
        im = hero.move(im)
    # hero.cell põe (200, 500) da folha no pé da célula
    k = hero.SCALE
    top = hero.cell(im, w, h, h / 2)
    M = Image.new('RGBA', (w, h))
    dx = round(p.x * w - (w / 2 + (nx - 200) * k))
    dy = round((1 - p.y) * h - (h / 2 + (ny - 500) * k))
    M.paste(top, (dx, dy))
    out = Image.fromarray(a)
    out.alpha_composite(M)
    return np.array(out)


def render(name):
    import bpy, doll
    from cast import CAST
    from ink import ink
    if name == 'Red':
        import hero
        todo = hero.frames()
        sheet = Image.new('RGBA', (768, -(-len(todo) // 8) * 144))
        for i, f in enumerate(todo):
            sheet.paste(f, (i % 8 * 96, i // 8 * 144))
        return save(sheet, name, len(todo))
    who = name[:-4] if name.endswith('Gear') else name
    c = dict(CAST[who])
    if name == 'SittingBoy':
        c['seat'] = True
    doll.MATS.clear()
    doll.reset()
    big = wide(name)
    w, h, foot = (48, 48, 14) if big else (24, 36, 4)
    doll.frame(w, h, foot, 4 * ZOOM)
    doll.PART.clear()
    pen = doll.lines()
    d = doll.Doll(c)
    props = Props(d, c) if big and name != 'OldManLyingDown' else None
    heads = None
    if name == 'RedGear':        # a cabeça é a da folha de referência
        import hero
        heads = hero.heads()
        for o in d.head.children_recursive:
            o.visible_camera = o.visible_shadow = False
    todo = tasks(name)
    sheet = Image.new('RGBA', (8 * w * 4, -(-len(todo) // 8) * h * 4))
    tmp = tempfile.mktemp(suffix='.png')
    for i, t in enumerate(todo):
        dx, dy = act(d, props, c, t)
        if c.get('swim'):
            d.root.location = (0, 0, -3.2 if not c.get('tube') else -1.2)
        a = ink(*shoot(pen, tmp), ZOOM)
        if heads:
            a = crown(a, d, heads[facing(t)], t)
        if c.get('swim'):
            a = cut(a, (h - foot - (5 if not c.get('tube') else 2)) * 4, 6.4 if not c.get('tube') else 5.6)
        a = Image.fromarray(a)
        cell = Image.new('RGBA', a.size)
        cell.paste(a, (dx * 4, dy * 4))
        sheet.paste(cell, (i % 8 * w * 4, i // 8 * h * 4))
    os.remove(tmp)
    return save(sheet, name, len(todo))


def save(sheet, name, n):
    try:
        import imagequant
        out = imagequant.quantize_pil_image(sheet, dithering_level=.6, max_colors=256)
    except ImportError:
        out = sheet
    out.save(OUT / f'{name}.png', optimize=True)
    return name, n


def all_names():
    from cast import CAST
    return [n for p in PLAYERS for n in (p, p + 'Gear')] + [n for n in CAST if n not in PLAYERS]


if __name__ == '__main__':
    OUT.mkdir(parents=True, exist_ok=True)
    names = sys.argv[1:] or all_names()
    devnull = os.open(os.devnull, os.O_WRONLY)
    out = os.dup(1)
    os.dup2(devnull, 1)
    with multiprocessing.get_context('spawn').Pool(os.cpu_count(), maxtasksperchild=1) as pool:
        for n in pool.imap_unordered(render, names):
            os.write(out, f'{n[0]} {n[1]}\n'.encode())
