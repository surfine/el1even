"""disp.py: Pro Display XDR on the Pro Stand.  Local frame: +y behind the screen, z up from the desk, x to the right seen from the front.
Sizes: Apple's tech specs 118468 (718 x 412 x 27, stand 180 wide, 236 deep, 433 high, pictures measured at 1 mm per pixel); raster and arm details: photos of the back; recess ratios: saccade.com (2019)"""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK,args; from k import *
W,H,D=.718,.412,.027; HZ=.387; GAP=HZ-H/2; P=22.92e-3; R=P*3**.5/4; T_=.425*P; C1,C2=.26e-3,.09e-3; RA=R-C1-.06e-3; MZ=.0190
def fields():
    """(x, z, lower field?, windows without a partner) for the 428 recesses: per field seven rows of 31 and 30 in turn, symmetric about the middle.  Along the outer edge there is nothing behind the outward window: 1 = right, 2 = left, 4 = outward (up)"""
    for lo in(0,1):
        for j in range(7):
            n=31-j%2
            for i in range(n): yield (i-(n-1)/2)*P, HZ+(1-2*lo)*(H/2-MZ-j*2*R), lo, (0 if n==30 else 1 if i==30 else 2 if i==0 else 0)+(4 if j==0 else 0)
def bowl(name,rad,cen,dirs,wa,up,mats,top=0.):
    """the inside of a sphere below its rim, cut open by circular windows; built in the stereographic plane, where circles stay circles.  up=+1: opens towards +y"""
    f=lambda P:np.stack([2*P[:,0]/(1+(P**2).sum(1)),-(1-(P**2).sum(1))/(1+(P**2).sum(1)),2*P[:,1]/(1+(P**2).sum(1))],1)      # plane -> unit sphere, rim at |P|=1, y<0
    g=lambda S:np.stack([S[:,0],S[:,2]],1)/(1-S[:,1])[:,None]; rm=math.sqrt((1-top)/(1+top)); out=np.array(circ(rm,128)); L=[]
    for d_,w in zip(dirs,wa):
        d_=np.array(d_,float)*(1,up,1); d_/=np.linalg.norm(d_); u=np.cross(d_,(0,0,1.)); u/=np.linalg.norm(u); v=np.cross(d_,u); t=np.linspace(0,2*pi,72,endpoint=False)[:,None]; S=d_*math.cos(w)+(np.cos(t)*u+np.sin(t)*v)*math.sin(w); L.append(g(S))
    st=.052; X,Y=np.meshgrid(np.arange(-1,1.01,st),np.arange(-1,1.01,st*.866)); X[1::2]+=st/2; G_=np.stack([X.ravel(),Y.ravel()],1); G_=G_[np.hypot(*G_.T)<rm-st*.6]
    for l in L: c=l.mean(0); q=np.linalg.norm(l-c,axis=1).max(); G_=G_[np.linalg.norm(G_-c,axis=1)>q+st*.5]
    o=holes(name,[tuple(p) for p in out],[[tuple(p) for p in l] for l in L],mats,0,extra=[tuple(p) for p in G_]); m=o.data; k=len(m.vertices); co=np.empty(k*3,'f4'); m.vertices.foreach_get('co',co); co=co.reshape(-1,3).astype(float); S=f(co[:,[0,2]]); S[:,1]*=up; m.vertices.foreach_set('co',(S*rad+np.array(cen)).astype('f4').ravel()); m.update(); return normals(o,-S)
