"""Extrai da imagem aprovada os materiais contínuos, os recortes e a pintura de Pallet."""
from pathlib import Path
import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter
ROOT = Path(__file__).resolve().parent.parent
R=Image.open(ROOT/'docs/referencia-hd.jpg').convert('RGB')
S = 64 / 48

big=np.asarray(R.resize((1536,1152),3)).astype(np.float32)
rng=np.random.default_rng(7)
def quilt(rects,N=256,b=64,o=20,flat=18,tries=60,keep=1.):
    # textura periódica por costura de recortes
    src=[big[int(y0*S):int(y1*S),int(x0*S):int(x1*S)] for x0,y0,x1,y1 in rects]
    mean=np.concatenate([s.reshape(-1,3) for s in src]).mean(0)
    out=[]
    for s in src:
        low=np.stack([gaussian_filter(s[...,c],flat,mode='reflect') for c in range(3)],-1)
        out.append(s-(low-mean)*keep)
    src=out;st=b-o
    n=int(np.ceil(N/st));step=N/n
    acc=np.zeros((N,N,3),np.float32);done=np.zeros((N,N),bool)
    for j in range(n):
        for i in range(n):
            y,x=int(j*step),int(i*step);yy=(np.arange(b)+y)%N;xx=(np.arange(b)+x)%N
            cur=acc[np.ix_(yy,xx)];dm=done[np.ix_(yy,xx)];best=None
            for _ in range(tries):
                s=src[rng.integers(len(src))]
                if s.shape[0]<b or s.shape[1]<b: continue
                a=rng.integers(s.shape[0]-b+1);c=rng.integers(s.shape[1]-b+1);p=s[a:a+b,c:c+b]
                e=(((p-cur)**2).sum(-1)*dm).sum()
                if best is None or e<best[0]:best=(e,p)
            p=best[1]
            # peso: mantém o existente nas bordas, costura em ~8 px no ponto de menor erro
            err=((p-cur)**2).sum(-1)
            w=np.ones((b,b),np.float32)
            def cut(err,dm):
                m=np.ones((b,b),np.float32);E=err[:,:o].copy();C=E.copy()
                for r in range(1,b):
                    pr=np.pad(C[r-1],1,constant_values=1e18);C[r]+=np.minimum(np.minimum(pr[:-2],pr[1:-1]),pr[2:])
                k=int(C[-1].argmin())
                for r in range(b-1,-1,-1):
                    m[r,:k]=0
                    if r: 
                        lo=max(0,k-1);k=lo+int(C[r-1][lo:k+2].argmin())
                return m
            if dm[:,:o].mean()>.9:w*=cut(err,dm)
            if dm[:o].mean()>.9:w*=cut(err.T,dm.T).T
            if dm[:,-o:].mean()>.9:w*=cut(err[:,::-1],dm)[:,::-1]
            if dm[-o:].mean()>.9:w*=cut(err[::-1].T,dm.T).T[::-1]
            w=gaussian_filter(w,1.2);w=np.where(dm,w,1)[...,None]
            acc[np.ix_(yy,xx)]=cur*(1-w)+p*w;done[np.ix_(yy,xx)]=True
    return acc.clip(0,255).astype(np.uint8)
M={}
M['grass']=quilt([(440,560,520,688),(195,462,420,512)],b=56,o=18)
M['dirt']=quilt([(110,400,590,450),(130,180,180,700),(545,160,592,420),(535,650,590,800),(600,770,1000,800)],b=56,o=18)
M['water']=quilt([(306,798,508,862)],b=72,o=26)
M['tall']=quilt([(112,765,280,815),(545,818,745,862)],b=52,o=18,flat=60)

sheet=np.concatenate([np.concatenate([M['grass'],M['dirt']],1),np.concatenate([M['water'],M['tall']],1)])
Image.fromarray(sheet).save(ROOT/'hd/materials.png')

