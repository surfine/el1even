"""sdf.py: solids as distance functions on numpy arrays (metres), turned into clean meshes with exact normals, occlusion and edge data"""
import numpy as np, math, time
import openvdb as vdb
from concurrent.futures import ThreadPoolExecutor
mn,mx,ab,hy,cl=np.minimum,np.maximum,np.abs,np.hypot,np.clip
def smin(a,b,k): h=mx(k-ab(a-b),0)/k; return mn(a,b)-h*h*k*.25
def smax(a,b,k): h=mx(k-ab(a-b),0)/k; return mx(a,b)+h*h*k*.25
def un(k,*f):
    r=f[0]
    for g in f[1:]: r=smin(r,g,k) if k else mn(r,g)
    return r
def ix(k,*f):
    r=f[0]
    for g in f[1:]: r=smax(r,g,k) if k else mx(r,g)
    return r
def cut(a,b,k=0): return smax(a,-b,k) if k else mx(a,-b)
def box2(u,v,hu,hv,r=0): p=ab(u)-hu+r; q=ab(v)-hv+r; return hy(mx(p,0),mx(q,0))+mn(mx(p,q),0)-r
def box3(x,y,z,a,b,c,r=0): p=ab(x)-a+r; q=ab(y)-b+r; s=ab(z)-c+r; return np.sqrt(mx(p,0)**2+mx(q,0)**2+mx(s,0)**2)+mn(mx(p,mx(q,s)),0)-r
def cyl(a,b,c,R,H,r=0): p=hy(a,b)-R+r; q=ab(c)-H+r; return hy(mx(p,0),mx(q,0))+mn(mx(p,q),0)-r       # axis along c
def ring(a,b,c,R,w,H,r=0): p=ab(hy(a,b)-R)-w+r; q=ab(c)-H+r; return hy(mx(p,0),mx(q,0))+mn(mx(p,q),0)-r
def ball(x,y,z,c,R): return np.sqrt((x-c[0])**2+(y-c[1])**2+(z-c[2])**2)-R
def ell(x,y,z,c,R):
    a,b,d=(x-c[0])/R[0],(y-c[1])/R[1],(z-c[2])/R[2]; k0=np.sqrt(a*a+b*b+d*d)+1e-9; k1=np.sqrt((a/R[0])**2+(b/R[1])**2+(d/R[2])**2)+1e-9; return k0*(k0-1)/k1
def cap(x,y,z,A,B,ra,rb=None):
    A=np.asarray(A,float);B=np.asarray(B,float); d=B-A; L=float(d@d); px,py,pz=x-A[0],y-A[1],z-A[2]; t=cl((px*d[0]+py*d[1]+pz*d[2])/L,0,1); return np.sqrt((px-d[0]*t)**2+(py-d[1]*t)**2+(pz-d[2]*t)**2)-(ra+((ra if rb is None else rb)-ra)*t)
def rod(x,y,z,A,B,R,r=0):                                                       # flat-ended cylinder between two points
    A=np.asarray(A,float);B=np.asarray(B,float); d=B-A; L=float(np.sqrt(d@d)); d=d/L; m=(A+B)/2; px,py,pz=x-m[0],y-m[1],z-m[2]; t=px*d[0]+py*d[1]+pz*d[2]; q=np.sqrt(mx((px-d[0]*t)**2+(py-d[1]*t)**2+(pz-d[2]*t)**2,0)); p=q-R+r; s=ab(t)-L/2+r; return hy(mx(p,0),mx(s,0))+mn(mx(p,s),0)-r
def chain(x,y,z,P,r,k=0): return un(k,*[cap(x,y,z,P[i],P[i+1],r) for i in range(len(P)-1)])
def rep(v,s,n,c=0): return v-c-s*cl(np.round((v-c)/s),-n,n)
def tri(v): v=v-np.floor(v); return ab(v-.5)*4-1
def ss(a,b,v): t=cl((v-a)/(b-a),0,1); return t*t*(3-2*t)
def cr(P,k=6):
    P=[np.array(p,float) for p in P]; o=[]
    for i in range(len(P)-1):
        a,b,c,d=P[max(0,i-1)],P[i],P[i+1],P[min(len(P)-1,i+2)]
        for j in range(k): t=j/k; o.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return o+[P[-1]]
