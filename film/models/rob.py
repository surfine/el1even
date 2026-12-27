"""rob.py: robot v2 as Blender objects with node materials, and its movements (ported from the Metal presenter)"""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK
from k import *; import struct,json
AR=WORK+'robot/'
def load(path):
    b=open(path,'rb').read(); o=4; P=[]
    def u():
        nonlocal o; v=struct.unpack_from('<I',b,o)[0]; o+=4; return v
    def st():
        nonlocal o; n=u(); s=b[o:o+n].decode(); o+=n; return s
    for _ in range(u()):
        n,p=st(),st(); piv=struct.unpack_from('<3f',b,o); o+=12; nv,ni=u(),u(); V=np.frombuffer(b,'<f4',nv*13,o).reshape(-1,13); o+=nv*52; I=np.frombuffer(b,'<u4',ni,o).reshape(-1,3); o+=ni*4; P.append((n,p,piv,V,I))
    return P
def texture(name,path,w,h,c):
    i=bpy.data.images.new(name,w,h,alpha=True,float_buffer=False,is_data=True); a=np.fromfile(path,'u1').reshape(h,w,c)[::-1].astype('f4')/255; a=a if c==4 else np.concatenate([np.repeat(a,3,2),np.ones((h,w,1),'f4')],2); i.alpha_mode='CHANNEL_PACKED'; i.pixels.foreach_set(a.ravel()); i.pack(); return i
def box(m,img,scale,off,blend=.25):
    """an image laid on from three sides, in the frame of the part"""
    x=m.t.nodes.new('ShaderNodeTexImage'); x.image=img; x.projection='BOX'; x.projection_blend=blend; m.put(x.inputs[0],m.map(m.obj(),(scale,)*3,(off,)*3)); q=m.t.nodes.new('ShaderNodeSeparateColor'); m.put(q.inputs[0],x.outputs[0]); return q.outputs[0],q.outputs[1],q.outputs[2],x.outputs[1]
VAL={}                                                                                                # the numbers that move: blink, loudness, time
def val(m,name):
    x=m.t.nodes.new('ShaderNodeValue'); x.name=x.label=name; VAL.setdefault(name,[]).append(x); return x.outputs[0]
def face(m):
    """eyes and mouth behind the visor, in metres of the head"""
    ma=m.ma; x,y,z=m.sep(m.obj()); z=ma('SUBTRACT',z,.158); t=val(m,'time'); bl=val(m,'blink'); lo=val(m,'loud'); P=.00205
    sx=ma('SUBTRACT',x,ma('ADD',ma('MULTIPLY',ma('SINE',ma('MULTIPLY',t,.37)),.0022),ma('MULTIPLY',ma('SINE',ma('ADD',ma('MULTIPLY',t,.91),1)),.0016)))
    ex=ma('DIVIDE',ma('ABSOLUTE',ma('SUBTRACT',ma('ABSOLUTE',sx),.0315)),.0118); ez=ma('DIVIDE',ma('ABSOLUTE',ma('SUBTRACT',z,ma('MULTIPLY',ma('SINE',ma('MULTIPLY',t,.53)),.0012))),ma('MULTIPLY',ma('MAXIMUM',bl,.09),.0158))
    d=ma('POWER',ma('ADD',ma('POWER',ex,2.7),ma('POWER',ez,2.7)),1/2.7); e=m.rmp(d,1.05,.95); inn=m.rmp(d,.35,1.,1.,.72); gl=ma('MULTIPLY',ma('EXPONENT',ma('MULTIPLY',ma('MAXIMUM',ma('SUBTRACT',d,1),0),-2.6)),.055)
    wi=val(m,'wide'); op=ma('MINIMUM',lo,1.3); mw=ma('MULTIPLY',.0215,ma('SUBTRACT',1,ma('MULTIPLY',wi,.42))); mh=ma('ADD',.00165,ma('MULTIPLY',op,.0078)); cur=ma('MULTIPLY',ma('MULTIPLY',sx,sx),ma('MULTIPLY',11.,ma('MAXIMUM',ma('SUBTRACT',1,ma('MULTIPLY',op,.95)),0)))
    zz=ma('SUBTRACT',ma('SUBTRACT',z,-.0405),cur); md=ma('POWER',ma('ADD',ma('POWER',ma('DIVIDE',ma('ABSOLUTE',sx),mw),2.5),ma('POWER',ma('DIVIDE',ma('ABSOLUTE',zz),mh),2.3)),1/2.4); mo=ma('MULTIPLY',m.rmp(md,1.07,.93),m.rmp(ma('MULTIPLY',md,m.rmp(op,.10,.55)),0.,1.,.62,1.)); mg=ma('MULTIPLY',ma('EXPONENT',ma('MULTIPLY',ma('MAXIMUM',ma('SUBTRACT',md,1),0),-1.5)),.030); gl=ma('ADD',gl,mg)
    fx=ma('SUBTRACT',ma('FRACT',ma('DIVIDE',x,P)),.5); fz=ma('SUBTRACT',ma('FRACT',ma('DIVIDE',z,P)),.5); dot=m.rmp(ma('SQRT',ma('ADD',ma('MULTIPLY',fx,fx),ma('MULTIPLY',fz,fz))),.50,.28,.72,1.14)
    c=ma('MULTIPLY',ma('ADD',ma('MULTIPLY',ma('MULTIPLY',e,inn),3.4),ma('MULTIPLY',mo,2.7)),dot); wh=ma('MULTIPLY',ma('MULTIPLY',ma('MULTIPLY',e,inn),.7),dot); front=ma('LESS_THAN',y,-.02)
    mk=lambda q: ma('MULTIPLY',ma('ADD',ma('MULTIPLY',ma('ADD',c,gl),q),wh),front); r=m.t.nodes.new('ShaderNodeCombineColor'); [m.put(r.inputs[i],mk(q)) for i,q in enumerate((.30,.86,1.))]; return r.outputs[0]
