"""Gera native/people.h a partir dos fontes do pret/pokefirered.

python3 tools/actors.py PASTA_DO_POKEFIRERED
"""
import re
import sys
from pathlib import Path
from people import PLAYERS, STILL, STEP, all_names

src = Path(sys.argv[1]) / 'src/data/object_events'
order = re.findall(r'\[OBJ_EVENT_GFX_\w+\]\s*=\s*&gObjectEventGraphicsInfo_(\w+)', (src / 'object_event_graphics_info_pointers.h').read_text())
info = {}
for m in re.finditer(r'gObjectEventGraphicsInfo_(\w+) = \{(.*?)\n\};', (src / 'object_event_graphics_info.h').read_text(), re.S):
    get = lambda k: re.search(r'\.%s = ([^,\n]+)' % k, m[2])[1]
    info[m[1]] = int(get('width')), int(get('height')), get('images')
pics = {m[1]: m[2].count('_frame') for m in re.finditer(r'(sPicTable_\w+)\[\] = \{(.*?)\};', (src / 'object_event_pic_tables.h').read_text(), re.S)}
names = all_names()
rows = []
for gid, name in enumerate(order):
    w, h, table = info[name]
    pic, n = table.split('_')[1], pics[table]
    who = next((p for p in PLAYERS if pic.startswith(p) and name.startswith(p)), None)
    if w > 32:
        rows.append((gid, '', 'NONE', 0, 0, name)); continue
    if who:
        kind = {'Normal': 'PLAYER', 'Bike': 'BIKE', 'Surf': 'SURF', 'Item': 'ITEM', 'VSSeekerBike': 'SEEK', 'Fish': 'FISH'}[pic[len(who):]]
        sheet = who if kind == 'PLAYER' else who + 'Gear'
    elif pic in names:
        sheet = pic
        kind = 'LIE' if pic == 'OldManLyingDown' else 'BIKE' if pic == 'Biker' else 'STILL' if pic in STILL else 'WALK'
        # O último quadro destas tabelas é de outra pose ou de outro personagem.
        if pic in ('OldMan2', 'RSBrendan'):
            n = 9
    else:
        sheet, kind = f't{gid}', 'THING'
    rows.append((gid, sheet, kind, n, STEP.get(sheet, 8), name))
out = ['// Gerado por tools/actors.py. Uma linha por OBJ_EVENT_GFX: folha, conjunto de poses, quadros, passos do ciclo.']
out += [f'{{"{s}",SET_{k},{n},{c}}}, // {g} {nm}' for g, s, k, n, c, nm in rows]
Path(__file__).resolve().parent.parent.joinpath('native/people.h').write_text('\n'.join(out) + '\n')
print(len(rows), sum(r[2] == 'THING' for r in rows), 'objetos')
