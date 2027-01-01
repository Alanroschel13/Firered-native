"""Interiores: refaz piso, parede e móveis sem o traço preto do jogo original.

repaint() recebe a imagem do jogo (1x) e devolve a pintura 4x: o traço vira
sombra de canto na cor do próprio objeto e cada peça ganha volume e luz.
"""
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter, minimum_filter, label, uniform_filter

LUMA = np.array([.3, .59, .11], np.float32)
rng = np.random.default_rng(11)


def wrap(sy, sx):
    """Ruído que se repete a cada bloco de 64 px."""
    n = np.tile(rng.normal(size=(64, 64)), (3, 3))
    n = gaussian_filter(n, (sy, sx))[64:128, 64:128]
    return (n / n.std()).astype(np.float32)


FINE, SOFT, GRAIN = wrap(.7, .7), wrap(7, 7), wrap(.6, 6)


def outline(img):
    """Traço: pixel bem mais escuro que os dois lados, em alguma direção."""
    l = img.astype(np.float32) @ LUMA
    p = np.pad(l, 3, mode='edge')
    H, W = l.shape
    at = lambda dy, dx: p[3 + dy:3 + dy + H, 3 + dx:3 + dx + W]
    line = np.zeros(l.shape, bool)
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        for a, b in ((1, 1), (1, 2), (2, 1)):
            line |= (at(-a * dy, -a * dx) > l + 34) & (at(b * dy, b * dx) > l + 34)
    return line & (l < 128) & (l > 12)


def fill(img, hole, passes=6):
    """Espalha a cor em volta para dentro do traço."""
    c = img.astype(np.float32)
    known = ~hole
    for _ in range(passes):
        if known.all():
            break
        w = known.astype(np.float32)
        s = uniform_filter(w, 3) * 9
        m = np.stack([uniform_filter(c[..., k] * w, 3) * 9 for k in range(3)], -1) / np.maximum(s, 1)[..., None]
        new = ~known & (s > .5)
        c[new] = m[new]
        known |= new
    return c


def up(a, s=0):
    a = np.kron(a.astype(np.float32), np.ones((4, 4), np.float32))
    return gaussian_filter(a, s) if s else a


def tone(c):
    """Paleta mais quente e menos elétrica, como no mapa de Pallet."""
    c = c.astype(np.float32)
    l = (c @ LUMA)[..., None]
    r, g, b = c[..., 0], c[..., 1], c[..., 2]
    # Amarelo esverdeado do jogo vira madeira de carvalho.
    k = np.clip((g - b - 46) / 30, 0, 1) * np.clip((40 - abs(r - g)) / 16, 0, 1) * np.clip((232 - l[..., 0]) / 30, 0, 1)
    oak = np.array([202, 152, 98], np.float32) * (l / 172) ** .9
    c = c + (oak - c) * (k * .88)[..., None]
    l = (c @ LUMA)[..., None]
    sat = c.max(-1, keepdims=True) - c.min(-1, keepdims=True)
    k = np.where(sat > 110, .84, .95)
    c = l + (c - l) * k
    white = np.clip((l - 190) / 65, 0, 1) * np.clip(1 - sat / 40, 0, 1)
    c = c * (1 - white * np.array([.03, .05, .09]))
    return c * .96 + np.array([6, 4, 0])


def planks(ids):
    """Variação de brilho por tábua ou ladrilho de um bloco que se repete."""
    big = np.tile(ids, (3, 3))
    out, across = np.zeros((16, 16), np.float32), np.zeros((16, 16), bool)
    for v in np.unique(ids):
        lab, n = label(big == v)
        for i in np.unique(lab[16:32, 16:32]):
            if i == 0:
                continue
            m = lab == i
            ys, xs = np.nonzero(m)
            size = len(ys)
            if size < 10 or size > 400 or ys.min() == 0 or xs.min() == 0 or ys.max() == 47 or xs.max() == 47:
                continue
            key = (int(ys.mean() * 2) % 32) * 37 + (int(xs.mean() * 2) % 32) * 101 + size
            m = m[16:32, 16:32]
            out[m] = (key * 2654435761 % 1000) / 500 - 1
            across[m] = np.ptp(xs) >= np.ptp(ys)
    return out, across


def prepare(img, floor, jitter):
    """Tira o traço e acerta as cores ainda no tamanho original."""
    line = outline(img) & ~floor
    void = (img.astype(np.float32) @ LUMA) < 12
    base = tone(fill(img, line)) * (1 + .055 * jitter * floor)[..., None]
    return base.clip(0, 255), line, void