def pchip(x,y,q):
    h=np.diff(x); d=np.diff(y)/h; m=np.zeros(len(x)); m[0],m[-1]=d[0],d[-1]
    for i in range(1,len(x)-1):
        if d[i-1]*d[i]>0: a=2*h[i]+h[i-1]; b=h[i]+2*h[i-1]; m[i]=(a+b)/(a/d[i-1]+b/d[i])
    i=cl(np.searchsorted(x,q)-1,0,len(h)-1); t=(q-x[i])/h[i]; return (2*t**3-3*t*t+1)*y[i]+(t**3-2*t*t+t)*h[i]*m[i]+(-2*t**3+3*t*t)*y[i+1]+(t**3-t*t)*h[i]*m[i+1]
class Loft:
    """rows: height, half width, half depth, centre x, centre y; a superellipse of power n at each height.  axis 'z' or 'y'"""
    def __init__(s,K,n=2.4,axis='z'): K=np.array([tuple(k)+(0,)*(5-len(k)) for k in K],float); s.z=np.linspace(K[0,0],K[-1,0],700); s.r=[pchip(K[:,0],K[:,i],s.z) for i in range(1,5)]; s.d=[np.gradient(r,s.z) for r in s.r]; s.n=n; s.ax=axis
    def __call__(s,x,y,z,sx=0,sc=1.):
        if s.ax=='y': y,z=z,y
        q=cl(z,s.z[0],s.z[-1]); a,b,cx,cy=(np.interp(q,s.z,r) for r in s.r); da,db,dx,dy=(np.interp(q,s.z,r) for r in s.d); u=(x-cx-sx)/a; v=(y-cy)/b; au=ab(u)+1e-5; av=ab(v)+1e-5; n=s.n
        pu=au**(n-1); pv=av**(n-1); S=(pu*au+pv*av)**(1/n); t=S**(1-n); gx=t*pu/a; gy=t*pv/b; gz=gx*(np.sign(u)*dx+au*da)+gy*(np.sign(v)*dy+av*db); return (S-1)/np.sqrt(gx*gx+gy*gy+gz*gz+1e-9)
