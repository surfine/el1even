"""fine.py [part ...]: the robot with a mesh that follows its own edges.
The distance functions round every crease with a radius of .3 to 2 mm; the old mesh had cells of 1 mm and cut teeth into them.
Here each edge of that mesh is split where its two normals differ or its middle is off the surface, and every new point is put on the surface"""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK,args; import time
import sdf; from sdf import *
def refine(F,P,T,levels=4,ang=21.,tol=.00005,short=.00042,wear=.2):
    P=P.astype('f8'); eye3=np.eye(3)
    def grad(p,e=.00007): a=np.stack([F(p+eye3[i]*e)-F(p-eye3[i]*e) for i in range(3)],-1); l=np.linalg.norm(a,axis=1); return a/(l[:,None]+1e-15),l/(2*e)
    def on(p,lim,it=3):
        lim=np.broadcast_to(lim,(len(p),)).copy()
        for _ in range(it): n,m=grad(p); s=cl(F(p)/mx(m,.45),-lim,lim); p=p-n*s[:,None]
        return p
    def convex(p,e=.0022): return cl((sum(F(p+eye3[i]*e)+F(p-eye3[i]*e) for i in range(3))-6*F(p))/e**2/420.,-1,1)
    P=on(P,.0005,2); n,_=grad(P); cv=convex(P)
    for lv in range(levels):
        E=np.sort(np.concatenate([T[:,[0,1]],T[:,[1,2]],T[:,[2,0]]]),1); key=E[:,0]*len(P)+E[:,1]; u,inv=np.unique(key,return_inverse=True); A,B=u//len(P),u%len(P); d=P[A]-P[B]; L=np.linalg.norm(d,axis=1); long=L>2*short; dv=np.einsum('ij,ij->i',n[A],n[B])<math.cos(math.radians(ang)); f=long&dv
        k=np.where(long&~dv)[0]; mid=(P[A[k]]+P[B[k]])/2; f[k]=ab(F(mid))>np.maximum(tol,L[k]*.006)
        f|=(L>.0019)&(ab(cv[A]-cv[B])>wear)                                                 # the wear follows this number: no big triangle may smear it
        # an edge that is much longer than a split neighbour is split too, or slivers grow
        fl=f[inv].reshape(3,-1); Lt=L[inv].reshape(3,-1); g=fl.any(0)&(Lt.max(0)>1.6*np.where(fl,Lt,0).max(0)); i=np.argmax(Lt,0); q=inv.reshape(3,-1)[i,np.arange(T.shape[0])][g]; f[q]|=long[q]
        w=np.where(f)[0]
        if not len(w): break
        m=on((P[A[w]]+P[B[w]])/2,L[w]*.55); idx=np.full(len(u),-1,'i8'); idx[w]=np.arange(len(w))+len(P); nm,_=grad(m); P=np.concatenate([P,m]); n=np.concatenate([n,nm]); cv=np.concatenate([cv,convex(m)])
        M=idx[inv].reshape(3,-1).T; c=(M>=0).sum(1); out=[T[c==0]]
        t,e=T[c==3],M[c==3]; out+=[np.stack(x,1) for x in((t[:,0],e[:,0],e[:,2]),(e[:,0],t[:,1],e[:,1]),(e[:,2],e[:,1],t[:,2]),(e[:,0],e[:,1],e[:,2]))]
        for r in range(3):
            t=np.roll(T,-r,1); e=np.roll(M,-r,1); s=(c==1)&(e[:,0]>=0); out+=[np.stack([t[s,0],e[s,0],t[s,2]],1),np.stack([e[s,0],t[s,1],t[s,2]],1)]
            s=(c==2)&(e[:,2]<0); a,b,cc,x,y=t[s,0],t[s,1],t[s,2],e[s,0],e[s,1]; out.append(np.stack([x,b,y],1)); z=np.linalg.norm(P[a]-P[y],axis=1)<np.linalg.norm(P[x]-P[cc],axis=1)
            out+=[np.stack([a[z],x[z],y[z]],1),np.stack([a[z],y[z],cc[z]],1),np.stack([a[~z],x[~z],cc[~z]],1),np.stack([x[~z],y[~z],cc[~z]],1)]
        T=np.concatenate(out)
    return P,T,n
def mesh(fn,lo,hi,h,adapt=.35,ao=(.004,.010,.024,.05),edge=.0022,verbose=''):
    t0=time.time(); D,lo=grid(fn,lo,hi,h); out={}
    for k,d in D.items():
        if not ((d<0).any() and (d>0).any()): continue
        g=vdb.FloatGrid(); g.background=3*h; g.gridClass=vdb.GridClass.LEVEL_SET; g.copyFromArray(d,tolerance=0); P,T,Q=g.convertToPolygons(isovalue=0.,adaptivity=adapt); P=P.astype(float)*h+lo; T=np.concatenate([T.reshape(-1,3),Q[:,[0,1,2]],Q[:,[0,2,3]]]).astype(np.int64); n0=len(T)
        F=lambda p:split(fn,p)[k]
        a,b,c=P[T[:,0]],P[T[:,1]],P[T[:,2]]; T=T[np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-13]
        if h<.01: P,T,n=refine(F,P,T)
        else: e=h*.35; n=np.stack([F(P+np.eye(3)[i]*e)-F(P-np.eye(3)[i]*e) for i in range(3)],-1); n/=np.linalg.norm(n,axis=1,keepdims=True)+1e-12
        f0=F(P); lap=sum(F(P+np.eye(3)[i]*edge)+F(P-np.eye(3)[i]*edge)-2*f0 for i in range(3))/edge**2; oc=np.zeros(len(P)); W=0
        for j,q in enumerate(ao): r=split(fn,P+n*(q+h*.3)); m=np.min([r[a] for a in r],0); w=.8**j; oc+=w*cl(1-m/q,0,1); W+=w
        a,b,c=P[T[:,0]],P[T[:,1]],P[T[:,2]]; fl=np.einsum('ij,ij->i',np.cross(b-a,c-a),n[T].mean(1))<0; T[fl]=T[fl][:,::-1]; T=T[np.linalg.norm(np.cross(b-a,c-a),axis=1)>1e-14]; out[k]=(P,n,T,1-oc/W,lap)
        if verbose: print(verbose,k,n0,'->',len(T),'max off %.4f mm'%(ab(f0).max()*1e3),'%.1fs'%(time.time()-t0),flush=True)
    return out
sdf.mesh=mesh
import bot; bot.mesh=mesh; bot.tube=lambda P,r,seg=12,k=6,caps=True: tube(P,r,28,14)
if __name__=='__main__':
    import botout; a=args(); t=time.time()
    for p in a or ['pelvis','chest','head','armL','foreL','thighL','shinL','footL']: botout.write(bot.build([p]),WORK+'robot/robotx_%s.el11'%p); print('done %s %.0fs'%(p,time.time()-t),flush=True)