def enlarge(net, images):
    import torch
    with torch.inference_mode():
        x = torch.from_numpy(np.stack(images).astype(np.float32) / 255).permute(0, 3, 1, 2)
        return net(x).clamp(0, 1).permute(0, 2, 3, 1).numpy() * 255


def light(y, base, line, void, floor, across, origin=(0, 0)):
    """Volume, grão da madeira e sombra de canto sobre a imagem ampliada."""
    # O ampliador escurece as juntas do piso: limita ao tom original.
    low = np.kron(np.stack([minimum_filter(base[..., i], 3) for i in range(3)], -1), np.ones((4, 4, 1), np.float32))
    y = np.where(np.kron(floor, np.ones((4, 4), bool))[..., None], np.maximum(y, low), y)
    H, W = y.shape[:2]
    ink, soft = up(line, 1.5), up(line, 3.2)
    # Luz de cima e da esquerda: claro logo abaixo de uma borda, escuro antes dela.
    d = np.roll(soft, 4, 0) - np.roll(soft, -4, 0) + .5 * (np.roll(soft, 4, 1) - np.roll(soft, -4, 1))
    k = 1 + .24 * np.clip(d, -1, 1) * (1 - up(floor, 2)) - .14 * np.clip(up(line | void, 9), 0, 1)
    k = k * (1 - .46 * np.clip(ink * 1.15, 0, 1))
    yy, xx = np.ogrid[origin[0]:origin[0] + H, origin[1]:origin[1] + W]
    tex = lambda n: n[yy % 64, xx % 64]
    warm = np.clip((y[..., 0] - y[..., 2] - 40) / 50, 0, 1) * np.clip((y[..., 0] - y[..., 1] - 12) / 20, 0, 1)
    grain = np.where(np.kron(across | ~floor, np.ones((4, 4), bool)), tex(GRAIN), tex(GRAIN.T))
    k = k * (1 + .010 * tex(FINE) + .012 * tex(SOFT) + .045 * warm * grain)
    out = y * k[..., None] + np.clip(ink, 0, 1)[..., None] * np.array([14, 6, 3])
    return (out * (1 - up(void, 1.0)[..., None])).clip(0, 255)


