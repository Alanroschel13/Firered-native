"""Check ordinary NPCs against the game's pose layout, including wide cells."""
from pathlib import Path
import sys
from PIL import Image

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'tools'))
from people import tasks, wide

count = poses = 0
dedicated = set('Red Green Blue ProfOak Misty Brock LtSurge Erika Koga Sabrina Blaine Giovanni'.split())
for path in sorted((root / 'hd/people').glob('*.png')):
    name = path.stem
    if name in dedicated or name.endswith('Gear'):
        continue
    frames = tasks(name)
    w, h = (192, 192) if wide(name) else (96, 144)
    with Image.open(path) as image:
        alpha = image.convert('RGBA').getchannel('A').point(lambda a: 255 if a > 80 else 0)
    assert alpha.size == (8*w, ((len(frames)+7)//8)*h), name
    for i, pose in enumerate(frames):
        x, y = i % 8*w, i // 8*h
        box = alpha.crop((x,y,x+w,y+h)).getbbox()
        assert box and box[0] and box[1] and box[2] < w and box[3] < h, (name, pose, box)
        if not wide(name) and not name.endswith('Water') and pose[0] in ('idle','walk'):
            assert 122 <= box[3] <= 136, (name, pose, box)
    poses += len(frames)
    count += 1
print(count, 'NPC sheets,', poses, 'poses OK')
