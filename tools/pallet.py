"""Run from repo root with blender -b -t 3 -P tools/pallet.py -- hero or town."""
import bpy, math, random, sys, os
from math import sin, cos, pi, sqrt
from mathutils import Vector
b=bpy; b.ops.wm.read_factory_settings(use_empty=True)
s=b.context.scene
s.render.engine='CYCLES'
s.cycles.samples=24
s.cycles.max_bounces=2
s.cycles.use_denoising=False
s.render.resolution_percentage=100
s.render.film_transparent=True
s.view_settings.view_transform='Standard'
s.world=b.data.worlds.new("Sky")
s.world.color=(.63,.73,.9)
b.ops.object.light_add(type='SUN',location=(5,2,10))
sun=b.context.object
sun.rotation_euler=Vector((.55,.38,-1)).to_track_quat('-Z','Y').to_euler()
sun.data.energy=3.1
sun.data.angle=.18
b.ops.object.camera_add()
cam=s.camera=b.context.object
cam.data.type='ORTHO'
def camera(x,y,z,w,h,px):
 cam.location=(x,-y-30,z+30)
 cam.rotation_euler=(pi/4,0,0)
 cam.data.ortho_scale=max(w,h)
 s.render.resolution_x=int(px*w)
 s.render.resolution_y=int(px*h)
def render(name):
 s.render.filepath=os.path.abspath('legacy08/'+name+'.png')
 b.ops.render.render(write_still=True)
mats={}; meshes={}
def obj(kind,c,x,y,z,w,d,h,rot=0):
 key=(kind,c)
 if key not in meshes:
  if kind=='round': b.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=14,radius=.5)
  elif kind=='leaf': b.ops.mesh.primitive_ico_sphere_add(subdivisions=2,radius=.5)
  else: b.ops.mesh.primitive_cube_add(size=1)
  o=b.context.object
  meshes[key]=o.data
  if kind=='round':
   for f in o.data.polygons:f.use_smooth=True
  if c not in mats:
   m=mats[c]=b.data.materials.new(c)
   m.diffuse_color=tuple((v/255)**2.2 for v in bytes.fromhex(c))+(1,)
  o.data.materials.append(mats[c])
 else:
  o=b.data.objects.new(c,meshes[key]);s.collection.objects.link(o)
 o.location=(x,-y,z);o.scale=(w,d,h);o.rotation_euler.x=rot
 return o
def ball(*args):return obj('round',*args)
def box(*args):return obj('box',*args)
def leaf(*args):return obj('leaf',*args)
red='ed3435'; navy='233350'; skin='ffb879'; white='fff3d9'; hair='38212b'; gold='ffbb34'
def player(step):
 root=b.data.objects.new('Trainer',None);s.collection.objects.link(root)
 ball(navy,0,0,.68,.62,.51,.76)
 ball(red,0,0,.78,.72,.53,.56)
 box(white,0,.269,.74,.17,.03,.49)
 ball('b06527',0,-.28,.76,.64,.38,.68)
 ball(gold,0,-.39,.82,.59,.24,.5)
 for i in (-1,1):
  a=step*i
  ball('466697',i*.17,a*.14,.33,.3,.32,.49,a*.3)
  ball(red,i*.17,.075+a*.23,.16,.33,.5,.25)
  ball(white,i*.17,.08+a*.23,.09,.34,.51,.13)
  ball(navy,i*.38,-a*.12,.8,.26,.33,.33)
  ball(skin,i*.39,-a*.22,.62,.23,.25,.33)
  ball(gold,i*.25,.203,.83,.083,.08,.36)
 ball(hair,0,-.05,1.32,1.08,1,1.02)
 ball(skin,0,.139,1.27,.97,.88,.85)
 for i in (-1,1):
  ball(skin,i*.47,.09,1.25,.17,.21,.25)
  ball(hair,i*.43,.26,1.45,.17,.24,.49)
  ball(navy,i*.184,.536,1.29,.115,.085,.205)
  ball(white,i*.184-.018,.577,1.33,.04,.022,.06)
  for j in range(3):leaf(hair,i*(.36+j*.065),-.28+j*.13,1.18,.28,.3,.37+j*.06)
 ball(hair,0,.565,1.13,.11,.03,.035)
 ball(red,0,-.025,1.65,1.23,1.19,.84)
 ball(white,0,.33,1.69,1,.49,.65)
 ball(red,0,.51,1.56,1.17,.71,.105,-.18)
 ball(red,0,0,2.06,.14,.14,.08)
 ball(navy,0,.57,1.79,.24,.06,.22)
 ball(white,0,.596,1.79,.115,.028,.11)
 for o in list(s.objects):
  if o.type=='MESH':o.parent=root
 return root
if sys.argv[-1]=='hero':
 camera(0,0,.93,2.4,2.4,80)
 cam.location=(0,-30,.93+30/sqrt(3));cam.rotation_euler.x=pi/3
 s.cycles.samples=32
 for step in (0,-1,1):
  p=player(step)
  for face,angle in enumerate((0,pi,-pi/2)):
   p.rotation_euler.z=angle
   render('walk'+str(face if not step else 3+face*2+int(step>0)))
  for o in list(p.children):b.data.objects.remove(o,do_unlink=True)
 sys.exit(0)
random.seed(7)
r=random.uniform
def tile(c,x,y,w,d,z=.012):
 box(c,x,y*sqrt(2),z,w,d*sqrt(2),.014)
