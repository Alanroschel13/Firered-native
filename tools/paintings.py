"""Gera native/paintings.h: de quais mapas cada pintura de hd/maps pode ser vista.

python3 tools/paintings.py ROM_ORIGINAL_REV1 POKEFIRERED
"""
import json
from pathlib import Path
import sys
from gba import Rom

rom, pret = Rom(sys.argv[1]), Path(sys.argv[2])
shift = 0x120b8 if rom.kind == 'ptbr' else 0
names = json.loads((pret/'data/layouts/layouts.json').read_text())['layouts']
number = {z['id']: i+1 for i, z in enumerate(names) if 'id' in z}
maps = [json.loads(p.read_text()) for p in sorted((pret/'data/maps').glob('*/map.json'))]
layout = {m['id']: number[m['layout']] for m in maps}
painted = sorted(int(p.stem) for p in Path('hd/maps').glob('*.jpg'))
painted.extend([89, 117])
rows = {(i, i, 0, 0) for i in painted}
for m in maps:
    here = number[m['layout']]
    for c in m.get('connections') or []:
        there, side, at = layout[c['map']], c['direction'], c['offset']
        if there not in painted or side not in ('up', 'down', 'left', 'right'):
            continue
        a, b = rom.layouts[here], rom.layouts[there]
        rows.add((here, there,
                  {'left': -b['width'], 'right': a['width']}.get(side, at),
                  {'up': -b['height'], 'down': a['height']}.get(side, at)))
text = ''.join('{0x%08x,0x%08x,%d,%d,%d},\n' % (rom.layouts[a]['address']-shift, rom.layouts[b]['address']-shift, b, x, y)
               for a, b, x, y in sorted(rows))
Path('native/paintings.h').write_text('// Gerado por tools/paintings.py.\n'+text)
print(text, end='')
