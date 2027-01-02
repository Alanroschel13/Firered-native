"""Build private map reference packs. Run from the project root after preparing the atlases."""
import csv
import io
import json
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile
from PIL import Image
from gba import Rom

rom, pret, atlas, classes, native, out = map(Path, sys.argv[1:7])
out.mkdir(parents=True, exist_ok=True)
images = out / 'renders'
images.mkdir(exist_ok=True)
layouts = Rom(rom).layouts
names = json.loads((pret/'data/layouts/layouts.json').read_text())['layouts']
cities = [81,79,80,82,83,84,85,86,87,207,88]+list(range(230,237))
pilot = [81,79,89,117]
packs = {0:'00-Comece-aqui',1:'01-Cidades',2:'02-Rotas-e-Floresta',
         3:'03-Outros-mapas-001-229',4:'04-Outros-mapas-230-383'}
jobs = {}
for i in dict.fromkeys(cities+pilot+list(range(90,114))+list(layouts)):
    if i in (4,14,46,52,53,54,78) or i not in layouts:
        continue
    z, a = names[i-1], layouts[i]
    assert (a['width'],a['height']) == (z['width'],z['height'])
    group = 1 if i in cities else 2 if 89<=i<=113 or i==117 else 3 if i<230 else 4
    scale = 64 if group==1 or i in pilot else 32
    name = '%03d_%s.jpg'%(i,z['name'].removesuffix('_Layout'))
    jobs[i] = (group,name,a['width']*scale,a['height']*scale,scale)
if len(jobs)!=357:
    raise ValueError('Unexpected layout count')
if '--reuse' not in sys.argv[7:]:
    commands = ''.join(f'{i} {s} {images/name}\n' for i,(_,name,_,_,s) in jobs.items())
    subprocess.run(['java','-Xmx768m',f'-Djava.library.path={native}','-cp',classes,
                    'br.firered.MapExport',rom,atlas],input=commands,text=True,check=True)
events = {}
for p in sorted((pret/'data/maps').glob('*/map.json')):
    info = json.loads(p.read_text())
    for warp in info.get('warp_events',[]):
        events.setdefault(info['layout'],[]).append((info['name'],warp))
for group, title in packs.items():
    index, doors = io.StringIO(), io.StringIO()
    iw,dw = csv.writer(index),csv.writer(doors)
    iw.writerow(['arquivo','largura_px','altura_px','px_por_bloco'])
    dw.writerow(['arquivo','mapa','x_bloco','y_bloco','centro_x_px','centro_y_px','destino'])
    with ZipFile(out/(title+'.zip'),'w') as bundle:
        bundle.write('hd/maps/078.jpg','078_Pallet_REFERENCIA.jpg')
        bundle.write('tools/map-prompt.txt','LEIA-ME.txt')
        for i,(g,name,w,h,s) in jobs.items():
            if not (i in pilot if group==0 else group==g):
                continue
            with Image.open(images/name) as frame:
                assert frame.size==(w,h),name
                frame.load()
            bundle.write(images/name,name)
            iw.writerow([name,w,h,s])
            for label,warp in events.get(names[i-1]['id'],[]):
                x,y=warp['x'],warp['y']
                if isinstance(x,int) and isinstance(y,int) and 0<=x<w//s and 0<=y<h//s:
                    dw.writerow([name,label,x,y,x*s+s//2,y*s+s//2,warp['dest_map']])
        bundle.writestr('dimensoes.csv',index.getvalue())
        bundle.writestr('entradas-pret.csv',doors.getvalue())
    with ZipFile(out/(title+'.zip')) as bundle:
        assert bundle.testzip() is None
        print(title,len(bundle.namelist())-4,flush=True)
