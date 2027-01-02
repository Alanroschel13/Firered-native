"""Regras de cor, materiais e objetos aplicadas a cada bloco 16x16 do jogo."""
from pathlib import Path
from PIL import Image
from gba import *
from scipy.ndimage import gaussian_filter,label,zoom
from collections import Counter,defaultdict
import cv2
ROOT=Path(__file__).resolve().parent.parent
_m=np.array(Image.open(ROOT/'hd/materials.png').convert('RGB'))
M=dict(grass=_m[:256,:256],dirt=_m[:256,256:],water=_m[256:,:256],tall=_m[256:,256:])
SP={p.stem:np.array(Image.open(p)) for p in (ROOT/'hd/sprites').glob('*.png')}
GRASS=M['grass'].mean((0,1));DIRT=M['dirt'].mean((0,1));WATER=M['water'].mean((0,1));TALL=M['tall'].mean((0,1))
# cores da ROM -> cores da referência
LUT={(115,205,164):GRASS,(65,180,139):GRASS,(24,164,106):(104,154,72),(164,230,197):DIRT,(139,222,189):(188,172,106),
(189,230,164):(176,172,92),(172,222,164):(176,172,92),(238,230,139):(206,183,124),(222,197,139):(196,170,112),(213,197,131):(200,175,115),(197,172,106):(190,163,103),(230,222,164):(212,190,134),
(189,255,139):(150,205,90),(131,213,98):(104,176,76),(57,148,49):(50,128,70),(57,90,16):(28,84,56),
(74,148,222):(80,160,196),(74,123,222):(66,138,184),(49,98,180):(44,108,158),(65,123,189):(56,124,172),(82,123,205):(66,134,182),(82,156,230):(92,170,204),(98,164,222):(86,166,200),(139,164,255):(150,205,220),
(238,213,197):(226,200,160),(222,197,164):(205,174,130),(189,148,139):(168,130,92),(148,106,106):(136,98,66),(123,74,74):(112,76,50),(90,57,65):(78,52,38),
(222,230,230):(214,208,192),(205,222,238):(214,216,214),(172,189,205):(176,180,182)}
def grade(c,general=False):
    out=np.zeros(c.shape,np.float32)
    for i in np.ndindex(c.shape[:-1]):
        k=tuple(int(v) for v in c[i])
        if k in LUT: out[i]=LUT[k];continue
        v=np.array(k,np.float32);l=v@[.3,.59,.11]
        if general and k[1]>k[0]+25 and k[2]>k[0]+15 and k[1]>=k[2]: out[i]=GRASS*(l/172)**.8;continue
        if k[1]>k[0]+100 and k[1]>=k[2]>90: out[i]=GRASS*(l/172)**.8;continue
        if general and max(k)-min(k)<50 and k[2]>=k[1] and l<215: v=np.array([l+4,l+1,l-4],np.float32)
        r_,g_,b_=map(float,v)
        if general and r_>g_+8 and abs(g_-b_)<26 and r_-b_<90: v=np.array([r_*.98,(g_*.6+b_*.4)*.97+4,min(g_,b_)*.76],np.float32)
        elif general and r_>140 and abs(r_-g_)<40 and b_<g_*.68: v=DIRT*(l/180)
        if l<70: v=v*.75+np.array([30,22,18])
        out[i]=np.clip(l+(v-l)*1.02+np.array([6,2,-6])*(l/255),0,255)*.97
    return out.clip(0,255).astype(np.uint8)
WOOD=set([*range(313,316),*range(321,324),*range(329,332),*range(354,357),*range(362,365),*range(370,373),*range(445,448),*range(453,456)])
PAVE=set([*range(357,360),*range(365,368),*range(373,376),405,406,413,414,*range(440,445),*range(448,453),*range(456,459)])
TIPS={14:1,15:1,11:13,12:13,181:124,214:231,215:231,266:299,267:299}
TREE=set([*range(20,24),*range(28,32),*range(36,40)])
OBJ,G,D,W,T,P,F,C=range(8) # objeto, grama, terra, água, mato, calçada, piso de rocha, piso liso
def classes(P_,passable,general,use):
    col=P_.colors;key=col[...,0]*65536+col[...,1]*256+col[...,2];K=lambda *r:[a*65536+b*256+c for a,b,c in r]
    grass=K((115,205,164),(65,180,139),(24,164,106));mint=K((164,230,197),(139,222,189))
    sand=K((189,230,164),(172,222,164),(238,230,139),(222,197,139),(213,197,131),(197,172,106),(230,222,164))
    blue=K((74,148,222),(74,123,222),(49,98,180),(65,123,189),(82,123,205),(82,156,230),(98,164,222),(139,164,255))
    out=np.zeros((1024,16,16),np.uint8)
    floor=np.zeros(256)
    for m in np.nonzero(passable>.5)[0]:
        a,b=P_.half(m,0),P_.half(m,1);floor+=np.bincount(np.where(b,0,a).ravel(),minlength=256)*min(use[m],200)
    floor[0]=0;order=np.argsort(-floor);cum=np.cumsum(floor[order]);ok=order[:1+int((cum<.9*max(cum[-1],1)).sum())]
    ok=[c for c in ok if floor[c]>0]
    for m in range(1024):
        a,b=P_.half(m,0),P_.half(m,1);k=key.ravel()[np.where(b,b,a)]
        c=np.zeros((16,16),np.uint8)
        beh=int(P_.attrs[m])&0x1ff
        if passable[m]>.5: c[(b==0)]=F if general else C
        elif m not in WOOD: c[np.isin(np.where(b,b,a),ok)]=F if general else C
        if general:
            c[np.isin(k,grass)]=G
            n=np.isin(k,mint)
            if n.sum()>=60:c[n]=D
            elif m in(8,9,16,17,1,13): c[n]=G
            else: c[n&(c!=0)]=G
            n=np.isin(k,sand)
            if n.sum()>=40 and m not in WOOD:c[n]=D
            elif m in WOOD:c[n]=OBJ
            if 0x10<=beh<=0x1b or 0x50<=beh<=0x53 or (np.isin(k,blue).sum()>20 and np.isin(k,sand).sum()>60):c[np.isin(k,blue)]=W
            if m in PAVE:c[~np.isin(k,grass)]=P
            if m==13 or beh==2:c[:]=T
        out[m]=c
    return out