BGR=np.asarray(R)[...,::-1].copy()
def cut(x0,y0,x1,y1,fg,bg=None,k=4,it=6,pad=0):
    c=cv2.resize(BGR[y0:y1,x0:x1],None,fx=k,fy=k,interpolation=cv2.INTER_CUBIC)
    m=np.full(c.shape[:2],cv2.GC_PR_BGD,np.uint8)
    P=lambda p:[np.round((np.array(p,float)-[x0,y0])*k).astype(np.int32)]
    for p in bg or []:cv2.fillPoly(m,P(p),cv2.GC_BGD)
    for p,s in fg:cv2.fillPoly(m,P(p),cv2.GC_FGD if s else cv2.GC_PR_FGD)
    a,b=np.zeros((1,65)),np.zeros((1,65));cv2.grabCut(c,m,None,a,b,it,cv2.GC_INIT_WITH_MASK)
    a=((m==1)|(m==3)).astype(np.uint8)
    n,l,s,_=cv2.connectedComponentsWithStats(a);a=(l==1+s[1:,4].argmax()).astype(np.uint8)
    a=cv2.morphologyEx(a,cv2.MORPH_CLOSE,np.ones((5,5),np.uint8))
    a=cv2.GaussianBlur(cv2.erode(a,np.ones((3,3),np.uint8)).astype(np.float32),(0,0),1.5)
    f=k*48/64
    o=np.dstack([c[...,::-1].astype(np.float32)*a[...,None],a*255])
    w=round((x1-x0)/48*64);h=round((y1-y0)/48*64)
    o=cv2.resize(o,(w,h),interpolation=cv2.INTER_AREA);al=o[...,3:]/255
    o[...,:3]=np.where(al>.01,o[...,:3]/np.maximum(al,.01),0)
    return o.clip(0,255).astype(np.uint8)

S={}
# coluna esquerda: ponta em (39,50); frente: tronco em (425,108)
S['crown']=cut(0,46,86,166,[([(39,50),(10,112),(18,120),(39,130),(62,120),(68,112)],1),([(37,49),(41,49),(86,140),(70,160),(5,160),(0,140)],0)],[[(0,46),(30,46),(4,90),(0,90)],[(48,46),(86,46),(86,105),(72,96)]])
S['foot']=cut(374,0,478,112,[([(425,0),(405,0),(396,70),(425,82),(456,70),(446,0)],1),([(415,80),(436,80),(440,104),(412,104)],1),([(402,0),(448,0),(478,75),(460,92),(442,108),(408,108),(392,92),(374,75)],0)],[[(374,0),(394,0),(386,20),(374,30)],[(456,0),(478,0),(478,30),(464,20)],[(374,98),(398,98),(398,112),(374,112)],[(452,98),(478,98),(478,112),(452,112)]])
S['flower']=cut(246,540,290,592,[([(262,545),(274,552),(282,560),(282,568),(270,578),(256,572),(250,556)],1)],None)
S['sign']=cut(428,492,484,546,[([(435,504),(478,504),(478,529),(435,529)],1),([(438,529),(443,529),(443,542),(438,542)],1),([(469,529),(474,529),(474,542),(469,542)],1),([(447,497),(458,497),(458,505),(447,505)],1)],None)
S['mail']=cut(202,304,240,376,[([(208,318),(220,310),(231,318),(232,352),(208,352)],1),([(217,352),(223,352),(223,371),(217,371)],1)],None)
c,f=S['crown'].astype(float),S['foot'].astype(float)
m=np.zeros(f.shape[:2],np.uint8)
cv2.fillPoly(m,[np.array([(0,0),(139,0),(139,88),(128,97),(118,101),(95,109),(69,118),(45,109),(20,101),(8,97),(0,88)])],255)
cv2.fillPoly(m,[np.array([(47,105),(92,105),(93,131),(90,138),(78,143),(60,143),(48,138),(46,131)])],255)
f[...,3]=np.minimum(f[...,3],cv2.GaussianBlur(m,(0,0),1))
T=np.zeros((204,150,4));C=np.zeros_like(T)
T[55:55+149,5:144]=f;C[2:162,21:136]=c     # centro x=74
t=np.clip((np.arange(204)-88)/10,0,1)[:,None,None]
pm=lambda a:np.dstack([a[...,:3]*a[...,3:]/255,a[...,3:]])
T=pm(C)*(1-t)+pm(T)*t
T=cv2.resize(T.astype(np.float32)[:,5:144],(128,186),interpolation=cv2.INTER_AREA)
a=T[...,3:]/255;T[...,:3]=np.where(a>.01,T[...,:3]/np.maximum(a,.01),0)
fl=S['flower'][4:62].astype(float);r,g,b=fl[...,0],fl[...,1],fl[...,2]
k=np.clip(np.maximum((g-r+2)/14,(r-g-52)/14),0,1);k=cv2.morphologyEx(np.pad(k,9),cv2.MORPH_CLOSE,np.ones((9,9)))[9:-9,9:-9];k=gaussian_filter(k,.7)
yy,xx=np.mgrid[:58,:59];lim=np.where(xx<27,43,np.where(xx>52,0,51));k*=np.clip((lim-yy)/2,0,1)
fl[...,3]*=k
sg=S['sign'];ml=S['mail']
out=dict(tree=T.clip(0,255).astype(np.uint8),flower=fl.astype(np.uint8),sign=sg,mail=ml)
(ROOT/'hd/sprites').mkdir(exist_ok=True)
for k,v in out.items(): Image.fromarray(v).save(ROOT/f'hd/sprites/{k}.png')