camera(12,10*sqrt(2),0,24,20,80)
tile('65bf68',12,10,26,22,-.01)
for x,y,w,d in [(12,3,20,2),(3,10,2,15),(21,10,2,15),(11.5,6,3,5),(12,8.95,19,1.9),(11.5,12,3,6),(12,15,18,1.95),(5.5,16,5,2),(19.5,16,3,2),(13,1,2,3)]:
 tile('e4bf87',x,y,w,d)
for i in range(550):
 x,y=r(1,23),r(1,20)
 if 2<x<22 and (8<y<9.87 or 2<y<3.9 or x<4 or x>20 or 14<y<15.9):
  ball(random.choice(['eab978','fff1bf']),x,y*sqrt(2),.022,r(.05,.23),.1,.023)
 else:
  leaf(random.choice(['9fdf56','49ad60']),x,y*sqrt(2),0,.11,.12,.18)
def home(x,end,w,lab=False):
 y=end*sqrt(2)
 wall='ffe299' if lab else 'fff2d5'
 box(wall,x,y-1.47,1.35,w-.34,2.94,2.7)
 box('8596af',x,y-1.48,.19,w-.22,3,.38)
 for j in (-1,1):box(white,x+j*(w/2-.21),y-1.48,1.4,.18,3.08,2.6)
 door=x if lab else x-1
 box(navy,door,y,.96,1.04,.14,1.92)
 box('168684' if lab else 'b75031',door,y+.08,.9,.82,.07,1.72)
 box('94e3fb',door,y+.13,1.24,.6,.04,.64)
 ball(gold,door+.27,y+.18,.71,.13,.12,.13)
 box('fff5ce',door,y+.19,.08,1.3,.5,.16)
 for a in ([x-2,x+2] if lab else [x+.91]):
  box(navy,a,y,1.32,1.6,.13,1.23)
  box('5db4ee',a,y+.08,1.33,1.43,.05,1.04)
  box('b9edff',a,y+.11,1.15,1.43,.04,.52)
  box(white,a,y+.15,1.35,.075,.05,1.12)
  box(white,a,y+.15,.71,1.86,.28,.15)
  box('de7041',a,y+.15,1.98,1.77,.4,.11)
 box(navy,x,y-1.47,2.61,w,3.54,.25)
 if lab:
  box('a9b5c8',x,y-1.47,2.8,w-.19,3.33,.16)
  for j in range(13):box('78899e',x-3+j*.5,y-1.47,2.9,.032,3.27,.035)
  box('aa4739',x+2.25,y-2.1,3.32,1.12,1.22,1)
  box(navy,x+2.25,y-2.1,3.85,1.24,1.3,.15)
  for j in (-1,1):ball('74daff',x+j*.66,y+.03,2.05,.64,.3,.64)
 else:
  for j in (-1,1):
   for k in range(6):
    box(['d83e29','ec5731','f66b38'][k%3],x,y-1.47+j*(.15+.305*k),3.95-.23*k,w+.15,.46,.18,j*.64)
   for k in range(11):
    box('ff8146',x-2.47+.494*k,y-1.47+j*.91,3.45,.053,2.29,.084,j*.64)
  box('ffa653',x,y-1.47,4.13,w+.2,.25,.22)
  box(navy,x-3,y+.03,.55,.13,.14,1.1)
  ball('5482ab',x-3,y+.03,1.07,.64,.73,.58)
  box(red,x-2.7,y+.09,1.32,.08,.26,.26)
home(7.5,7.87,5);home(16.5,7.87,5);home(16.5,13.86,7,True)
tile('218ca4',9,18.55,4.26,3.28,.033)
tile('3ecbdd',9,18.65,3.96,3.28,.048)
for i in range(28):
 ball('a7fff6',r(7.2,10.8),r(17.2,20)*sqrt(2),.064,r(.09,.39),.049,.016)
for a,y,n in [(5,11.6,5),(13,16.6,6)]:
 box('966042',a+n/2,y*sqrt(2),.53,n,.16,.2)
 for i in range(n*2):
  box(white,a+.25+i*.5,y*sqrt(2)+.11,.48,.35,.19,.95)
for i in range(5):
 for j in range(3):
  x=5.36+i*.9;y=(12.2+j*.61)*sqrt(2)
  leaf('328043',x,y,.16,.92,.94,.54)
  for k in range(4):
   ball(['ff3e50','ff8764','ffde36'][j],x+.2*cos(k*1.57),y+.2*sin(k*1.57),.42,.32,.32,.31)
  ball('fff397',x,y,.51,.23,.23,.22)
box('79492f',5.5,20.43,.6,.16,.19,1.2)
box('cc8047',5.5,20.43,1.13,1.09,.16,.68)
for j in range(3):box(white,5.5,20.53,1+j*.14,.64,.035,.039)
def tree(x,y):
 y=y*sqrt(2)
 box('6c4629',x,y,.57,.55,.55,1.14)
 for i in range(7):
  a=i*2*pi/7
  leaf('207747',x+.58*cos(a),y+.58*sin(a),1.12,1.36,1.39,1.49)
  leaf('45a53c',x+.51*cos(a),y+.51*sin(a),1.76,1.18,1.3,1.4)
 leaf('91ce3b',x,y,2.32,1.75,1.78,1.55)
for x in range(1,24,2):
 if x!=13:tree(x,1.41)
for y in range(3,22,2):
 for x in (1,23):tree(x,y)
render('pallet')