def recess(mi,po,miss=0):
    """one milled recess (windows up, lower left, lower right): chamfer, bowl, window edges, and the bowl milled from the other side; miss: the windows that are not there (see fields)"""
    q=P/3**.5; Dc=math.hypot(q,T_); dA=(Dc*Dc+RA*RA-R*R)/(2*Dc); w=math.sqrt(RA*RA-dA*dA)+C2; aA=math.asin(w/RA); aB=math.asin(w/R); dirs=[(q*math.cos(t),-T_,q*math.sin(t)) for t in(pi/2,pi/2+2*pi/3,pi/2+4*pi/3)]; back=[(-x,T_,-z) for x,_,z in dirs]
    rim=miss&4; dirs=[d for d in dirs if not(miss&1 and d[0]>1e-6 or miss&2 and d[0]<-1e-6 or miss&4 and d[2]>1e-6)]
    O=[bowl('bowl',RA,(0,0,0),dirs,[aA]*len(dirs),1,[mi],C1/RA)]
    r1=math.sqrt(RA*RA-C1*C1); n=128; V=[(r1*c,-C1,r1*s) for c,s in circ(1,n)]+[((RA+C1)*c,0,(RA+C1)*s) for c,s in circ(1,n)]; no=[(-.7071*c,.7071,-.7071*s) for c,s in circ(1,n)]*2; O.append(normals(me('rim',V,[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],[po]),no))
    for d_ in dirs:                                                                                 # the lens-shaped edge where two bowls meet
        d_=np.array(d_)/np.linalg.norm(d_); u=np.cross(d_,(0,0,1.)); u/=np.linalg.norm(u); v=np.cross(d_,u); t=np.linspace(0,2*pi,72,endpoint=False)[:,None]; e=np.cos(t)*u+np.sin(t)*v; a_=d_*RA*math.cos(aA)+e*w; b_=d_*(Dc-R*math.cos(aB))+e*w; O.append(normals(me('lens',np.r_[a_,b_],[(i,(i+1)%72,72+(i+1)%72,72+i) for i in range(72)],[po]),-np.r_[e,e]))
    if not rim: O.append(bowl('back',R,(0,-T_,q),back+[(0,1,.001)],[aB]*3+[math.radians(19.6)],-1,[mi],0.))                             # next to the outer edge there is no room for it
    [x.select_set(False) for x in bpy.data.objects]; [x.select_set(True) for x in O]; bpy.context.view_layer.objects.active=O[0]; bpy.ops.object.join(); return O[0]
def alumill():
    """the milled bowl: satin, with the faint rings of the ball cutter, a little different in every recess"""
    m=M('mill',(.68,.68,.69),.36,1); o=m.obj(); x,y,z=m.sep(o); r=m.rnd(); an=m.ma('ARCTAN2',y,m.ma('SQRT',m.ma('ADD',m.ma('MULTIPLY',x,x),m.ma('MULTIPLY',z,z)))); w=m.ma('SINE',m.ma('ADD',m.ma('MULTIPLY',an,210),m.ma('MULTIPLY',r,40))); n_=m.noise(m.n('VectorMath',0,{'operation':'ADD'},i0=o,i1=m.com(r,r,r)),500,3); w=m.ma('MULTIPLY',w,m.rmp(n_,.3,.7,.2,1)); m.set(Roughness=m.ma('ADD',m.rmp(n_,.2,.8,.35,.39),m.ma('MULTIPLY',r,.02)),Normal=m.bump(w,.7e-6,.5)); return m
def metals():
    return mk('blast',lambda:blast('blast',(.735,.735,.745),.41)),mk('polish',lambda:polish('polish',(.80,.80,.81),.17)),mk('seam',lambda:M('seam',(.003,.003,.003),.7))
