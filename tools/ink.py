"""Acabamento dos personagens: contorno escuro fino e cor um pouco mais viva."""
import numpy as np
from scipy.ndimage import gaussian_filter, maximum_filter


def ink(a, width=1.35):
    a = a.astype(np.float32) / 255
    rgb, al = a[..., :3], a[..., 3]
    near = np.stack([maximum_filter(1 - rgb[..., k] * al, 3) for k in range(3)], -1)
    wide = np.clip(gaussian_filter(maximum_filter(al, 3), .55) * width - .12, 0, 1)
    # cor do contorno: a cor vizinha, bem mais escura
    w = gaussian_filter(al, 1.2)[..., None] + 1e-4
    around = np.stack([gaussian_filter(rgb[..., k] * al, 1.2) for k in range(3)], -1) / w
    line = around * .30 + np.array([.03, .02, .06])
    l = (rgb @ np.array([.3, .59, .11], np.float32))[..., None]
    rgb = np.clip(l + (rgb - l) * 1.10, 0, 1)
    rgb = np.clip((rgb - .5) * 1.06 + .5, 0, 1)
    out = al + wide * (1 - al)
    c = (rgb * al[..., None] + line * (wide * (1 - al))[..., None]) / (out[..., None] + 1e-5)
    return (np.concatenate([c, out[..., None]], -1).clip(0, 1) * 255 + .5).astype(np.uint8)
