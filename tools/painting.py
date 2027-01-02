"""Encaixa um cenário pintado na grade do jogo e grava hd/maps/NNN.jpg e NNN.png.

python3 tools/painting.py NUMERO PINTURA CENARIO.jpg ROM PESOS.pth [ATLAS] [X,Y,LADO] [RECUSAS]

CENARIO é o quadro exportado por tools/MapExport.java. X,Y,LADO é o quadro que a
pintura cobre, em blocos do mapa, como em tools/frame.py. Sem ele, cobre o mapa todo.
RECUSAS são retângulos x,y,largura,altura separados por ponto e vírgula. Neles e fora
do quadro a máscara vale 255 e o aplicativo usa o atlas.
"""
from multiprocessing import get_context
from pathlib import Path
import sys
import cv2
import numpy as np
from gba import Rom


def edges(image):
    image = cv2.GaussianBlur(image.astype(np.float32), (0, 0), 1)
    return cv2.magnitude(cv2.Sobel(image, 5, 1, 0), cv2.Sobel(image, 5, 0, 1))


def drift(paint, game, size=28):
    """Desvio suave (polinômio de grau 2) da pintura em relação ao cenário, em pixels."""
    a, b = edges(cv2.cvtColor(paint, 6)), edges(cv2.cvtColor(game, 6))
    n, reach = size*6, size//3
    at, found = [], []
    for y in range(reach, a.shape[0]-n-reach, n//3):
        for x in range(reach, a.shape[1]-n-reach, n//3):
            part = b[y:y+n, x:x+n]
            if part.std() < 20:
                continue
            score = cv2.matchTemplate(a[y-reach:y+n+reach, x-reach:x+n+reach], part, cv2.TM_CCOEFF_NORMED)
            _, best, _, (u, v) = cv2.minMaxLoc(score)
            if best > .35 and 0 < u < 2*reach and 0 < v < 2*reach:
                at.append((x+n/2, y+n/2))
                found.append((u-reach, v-reach))
    at, found = np.array(at), np.array(found, float)
    base = lambda p: np.stack([np.ones(len(p)), *(p/1000).T, (p[:, 0]/1000)**2,
                               (p[:, 1]/1000)**2, p[:, 0]*p[:, 1]/1e6], 1)
    keep = np.ones(len(at), bool)
    for _ in range(8):
        fit = np.linalg.lstsq(base(at[keep]), found[keep], rcond=None)[0]
        error = np.linalg.norm(base(at)@fit-found, axis=1)
        keep = error < max(1., 2.5*np.median(error[keep]))
    print('Encaixe: %d de %d recortes, resíduo mediano %.2f px, desvio até %.1f px' % (
        keep.sum(), len(at), np.median(error[keep]), np.abs(base(at)@fit).max()))
    yy, xx = np.mgrid[:a.shape[0], :a.shape[1]]
    move = (base(np.stack([xx.ravel(), yy.ravel()], 1))@fit).reshape(*a.shape, 2)
    return move.astype(np.float32)


def enlarge(job):
    import torch
    from upscale import load
    torch.set_num_threads(1)
    piece, weights = job
    with torch.no_grad():
        x = torch.from_numpy(piece[..., ::-1].copy()).float().permute(2, 0, 1)[None]/255
        return (load(weights)(x).clamp(0, 1)[0].permute(1, 2, 0).numpy()[..., ::-1]*255).astype(np.uint8)


def sharpen(image, weights, tile=160, pad=8):
    """Real-ESRGAN x4 em ladrilhos."""
    h, w = image.shape[:2]
    big = cv2.copyMakeBorder(image, pad, pad+tile, pad, pad+tile, cv2.BORDER_REFLECT)
    spots = [(y, x) for y in range(0, h, tile) for x in range(0, w, tile)]
    out = np.zeros(((h+tile)*4, (w+tile)*4, 3), np.uint8)
    with get_context('spawn').Pool(4) as pool:
        jobs = ((big[y:y+tile+2*pad, x:x+tile+2*pad], weights) for y, x in spots)
        for (y, x), part in zip(spots, pool.imap(enlarge, jobs)):
            out[y*4:(y+tile)*4, x*4:(x+tile)*4] = part[pad*4:-pad*4, pad*4:-pad*4]
    return out[:h*4, :w*4]


def tone(image, rom, number, cells, style=80):
    """Ajuste linear de cor que aproxima os blocos em comum da pintura de estilo."""
    mine, other = rom.layouts[number], rom.layouts[style]
    model = cv2.imread('hd/maps/%03d.jpg' % style)
    if number in (style, 78) or model is None or mine['primary'] != other['primary']:
        return image

    def means(art, cells):
        small = cv2.resize(art, (cells.shape[1]*4, cells.shape[0]*4), interpolation=cv2.INTER_AREA)
        return {m: np.median([small[y*4:y*4+4, x*4:x*4+4].reshape(-1, 3) for y, x in np.argwhere(cells == m)], 0)
                for m in np.unique(cells[cells < 640])}
    a, b = means(image, cells), means(model, other['cells'])
    both = sorted(set(a) & set(b))
    x = np.concatenate([a[m] for m in both])/255
    y = np.concatenate([b[m] for m in both])/255
    base = lambda v: np.concatenate([v, np.ones((*v.shape[:-1], 1))], -1)
    near = np.hstack([np.eye(3), np.zeros((3, 1))]).T
    keep = np.ones(len(x), bool)
    for _ in range(5):
        u = base(x[keep])
        fit = near+np.linalg.solve(u.T@u+np.eye(4)*keep.sum()*.004, u.T@(y[keep]-u@near))
        error = np.abs(base(x)@fit-y).max(1)
        keep = error < max(.05, 2.5*np.median(error))
    print('Cor: %d blocos em comum, diferença mediana %.1f -> %.1f' % (
        len(both), np.median(np.abs(x-y))*255, np.median(np.abs(base(x)@fit-y))*255))
    return (base(image.astype(np.float32)/255)@fit*255).clip(0, 255).astype(np.uint8)


def water(rom, layout, atlas):
    """Água que se move por baixo da animação do aplicativo, pelos materiais dos blocos."""
    h, w = layout['cells'].shape
    mask = np.zeros((h*64, w*64), np.uint8)
    shift = 0x120B8 if rom.kind == 'ptbr' else 0
    sets = {k: cv2.imread('%s/%08x.png' % (atlas, layout[k]-shift), 0) for k in ('primary', 'secondary')}
    for y in range(h):
        for x in range(w):
            m = int(layout['cells'][y, x])
            sheet, m = (sets['primary'], m) if m < 640 else (sets['secondary'], m-640)
            block = sheet[m//16*64:m//16*64+64, m % 16*64:m % 16*64+64]
            mask[y*64:y*64+64, x*64:x*64+64] = np.where(block == 3*32, 3*32, 0)
    return mask


if __name__ == '__main__':
    number, source, game, rom, weights = sys.argv[1:6]
    atlas = sys.argv[6] if len(sys.argv) > 6 else 'build/hd'
    rom = Rom(rom)
    layout = rom.layouts[int(number)]
    H, W = layout['cells'].shape
    paint, game = cv2.imread(source), cv2.imread(game)
    if len(sys.argv) > 7:
        x0, y0, n = map(int, sys.argv[7].split(','))
        nx = ny = n
    else:
        x0, y0, nx, ny = 0, 0, W, H
    refused = [tuple(map(int, r.split(','))) for r in sys.argv[8].split(';')] if len(sys.argv) > 8 else []
    # Parte do mapa que a pintura cobre: blocos l..l+w e t..t+h.
    l, t = max(x0, 0), max(y0, 0)
    w, h = min(x0+nx, W)-l, min(y0+ny, H)-t
    sy, sx = paint.shape[0]/ny, paint.shape[1]/nx
    paint = paint[round((t-y0)*sy):round((t-y0+h)*sy), round((l-x0)*sx):round((l-x0+w)*sx)]
    g = game.shape[0]//H
    game = game[t*g:(t+h)*g, l*g:(l+w)*g]
    size = 28
    move = drift(cv2.resize(paint, (w*size, h*size), interpolation=cv2.INTER_AREA),
                 cv2.resize(game, (w*size, h*size), interpolation=cv2.INTER_AREA), size)
    big = sharpen(paint, weights)
    yy, xx = np.mgrid[:h*64, :w*64].astype(np.float32)
    move = cv2.resize(move, (w*64, h*64))
    # Reduz a rede x4 antes de amostrar para não serrilhar.
    big = cv2.resize(big, (w*96, h*96), interpolation=cv2.INTER_AREA)
    xx, yy = ((xx+.5)/64+move[..., 0]/size)*96-.5, ((yy+.5)/64+move[..., 1]/size)*96-.5
    final = cv2.remap(cv2.GaussianBlur(big, (0, 0), .6), xx, yy, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    final = tone(final, rom, int(number), layout['cells'][t:t+h, l:l+w])
    # Só ondula o que a pintura também mostra como água.
    soft = cv2.GaussianBlur(final, (0, 0), 3).astype(int)
    wet = water(rom, layout, atlas)[t*64:(t+h)*64, l*64:(l+w)*64]
    wet[soft[..., 0] < soft[..., 2]+25] = 0
    edge = ((t*64, (H-t-h)*64), (l*64, (W-l-w)*64))
    final = np.pad(final, (*edge, (0, 0)), 'edge')
    wet = np.pad(wet, edge, constant_values=255)
    for x, y, a, b in refused:
        wet[y*64:(y+b)*64, x*64:(x+a)*64] = 255
    out = Path('hd/maps')
    out.mkdir(exist_ok=True)
    cv2.imwrite(str(out/('%03d.jpg' % int(number))), final,
                [cv2.IMWRITE_JPEG_QUALITY, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
    cv2.imwrite(str(out/('%03d.png' % int(number))), wet)