def mk(n,f): return MATS[n] if n in MATS else f()
def body(screen=None):
    bl,po,seam=metals(); mi=alumill(); blk=M('inner',(.004,.004,.005),.6); gl=M('glass',(.002,.002,.0025),.045); gl.set(**{'Coat Weight':1.,'Coat Roughness':.02}); port=M('port',(.012,.012,.013),.35,.3); ink=M('print',(.016,.016,.018),.55); st=mk('steel',lambda:M('steel',(.70,.70,.71),.22,1)); c=.0010; r=.0095; z0=HZ; O=[]
    # sides: loops of the rounded outline from the back edge to the front glass
    L=[[(x,y,z+z0) for x,z in rr(W-2*i,H-2*i,r-i,14)] for i,y in((c,0),(0,-c),(0,-D+.0008),(.0008,-D),(.0022,-D),(.0024,-D+.0006))]; V,F=loft(L,False,False); n=len(L[0]); O.append(me('side',V,[f[::-1] for f in F],[bl,po,seam],True,[(1,0,1,0,2)[j] for j in range(5) for _ in range(n)],angle=30))
    # the back: one sheet with every opening in it.  Seen from behind, the sockets are to the right of the stand
    PR=.0432; usb=[(-.1175-.0155*i,HZ) for i in range(4)]; lob=[(-.0780+a*.0051,HZ+b) for a,b in((-1,.0022),(1,.0022),(0,-.0038))]; tre=[]
    for k in range(144):                                                                             # outline of the three-lobed mains socket
        t=2*pi*k/144; d=(math.cos(t),math.sin(t)); cx,cz=-.0780,HZ; q=0
        for x,z in lob: b=(x-cx)*d[0]+(z-cz)*d[1]; e=(x-cx)**2+(z-cz)**2-.0053**2; q=max(q,b+math.sqrt(max(b*b-e,0)))
        tre.append((cx+q*d[0],cz+q*d[1]))
    out=[(x,z+z0) for x,z in rr(W-2*c,H-2*c,r-c,14)]; hol=[[(x,z+HZ) for x,z in circ(PR,144)],tre]+[rr(.0031,.0089,.00154,7,x,z) for x,z in usb]; F_=list(fields()); O.append(holes('back',out,hol+[circ(RA+C1,128,x,z) for x,z,_,_ in F_],[bl],0.))
    for l,dp,ma in [(hol[0],.004,seam),(hol[1],.011,port)]+[(h_,.007,port) for h_ in hol[2:]]: n=len(l); V=[(x,0,z) for x,z in l]+[(x,-dp,z) for x,z in l]; O.append(me('rec',V,[((i+1)%n,i,n+i,n+(i+1)%n) for i in range(n)]+[tuple(range(n,2*n))[::-1]],[ma],False))
    for x,z in usb: O.append(at(slab('tongue',.0008,.0064,.0046,.0004,.0001,[port]),(x,-.0070,z),(-pi/2,0,0)))
    for (x,z),y in zip(lob,(-.0110,)*3): O.append(at(lathe('pin',[(.0012,0),(.0012,.0078),(.0006,.0088),(.0001,.0090)],[st],20),(x*.55-.0780*.45,y,HZ+(z-HZ)*.55),(-pi/2,0,0)))
    for l,g in [(hol[0],0)]+[(h_,1) for h_ in hol[1:]]:                                               # a hairline chamfer around each opening
        a=np.array(l); ce=a.mean(0); d=a-ce; b=ce+d*(1+.00045/np.linalg.norm(d,axis=1)[:,None]); n=len(a); V=[(u,-.0003,v) for u,v in a]+[(u,.00002,v) for u,v in b]; O.append(me('ch',V,[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],[po]))
    ce={}
    for x,z,lo,m in F_:
        if lo: m=(m&4)|((m&1)<<1)|((m&2)>>1)                                                         # the lower field is the upper one turned round
        if m not in ce: o=ce[m]=recess(mi,po,m)
        else: o=bpy.data.objects.new('cell',ce[m].data); bpy.context.scene.collection.objects.link(o)
        o.location=(x,0,z); o.rotation_euler=(0,pi if lo else 0,0); O.append(o)
    O.append(at(slab('core',W-.008,H-.008,.0065,.006,.0,[blk]),(0,-.0225,z0),(-pi/2,0,0)))
    f=dict(rot=(pi/2,0,pi),align='LEFT',font='/System/Library/Fonts/Helvetica.ttc'); t=text('Pro Display XDR',.0134,[ink],(-.2262,.00004,HZ-.0002),**f); bpy.context.view_layer.update(); k_=.0910/t.dimensions.x; t.scale=(k_,k_,k_); O.append(t); b=[(-.1172,.0118),(-.1180,.0098),(-.1175,.0098),(-.1179,.0082),(-.1165,.0104),(-.1170,.0104),(-.1166,.0118)]; O.append(me('bolt',[(x,.00004,HZ+z-.0006) for x,z in b],[tuple(range(7))],[ink],False))
    # front: black border, picture, one sheet of glass
    b=.0092; O.append(at(slab('glass',W-.0050,H-.0050,.0012,r-.002,.0003,[gl]),(0,-D+.0010,z0),(pi/2,0,0)))
    if screen: V=[(-W/2+b,-D-.00025,z0-H/2+b),(W/2-b,-D-.00025,z0-H/2+b),(W/2-b,-D-.00025,z0+H/2-b),(-W/2+b,-D-.00025,z0+H/2-b)]; O.append(me('picture',V,[(0,1,2,3)],[screen],False,uv=[(0,0),(1,0),(1,1),(0,1)]))
    # the magnetic puck of the stand, flush in the back, with its lock slider below the arm
    pk=lambda prof,ma,n=128,fm=None:at(lathe('puck',prof,ma,n,fm),(0,0,HZ),(-pi/2,0,0)); O.append(pk([(.04292,-.004),(.04292,-.00025),(.0427,.00004),(.0001,.00004)],[bl,po],144,[0,1,0])); s=[(x,z+HZ-.0300) for x,z in rr(.0046,.0104,.0023,8)]; n=len(s); q=np.array(s); ce_=q.mean(0); a=ce_+(q-ce_)*1.10
    O.append(me('slot',[(x,.00012,z) for x,z in a]+[(x,.00009,z) for x,z in s],[tuple(range(n,2*n))]+[(i,(i+1)%n,n+(i+1)%n,n+i) for i in range(n)],[seam,po],False,[0]+[1]*n)); O.append(at(slab('slider',.0034,.0046,.0009,.0016,.0003,[st],2,8),(0,.0001,HZ-.0277),(-pi/2,0,0))); return O