class Furniture:
    """Acha os móveis de furniture.py em todos os interiores."""

    def __init__(self, rom, pair, primary, folder, shift=0):
        from PIL import Image
        from pathlib import Path
        from furniture import PIECES, UNDER, CORE, MANUAL
        self.found = {}      # (conjunto, bloco) -> [(peça, linha, coluna)]
        self.clean = {}      # (par, bloco) -> imagem sem o móvel
        self.art = {}
        rooms = [l for l in rom.layouts.values() if l['primary'] == primary]
        used = {}
        for l in rooms:
            used.setdefault((l['primary'], l['secondary']), set()).update(np.unique(l['cells']).tolist())
        used = {k: np.array(sorted(v)) for k, v in used.items()}
        samples = [(n, a, p[1]) for n, p in PIECES.items() for a in (p[0] if isinstance(p[0], list) else [p[0]])]
        for name, (layout, x, y, w, h, *skip), rects in samples:
            skip = skip[0] if skip else 0   # começa nesta coluna da peça
            under = UNDER.get(name) if name not in self.art else None   # só vale para o primeiro exemplo
            own = rom.layouts[layout]
            own = (own['primary'], own['secondary']), own['cells'][y:y + h, x:x + w]
            self.art[name] = np.array(Image.open(Path(folder) / f'{name}.png').convert('RGBA'))
            l = rom.layouts[layout]
            im = pair((l['primary'], l['secondary'])).raw
            shot = np.concatenate([np.concatenate([im[l['cells'][y + j, x + i]] for i in range(w)], 1) for j in range(h)])
            box = np.zeros(shot.shape[:2], bool)
            for x0, y0, x1, y1 in rects[:1]:
                box[y0:y1, max(0, x0 - 16 * skip):x1 - 16 * skip] = True
            core = self.core(shot, box)
            if name in CORE:
                x0, y0, x1, y1 = CORE[name]
                core = np.zeros_like(box)
                core[y0:y1, x0:x1] = True
            x0, y0, x1, y1 = rects[-1]
            box[y0:y1, max(0, x0 - 16 * skip):x1 - 16 * skip] = True
            need = [(j, i, core[j * 16:j * 16 + 16, i * 16:i * 16 + 16]) for j in range(h) for i in range(w)]
            need = [(j, i, m, shot[j * 16:j * 16 + 16, i * 16:i * 16 + 16]) for j, i, m in need if m.sum() >= 14]
            cover = [(j, i, box[j * 16:j * 16 + 16, i * 16:i * 16 + 16]) for j in range(h) for i in range(w)]
            hits, tables = 0, {}
            for room in rooms:
                key = room['primary'], room['secondary']
                im, c = pair(key).raw, room['cells']
                ok = np.ones((max(0, c.shape[0] - h + 1), max(0, c.shape[1] - w + 1)), bool)
                if key not in tables:
                    # Começa pelo bloco mais cheio; quase sempre já descarta o conjunto.
                    use, tables[key] = used[key], []
                    for j, i, m, want in sorted(need, key=lambda t: -t[2].sum()):
                        good = np.zeros(1024, bool)
                        good[use] = (np.abs(im[use][:, m].astype(np.int16) - want[m]).max(-1) < 26).mean(-1) > .84
                        tables[key].append((j, i, good))
                        if not good.any():
                            break
                if not tables[key][-1][2].any():
                    continue
                for j, i, good in tables[key]:
                    ok &= good[c[j:j + ok.shape[0], i:i + ok.shape[1]]]
                for Y, X in zip(*np.nonzero(ok)):
                    hits += 1
                    for j, i, m in cover:
                        b = int(c[Y + j, X + i])
                        at = (key[0] if b < 640 else key[1], b)
                        if m.any() and (name, j, i + skip) not in self.found.setdefault(at, []):
                            self.found[at].append((name, j, i + skip))
                        if m.any() and (key, b) not in self.clean:
                            floor = None
                            if under and b == own[1][j, i] and (b < 640 or key == own[0]):
                                floor = under[j * w + i] if not skip else None
                            self.clean[key, b] = key, c, Y + j, X + i, m, (X - 1, X + w), Y + h, floor
            print(name, hits, flush=True) if __name__ != '__mp_main__' else None
        for s, blocks in MANUAL.items():
            for b, (floor, parts) in blocks.items():
                self.found[s + shift, b] = parts
                P = pair((primary, s + shift))
                self.clean[(primary, s + shift), b] = P.raw[floor].copy(), floor
        for at, (key, c, y, x, m, sides, below, floor) in [(k, v) for k, v in self.clean.items() if len(v) > 2]:
            self.clean[at] = self.wipe(pair(key), key, c, y, x, m, sides, below, floor)

    @staticmethod
    def core(shot, box):
        """Pixels do móvel: o retângulo sem o fundo que entra até o traço."""
        l = shot.astype(np.float32) @ LUMA
        wall = (l < 112) & box
        out, n = label(~wall)
        edge = ~box
        edge[[0, -1]] = True
        edge[:, [0, -1]] = True
        edge |= np.roll(edge, 1, 0) | np.roll(edge, -1, 0) | np.roll(edge, 1, 1) | np.roll(edge, -1, 1)
        outside = np.isin(out, np.unique(out[edge & (out > 0)]))
        m = box & ~outside
        return m if m.sum() > .35 * box.sum() else box

    def busy(self, key, b):
        return b < 0 or (key[0] if b < 640 else key[1], b) in self.found

    def wipe(self, P, key, c, y, x, m, sides, below, best):
        im = P.raw
        b = int(c[y, x])
        free = ~m
        if best is None and free.sum() >= 24:
            use = np.unique(c)
            use = [u for u in use if not self.busy(key, int(u)) and im[u].max() > 20]
            if use:
                score = (np.abs(im[use][:, free].astype(int) - im[b][free]).max(-1) < 10).mean(-1)
                if score.max() > .8:
                    best = use[int(score.argmax())]
        if best is None:
            near = [int(c[y, xx]) for xx in sides if 0 <= xx < c.shape[1]]
            if below < c.shape[0]:
                near.append(int(c[below, x]))
            near = [n for n in near if not self.busy(key, n) and im[n].max() > 20]
            if near and y == below - 1:
                # No pé do móvel, o fundo é piso.
                near.sort(key=lambda n: -(P.cls[n] == 7).sum())
            best = near[0] if near else None
        out = im[b].copy()
        if best is None:
            return fill(out, m, 16).astype(np.uint8), None
        out[m] = im[best][m]
        return out, best

    def dress(self, s, m, img):
        """Põe as peças 3D sobre a pintura 64x64 do bloco."""
        for name, j, i in self.found.get((s, m), ()):
            a = self.art[name][j * 64:j * 64 + 64, i * 64:i * 64 + 64].astype(np.float32)
            k = a[..., 3:] / 255
            img = img * (1 - k) + a[..., :3] * k
        return img