def groove(s,f,h,w=.0014,d=.0024,r=.0008): return smax(s,-mx(ab(h)-w/2,-(f+d)),r)
def plate(f,g,out,inn,r=.0028): return smax(smax(f-out,-(f+inn),min(r,.0016)),g,r)        # the part of a skin between two offsets, inside region g
POOL=ThreadPoolExecutor(10)
def grid(fn,lo,hi,h,B=20,lip=1.5):
    lo=np.array(lo,float); nb=np.ceil((np.array(hi)-lo)/(B*h)).astype(int); N=nb*B+1; I=np.stack(np.meshgrid(*[np.arange(k) for k in nb],indexing='ij'),-1).reshape(-1,3); c=lo+(I+.5)*B*h; fc=fn(c[:,0],c[:,1],c[:,2]); keys=list(fc); R=B*h*.866*lip+2*h; D={}
    for k in keys:
        v=np.broadcast_to(fc[k],(len(c),)); s=np.where(v<0,-3*h,3*h).astype(np.float32).reshape(nb)
        for a in range(3): s=np.repeat(s,B,a); s=np.concatenate([s,np.take(s,[-1],a)],a)
        D[k]=s
    act=np.where(np.min([ab(np.broadcast_to(fc[k],(len(c),))) for k in keys],0)<R)[0]; i=(np.arange(B+1)*h).astype(np.float32)
    def go(b):
        o=(lo+I[b]*B*h).astype(np.float32); x=o[:,0,None,None,None]+i[None,:,None,None]; y=o[:,1,None,None,None]+i[None,None,:,None]; z=o[:,2,None,None,None]+i[None,None,None,:]; r=fn(x,y,z)
        for k in keys:
            v=cl(np.broadcast_to(r[k],(len(b),B+1,B+1,B+1)),-3*h,3*h)
            for j,q in enumerate(b): a=I[q]*B; D[k][a[0]:a[0]+B+1,a[1]:a[1]+B+1,a[2]:a[2]+B+1]=v[j]
    list(POOL.map(go,np.array_split(act,max(1,len(act)//40)))); return D,lo
def split(fn,p,n=60000):
    o=list(POOL.map(lambda q:fn(q[:,0],q[:,1],q[:,2]),np.array_split(p,max(1,len(p)//n)))); return {k:np.concatenate([np.broadcast_to(a[k],(len(q),)) for a,q in zip(o,np.array_split(p,max(1,len(p)//n)))]) for k in o[0]}
def mesh(fn,lo,hi,h,adapt=.35,ao=(.004,.010,.024,.05),edge=.0022,verbose=''):
    """-> {key: (points, normals, triangles, occlusion 0..1, edge convexity)}"""
    t0=time.time(); D,lo=grid(fn,lo,hi,h); out={}
    for k,d in D.items():
        if not ((d<0).any() and (d>0).any()): continue
        g=vdb.FloatGrid(); g.background=3*h; g.gridClass=vdb.GridClass.LEVEL_SET; g.copyFromArray(d,tolerance=0); P,T,Q=g.convertToPolygons(isovalue=0.,adaptivity=adapt.get(k,adapt['']) if isinstance(adapt,dict) else adapt); P=P.astype(float)*h+lo; T=np.concatenate([T.reshape(-1,3),Q[:,[0,1,2]],Q[:,[0,2,3]]]).astype(np.int64)
        F=lambda p:split(fn,p)[k]
        def grad(p,e): a=np.stack([F(p+np.eye(3)[i]*e)-F(p-np.eye(3)[i]*e) for i in range(3)],-1); return a/(np.linalg.norm(a,axis=1,keepdims=True)+1e-12),np.linalg.norm(a,axis=1)/(2*e)
        for _ in range(2): n,m=grad(P,h*.35); s=F(P)/mx(m,.4); P=P-n*cl(s,-h*.9,h*.9)[:,None]
        n,_=grad(P,h*.35); f0=F(P); lap=sum(F(P+np.eye(3)[i]*edge)+F(P-np.eye(3)[i]*edge)-2*f0 for i in range(3))/edge**2; oc=np.zeros(len(P)); W=0
        for j,q in enumerate(ao): r=split(fn,P+n*(q+h*.3)); m=np.min([r[a] for a in r],0); w=.8**j; oc+=w*cl(1-m/q,0,1); W+=w
        a,b,c=P[T[:,0]],P[T[:,1]],P[T[:,2]]; fl=np.einsum('ij,ij->i',np.cross(b-a,c-a),n[T].mean(1))<0; T[fl]=T[fl][:,::-1]; T=T[np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-13]; out[k]=(P,n,T,1-oc/W,lap)
    if verbose: print(verbose,'%.1fs'%(time.time()-t0),{k:len(v[2]) for k,v in out.items()},flush=True)
    return out
def tube(P,r,seg=12,k=6,caps=True):
    P=np.array(cr(P,k)); t=np.gradient(P,axis=0); t/=np.linalg.norm(t,axis=1,keepdims=True); u=np.cross(t[0],(0,0,1) if abs(t[0][2])<.9 else (1,0,0)); u/=np.linalg.norm(u); V=[];N=[]; R=np.broadcast_to(r,(len(P),))
    for i in range(len(P)): u=u-t[i]*(u@t[i]); u/=np.linalg.norm(u); w=np.cross(t[i],u); a=np.arange(seg)/seg*2*np.pi; d=np.cos(a)[:,None]*u+np.sin(a)[:,None]*w; V.append(P[i]+d*R[i]); N.append(d)
    T=[]; 
    for i in range(len(P)-1):
        for j in range(seg): a,b=i*seg+j,i*seg+(j+1)%seg; T+=[(a,b,b+seg),(a,b+seg,a+seg)]
    return np.concatenate(V),np.concatenate(N),np.array(T)