def stand():
    """the Pro Stand: a flat upright on a flat plate, milled as one piece, and the two-axis arm"""
    bl,po,seam=metals(); st=mk('steel',lambda:M('steel',(.70,.70,.71),.22,1)); rub=mk('foot',lambda:M('foot',(.012,.012,.012),.75)); br=brush('armmetal',(.735,.735,.745),.34,.45); O=[]; X=.090; c=.0008; yf,yr,z0,z1=-.0682,.1678,.0017,.0092; y1,y2,zt=.1190,.1310,.4330; Rb,Rt,Rf=.0130,.0160,.0105; n=16
    A=[];B=[]                                                                                        # stations: A on the face, B on the side wall, from the front edge over the plate and the upright's front to its top
    for i in range(n+1): t=pi/2*i/n; A.append((X-Rb+(Rb-c)*math.sin(t),yf+Rb-(Rb-c)*math.cos(t),z1)); B.append((X-Rb+Rb*math.sin(t),yf+Rb-Rb*math.cos(t),z1-c))
    nb=len(A)
    for i in range(n+1): t=pi/2*i/n; s_,c_=math.sin(t),math.cos(t); y,z=y1-Rf+Rf*s_,z1+Rf-Rf*c_; A.append((X-c,y,z)); B.append((X,y+c*s_,z-c*c_))
    nf=len(A)
    for i in range(n+1): t=pi/2*i/n; A.append((X-Rt+(Rt-c)*math.cos(t),y1,zt-Rt+(Rt-c)*math.sin(t))); B.append((X-Rt+Rt*math.cos(t),y1+c,zt-Rt+Rt*math.sin(t)))
    def mir(P_,q): return [(x,q(y),z) for x,y,z in P_]
    A2=[];B2=[]                                                                                      # the same behind the upright
    for i in range(n+1): t=pi/2*i/n; A2.append((X-Rb+(Rb-c)*math.sin(t),yr-Rb+(Rb-c)*math.cos(t),z1)); B2.append((X-Rb+Rb*math.sin(t),yr-Rb+Rb*math.cos(t),z1-c))
    for i in range(n+1): t=pi/2*i/n; s_,c_=math.sin(t),math.cos(t); y,z=y2+Rf-Rf*s_,z1+Rf-Rf*c_; A2.append((X-c,y,z)); B2.append((X,y-c*s_,z-c*c_))
    for i in range(n+1): t=pi/2*i/n; A2.append((X-Rt+(Rt-c)*math.cos(t),y2,zt-Rt+(Rt-c)*math.sin(t))); B2.append((X-Rt+Rt*math.cos(t),y2-c,zt-Rt+Rt*math.sin(t)))
    V=[];F=[];fm=[]
    def add(p): V.append(p); return len(V)-1
    def quad(a,b,d,e,m): F.append((a,b,d,e)); fm.append(m)
    sl=[(x,z+.2793) for x,z in rr(.0420,.1220,.02099,20)]; sc=.0021; so=[(x,z+.2793) for x,z in rr(.0420+2*sc,.1220+2*sc,.02099+sc,20)]
    for a,b,yface,sg in((A,B,y1,1),(A2,B2,y2,-1)):
        ia=[[add((k*x,y,z)) for x,y,z in a] for k in(1,-1)]; ib=[[add((k*x,y,z)) for x,y,z in b] for k in(1,-1)]; e=lambda i,j,k,l:(i,j,k,l) if sg>0 else (l,k,j,i)
        for i in range(len(a)-1):
            if i<nf-1: quad(*e(ia[1][i],ia[0][i],ia[0][i+1],ia[1][i+1]),0)                            # plate and fillet; the upright's face follows with its slot
            quad(*e(ia[0][i],ib[0][i],ib[0][i+1],ia[0][i+1]),1); quad(*e(ib[1][i],ia[1][i],ia[1][i+1],ib[1][i+1]),1)
        quad(*e(ib[1][0],ib[0][0],ia[0][0],ia[1][0]),1); quad(*e(ia[1][-1],ia[0][-1],ib[0][-1],ib[1][-1]),1)
        f=[(x,z) for x,y,z in a[nf-1:]]; o=holes('upface',f+[(-x,z) for x,z in f[::-1]],[so],[bl],yface); O.append(o)
        if sg<0: o.data.flip_normals()
        if sg>0: tA=ib
        else: tB=ib
    for i in range(nf,len(A)-1): quad(tA[0][i],tB[0][i],tB[0][i+1],tA[0][i+1],0); quad(tB[1][i],tA[1][i],tA[1][i+1],tB[1][i+1],0)       # rounded shoulders and the top edge
    quad(tA[1][-1],tA[0][-1],tB[0][-1],tB[1][-1],0)
    cz=.0006; lo=[];                                                                                  # lower edge of the plate, all the way round
    ring=[(x,y) for x,y,_ in B[:nb]]+[(x,y) for x,y,_ in B2[:nb]][::-1]; ring+= [(-x,y) for x,y in ring[::-1]]; w1=[add((x,y,z0+cz)) for x,y in ring]; ra=np.array(ring); ri=np.array(rr(2*X-2*cz,yr-yf-2*cz,Rb-cz,n)); ctr=np.array((0,(yf+yr)/2)); g=(ra-ctr)*(1-cz/np.array([X,(yr-yf)/2]))+ctr; w0=[add((x,y,z0)) for x,y in g]; k=len(ring)
    for i in range(k): quad(w0[i],w0[(i+1)%k],w1[(i+1)%k],w1[i],1)
    F.append(tuple(w0[::-1])); fm.append(0)
    for a,s_ in((tA,1),(tB,-1)):                                                                       # end faces and corners of the plate
        for i in range(nb-1):
            for q in(0,1):
                x,y,z=V[a[q][i]]; x2,y2_,z2=V[a[q][i+1]]; p=add((x,y,z0+cz)); p2=add((x2,y2_,z0+cz)); f=(p,p2,a[q][i+1],a[q][i]); F.append(f if (q==0)==(s_>0) else f[::-1]); fm.append(0)
        p=add((*V[a[1][0]][:2],z0+cz)); p2=add((*V[a[0][0]][:2],z0+cz)); f=(p,p2,a[0][0],a[1][0]); F.append(f if s_>0 else f[::-1]); fm.append(0)
    O.append(me('stand',V,F,[bl,po],True,fm,angle=24))
    side=[(y,z) for x,y,z in B[nb-1:nf+1]]+[(y,z) for x,y,z in B2[nb-1:nf+1]][::-1]; side+=[(yr-Rb,z0+cz),(yf+Rb,z0+cz)]                  # the flat side wall in the shape of an upturned T
    for k_ in(1,-1): o=flat('tee',side,[],[bl]); m=o.data; co=np.empty(len(m.vertices)*3,'f4'); m.vertices.foreach_get('co',co); co=co.reshape(-1,3); m.vertices.foreach_set('co',np.stack([np.full(len(co),k_*X,'f4'),co[:,0],co[:,1]],1).ravel()); m.update(); O.append(o)
    a=np.array(so); b=np.array(sl); k=len(a)                                                          # the cable slot: rounded lips, blasted wall
    pr=[(a+(b-a)*math.sin(t),y1+sc*(1-math.cos(t))) for t in np.linspace(0,pi/2,6)]+[(a+(b-a)*math.sin(t),y2-sc*(1-math.cos(t))) for t in np.linspace(0,pi/2,6)][::-1]; V=[(x,y,z) for l,y in pr for x,z in l]; O.append(me('slotwall',V,[(j*k+i,(j+1)*k+i,(j+1)*k+(i+1)%k,j*k+(i+1)%k) for j in range(len(pr)-1) for i in range(k)],[bl],True))
    for sx in(-1,1):
        for sy in(yf+.020,yr-.020): O.append(at(slab('foot',.026,.018,.0018,.004,.0003,[rub],1,6),(sx*(X-.022),sy,0)))
    # ---- the arm: 87.5 wide, round at both ends, hollowed sides with the turned caps of the two axes
    La=.0860; Ra=.0160; xa=.04375; ya=.0165; yb=ya+La; m=36
    def out(r): return [(yb+r*math.cos(t),HZ+r*math.sin(t)) for t in np.linspace(-pi/2,pi/2,m)]+[(ya+r*math.cos(t),HZ+r*math.sin(t)) for t in np.linspace(pi/2,1.5*pi,m)]
    pf=[(Ra,xa-.0006),(Ra-.0006,xa),(Ra-.0024,xa),(Ra-.0027,xa-.0004)]+[(Ra-.0027-.0031*math.sin(t),xa-.0004-.0020*(1-math.cos(t))-.0002*t) for t in np.linspace(0,pi/2,6)[1:]]; pf.append((pf[-1][0]-.0003,pf[-1][1]-.0002)); k=2*m; V=[];F=[];fm=[];U=[]; per=np.array(out(Ra)); sL=np.r_[0,np.cumsum(np.linalg.norm(np.diff(per,axis=0),axis=1))]
    for sx in(-1,1):
        for r,x in pf: V+=[(sx*x,y,z) for y,z in out(r)]; U+=[(s_,x) for s_ in sL]
    q=len(pf)
    for h_,sx in((0,-1),(q,1)):
        for j in range(q-1):
            for i in range(k): f=((h_+j)*k+i,(h_+j)*k+(i+1)%k,(h_+j+1)*k+(i+1)%k,(h_+j+1)*k+i); F.append(f if sx>0 else f[::-1]); fm.append(1 if j in(0,2) else 2)
    for i in range(k): F.append((i,(i+1)%k,q*k+(i+1)%k,q*k+i)); fm.append(0)
    O.append(me('arm',V,F,[br,po,bl],True,fm,uv=U,angle=26)); rp,xp=pf[-1]; cup=.0076
    turn=M('turn',(.76,.76,.77),.20,1); o_=turn.obj(); x_,y_,z_=turn.sep(o_); rad=turn.ma('SQRT',turn.ma('ADD',turn.ma('MULTIPLY',x_,x_),turn.ma('MULTIPLY',y_,y_))); nz=turn.noise(turn.com(rad,0,0),6500,3,.6); turn.set(Anisotropic=.8,Tangent=turn.n('Tangent',0,{'direction_type':'RADIAL','axis':'Z'}),Roughness=turn.rmp(nz,.25,.75,.13,.24),Normal=turn.bump(nz,8e-6,.5))
    for sx in(-1,1):
        o=flat('panel',[(y,z) for y,z in out(rp)],[[(y0_+cup*math.cos(t),HZ+cup*math.sin(t)) for t in np.linspace(0,2*pi,72,endpoint=False)] for y0_ in(ya,yb)],[br]); mm_=o.data; co=np.empty(len(mm_.vertices)*3,'f4'); mm_.vertices.foreach_get('co',co); co=co.reshape(-1,3); mm_.vertices.foreach_set('co',np.stack([np.full(len(co),sx*xp,'f4'),co[:,0],co[:,1]],1).ravel()); u=mm_.uv_layers.new(name='UVMap'); vi=np.empty(len(mm_.loops),'i4'); mm_.loops.foreach_get('vertex_index',vi); u.data.foreach_set('uv',co[vi][:,:2].ravel()); mm_.update(); O.append(o)
        for y0_ in(ya,yb): pr=[(.0076,0),(.0076,-.0004),(.00725,-.0005),(.0069,-.0004),(.0064,-.0009),(.0019,-.0036),(.0015,-.0037),(.0015,-.0062),(.0001,-.0062)]; O.append(at(lathe('axis',pr,[turn,po,seam],96,[1,2,1,1,0,1,2,2],axis='x' if sx>0 else '-x'),(sx*xp,y0_,HZ)))
    for y,dy in((-.0005,.0025),(.1175,.0020)): O.append(at(slab('neck',.0660,.0085,dy,.0040,.0003,[seam],1,8),(0,y,HZ),(-pi/2,0,0)))
    return O
