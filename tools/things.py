"""Objetos e Pokémon que aparecem nos mapas, ampliados a partir da ROM.

python3 tools/things.py ROM PESOS.pth SAIDA   (grava SAIDA/people/t*.png)
"""
import re, struct, sys
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from gba import Rom, TABLES, rgb

SURF_BLOB = 0x08396B78


def main(path, weights, out):
    import torch
    from upscale import load
    net = load(weights)
    r = Rom(path)
    d = r.data
    red = d.index(bytes([255, 255, 0, 17, 2, 17, 0, 2, 16, 0, 32, 0]), 0x300000)
    table = d.index(struct.pack('<I', red | 0x08000000), 0x300000)
    # Tabela de paletas: pares (endereço, etiqueta 0x11xx).
    p, pals = 0x300000, {}
    good = lambda q: d[q + 3] == 8 and d[q + 5] == 0x11 and d[q + 6] == d[q + 7] == 0
    while p < 0x500000 and not all(good(p + 8 * i) for i in range(10)):
        p += 4
    while good(p):
        pals[struct.unpack_from('<H', d, p + 4)[0]] = r.u32(p)
        p += 8
    rows = re.findall(r'\{"(\w*)",SET_(\w+),(\d+)', (Path(__file__).resolve().parent.parent / 'native/people.h').read_text())
    jobs = []
    for i, (name, kind, n) in enumerate(rows):
        if kind != 'THING':
            continue
        info = r.u32(table + 4 * i) & 0xFFFFFF
        tag, w, h = (struct.unpack_from('<H', d, info + k)[0] for k in (2, 8, 10))
        images, seen = r.u32(info + 28), []
        for f in range(int(n)):
            at = r.u32(images + 8 * f)
            if at not in seen:
                seen.append(at)
        jobs.append((name, w, h, seen, pals[tag]))
    shift = TABLES['ptbr'] - TABLES['rev1'] if r.kind == 'ptbr' else 0
    jobs.append(('t152', 32, 32, [SURF_BLOB + shift + 512 * f for f in range(6)], pals[0x1100]))
    dest = Path(out) / 'people'
    dest.mkdir(parents=True, exist_ok=True)
    for name, w, h, frames, pal in jobs:
        colors = rgb(r.u16s(pal, 16)).astype(np.uint8)
        sheet = np.zeros((h * 4, w * 4 * len(frames), 4), np.uint8)
        for f, at in enumerate(frames):
            raw = np.frombuffer(d, np.uint8, w * h // 2, at & 0xFFFFFF)
            px = np.stack([raw & 15, raw >> 4], 1).reshape(h // 8, w // 8, 8, 8).transpose(0, 2, 1, 3).reshape(h, w)
            big = np.pad(px, 4)
            near = distance_transform_edt(big == 0, return_distances=False, return_indices=True) if big.any() else None
            img = colors[big[tuple(near)] if near is not None else big]
            with torch.no_grad():
                y = net(torch.from_numpy(img.copy()).float().permute(2, 0, 1)[None] / 255)[0].clamp(0, 1).permute(1, 2, 0).numpy()
            a = gaussian_filter(np.kron(big > 0, np.ones((4, 4))).astype(np.float32), 1.7)
            a = np.clip((a - .5) * 3.2 + .5, 0, 1)
            cell = np.dstack([y * 255, a * 255]).clip(0, 255).astype(np.uint8)[16:-16, 16:-16]
            sheet[:, f * w * 4:(f + 1) * w * 4] = cell
        Image.fromarray(sheet).save(dest / f'{name}.png', optimize=True)
    print(len(jobs), 'objetos')


if __name__ == '__main__':
    main(*sys.argv[1:4])
