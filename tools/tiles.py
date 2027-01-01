"""Pinta os blocos de todos os mapas da ROM e grava um atlas por conjunto.

python3 tools/tiles.py ROM PESOS.pth SAIDA
"""
import multiprocessing,os,sys,time
from paint import *
r=Rom(sys.argv[1])
GEN=Counter(l['primary'] for l in r.layouts.values() if l['width']*l['height']>1000).most_common(1)[0][0]
nb=defaultdict(Counter);col=defaultdict(lambda:[0,0]);pairs=Counter()
for l in r.layouts.values():
    k=(l['primary'],l['secondary']);c=l['cells'];h,w=c.shape;pairs[k]+=1
    raw=r.u16s(r.u32(l['address']+12),w*h).reshape(h,w)>>10&3
    b=l['border'];bw=r.data[(l['address']&0xffffff)+24];
    if not len(b): bw=2;b=r.u16s(r.u32(l['address']+8),4)&1023
    B=b.reshape(-1,bw)
    e=np.zeros((h+2,w+2),int)
    for y in range(h+2):
        for x in range(w+2): e[y,x]=B[(y-1)%B.shape[0],(x-1)%bw]
    e[1:-1,1:-1]=c
    for y in range(h+2):
        for x in range(w+2):
            m=int(e[y,x]);s=k[0] if m<640 else k[1]
            if 0<y<h+1 and 0<x<w+1:
                nb[s,m][k,tuple(e[y-1:y+2,x-1:x+2].ravel().tolist())]+=1
                col[s,m][0]+=1;col[s,m][1]+=raw[y-1,x-1]==0
            else: nb[s,m]
PC={}
def pair(k):
    if k not in PC:
        P_=Pair(r,*k);pas=np.array([ (lambda v:v[1]/v[0] if v[0] else 0)(col.get((k[0] if m<640 else k[1],m),[0,0])) for m in range(1024)])
        g=k[0]==GEN;P_.g=grade(P_.colors,g);P_.cls=classes(P_,pas,g,np.array([col.get((k[0] if m<640 else k[1],m),[0,0])[0] for m in range(1024)]));P_.im=np.zeros((1024,16,16,3),np.uint8)
        for m in range(1024):
            a,b=P_.half(m,0),P_.half(m,1);P_.im[m]=P_.g.reshape(-1,3)[np.where(b,b,a)]
        PC[k]=P_
    return PC[k]
jobs=[]
for s in list({q[0] for q in nb}):
    ts=r.tileset(s)
    for m in range(ts['count']):
        if ts['metatiles'][m].any(): nb[s,m+640*ts['secondary']]
anyp={}
for k in pairs: anyp.setdefault(k[0],k);anyp.setdefault(k[1],k)
for (s,m),ctr in sorted(nb.items()):
    if ctr:
        # contexto mais comum dos quatro lados, depois a melhor instância
        side=Counter()
        for (k,n),q in ctr.items(): side[n[1],n[3],n[5],n[7]]+=q
        b=side.most_common(1)[0][0];k,n=max(((q,kn) for kn,q in ctr.items() if (kn[1][1],kn[1][3],kn[1][5],kn[1][7])==b),key=lambda t:t[0])[1]
    else: k,n=anyp[s],(m,)*9
    jobs.append((s,m,k,n))
def patch(a,n): # 3x3 blocos -> 32x32 centrado
    return np.concatenate([np.concatenate([a[n[3*j+i]] for i in range(3)],1) for j in range(3)])[8:40,8:40]
def work(chunk):
    import torch
    from upscale import load
    torch.set_num_threads(1);net=load(sys.argv[2]);jobs=chunk;res={}
    for z in range(0,len(jobs),96):
        J=jobs[z:z+96];x=np.stack([patch(pair(k).im,n) for _,_,k,n in J])
        with torch.no_grad(): y=net(torch.from_numpy(x).float().permute(0,3,1,2)/255).clamp(0,1).permute(0,2,3,1).numpy()*255
        for (s,m,k,n),im in zip(J,y): res[s,m]=finish(im,patch(pair(k).cls,n))
    return res
SHIFT=TABLES['ptbr']-TABLES['rev1'] if r.kind=='ptbr' else 0
def export(res,out):
    """Cor em .jpg, material x32 em .png, 16 blocos por linha. Nomes pelo endereço na ROM original."""
    os.makedirs(out,exist_ok=True)
    for s in sorted({k[0] for k in res}):
        base=640 if r.tileset(s)['secondary'] else 0
        ids=[m for q,m in res if q==s];n=(max(ids)-base)//16+1
        c=np.zeros((n*64,1024,3),np.uint8);k=np.zeros((n*64,1024),np.uint8)
        for m in ids:
            i=m-base;y,x=i//16*64,i%16*64;c[y:y+64,x:x+64],k[y:y+64,x:x+64]=res[s,m]
        Image.fromarray(c).save(f'{out}/{s-SHIFT:08x}.jpg',quality=90,subsampling=0)
        Image.fromarray(k*32).save(f'{out}/{s-SHIFT:08x}.png',optimize=True)
if __name__=='__main__':
    t0=time.time();print(len(jobs),'blocos');res={}
    n=os.cpu_count()
    with multiprocessing.get_context('spawn').Pool(n) as pool:
        for part in pool.imap_unordered(work,[jobs[i::n*3] for i in range(n*3)]):res.update(part);print(len(res),round(time.time()-t0),'s',flush=True)
    if (GEN,1) in res:
        und={i:tuple(a.copy() for a in res[GEN,i]) for i in(1,13,124,231,299)};und[13][0][:]=TALL;und[13][1][:]=T;und[1][0][:]=GRASS;und[1][1][:]=G
        for (s,m),(im,c) in res.items():
            if s==GEN:special(m,im,c,und)
    export({k:(a.clip(0,255).astype(np.uint8),b) for k,(a,b) in res.items()},sys.argv[3])
