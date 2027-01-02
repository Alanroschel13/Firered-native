"""Recorta das pinturas de hd/maps os desenhos que outros mapas repetem.

python3 tools/harvest.py ROM [ATLAS]

Grava hd/blocks.jpg e hd/blocks.png (64x64 por bloco, 16 por linha), a lista
hd/blocks.txt e hd/ground.png com grama, terra, água, mato e calçamento.
Na máscara, 255 conserva o atlas e 16 é desenho com sombra própria. O resto é
32 vezes o material de native/field.h mais a sombra pintada sobre ele, de 0 a 15.
"""
from collections import Counter, defaultdict
from pathlib import Path
import sys
import cv2
import numpy as np
from PIL import Image
from gba import Pair, Rom

# Pinturas em ordem de preferência. A primeira define o chão.
STYLE = 80
ORDER = [80, 81, 82, 83, 85, 86, 84, 207, 79]
KEEP, DRAWN = 255, 16
GRASS, DIRT, PAVE = 1, 2, 5


def load(path):
    return np.asarray(Image.open(path).convert('RGB'))


def quilt(image, good, n=256, b=72, o=28, tries=500, seed=3):
    """Textura periódica n x n costurada com recortes onde `good` é verdadeiro."""
    rng = np.random.default_rng(seed)
    low = cv2.GaussianBlur(image, (0, 0), 24)
    mean = image[good].mean(0)
    flat = image-(low-mean)*.85
    total = cv2.integral(good.astype(np.uint8))
    full = total[b:, b:]-total[:-b, b:]-total[b:, :-b]+total[:-b, :-b] == b*b
    spots = np.argwhere(full)
    k = int(np.ceil(n/(b-o)))
    out, done = np.zeros((n, n, 3), np.float32), np.zeros((n, n), bool)
    ramp = np.minimum(np.arange(b)+1, np.arange(b)[::-1]+1)
    for j in range(k):
        for i in range(k):
            at = np.ix_((np.arange(b)+j*n//k) % n, (np.arange(b)+i*n//k) % n)
            old, seen = out[at], done[at]
            best = None
            for y, x in spots[rng.integers(len(spots), size=tries)]:
                part = flat[y:y+b, x:x+b]
                cost = (((part-old)**2).sum(-1)*seen).sum()
                if best is None or cost < best[0]:
                    best = cost, part
            part = best[1]
            # Corte onde os dois recortes mais se parecem, suavizado em poucos pixels.
            w = np.minimum.outer(ramp, ramp).astype(np.float32)
            error = cv2.GaussianBlur(((part-old)**2).sum(-1), (0, 0), 2)
            w = 1/(1+np.exp(-(w-o*.4-np.clip(error/max(error[seen].mean(), 1), 0, 3)*2 if seen.any() else w)/1.2))
            w = np.where(seen, w, 1)[..., None].astype(np.float32)
            out[at] = old*(1-w)+part*w
            done[at] = True
    return out.clip(0, 255).astype(np.uint8)


def grow(mask, n):
    return cv2.dilate(mask.astype(np.uint8), cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (2*n+1, 2*n+1))) > 0


def main():
    rom = Rom(sys.argv[1])
    atlas = Path(sys.argv[2] if len(sys.argv) > 2 else 'build/hd')
    shift = 0x120B8 if rom.kind == 'ptbr' else 0
    # Pallet (78) não segue a grade bloco a bloco e fica só na própria pintura.
    numbers = sorted((int(p.stem) for p in Path('hd/maps').glob('*.jpg') if p.stem != '078'),
                     key=lambda i: (ORDER.index(i) if i in ORDER else len(ORDER), i))
    primary = rom.layouts[STYLE]['primary']
    town = [l for l in rom.layouts.values() if l['primary'] == primary]
    pairs = {l['secondary']: Pair(rom, primary, l['secondary']) for l in town}
    masks = {s: np.asarray(Image.open(atlas/('%08x.png' % (s-shift))))//32 for s in (primary, *pairs)}

    def kinds(second, m):
        sheet, m = (masks[primary], m) if m < 640 else (masks[second], m-640)
        return sheet[m//16*64:m//16*64+64, m % 16*64:m % 16*64+64]
    memo = {}

    def keys(second, m):
        """Os quatro quadrantes do desenho original. O mesmo pixel a pixel é o mesmo desenho."""
        k = (0 if m < 640 else second, m)
        if k not in memo:
            im, kind = pairs[second].image(m), kinds(second, m)
            # O chão em volta pode mudar. O que identifica o desenho são os pixels dele.
            im = np.where(kind[2::4, 2::4, None] == 0, im, 0)
            memo[k] = [im[y*8:y*8+8, x*8:x*8+8].tobytes() if (kind[y*32:y*32+32, x*32:x*32+32] == 0).sum() > 40
                       else None for y in (0, 1) for x in (0, 1)]
        return memo[k]
    def same(second, m):
        """Bloco inteiro, com o chão. Vazio quando não há desenho nele."""
        if not any(keys(second, m)):
            return None
        return np.where(kinds(second, m)[2::4, 2::4, None] == 0, pairs[second].image(m), 0).tobytes()
    paint = {i: load('hd/maps/%03d.jpg' % i).astype(np.float32) for i in numbers}

    covered = {i: np.asarray(Image.open('hd/maps/%03d.png' % i)) for i in numbers}

    # Chão: só a pintura de estilo, longe de qualquer desenho.
    art, l = paint[STYLE], rom.layouts[STYLE]
    h, w = l['cells'].shape
    kind = np.concatenate([np.concatenate([kinds(l['secondary'], int(m)) for m in row], 1) for row in l['cells']])
    r, g, b = cv2.split(cv2.GaussianBlur(art, (0, 0), 2.5))
    far = ~grow(kind == 0, 14)
    leaf = (kind == GRASS) & far & ~grow((r > g-8) | (b > g-62) | (g < 142), 5)
    sheet = np.zeros((768, 512, 3), np.uint8)
    sheet[:512] = load('hd/materials.png')[:512]
    sheet[:256, :256] = quilt(art, leaf)
    sheet[:256, 256:] = quilt(art, (kind == DIRT) & ~grow(kind != DIRT, 14))
    sheet[512:, :256] = quilt(art, (kind == PAVE) & ~grow(kind != PAVE, 10) & ~grow(g < 170, 3), b=96, o=36)
    sheet[512:, 256:] = sheet[512:, :256]
    Image.fromarray(sheet).save('hd/ground.png', optimize=True)
    base = {GRASS: sheet[:256, :256], DIRT: sheet[:256, 256:], PAVE: sheet[512:, :256]}
    base = {k: v.reshape(-1, 3).mean(0) for k, v in base.items()}

    # Onde cada quadrante e cada bloco aparecem nas pinturas.
    whole, where = defaultdict(list), defaultdict(list)
    for i in numbers:
        l = rom.layouts[i]
        if l['primary'] != primary:
            continue
        for y, x in np.ndindex(l['cells'].shape):
            if covered[i][y*64, x*64] == 255:
                continue
            full = same(l['secondary'], int(l['cells'][y, x]))
            if full:
                whole[full].append((i, y, x))
            for q, k in enumerate(keys(l['secondary'], int(l['cells'][y, x]))):
                if k:
                    where[q, k].append((i, y, x))
    known = [[(k, np.frombuffer(k, np.uint8).reshape(64, 3).astype(int)) for (p, k) in where if p == q] for q in range(4)]

    def nearest(q, key):
        """Mesmo desenho a menos de poucos pixels do contorno, que mudam com o chão."""
        if not key or where.get((q, key)):
            return key
        a = np.frombuffer(key, np.uint8).reshape(64, 3).astype(int)
        size, best = (a.sum(1) > 0).sum(), (9, None)
        for other, b in known[q]:
            wrong = int((np.abs(a-b).max(1) > 24).sum())
            if wrong < best[0] and wrong*6 <= size:
                best = wrong, other
        return best[1] or key
    close = {}
    use, beside = Counter(), defaultdict(Counter)
    for l in town:
        c, s = l['cells'], l['secondary']
        ident = np.where(c < 640, c, c+(list(pairs).index(s)+1)*1024)
        for y, x in np.ndindex(c.shape):
            k = int(ident[y, x])
            use[k] += 1
            for d, (v, u) in enumerate(((0, 1), (1, 0), (0, -1), (-1, 0))):
                if 0 <= y+v < c.shape[0] and 0 <= x+u < c.shape[1]:
                    beside[k, d][int(ident[y+v, x+u])] += 1
    patch = lambda c: paint[c[0]][c[1]*64:c[1]*64+64, c[2]*64:c[2]*64+64]
    chosen, out = {}, {}
    for k, _ in use.most_common():
        second = next(iter(pairs)) if k < 1024 else list(pairs)[k//1024-1]
        m = k % 1024
        quads = [close.setdefault((q, key), nearest(q, key)) for q, key in enumerate(keys(second, m))]
        votes = Counter(c for q, key in enumerate(quads) if key for c in where.get((q, key), ()))
        if not votes:
            continue
        most = max(votes.values())
        full = whole.get(same(second, m))
        options = full or [c for c, v in votes.items() if v == most]
        first = min(numbers.index(c[0]) for c in options)
        options = [c for c in options if numbers.index(c[0]) == first][:80]
        stack = np.stack([cv2.resize(patch(c), (16, 16), interpolation=cv2.INTER_AREA) for c in options])
        cost = np.abs(stack-np.median(stack, 0)).mean((1, 2, 3))
        for n, c in enumerate(options):
            for d, (v, u) in enumerate(((0, 1), (1, 0), (0, -1), (-1, 0))):
                for other, count in beside[k, d].most_common(3):
                    if chosen.get(other) == (c[0], c[1]+v, c[2]+u):
                        cost[n] -= 8*count/use[k]
        cell = options[int(cost.argmin())]
        chosen[k] = cell
        kind = kinds(second, m)
        color, mask = np.zeros((64, 64, 3), np.float32), np.full((64, 64), KEEP, np.uint8)
        for q, key in enumerate(quads):
            if not full and (not key or not where.get((q, key))):
                continue
            at = np.s_[q//2*32:q//2*32+32, q % 2*32:q % 2*32+32]
            source = cell if full or cell in where[q, key] else where[q, key][0]
            part, below = patch(source)[at], rom.layouts[source[0]]
            below = kinds(below['secondary'], int(below['cells'][source[1:]]))
            soft = cv2.GaussianBlur(patch(source), (0, 0), 1.2)[at]
            # Chão da pintura, inteiro ou sombreado, e quanto de sombra ele tem.
            floor, shade = np.zeros((32, 32), bool), np.zeros((32, 32), np.float32)
            for n in np.unique(below):
                if n not in base:
                    continue
                k_ = soft@[.3, .59, .11]/(base[n]@[.3, .59, .11])
                like = np.abs(soft-base[n]*np.minimum(k_, 1)[..., None]).max(-1) < (36 if n == GRASS else 22)
                like &= grow(below == n, 6)[at] & (k_ > .3) & ~floor
                shade = np.where(like, np.clip((.95-k_)/.05, 0, 15), shade)
                floor |= like
            ground = kind[at]
            # Sobre outro tipo de chão só vale o próprio desenho.
            alike = (ground == below[at]) | grow(kind == 0, 2)[at]
            # Longe do desenho, um tufo ou pedrinha da pintura ficaria cortado. A água é do atlas.
            near = np.where(ground == 3, grow(kind == 0, 3)[at], grow(kind == 0, 10)[at])
            drawn = (kind == 0)[at] | (~floor & alike & near)
            shade = np.where(floor, shade, 0)
            put = np.where(drawn, DRAWN, np.where(np.isin(ground, list(base)), ground*32+shade.astype(int), KEEP))
            fill = part.copy()
            for n, mean in base.items():
                fill[(put != DRAWN) & (ground == n)] = mean
            color[at], mask[at] = fill, put
        if (mask == DRAWN).any():
            out[k] = color, mask
    names = {k: (primary if k < 1024 else list(pairs)[k//1024-1])-shift for k in out}
    order = sorted(out, key=lambda k: (names[k], k % 1024))
    rows = (len(order)+15)//16
    big, flags = np.zeros((rows*64, 1024, 3), np.uint8), np.full((rows*64, 1024), KEEP, np.uint8)
    for n, k in enumerate(order):
        at = np.s_[n//16*64:n//16*64+64, n % 16*64:n % 16*64+64]
        big[at], flags[at] = out[k][0].clip(0, 255), out[k][1]
    Image.fromarray(big).save('hd/blocks.jpg', quality=92, subsampling=0)
    Image.fromarray(flags).save('hd/blocks.png', optimize=True)
    Path('hd/blocks.txt').write_text(''.join('%08x %d\n' % (names[k], k % 1024-(640 if k >= 1024 else 0)) for k in order))
    total = sum(use.values())
    print('%d blocos, %.0f%% das células com desenho coberto' % (
        len(order), 100*sum(use[k] for k in order)/sum(
            use[k] for k in use if any(keys(next(iter(pairs)) if k < 1024 else list(pairs)[k//1024-1], k % 1024)))))


if __name__ == '__main__':
    main()
