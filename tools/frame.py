"""Monta o quadro quadrado que vai ao gerador: um mapa e as rotas em volta.

python3 tools/frame.py POKEFIRERED CENARIOS NUMERO X,Y,LADO SAIDA.jpg

CENARIOS é a pasta com os quadros NNN.jpg de tools/MapExport.java, todos com 32 px
por bloco. X e Y são o canto do quadro em blocos do mapa e podem ser negativos.
"""
import json
from pathlib import Path
import sys
import numpy as np
from PIL import Image

pret, scenes, number, window, out = sys.argv[1:6]
number = int(number)
x0, y0, n = map(int, window.split(','))
names = json.loads((Path(pret)/'data/layouts/layouts.json').read_text())['layouts']
index = {z['id']: i+1 for i, z in enumerate(names) if 'id' in z}
maps = [json.loads(p.read_text()) for p in sorted((Path(pret)/'data/maps').glob('*/map.json'))]
layout = {m['id']: index[m['layout']] for m in maps}
here = next(m for m in maps if index[m['layout']] == number)
scene = lambda i: np.asarray(Image.open('%s/%03d.jpg' % (scenes, i)).convert('RGB'))
town = scene(number)
h, w = town.shape[0]//32, town.shape[1]//32
# Cantos sem mapa repetem a faixa mais próxima, de dois em dois blocos como a mata.
pick = lambda a, size: np.where(a < 0, a % 2, np.where(a >= size, size-2+(a-size) % 2, a))
ys, xs = pick(np.arange(y0, y0+n), h), pick(np.arange(x0, x0+n), w)
frame = town.reshape(h, 32, w, 32, 3)[ys][:, :, xs].reshape(n*32, n*32, 3).copy()
for c in here['connections'] or []:
    side, at = c['direction'], c['offset']
    if side not in ('up', 'down', 'left', 'right'):
        continue
    part = scene(layout[c['map']])
    ph, pw = part.shape[0]//32, part.shape[1]//32
    x = {'left': -pw, 'right': w}.get(side, at)-x0
    y = {'up': -ph, 'down': h}.get(side, at)-y0
    u, v, r, b = max(x, 0), max(y, 0), min(x+pw, n), min(y+ph, n)
    if u < r and v < b:
        frame[v*32:b*32, u*32:r*32] = part[(v-y)*32:(b-y)*32, (u-x)*32:(r-x)*32]
Image.fromarray(frame).save(out, quality=95, subsampling=0)