def materials(ver,wear=1.):
    """ver 0 = gold and blue, 1 = steel and red"""
    W=texture('wear',AR+'wear.rgba',2048,2048,4); G=texture('grunge',AR+'grunge.rgba',1024,1024,4); D=texture('decal',AR+'decal.r8',2048,1024,1); gold=(.92,.60,.235) if ver==0 else (.76,.775,.80); acc=(.022,.080,.250) if ver==0 else (.190,.016,.026)
    #      base                 metal rough coat wear scratch smudge
    T=dict(gold=(gold,1,.255,.35,.55,.5,.16),acc=(acc,.30,.30,1,.75,.5,.16),dark=((.026,.027,.030),0,.44,0,.45,.35,.16),steel=((.56,.565,.58),1,.27,0,0,.7,.16),rub=((.016,.016,.017),0,.68,0,0,.1,.16),glass=((.0025,.003,.004),0,.045,0,0,.10,.05),chr=((.78,.79,.80),1,.085,0,0,.35,.05),em=((.01,.01,.01),0,.25,0,0,0,0),eye=((.01,.01,.01),0,.25,0,0,0,0),mouth=((.01,.01,.01),0,.25,0,0,0,0),cop=((.42,.085,.022),0,.38,0,0,.1,.16),dec=((.018,.018,.020) if ver==0 else (.028,.028,.030),0,.5,0,0,.3,.1)); O=[]
    for n,(b,me_,ro,cc,we,scr,smu) in T.items():
        m=M('r_'+n,b,ro,me_,.5); ma=m.ma; id_,ao,ed=m.sep(m.at('c','Vector')); e0,e1,e2=m.sep(m.at('e','Vector')); a=box(m,W,2.4,.0); q=box(m,G,.55,.33); g=box(m,G,1.6,.0); g2=box(m,G,5.,.2)
        if n in('em','eye','mouth'): m.set(**{'Emission Color':(.16,.78,1.),'Emission Strength':4.}); O.append(m); continue
        rn=lambda k:ma('FRACT',ma('MULTIPLY',e0,k)); col=m.mix(1.,b,m.mix(rn(7.3),(.93,)*3,(1.05,)*3),'MULTIPLY')
        if me_>.5: col=m.mix(1.,col,m.mix(rn(3.7),(.965,.985,1.02),(1.02,1.,.965)),'MULTIPLY')
        sm=ma('ADD',ma('MULTIPLY',ma('SUBTRACT',q[0],.5),.75),ma('MULTIPLY',ma('SUBTRACT',a[3],.5),.55)); r=ma('ADD',ro,ma('ADD',ma('MULTIPLY',sm,smu*1.7),ma('MULTIPLY',ma('SUBTRACT',rn(5.1),.5),.05)))
        met=float(me_); coat=float(cc)
        if we:                                                                                        # plating gone at the edges and in the deep scratches
            w=ma('ADD',ma('ADD',ma('SUBTRACT',ma('MULTIPLY',ed,1.15),.36),ma('MULTIPLY',ma('SUBTRACT',g[0],.5),1.7)),ma('MULTIPLY',ma('SUBTRACT',g2[3],.5),.8)); w=m.rmp(w,*((.34,1.05) if n in('gold','dark') else (.36,.66))); w=ma('MULTIPLY',ma('MAXIMUM',w,ma('MULTIPLY',m.rmp(a[2],.50,.85),.30)),we*wear); bare=(.17,.175,.185) if n=='dark' else ((.60,.545,.465) if ver==0 else (.52,.515,.505)) if n=='gold' else (.50,.495,.485)
            col=m.mix(ma('MULTIPLY',w,.85),col,bare); r=m.lerp(ma('MULTIPLY',w,.8),r,.38); met=m.lerp(w,met,1.); coat=ma('MULTIPLY',coat,ma('SUBTRACT',1,w))
        r=ma('ADD',r,ma('MULTIPLY',a[2],scr*.17)); k=.3 if n in('glass','chr','dec') else 1.
        if n!='dec':                                                                                  # dirt that stays in the joints
            d=ma('MULTIPLY',ma('MULTIPLY',m.rmp(ao,.70,.18),k),ma('ADD',.55,ma('MULTIPLY',g[0],.9))); d=ma('MINIMUM',d,1.); col=m.mix(ma('MULTIPLY',d,.72),col,(.045,.036,.027)); r=m.lerp(ma('MULTIPLY',d,.7),r,.74); met=m.lerp(ma('MULTIPLY',d,.7),met,0.); coat=ma('MULTIPLY',coat,ma('SUBTRACT',1,d))
        r=ma('MAXIMUM',ma('MINIMUM',r,1.),.035); h=ma('ADD',ma('MULTIPLY',a[2],-1.),ma('MULTIPLY',a[3],.10)); m.set(**{'Base Color':col,'Roughness':r,'Metallic':met,'Normal':m.bump(h,2.2e-5 if n!='glass' else 3e-6,.6)})
        if cc: m.set(**{'Coat Weight':coat,'Coat Roughness':.07,'Coat IOR':1.5})
        if n=='glass':
            side=ma('MULTIPLY',ma('GREATER_THAN',e0,1.5),ma('LESS_THAN',e0,2.5)); arm=ma('MULTIPLY',ma('GREATER_THAN',e0,2.5),ma('LESS_THAN',e0,3.5)); x,y,z=m.sep(m.obj()); row=ma('FLOOR',ma('MULTIPLY',z,190)); ran=m.n('TexWhiteNoise',0,{'noise_dimensions':'1D'},W=row); ran2=m.n('TexWhiteNoise',0,{'noise_dimensions':'1D'},W=ma('ADD',row,77.7)); bar=ma('MULTIPLY',ma('MULTIPLY',ma('GREATER_THAN',ma('FRACT',ma('MULTIPLY',z,190)),.5),ma('LESS_THAN',ma('ABSOLUTE',y),ma('ADD',.0035,ma('MULTIPLY',ran,.009)))),ma('ADD',.15,ma('MULTIPLY',ran2,.75)))
            m.set(**{'Specular IOR Level':.22,'Emission Color':m.mix(arm,m.mix(side,(0,0,0),face(m)),m.mix(1.,(.12,.75,.9),m.com(bar,bar,bar),'MULTIPLY')),'Emission Strength':1.})
        if n=='dec':
            cell=ma('FLOOR',ma('ADD',e0,.5)); four=ma('COMPARE',cell,4,.1); u,v=e1,ma('SUBTRACT',1,e2); U=m.lerp(four,ma('MULTIPLY',ma('ADD',u,ma('MODULO',cell,2)),.5),ma('MULTIPLY',u,.5)); Vv=m.lerp(four,ma('MULTIPLY',ma('ADD',v,ma('FLOOR',ma('MULTIPLY',cell,.5))),.25),ma('ADD',.5,ma('MULTIPLY',v,.5)))
            x=m.t.nodes.new('ShaderNodeTexImage'); x.image=D; m.put(x.inputs[0],m.com(U,ma('SUBTRACT',1,Vv))); al=ma('MULTIPLY',m.rmp(x.outputs[0],.42,.58),ma('MULTIPLY',m.rmp(ma('ADD',ma('MULTIPLY',a[2],.6),ma('MULTIPLY',g2[3],.55)),.80,.62),.96)); m.set(Alpha=al,Metallic=0.)
        O.append(m)
    return O