def cables(end=(.75,.62),end2=(.78,.70),route=None):
    """mains and Thunderbolt: from their sockets through the slot of the stand, down to the table and away"""
    from props import plug,rubcable
    rb=rubcable(); pm=mk('mains',lambda:black('mains',(.016,.016,.017),.42,2600,.4)); O=[at(lathe('mainsplug',[(.0001,0),(.0106,0),(.0110,.0005),(.0110,.0225),(.0106,.0236),(.0086,.0252),(.0076,.0275),(.0072,.0300),(.0060,.0304),(.0060,.0316),(.0069,.0320),(.0067,.0344),(.0056,.0348),(.0056,.0360),(.0063,.0364),(.0061,.0386),(.0051,.0390),(.0051,.0402),(.0057,.0406),(.0049,.0450),(.0037,.0470)],[pm],64),(-.0780,.0004,HZ),(-pi/2,0,0))]
    p=plug(); p.location=(-.1175,.0004,HZ); p.rotation_euler=(0,pi/2,pi); O.append(p)
    def slot(Q,r):                                                                                   # stay inside the opening of the upright, off the plate, on the table
        k=(Q[:,1]>.1190-r*.4)&(Q[:,1]<.1310+r*.4); c=np.stack([np.zeros(k.sum()),np.clip(Q[k][:,2],.2793-.0400,.2793+.0400)],1); d=Q[k][:,[0,2]]-c; l=np.linalg.norm(d,axis=1); g=np.minimum(1,(.0209-r)/np.maximum(l,1e-9))[:,None]; q=c+d*g; Q[k,0]=q[:,0]; Q[k,2]=q[:,1]
        b=(np.abs(Q[:,0])<.092)&(Q[:,1]<.170); Q[:,2]=np.maximum(Q[:,2],np.where(b,.0092,0)+r); return Q
    for nm,p0,y0,r,w,L,e in(('mainscable',(-.0780,.0474,HZ),.02,.0036,(.006,.125,.226),1.24,end),('tbcable',(-.1175,.0339,HZ),.02,.0023,(-.010,.125,.224),1.33,end2)):
        W=[p0,(p0[0],p0[1]+.03,p0[2]),(p0[0]*.55,.105,.32),w,(w[0]+.02,.20,.13)]+([(.10,.36,r),(.35,.52,r)] if route is None else [(a,b,r) for a,b in route])+[(e[0],e[1],r)]
        if route is not None: L=1.05*sum(math.dist(a,b) for a,b in zip(W,W[1:]))
        Q=hang(W,L,r,slot,hold=(4,4)); O.append(tube(nm,[tuple(q) for q in Q],r,[rb],14,2))
    return O