yy,xx=np.mgrid[:128,:128]
rn=np.random.default_rng(3)
def pn(sy,sx):
    n=np.tile(rn.normal(size=(64,64)),(3,3));n=gaussian_filter(n,(sy,sx))[64:128,64:128];return np.tile(n/n.std(),(2,2))
N1,N2=pn(2.2,1.0),pn(5,5)
ss=lambda a,b,x:(lambda t:t*t*(3-2*t))(np.clip((x-a)/(b-a),0,1))
def over(dst,cls,spr,x,y):
    h,w=spr.shape[:2];H,Wd=dst.shape[:2]
    y0,x0=max(0,y),max(0,x);y1,x1=min(H,y+h),min(Wd,x+w)
    if y1<=y0 or x1<=x0:return
    s=spr[y0-y:y1-y,x0-x:x1-x].astype(np.float32);a=s[...,3:]/255
    dst[y0:y1,x0:x1]=dst[y0:y1,x0:x1]*(1-a)+s[...,:3]*a;cls[y0:y1,x0:x1][a[...,0]>.5]=OBJ
def finish(img,c1):
    """img 128x128 ampliada, c1 32x32 classes -> cor e classe do centro 64x64"""
    hot=np.stack([gaussian_filter(np.kron(c1==i,np.ones((4,4))).astype(np.float32),2.2) for i in range(8)])
    cls=hot.argmax(0);img=img.astype(np.float32)
    g=np.kron(np.isin(c1,(G,T)),np.ones((4,4))).astype(np.float32);d=np.kron(c1==D,np.ones((4,4))).astype(np.float32)
    if d[24:104,24:104].any() or g[24:104,24:104].any():
        a=gaussian_filter(g,5);b=gaussian_filter(d,5);f=b/(a+b+1e-4);f=f+(N1*.07+N2*.05)*ss(.02,.15,np.minimum(a,b)*4)
        land=np.isin(cls,(G,D));w=ss(.44,.56,f)[...,None]
        base=GRASS*(1-w)+DIRT*w
        rim=np.exp(-((f-.36)/.09)**2)[...,None];base=base*(1-.20*rim)+np.array([60,110,40])*.20*rim
        sh=np.exp(-((f-.62)/.08)**2)[...,None];base*=1-.13*sh
        o=gaussian_filter(np.kron(~np.isin(c1,(G,D,T)),np.ones((4,4))).astype(np.float32),2.5)
        keep=ss(.05,.35,o)[...,None]
        img=np.where(land[...,None],img*keep+base*(1-keep),img)
        cls=np.where(land,np.where(w[...,0]>.5,D,G),cls)
    return img[32:96,32:96].copy(),cls[32:96,32:96].astype(np.uint8)
LEDGE=(135,176,177,143,150,151,184,185,192,193,200,201)
_r=cv2.imread(str(ROOT/'docs/referencia-hd.jpg'))[...,::-1][122:145,200:264].astype(np.float32)   # barranco gramado
_w=np.clip(np.arange(16)/15,0,1)[None,:,None];_s=_r[:,:48].copy();_s[:,:16]=_r[:,48:64]*(1-_w)+_r[:,:16]*_w
STRIP=cv2.resize(_s,(64,31),interpolation=cv2.INTER_CUBIC).clip(0,255)
DARK=np.array([40,92,58],np.float32)
def special(m,img,cls,und):
    """árvores, flores, placas vindas da referência"""
    t=SP['tree'];right=m%2;x=-64*right
    if m in TIPS:
        img[:],cls[:]=und[TIPS[m]];over(img,cls,t,x,14)
    elif m in TREE:
        dense=m in(20,21,28,29,36,37);img[:]=GRASS;cls[:]=G
        if dense:
            edge=ss(0,40,np.arange(64) if right else 63-np.arange(64))
            img[:]=img*(1-.72*edge[None,:,None])+DARK*.72*edge[None,:,None]
            if m>=36:
                q=ss(18,62,np.arange(64))[:,None,None];img[:]=img*(1-q)+GRASS*q
        over(img,cls,t,x,{20:-114,28:-50,36:-114}[m&~3 if m<36 else 36])
        if m<24:over(img,cls,t,x,14)
    elif m==4: img[:]=GRASS;cls[:]=G;over(img,cls,SP['flower'],3,6)
    elif m in(2,3): img[:]=GRASS;cls[:]=G;over(img,cls,cv2.resize(SP['sign'][6:],(70,66),interpolation=3),-3,0)
    elif m==13: img[:]=TALL;cls[:]=T
    elif m in LEDGE:
        o=cls==OBJ;yy=np.nonzero(o.any(1))[0]
        if len(yy):
            h=yy[-1]-yy[0]+1;s=cv2.resize(STRIP,(64,int(h)),interpolation=cv2.INTER_AREA).astype(np.float32)
            full=np.zeros_like(img);full[yy[0]:yy[-1]+1]=s;a=gaussian_filter(o.astype(np.float32),1)[...,None];img[:]=img*(1-a)+full*a
