"""Renderiza as folhas dos personagens em hd/people.

python3 tools/people.py [Nome ...]

Cada folha tem células de 96x144 (24x36 pixels do GBA, pés a 4 da base) com 8
por linha: 3 direções x (parado + ciclo de andar), ciclo de correr (jogador) e
quadros extras. As folhas *Gear têm células de 192x192 (pés a 14 da base).
"""
import multiprocessing, os, sys
from pathlib import Path
import numpy as np
from PIL import Image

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
        t += [('run', d, i / 24) for d in DIRS for i in range(24)] + [('look', -1, 0), ('look', 1, 0)]
    else:
        t += [('raise', 0, 0)]
    return t


def wide(name):
    return name.endswith('Gear') or name in ('Biker', 'OldManLyingDown')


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


def render(name):
    import hero, npc
    from cast import CAST
    who = name[:-4] if name.endswith('Gear') else name
    c = CAST[who]
    todo = tasks(name)
    big = wide(name)
    w, h = (192, 192) if big else (96, 144)
    sheet = Image.new('RGBA', (8 * w, -(-len(todo) // 8) * h))
    if name == 'Red':
        cells = hero.frames()
    elif name == 'Green':
        import sheets
        cells = hero.frames(list(sheets.views(name).values()), name)
    else:
        who = npc.walkers(who)
        cells = (npc.frame(who, c, t, big) for t in todo)
    for i, a in enumerate(cells):
        if c.get('swim'):
            a = Image.fromarray(cut(np.array(a), h - 16 - (20 if not c.get('tube') else 8), 6.4 if not c.get('tube') else 5.6))
        sheet.paste(a, (i % 8 * w, i // 8 * h))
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
