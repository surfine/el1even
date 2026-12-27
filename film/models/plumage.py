"""plumage.py: the adult plumage as relief.  About forty thousand short feathers are laid one by one from tail to bill, each over the root of the one behind it, on the map of the body (u round the bird, v from tail to bill).
plumeH.png 16 bit: height, 0..1 = 0..HMAX.   plumeA.png 8 bit: R one random number per feather, G shade (below .5 under the edge of the next feather, above .5 pale tip), B A way from this pixel to the middle of its feather, so a marking can colour whole feathers"""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK,args; from gentoo import *; import OpenImageIO as oiio
HMAX=.0007; DU,DV=.05,.024
def save(path,a,typ):
    h,w=a.shape[:2]; c=1 if a.ndim==2 else a.shape[2]; s=oiio.ImageSpec(w,h,c,typ); s.attribute('png:compressionLevel',2)
    if c==4: s.channelnames=('R','G','B','A'); s.alpha_channel=3; s.attribute('oiio:UnassociatedAlpha',1)
    o=oiio.ImageOutput.create(path); o.open(path,s); o.write_image(np.ascontiguousarray(a[::-1]).reshape(h,w,c)); o.close()
def blur(a,n,wrap):
    k=np.exp(-.5*(np.arange(-3*n,3*n+1)/n)**2).astype(np.float32); k/=k.sum()
    for ax in(0,1):
        p=[(0,0),(0,0)]; p[ax]=(3*n,3*n); q=np.pad(a,p,mode='wrap' if (ax==1 or wrap) else 'edge'); o=np.zeros_like(a)
        for i,w in enumerate(k): o+=w*(q[i:i+a.shape[0]] if ax==0 else q[:,i:i+a.shape[1]])
        a=o
    return a
class Canvas:
    def __init__(s,W,H): s.W,s.H=W,H; s.h=np.zeros((H,W),np.float32); s.r=np.zeros((H,W),np.float32); s.t=np.zeros((H,W),np.float32); s.du=np.zeros((H,W),np.float32); s.dv=np.zeros((H,W),np.float32); s.n=0
    def feather(s,x,y,wp,lp,yaw,pt,rise,cam,wmm,lmm,rng,barb,vwrap=False):
        """tip at (x,y) in pixels, root towards larger y.  wp half width, lp length in pixels; pt pointedness; rise, cam in metres"""
        y0,y1=int(math.floor(y)),int(math.ceil(y+lp))+1; m=wp*1.05+abs(yaw)*lp; x0,x1=int(math.floor(x-m)),int(math.ceil(x+m))+1
        if not vwrap: y0,y1=max(y0,0),min(y1,s.H)
        if y1-y0<2 or x1-x0<2: return
        Y,X=np.ogrid[y0:y1,x0:x1]; q=(Y-y)/lp; e=(X-x-yaw*(Y-y))/wp; ae=np.abs(e); pr=np.clip(1-np.clip(1-q/.42,0,1)**pt,0,1)**.5; fr=rng.random()*6.28; ed=pr*(1+.035*np.sin(e*17+fr)*(q<.3)); ok=(q>=0)&(q<=1)&(ae<=ed)
        if not ok.any(): return
        d=np.clip((ed-ae)*wp/max(wp*.35,1.5),0,1); xi=np.clip(1-q,0,1); b=np.sin((xi*lmm-ae*wmm*.75)/barb*6.283+fr)*np.clip((ae-.06)*8,0,1); hh=rise*(xi**1.15)+cam*(1-ae*ae)-.25*rise*(1-d)**2+.035*cam*b+.10*cam*np.exp(-(e/.07)**2); R=rng.random(); tp=np.clip(1-q/.30,0,1)*(.55+.45*(1-d))
        c=x-(-yaw*lp*.20); cy=y+lp*.20; iy=np.arange(y0,y1)%s.H; ix=np.arange(x0,x1)%s.W; sel=np.ix_(iy,ix); 
        for a,v in((s.h,hh),(s.r,R),(s.t,tp),(s.du,(c-X)/s.W),(s.dv,(cy-Y)/s.H)): w=a[sel]; w[ok]=np.broadcast_to(v,ok.shape)[ok]; a[sel]=w
        s.n+=1
    def out(s,name,n,wrap=False,sm=0):
        h=s.h-s.h.min(); h=blur(h,sm,wrap) if sm else h; c=blur(h,n,wrap)-h; cav=np.clip(c/.00006,0,1); g=np.clip(.5+.5*s.t*(1-cav)-.5*cav,0,1); f=OUT; save(f+name+'H.png',np.clip(h/HMAX*65535,0,65535).astype(np.uint16),'uint16'); A=np.stack([s.r,g,.5+s.du/(2*DU),.5+s.dv/(2*DV)],-1); save(f+name+'A.png',np.clip(A*255+.5,0,255).astype(np.uint8),'uint8'); print(name,s.n,'feathers, height up to %.2f mm'%(h.max()*1000),'reach',np.abs(s.du).max().round(4),np.abs(s.dv).max().round(4),flush=True)