def lay(V,I):
    """printed sheets lie on the shell, not in it"""
    from mathutils.bvhtree import BVHTree
    k=np.round(V[:,6])==11
    if not k.any(): return V
    V=V.copy(); shell=I[~k[I[:,0]]]; mid=V[shell[:,0],:3]
    for j in np.split(np.where(k)[0],np.where(np.diff(np.where(k)[0])>1)[0]+1):
        for j in np.array_split(j,max(1,len(j)//171)):
            lo,hi=V[j,:3].min(0)-.02,V[j,:3].max(0)+.02; f=shell[((mid>lo)&(mid<hi)).all(1)]; u,g=np.unique(f,return_inverse=True); T=BVHTree.FromPolygons(V[u,:3].astype(float).tolist(),g.reshape(-1,3).astype(int).tolist())
            for i in j:
                p=Vector(V[i,:3].astype(float)); n=Vector(V[i,3:6].astype(float)).normalized(); best=None
                for m in(n,-n):                                                                      # some of them were turned inside out: the side that sees the sheet from outside wins
                    h=T.ray_cast(p+m*.014,-m,.03)
                    if h[0] is not None and h[1].dot(m)>.3 and(best is None or (h[0]+m*0-p).length<best[0]): best=((h[0]-p).length,h[0],m)
                if best: V[i,:3]=best[1]+best[2]*.00035; V[i,3:6]=best[2]
    return V
def corners(V,I,near=20.,same=38.):
    """normals for each corner.  The normal of the shape where it fits the triangle; next to a crease the mean of the triangles on this side of it, or the big flat ones would get wedges of light"""
    P=V[:,:3].astype('f8'); f=np.cross(P[I[:,1]]-P[I[:,0]],P[I[:,2]]-P[I[:,0]]); ar=np.linalg.norm(f,axis=1); f/=ar[:,None]+1e-20; nv=V[:,3:6].astype('f8')[I]; out=nv.copy(); bad=np.einsum('ijk,ik->ij',nv,f)<np.cos(np.radians(near)); fi,ci=np.nonzero(bad); v=I[fi,ci].astype('i8')
    o=np.argsort(I.ravel(),kind='stable'); fa=o//3; st=np.searchsorted(I.ravel()[o],np.arange(len(V)+1)); cnt=(st[1:]-st[:-1])[v]; rep=np.repeat(np.arange(len(v)),cnt); g=fa[np.repeat(st[v],cnt)+np.arange(cnt.sum())-np.repeat(np.cumsum(cnt)-cnt,cnt)]; ok=np.einsum('ij,ij->i',f[g],f[fi[rep]])>np.cos(np.radians(same)); w=np.sqrt(ar[g])*ok
    a=np.stack([np.bincount(rep,f[g][:,k]*w,len(v)) for k in range(3)],1); l=np.linalg.norm(a,axis=1); z=l<1e-12; a[z]=f[fi[z]]; l[z]=1; out[fi,ci]=a/l[:,None]; return out.reshape(-1,3).astype('f4'),bad.mean()
def split(parts):
    """the glass of the face becomes a thing of its own, so that lamps can be kept off it"""
    for n,p,piv,V,I in parts:
        if n!='head': yield n,p,piv,V,I; continue
        m=(np.round(V[I[:,0],6])==5)&(V[I[:,0],9]>1.5)&(V[I[:,0],9]<2.5); yield n,p,piv,V,I[~m]; u,j=np.unique(I[m],return_inverse=True); yield 'visor','head',piv,V[u],j.reshape(-1,3)
def robot(ver,wear=1.):
    MT=materials(ver,wear); R={}
    for n,p,piv,V,I in split([q for f in('pelvis','chest','head','armL','foreL','thighL','shinL','footL') for q in load(AR+'robotx_%s.el11'%f)]):
        V=lay(V,I)
        d=bpy.data.meshes.new(n); d.vertices.add(len(V)); d.vertices.foreach_set('co',V[:,:3].astype('f4').ravel()); d.loops.add(I.size); d.loops.foreach_set('vertex_index',I.astype('i4').ravel()); d.polygons.add(len(I)); d.polygons.foreach_set('loop_start',np.arange(0,I.size,3,'i4')); d.update()
        for m in MT: d.materials.append(m.m)
        d.polygons.foreach_set('material_index',np.clip(np.round(V[I[:,0],6]),0,11).astype('i4')); d.polygons.foreach_set('use_smooth',np.ones(len(I),bool))
        for a,c in(('c',V[:,6:9]),('e',V[:,9:12])): x=d.attributes.new(a,'FLOAT_VECTOR','POINT'); x.data.foreach_set('vector',c.astype('f4').ravel())
        d.normals_split_custom_set_from_vertices(V[:,3:6].astype('f4')); print(n,len(I),'triangles'); o=bpy.data.objects.new('bot_'+n,d); bpy.context.scene.collection.objects.link(o); o.rotation_mode='QUATERNION'; R[n]=(o,p,Vector(piv))
    return R
# movement ---------------------------------------------------------------------------------------------------------------
PO={'rest':((.16,-.10,0),(-1.42,0,-.80),(.16,.10,0),(-1.30,0,.80)),'down':((.03,-.13,0),(-.22,0,0),(.03,.13,0),(-.22,0,0)),'open':((-.10,-.28,0),(-1.28,0,.22),(-.10,.28,0),(-1.28,0,-.22)),'wide':((-.22,-.52,0),(-1.02,0,.45),(-.22,.52,0),(-1.02,0,-.45)),'left':((-.55,-.62,0),(-.62,0,.35),(.10,.12,0),(-1.25,0,.70)),'right':((.10,-.12,0),(-1.25,0,-.70),(-.50,.55,0),(-.75,0,-.30)),'one':((.12,-.12,0),(-1.36,0,-.76),(-.42,.24,0),(-1.95,0,.10)),'oneb':((.12,-.12,0),(-1.36,0,-.76),(-.36,.40,0),(-1.98,0,-.32)),'onea':((-.40,-.62,0),(-1.62,0,.48),(.12,.12,0),(-1.36,0,.76)),'both':((-.40,-.16,0),(-1.45,0,-.12),(-.40,.16,0),(-1.45,0,.12)),'chest':((.12,-.12,0),(-1.36,0,-.76),(-.30,.18,0),(-2.10,0,.95)),'desk':((-.62,-.12,0),(-.80,0,-.10),(-.50,.10,0),(-.95,0,.12)),'wave':((.05,-.12,0),(-.3,0,0),(-.55,.95,0),(-1.75,0,-.10))}
sm=lambda x:(lambda t:t*t*t*(t*(t*6-15)+10))(min(1.,max(0.,x)))
class Act:
    def __init__(s,cfg): s.c=cfg; s.f=cfg['fps']; s.k=[(float(a),b) for a,b in cfg['poses']]; s.l=cfg.get('look') or [[0,0,0]]; s.t0=cfg.get('t0',0); s.sw=cfg.get('sway',1); s.L=cfg.get('loud') or []
    def loud(s,t,w=.05):
        v=[s.L[i] for i in(int(math.floor((t+w*k/3)*s.f)) for k in range(-3,4)) if 0<=i<len(s.L)]; return sum(v)/len(v) if v else 0.
    def mouth(s,t):
        """how far open, how narrow: from the voice, without the flutter"""
        a=s.loud(t+.01,.035); b=s.loud(t,.11); o=max(0.,(a*.75+b*.25)-.10)/.95; n=.5+.5*math.sin(t*7.9+3*b); return min(1.3,o),min(1.,max(0.,.25+.9*(b-a)+.35*n*o))
    def arm(s,t,k):
        lag=.07 if k%2 else 0.; c=np.array(PO[s.k[0][1]][k])
        for t1,n in s.k[1:]:
            if t-lag>t1: c=c+(np.array(PO[n][k])-c)*sm((t-lag-t1)/.72)
        return c
    def pose(s,t):
        T=t+s.t0; sw=s.sw; si=math.sin; b,a,c=si(T*1.75),si(T*.61),si(T*.43+1.7); e,f=s.loud(t,.22),s.loud(t-.12,.14); lk=np.array(s.l[0][1:3],float); g=lambda *v:np.array(v,float)
        for k in s.l[1:]:
            if t>k[0]: lk=lk+(np.array(k[1:3])-lk)*sm((t-k[0])/.55)
        p={'pelvis':g(0,.012*a*sw,.03*c*sw),'chest':g(.010*b+.020*(f-.4),-.020*a*sw,-.02*c*sw+.10*lk[0]),'head':g(lk[1]+.012*b-.085*(f-.35)+.015*si(T*1.1),.03*si(T*.52)*sw,lk[0]+.045*si(T*.77+.6)*sw),
           'armL':s.arm(t,0)+g(-.05*(e-.3)+.012*b,-.02*(e-.3),0),'foreL':s.arm(t,1)+g(-.16*(f-.35)*(.6+.4*si(T*2.1)),0,.02*si(T*1.3)),'armR':s.arm(t,2)+g(-.05*(e-.3)+.012*b,.02*(e-.3),0),'foreR':s.arm(t,3)+g(-.16*(f-.35)*(.6-.4*si(T*2.1)),0,-.02*si(T*1.4)),'thighL':g(0,-.045,0),'thighR':g(0,.045,0),'shinL':g(.02,0,0),'shinR':g(.02,0,0)}
        if any(n=='wave' and t1<t<t1+2.2 for t1,n in s.k): p['foreR'][1]+=.35*si(t*8.5)
        for n,v in (s.c.get('add') or {}).items(): p[n]=p.get(n,g(0,0,0))+g(*v)
        return p
    def blink(s,t):
        T=t+s.t0; k=math.floor(T/3.3); i=int(k)+3; f,r=1.,0.
        while i>0: f/=2; r+=f*(i%2); i//=2
        return 1-.92*max(0,1-abs(T-k*3.3-1.0-1.9*r)/.075)
def matrices(R,A,t):
    P=A.pose(t); c=A.c; x,y=(c.get('pos') or [0,0])[:2]; root=Matrix.Translation((x,y,0))@Matrix.Rotation(c.get('yaw',0),4,'Z'); w={}; E=lambda r:Matrix.Rotation(r[2],4,'Z')@Matrix.Rotation(r[1],4,'Y')@Matrix.Rotation(r[0],4,'X')
    for n,(o,p,pv) in R.items(): e=E(P.get(n,(0,0,0))); w[n]=root@Matrix.Translation(pv)@e if not p else w[p]@Matrix.Translation(pv-R[p][2])@e
    return w
def animate(R,A,f0,f1):
    """keys on every frame from f0-1 to f1+1; frame number = frame of the shot"""
    last={}
    for f in range(f0-1,f1+2):
        t=f/A.f; w=matrices(R,A,t)
        for n,(o,p,pv) in R.items():
            l,q,_=w[n].decompose(); q=q if n not in last or last[n].dot(q)>=0 else -q; last[n]=q; o.location=l; o.rotation_quaternion=q; o.keyframe_insert('location',frame=f); o.keyframe_insert('rotation_quaternion',frame=f)
        for k,v in(('time',t+A.t0),('blink',A.blink(t)),('loud',A.mouth(t)[0]),('wide',A.mouth(t)[1])):
            for x in VAL.get(k,[]): x.outputs[0].default_value=v; x.outputs[0].keyframe_insert('default_value',frame=f)
