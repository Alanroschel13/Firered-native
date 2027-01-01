"""Acabamento dos personagens: contorno fino por fora e entre as peças, como na folha de referência."""
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter, minimum_filter


def ink(a, lines, k):
    """a: cor RGBA; lines: peça e profundidade (16 bits); k: escala do desenho ampliado."""
    a = a.astype(np.float32) / 255
    rgb, al = a[..., :3], a[..., 3]
    h, w = al.shape
    solid = lines[..., 3] > 32768
    part = np.where(solid, np.round(lines[..., 0] / 65535 * 255), 0)
    deep = np.where(solid, lines[..., 1] / 65535 * 160, 999)
    inner = maximum_filter(part, 2) != minimum_filter(part, 2)
    jump = deep - minimum_filter(deep, 3) > .9
    edge = ((inner | jump) & solid).astype(np.float32)
    edge = np.clip(gaussian_filter(edge, .32 * k) * 2.3, 0, 1)
    l = (rgb @ np.array([.3, .59, .11], np.float32))[..., None]
    rgb = np.clip(l + (rgb - l) * .90, 0, 1)
    # cor da linha: a cor vizinha, bem mais escura e quente
    g = gaussian_filter(al, .9 * k)[..., None] + 1e-4
    around = np.stack([gaussian_filter(rgb[..., c] * al, .9 * k) for c in range(3)], -1) / g
    line = around * .26 + np.array([.07, .03, .05])
    rgb = rgb + (line - rgb) * (edge * .88)[..., None]
    out = np.clip(gaussian_filter(maximum_filter(al, int(.55 * k) * 2 + 1), .22 * k) * 1.3 - .15, 0, 1)
    total = al + out * (1 - al)
    c = rgb * al[..., None] + line * (out * (1 - al))[..., None]
    c, total = (v[:h // k * k, :w // k * k].reshape(h // k, k, w // k, k, -1).mean((1, 3)) for v in (c, total))
    return (np.concatenate([c / (total + 1e-5), total], -1).clip(0, 1) * 255 + .5).astype(np.uint8)