def body_map(fm='stand',W=4096,H=8192,seed=4):
    rng=np.random.default_rng(seed); F=form(fm); po=Pose(F); B=body(po,nt=180); nv,nu=1500,180; v=np.linspace(0,1,nv); G=B['P'][:-2,:-1]; Vg=B['V'][:-2,:-1]; Tg=B['T'][:-2,:-1]; P=np.zeros((nv,nu,3))
    for j in range(nu): x=np.maximum.accumulate(Vg[:,j]+np.arange(len(Vg))*1e-9); P[:,j]=np.stack([np.interp(v,x,G[:,j,i]) for i in range(3)],-1); t=np.interp(v,x,Tg[:,j]) if j==0 else t
    P[0]=P[1]; gv=np.linalg.norm(np.gradient(P,axis=0),axis=-1)*(nv-1); q=np.concatenate([P[:,-1:],P,P[:,:1]],1); gu=np.linalg.norm(q[:,2:]-q[:,:-2],axis=-1)/2*nu; gv=np.clip(gv,.15,1.4); C=Canvas(W,H)
    # size of the visible part: width, step between rows, in metres, by station
    ST=[0,2,6,9,11,12.5,14,15.5,18,20,21]; PW=[.0026,.0028,.0028,.0026,.0022,.0018,.00140,.00118,.00098,.00080,.00075]; PL=[.0032,.0034,.0035,.0032,.0027,.0023,.00185,.00155,.00125,.00100,.0009]
    # rows are lines of equal distance along the skin, counted from the tail: a feather is as long on the breast as on the back, however the bird bends
    pwt,plt=np.interp(t,ST,PW),np.interp(t,ST,PL); cw=np.concatenate([np.zeros((1,nu)),np.cumsum(gv[1:]/(nv-1)/plt[1:,None],0)])+np.linspace(0,1e-6,nv)[:,None]; J=np.arange(nu); top=cw[-1].max(); row=0; k_=-1.
    while k_<top+1:
        vk=np.array([np.interp(k_,cw[:,j],v) for j in J])+np.minimum(k_,0)*.004+np.maximum(k_-cw[-1],0)*.01; ji=np.clip((vk*(nv-1)).astype(int),0,nv-1); a=gu[ji,J]; cum=np.r_[0,np.cumsum(a/pwt[ji])]/nu; n=max(int(round(cum[-1])),8); pos=(np.arange(n)+.5*(row%2)+.5*rng.random()+rng.normal(size=n)*.17)/n*cum[-1]; u=np.interp(np.mod(pos,cum[-1]),cum,np.arange(nu+1)/nu); vu=np.interp(u*nu,np.arange(nu+1),np.r_[vk,vk[:1]])
        for i in rng.permutation(n):
            if vu[i]>1.003: continue
            k=min(int(u[i]*nu),nu-1); q_=ji[k]; g1,g2=gu[q_,k],gv[q_,k]; tt=t[q_]; pw,pl=pwt[q_],plt[q_]; L=pl*2.9; hd=ss(12,15,tt); big=rng.uniform(.86,1.16); w=pw*big*(1.42-.22*hd)/2; l=L*rng.uniform(.88,1.12); wv=.35*np.sin(u[i]*6.283*3+row*.013)*pl; yy=(vu[i]+(rng.normal()*.20*pl+wv)/g2)*H; x=u[i]*W; wp=w/g1*W; lp=l/g2*H; yaw=rng.normal()*(.075+.03*hd)*(wp/w)/(lp/l); rise=(.000085-.00003*hd)*rng.uniform(.75,1.25); cam=(.00007-.00003*hd)*rng.uniform(.8,1.2); C.feather(x,yy,wp,lp,yaw,2.0-.45*hd,rise,cam,w,l,rng,.00042-.00017*hd)
        k_+=1; row+=1
    C.out(F.D.get('own','plume'),max(int(.00035/.58*H),2),sm=1)
def tile_map(name,S,size,pw,pl,seed,hd=1.,yaw0=0.):
    """a tile that repeats: small stiff feathers of the flipper"""
    rng=np.random.default_rng(seed); C=Canvas(S,S); ny=int(round(size/pl)); nx=int(round(size/pw)); k=S/size
    for pas in(0,1):
        for r in range(ny):
            if pas and r>3: break
            for i in rng.permutation(nx): w=pw*rng.uniform(.80,1.20)*1.30/2; l=pl*2.6*rng.uniform(.85,1.15); C.feather((i+.5*(r%2)+rng.normal()*.24)*S/nx,(r+rng.normal()*.30)*S/ny,w*k,l*k,yaw0+rng.normal()*.11,2.0,.00006*rng.uniform(.6,1.4),.00004,w,l,rng,.0003,True)
    C.out(name,max(int(.0003*k),2),True)
if __name__=='__main__':
    t0=time.time(); w=args() or ['tile','body','sit']
    if 'tile' in w: tile_map('scale',1024,.032,.0016,.0020,9); print('%.1fs'%(time.time()-t0))
    for n,fm in(('body','stand'),('sit','sit')):
        if n in w: body_map(fm); print('%.1fs'%(time.time()-t0))
