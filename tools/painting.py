"""Encaixa um cenário pintado na grade do jogo e grava hd/maps/NNN.jpg e NNN.png.

python3 tools/painting.py NUMERO PINTURA CENARIO.jpg ROM PESOS.pth [ATLAS] [TOPO,ESQ,BASE,DIR]

CENARIO é o quadro exportado por tools/MapExport.java. Os quatro últimos valores
são as margens, em blocos, que a pintura traz além do mapa.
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
    top, left, bottom, right = map(int, sys.argv[7].split(',')) if len(sys.argv) > 7 else (0, 0, 0, 0)
    rom = Rom(rom)
    layout = rom.layouts[int(number)]
    h, w = layout['cells'].shape
    paint, game = cv2.imread(source), cv2.imread(game)
    # A pintura inteira cobre o mapa e as margens. Corta o mapa com folga para o encaixe.
    sy, sx = paint.shape[0]/(h+top+bottom), paint.shape[1]/(w+left+right)
    paint = paint[round(top*sy):round((top+h)*sy), round(left*sx):round((left+w)*sx)]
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
    out = Path('hd/maps')
    out.mkdir(exist_ok=True)
    cv2.imwrite(str(out/('%03d.jpg' % int(number))), final,
                [cv2.IMWRITE_JPEG_QUALITY, 92, cv2.IMWRITE_JPEG_SAMPLING_FACTOR, cv2.IMWRITE_JPEG_SAMPLING_FACTOR_444])
    cv2.imwrite(str(out/('%03d.png' % int(number))), water(rom, layout, atlas))
