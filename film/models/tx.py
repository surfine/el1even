"""tx.py: tileable surface synthesis with numpy; everything wraps"""
import numpy as np
F=np.float32
def freq(n): k=np.fft.fftfreq(n)*n; return k[None].astype(F),k[:,None].astype(F)
def spec(n,b,seed,ax=1.,ay=1.,lo=1,hi=1e9):
    r=np.random.default_rng(seed); f=np.fft.fft2(r.standard_normal((n,n)).astype(F)); x,y=freq(n); k=np.sqrt((x*ax)**2+(y*ay)**2)+1e-6; f*=np.where((k<lo)|(k>hi),0,k**-b); o=np.fft.ifft2(f).real; return ((o-o.mean())/o.std()).astype(F)
def blur(a,s,sy=None):
    n=a.shape[0]; x,y=freq(n); sy=s if sy is None else sy; return np.fft.ifft2(np.fft.fft2(a)*np.exp(-2*(np.pi/n)**2*((x*s)**2+(y*sy)**2))).real.astype(F)
def samp(a,x,y):
    n=a.shape[0]; i=np.floor(x).astype(int); j=np.floor(y).astype(int); u=(x-i).astype(F); v=(y-j).astype(F); i%=n; j%=n; i1=(i+1)%n; j1=(j+1)%n; return (a[j,i]*(1-u)+a[j,i1]*u)*(1-v)+(a[j1,i]*(1-u)+a[j1,i1]*u)*v
def warp(a,dx,dy): n=a.shape[0]; y,x=np.mgrid[0:n,0:n]; return samp(a,x+dx,y+dy)
def wor(n,c,seed,cy=None,jit=1.,wx=0,wy=0):
    """cells: distance to the nearest and second point, id of the cell, vector to the point"""
    cy=cy or c; r=np.random.default_rng(seed); p=(r.random((cy,c,2))-.5)*jit+.5; y,x=np.mgrid[0:n,0:n]; x=(x+wx)/n*c; y=(y+wy)/n*cy; i=np.floor(x).astype(int); j=np.floor(y).astype(int); d1=np.full((n,n),1e9,F); d2=d1.copy(); idn=np.zeros((n,n),int); vx=np.zeros((n,n),F); vy=vx.copy()
    for b in(-1,0,1):
        for a in(-1,0,1):
            q=p[(j+b)%cy,(i+a)%c]; ex=(i+a+q[...,0]-x)*n/c; ey=(j+b+q[...,1]-y)*n/cy; d=np.hypot(ex,ey).astype(F); m=d<d1; d2=np.where(m,d1,np.minimum(d2,d)); d1=np.where(m,d,d1); idn=np.where(m,((j+b)%cy)*c+(i+a)%c,idn); vx=np.where(m,ex,vx); vy=np.where(m,ey,vy)
    return d1,d2,idn,vx,vy
def val(idn,seed): r=np.random.default_rng(seed); return r.random(idn.max()+1).astype(F)[idn]
def ss(a,b,v): t=np.clip((v-a)/(b-a),0,1); return t*t*(3-2*t)
def nrm(a,lo=0,hi=1): return (a-a.min())/(a.max()-a.min())*(hi-lo)+lo
def lines(n,count,seed,L=(40,400),w=1.,curve=.002,ang=None,depth=(.2,1)):
    r=np.random.default_rng(seed); o=np.zeros((n,n),F)
    for _ in range(count):
        l=int(np.exp(r.uniform(np.log(L[0]),np.log(L[1])))); a=r.random()*6.283 if ang is None else ang+r.normal()*.12; k=r.normal()*curve; t=np.arange(l*2)/2; th=a+k*t; x=r.random()*n+np.cumsum(np.cos(th))*.5; y=r.random()*n+np.cumsum(np.sin(th))*.5; z=r.uniform(*depth)*np.sin(np.pi*t/l*2*.5)**.4 if l>2 else 1.
        for ox in(0,1):
            for oy in(0,1): i=np.floor(x).astype(int); j=np.floor(y).astype(int); wt=(1-abs(x-i-ox))*(1-abs(y-j-oy)); np.maximum.at(o,((j+oy)%n,(i+ox)%n),(z*wt).astype(F))
    return o
def normal(h,s): gx=(np.roll(h,-1,1)-np.roll(h,1,1))*s; gy=(np.roll(h,-1,0)-np.roll(h,1,0))*s; l=np.sqrt(gx*gx+gy*gy+1); return -gx/l*.5+.5,-gy/l*.5+.5
def cavity(h,ss_=(2,6,18,50)):
    """occlusion from height: how far below its surroundings a point lies, at several sizes"""
    o=0; sd=h.std()
    for s in ss_: o=o+np.clip((blur(h,s)-h)/(sd*.9),0,1.5)
    return np.clip(1-o/len(ss_),0,1)
def u8(*ch): return np.stack([np.clip(c*255+.5,0,255).astype(np.uint8) for c in ch],-1)
def down(a): return (a[::2,::2].astype(F)+a[1::2,::2]+a[::2,1::2]+a[1::2,1::2]).__mul__(.25)