def over(dst,cls,spr,x,y):
    h,w=spr.shape[:2];s=spr.astype(np.float32);a=s[...,3:]/255
    dst[y:y+h,x:x+w]=dst[y:y+h,x:x+w]*(1-a)+s[...,:3]*a

# Linhas e colunas da imagem encaixadas na grade de 24x20 blocos.
Y=np.interp((np.arange(1280)+.5)/64,[0,3.45,8,9.5,11,12,14,16,17,20],[0,148,368,430,499,545,642,708,761,863]).astype(np.float32)
X=(np.arange(1536)+.5)/64
a=X*48;b=np.interp(X,[0,5.5,7,11,12.5,24],[0,235,291,520,592,1152]);t=np.clip(((np.arange(1280)/64)-16.2)/.7,0,1)[:,None]
mx=(a[None]*(1-t)+b[None]*t).astype(np.float32)-.5;my=np.repeat(Y[:,None],1536,1)-.5
p=cv2.remap(BGR[...,::-1],mx,my,cv2.INTER_CUBIC,borderMode=cv2.BORDER_REPLICATE).astype(np.float32)
bl=cv2.GaussianBlur(p,(0,0),1.6);p=p+(p-bl)*.5
k=np.zeros((1280,1536),np.uint8)
sg=cv2.resize(out['sign'][6:],(66,62),interpolation=3);kk=np.ones_like(k)
s=np.zeros((1280,1536),np.float32);al=sg[...,3]/255.;s[14*64+8:14*64+70,5*64+6:5*64+72]=al;p*=1-.35*cv2.blur(s,(9,9))[...,None]
over(p,kk,sg,5*64-1,14*64)
w=(p[...,2]>p[...,0]+35)&(p[...,2]>p[...,1]+12);w[:17*64+20]=0;w[:,:7*64]=0;w[:,11*64:]=0
w=cv2.erode(cv2.morphologyEx(w.astype(np.uint8),cv2.MORPH_CLOSE,np.ones((15,15))),np.ones((7,7)))
k[w>0]=3;p[w>0]=cv2.GaussianBlur(p,(0,0),7)[w>0]
p=p.clip(0,255).astype(np.uint8)
Image.fromarray(p).save(ROOT/'hd/maps/078.jpg',quality=93,subsampling=0)
Image.fromarray(k*32).save(ROOT/'hd/maps/078.png',optimize=True)