def studio(tone=.075):
    """a seamless sweep, a large soft key from above left, a cool rim, a low strip for the edges"""
    de=M('sweep',(tone,tone,tone*1.02),.6); lathe('sweep',[(.0001,0)]+[(r,0) for r in(.5,1.5,3.)]+[(3.6+1.2*math.sin(t),1.2-1.2*math.cos(t)) for t in np.linspace(0,pi/2,24)]+[(4.8,5.)],[de],160,angle=60)
    area((-1.7,1.9,2.2),(0,0,.32),1.7,95,(1,.975,.94)); area((2.0,1.3,1.2),(0,0,.35),.7,34,(.80,.90,1)); area((-.5,-2.0,2.0),(0,0,.35),1.6,60,(1,.98,.96)); L=area((.5,2.3,.42),(0,0,.33),.35,9,(1,1,1),2.2); area((0,0,2.6),(0,.05,.3),1.4,26); return L
VIEWS=dict(mw=((-.80,.86,.515),(-.018,.055,.270),36),back=((.0,2.35,.46),(0,.05,.300),66),q=((1.18,1.62,.80),(.0,.06,.288),62),q2=((-1.22,1.56,.66),(.0,.06,.290),62),side=((2.9,.06,.42),(0,.055,.300),92),front=((-.95,-1.95,.62),(0,.03,.290),62),mac=((.215,.40,.60),(.125,0,.52),75),low=((-.62,.62,.20),(-.02,.09,.11),62),arm=((.36,.33,.455),(.0,.055,.392),70),hub=((-.20,.36,.47),(-.055,.02,.385),58),edge=((.33,.24,.50),(.315,0,.475),85))
def screen(path=None):
    """a lit picture for the panel: the file you name, or a plain gradient"""
    pic=M('pic',(0,0,0),.5); uv=pic.uv(); x,y,z=pic.sep(uv); c=pic.img(os.path.abspath(path),uv) if path else pic.mix(y,(.02,.05,.16),(.30,.42,.70)); pic.set(**{'Emission Color':c,'Emission Strength':1.1}); return pic
if __name__=='__main__':
    A=args(); K=dict(q.split('=',1) for q in A if '=' in q); V=[q for q in A if q in VIEWS] or ['q','front']; w=int(K.get('size',1600)); spp=int(K.get('spp',96))
    s=reset(); body(screen(K.get('picture'))); stand(); strip=studio()
    ca=cables() if 'mw' in V else []
    for n in V: strip.hide_render=n=='front'; [setattr(x,'hide_render',n!='mw') for o in ca for x in [o,*o.children_recursive]]; cam(*VIEWS[n]); render(WORK+'display/'+n+'.png',w,w*5//8,spp)
