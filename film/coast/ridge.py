"""ridge.py: a mountain range by the stream power law: land rises, rivers cut it (implicit solution of Braun and Willett 2013), slopes slide above the angle of rest -> ridge.f32 (n x n, metres)"""
import numpy as np,numba as nb,time,sys,heapq
from scipy.ndimage import zoom,gaussian_filter as G
@nb.njit(cache=True)
def flood(h,eps):
    """fill every hollow so that all water reaches the border (Barnes 2014)"""

    n,m=h.shape; w=h.copy(); done=np.zeros((n,m),nb.boolean); q=[(0.0,0,0)]; q.pop()
    for i in range(n):
        for j in (0,m-1): heapq.heappush(q,(w[i,j],i,j)); done[i,j]=True
    for j in range(1,m-1):
        for i in (0,n-1): heapq.heappush(q,(w[i,j],i,j)); done[i,j]=True
    while len(q):
        z,i,j=heapq.heappop(q)
        for di in(-1,0,1):
            for dj in(-1,0,1):
                a,b=i+di,j+dj
                if (di or dj) and 0<=a<n and 0<=b<m and not done[a,b]:
                    done[a,b]=True
                    if w[a,b]<z+eps: w[a,b]=z+eps
                    heapq.heappush(q,(w[a,b],a,b))
    return w
@nb.njit(cache=True)
def step(h,U,K,m_,dt,dx,jit):
    """one step of time: receivers, area of the catchment, new heights from the mouth up to the source"""
    n,m=h.shape; N=n*m; rec=np.arange(N); L=np.ones(N)
    for i in range(1,n-1):
        for j in range(1,m-1):
            s=0.; k=i*m+j
            for di in(-1,0,1):
                for dj in(-1,0,1):
                    if di or dj:
                        l=dx*(1.41421356 if di and dj else 1.); g=(h[i,j]-h[i+di,j+dj])/l*(1+jit*(np.random.random()-.5))
                        if g>s: s=g; rec[k]=(i+di)*m+j+dj; L[k]=l
    order=np.argsort(h.ravel()); A=np.full(N,dx*dx); f=h.ravel().copy()
    for q in range(N-1,-1,-1):
        k=order[q]; r=rec[k]
        if r!=k: A[r]+=A[k]
    u=U.ravel()
    for q in range(N):
        k=order[q]; r=rec[k]; i,j=k//m,k%m
        if i==0 or j==0 or i==n-1 or j==m-1: continue
        if r!=k: c=K*A[k]**m_*dt/L[k]; f[k]=(f[k]+dt*u[k]+c*f[r])/(1+c)
        else: f[k]+=dt*u[k]
    return f.reshape(n,m),A.reshape(n,m)
@nb.njit(cache=True,parallel=True)
def slide(h,dx,tan,rate):
    n,m=h.shape; o=h.copy()
    for i in nb.prange(1,n-1):
        for j in range(1,m-1):
            d=0.
            for di in(-1,0,1):
                for dj in(-1,0,1):
                    if di or dj:
                        l=dx*(1.41421356 if di and dj else 1.); g=h[i+di,j+dj]-h[i,j]; e=abs(g)-tan*l
                        if e>0: d+=rate*e*(1 if g>0 else -1)
            o[i,j]+=d
    return o
def fbm(n,seed,octs,base=4,gain=.5):
    r=np.random.default_rng(seed); a=np.zeros((n,n)); w=1.
    for o in range(octs):
        k=base*2**o
        if k>n: break
        g=r.standard_normal((k+3,k+3)); z=zoom(g,n/k,order=3)[:n,:n]; a+=w*z; w*=gain
    return a
Lm=24000.; T0=time.time(); y,x=np.mgrid[0:1,0:1]
def up(n):
    """where the land rises: one long range that bends, with a lower one beside it"""
    v,u=np.mgrid[0:n,0:n]/(n-1.); f=fbm(n,3,4,3,.5); f/=np.abs(f).max(); c=.50+.10*np.sin(u*5.2+.6); a=np.exp(-((v-c)/.17)**2)*(.80+.45*f)+.55*np.exp(-((v-.86-.05*np.sin(u*7))/.10)**2)*(.7+.6*f); e=np.minimum(np.minimum(u,1-u),np.minimum(v,1-v)); return np.clip(a,.02,None)*np.clip(e/.06,0,1)**1.
n=384; h=np.abs(fbm(n,8,7,4,.55)); h=h/h.max()*60.
for n,it in((384,150),(768,46),(1536,16)):
    if h.shape[0]!=n: h=zoom(h,n/h.shape[0],order=3); h+=fbm(n,20+n,6,n//16,.6)*Lm/n*.10; h=np.maximum(h,0)
    dx=Lm/n; U=up(n)
    for i in range(it):
        h=flood(h,1e-3); h,A=step(h,U*.0011,4.2e-6*1.0,.46,2.0e4,dx,.5)
        for k in range(3): h=slide(h,dx,.95,.06)
    print(n,'max %.0f mean %.0f'%(h.max(),h.mean()),'%.0fs'%(time.time()-T0),flush=True)
h=h/np.percentile(h,99.97)*2700.; h=G(h,.55); h.astype('<f4').tofile('ridge.f32')
