"""k.py: modelling and material kit for the lab (Blender 5.3, Cycles, metres)"""
import bpy,bmesh,math,random,sys,numpy as np
from mathutils import Vector,Matrix,geometry
pi=math.pi; MATS={}
def reset(w=1600,h=1000,spp=96,bounces=6):
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine='CYCLES'; p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.get_devices(); [setattr(d,'use',d.type=='METAL') for d in p.devices]
    s.cycles.device='GPU'; s.cycles.samples=spp; s.cycles.use_denoising=True; s.cycles.denoiser='OPENIMAGEDENOISE'; s.cycles.max_bounces=bounces; s.cycles.glossy_bounces=bounces; s.cycles.transmission_bounces=6; s.cycles.sample_clamp_indirect=6; s.cycles.use_adaptive_sampling=True; s.cycles.adaptive_threshold=.012; s.cycles.caustics_reflective=False; s.cycles.caustics_refractive=False
    s.render.resolution_x=w; s.render.resolution_y=h; s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; W=bpy.data.worlds.new('w'); s.world=W; W.use_nodes=True; W.node_tree.nodes['Background'].inputs[0].default_value=(.02,.024,.028,1); MATS.clear(); return s
# materials ------------------------------------------------------------------------------------------
class M:
    """a node material in few words; m.b is the Principled node"""
    def __init__(s,name,col=(.5,.5,.5),rough=.5,metal=0,spec=.5): s.m=bpy.data.materials.new(name); s.m.use_nodes=True; s.t=s.m.node_tree; s.b=next(n for n in s.t.nodes if n.type=='BSDF_PRINCIPLED'); s.set(**{'Base Color':col,'Roughness':rough,'Metallic':metal,'Specular IOR Level':spec}); MATS[name]=s; s._c={}
    def set(s,**k):
        for a,v in k.items(): s.put(s.b.inputs[a.replace('_',' ')],v)
        return s
    def put(s,i,v):
        if isinstance(v,bpy.types.NodeSocket): s.t.links.new(v,i)
        elif hasattr(v,'__len__') and len(v)==3 and i.type=='RGBA': i.default_value=(*v,1)
        else: i.default_value=v
    def n(s,typ,_o=0,_p={},**k):
        x=s.t.nodes.new('ShaderNode'+typ)
        for a,v in _p.items(): setattr(x,a,v)
        for a,v in k.items():
            a=a.replace('_',' '); s.put(x.inputs[int(a[1:])] if a[0]=='i' and a[1:].isdigit() else x.inputs[a],v)
        return x.outputs[_o] if not isinstance(_o,str) else x.outputs[_o]
    def obj(s): return s._c.setdefault('o',s.n('TexCoord','Object'))
    def uv(s): return s._c.setdefault('u',s.n('TexCoord','UV'))
    def gen(s): return s._c.setdefault('g',s.n('TexCoord','Generated'))
    def map(s,v,scale=(1,1,1),loc=(0,0,0),rot=(0,0,0)): return s.n('Mapping',Vector=v,Scale=scale,Location=loc,Rotation=rot)
    def noise(s,v,scale,detail=4,rough=.5,dist=0,out=0): return s.n('TexNoise',out,Vector=v,Scale=scale,Detail=detail,Roughness=rough,Distortion=dist)
    def vor(s,v,scale,out='Distance',feat='F1',rnd=1): return s.n('TexVoronoi',out,{'feature':feat},Vector=v,Scale=scale,Randomness=rnd)
    def ma(s,op,a,b=0,c=0,clamp=False): return s.n('Math',0,{'operation':op,'use_clamp':clamp},i0=a,i1=b,i2=c)
    def rmp(s,v,a,b,c=0,d=1,smooth=True): return s.n('MapRange',0,{'interpolation_type':'SMOOTHSTEP' if smooth else 'LINEAR'},Value=v,From_Min=a,From_Max=b,To_Min=c,To_Max=d)
    def ramp(s,v,*st):
        x=s.t.nodes.new('ShaderNodeValToRGB'); s.put(x.inputs[0],v); e=x.color_ramp.elements
        while len(e)<len(st): e.new(.5)
        for q,(p,c) in zip(e,st): q.position=p; q.color=(*c,1)
        return x.outputs[0]
    def mix(s,f,a,b,mode='MIX'):
        x=s.t.nodes.new('ShaderNodeMix'); x.data_type='RGBA'; x.blend_type=mode; x.clamp_result=False; s.put(x.inputs[0],f); s.put(x.inputs[6],a if isinstance(a,bpy.types.NodeSocket) else (*a,1)); s.put(x.inputs[7],b if isinstance(b,bpy.types.NodeSocket) else (*b,1)); return x.outputs[2]
    def lerp(s,f,a,b): return s.n('Mix',0,{'data_type':'FLOAT'},i0=f,i2=a,i3=b)
    def at(s,name,o='Color'): return s.n('Attribute',o,{'attribute_name':name})
    def sep(s,v): x=s.t.nodes.new('ShaderNodeSeparateXYZ'); s.put(x.inputs[0],v); return x.outputs
    def com(s,x,y,z=0): return s.n('CombineXYZ',X=x,Y=y,Z=z)
    def bump(s,h,dist,strength=1,normal=None): k=dict(Height=h,Distance=dist,Strength=strength); k.update({'Normal':normal} if normal else {}); return s.n('Bump',**k)
    def img(s,path,v=None,ext='CLIP',col=True,out=0,interp='Cubic'):
        x=s.t.nodes.new('ShaderNodeTexImage'); x.image=bpy.data.images.load(path,check_existing=True); x.extension=ext; x.interpolation=interp
        if not col: x.image.colorspace_settings.name='Non-Color'
        if v: s.put(x.inputs[0],v)
        return x.outputs[out]
    def ao(s,d): return s.n('AmbientOcclusion',1,{'samples':6},Distance=d)
    def rnd(s): return s._c.setdefault('r',s.n('ObjectInfo','Random'))
def fingers(m,v,base,lo=.0,hi=.10,scale=18):
    """handling marks: smudges that change only the gloss"""
    a=m.noise(v,scale,5,.62,.6); b=m.noise(v,scale*7,3,.5,2.); return m.ma('ADD',base,m.ma('MULTIPLY',m.ma('MULTIPLY',m.rmp(a,.48,.72),m.rmp(b,.3,.7,.4,1)),hi-lo))
def blast(name='blast',col=(.72,.725,.735),rough=.36):
    m=M(name,col,rough,1); o=m.obj(); g=m.noise(o,7000,2,.6); m.set(Normal=m.bump(g,1.6e-5,.55)); m.set(Roughness=fingers(m,o,rough,0,.018,14)); m.set(**{'Base Color':m.mix(m.noise(o,3,3),tuple(c*.97 for c in col),tuple(min(1,c*1.02) for c in col))}); return m
def polish(name='polish',col=(.82,.825,.835),rough=.13): return M(name,col,rough,1)
def brush(name='brush',col=(.74,.745,.755),rough=.30,aniso=.72,fine=9000):
    """brushed along U of the UV map (metres)"""
    m=M(name,col,rough,1); u=m.uv(); a=m.noise(m.map(u,(9,fine,1)),1,3,.7); b=m.noise(m.map(u,(3,2100,1)),1,2,.5); t=m.n('Tangent',0,{'direction_type':'UV_MAP'}); m.set(Anisotropic=aniso,Tangent=t,Roughness=m.ma('ADD',m.rmp(a,.2,.8,rough-.05,rough+.07),m.rmp(b,.3,.7,-.012,.018)),Normal=m.bump(a,7e-6,.5)); return m
def black(name='black',col=(.012,.012,.013),rough=.42,grain=2600,amt=.5):
    m=M(name,col,rough,0); o=m.obj(); m.set(Normal=m.bump(m.noise(o,grain,2,.55),3e-5,amt),Roughness=fingers(m,o,rough,-.02,.12,14)); return m
def paint(name,col,rough=.5,wear=.0,bumpy=1):
    m=M(name,col,rough,0); o=m.obj(); a=m.noise(o,900,2,.5); d=m.noise(o,5,6,.65); m.set(Normal=m.bump(a,4e-5*bumpy,.4),Roughness=m.rmp(d,.3,.75,rough-.05,rough+.12)); m.set(**{'Base Color':m.mix(m.rmp(d,.35,.8),col,tuple(c*.86 for c in col))}); return m
def glow(name,col,e): m=M(name,(0,0,0),.4); m.set(**{'Emission Color':col,'Emission Strength':e}); return m
# meshes ---------------------------------------------------------------------------------------------
def coll(name): c=bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); return c
def me(name,V,F,mats=(),smooth=True,fm=None,uv=None,col=None,link=None,wn=False,angle=None):
    m=bpy.data.meshes.new(name); V=np.asarray(V,'f4'); 
    if isinstance(F,np.ndarray):
        k=F.shape[1]; m.vertices.add(len(V)); m.vertices.foreach_set('co',V.ravel()); m.loops.add(F.size); m.loops.foreach_set('vertex_index',F.ravel().astype('i4')); m.polygons.add(len(F)); m.polygons.foreach_set('loop_start',np.arange(0,F.size,k,'i4')); m.update(calc_edges=True); m.validate()
    else: m.from_pydata([tuple(v) for v in V],[],[tuple(int(i) for i in f) for f in F]); m.update()
    for x in mats: m.materials.append(x.m if isinstance(x,M) else x)
    m.polygons.foreach_set('use_smooth',np.full(len(m.polygons),bool(smooth)))
    if fm is not None: m.polygons.foreach_set('material_index',np.asarray(fm,'i4'))
    if uv is not None: l=m.uv_layers.new(name='UVMap'); vi=np.empty(len(m.loops),'i4'); m.loops.foreach_get('vertex_index',vi); l.data.foreach_set('uv',np.asarray(uv,'f4')[vi].ravel())
    if col is not None:
        for n_,c in col.items(): c=np.asarray(c,'f4'); a=m.color_attributes.new(n_,'FLOAT_COLOR','POINT'); c4=np.ones((len(V),4),'f4'); c4[:,:c.shape[1]]=c; a.data.foreach_set('color',c4.ravel())
    o=bpy.data.objects.new(name,m); (link or bpy.context.scene.collection).objects.link(o)
    if angle: sharp(o,angle)
    if wn: w=o.modifiers.new('wn','WEIGHTED_NORMAL'); w.keep_sharp=True; w.weight=100
    return o
def sharp(o,deg):
    b=bmesh.new(); b.from_mesh(o.data); a=math.radians(deg)
    for e in b.edges: e.smooth= len(e.link_faces)!=2 or e.calc_face_angle(0)<a
    b.to_mesh(o.data); b.free(); return o
def rr(w,h,r,n=8,cx=0,cy=0):
    """rounded rectangle, counter-clockwise, n steps per corner"""
    r=min(r,w/2-1e-6,h/2-1e-6); P=[]
    for (x,y,a) in((w/2-r,h/2-r,0),(-w/2+r,h/2-r,pi/2),(-w/2+r,-h/2+r,pi),(w/2-r,-h/2+r,1.5*pi)):
        for i in range(n+1): t=a+pi/2*i/n; P.append((cx+x+r*math.cos(t),cy+y+r*math.sin(t)))
    return P
def circ(r,n=48,cx=0,cy=0): return [(cx+r*math.cos(2*pi*i/n),cy+r*math.sin(2*pi*i/n)) for i in range(n)]
def loft(L,cap0=True,cap1=True):
    """rings of equal length -> verts, faces"""
    n=len(L[0]); V=[p for l in L for p in l]; F=[(j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i) for j in range(len(L)-1) for i in range(n)]
    if cap0: F.append(tuple(range(n))[::-1])
    if cap1: F.append(tuple((len(L)-1)*n+i for i in range(n)))
    return V,F
def slab(name,w,d,h,r,b,mats,seg=3,n=8,z=0,bb=None,cham=False,edge=None,link=None,dish=0):
    """a rounded rectangular block with bevelled (or chamfered) edges, base at z; edge = material index of the bevel"""
    bb=b if bb is None else bb; L=[]; fm=[]; pr=[]
    def prof(b,up):
        if b<=0: return [(0,0)]
        if cham: return [(b,0),(0,b)] if up else [(0,b),(b,0)][::-1]
        return [(b*(1-math.sin(pi/2*i/seg)),b*(1-math.cos(pi/2*i/seg))) for i in range(seg+1)]
    lo=prof(bb,False) if bb>0 else [(0,0)]; hi=prof(b,True) if b>0 else [(0,0)]
    if cham: lo=[(bb,0),(0,bb)] if bb>0 else [(0,0)]; hi=[(0,b),(b,0)] if b>0 else [(0,0)]
    else: hi=hi[::-1]
    for i,z1 in lo: pr.append((i,z+z1))
    for i,z1 in hi: pr.append((i,z+h-z1))
    n0=len(pr); 
    for i,zz in pr: L.append([(x,y,zz) for x,y in rr(w-2*i,d-2*i,max(r-i,1e-5),n)])
    if dish:
        for k,q in((.12,.35),(.35,.8),(.7,1.)): i=pr[-1][0]+k*min(w,d)/2*.9; L.append([(x,y,z+h-dish*q) for x,y in rr(w-2*i,d-2*i,max(r-i*.6,1e-4),n)])
    V,F=loft(L); m=len(L[0]); 
    if edge is not None: fm=[edge if (j<len(lo)-1 or len(lo)-1<j<n0-1) else 0 for j in range(len(L)-1) for _ in range(m)]+[0,0]
    return me(name,V,F,mats,True,fm or None,link=link,wn=not dish,angle=50 if b<=0 or bb<=0 else None)
def lathe(name,prof,mats,n=64,fm=None,axis='z',link=None,angle=35,uv=False):
    V=[];F=[];M_=[];U=[]; s=0
    for j,(r,z) in enumerate(prof):
        if j: s+=math.hypot(r-prof[j-1][0],z-prof[j-1][1])
        for i in range(n): t=2*pi*i/n; V.append((r*math.cos(t),r*math.sin(t),z)); U.append((t*.05,s))
    for j in range(len(prof)-1):
        for i in range(n): F.append((j*n+i,j*n+(i+1)%n,(j+1)*n+(i+1)%n,(j+1)*n+i)); M_.append(fm[j] if fm else 0)
    if axis!='z': V=[{'y':(x,-z,y),'-y':(x,z,-y),'x':(z,y,-x),'-x':(-z,y,x)}[axis] for x,y,z in V]
    return me(name,V,F,mats,True,M_,uv=U if uv else None,link=link,angle=angle)
def tube(name,P,r,mats,n=12,sm=8,link=None,closed=False,caps=True):
    """a cable through points (Catmull-Rom); r may be a list"""
    P=[Vector(p) for p in P]; Q=[]
    for i in range(len(P)-1):
        a,b,c,d=P[max(0,i-1)],P[i],P[i+1],P[min(len(P)-1,i+2)]
        for j in range(sm): t=j/sm; Q.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    Q.append(P[-1]); T=[(Q[min(i+1,len(Q)-1)]-Q[max(i-1,0)]).normalized() for i in range(len(Q))]; u=T[0].orthogonal().normalized(); L=[]; U=[]; s=0
    for i,(q,t) in enumerate(zip(Q,T)):
        u=(u-t*u.dot(t)).normalized(); v=t.cross(u); R=r if not hasattr(r,'__len__') else float(np.interp(i/(len(Q)-1),np.linspace(0,1,len(r)),r)); s+=(q-Q[i-1]).length if i else 0
        L.append([q+R*(math.cos(2*pi*k/n)*u+math.sin(2*pi*k/n)*v) for k in range(n)]); U+= [(s,k/n) for k in range(n)]
    V,F=loft(L,caps,caps); return me(name,V,F,mats,True,uv=U,link=link)
def hang(W,L,r,hit=None,hold=(3,3),n=150,it=6000,stiff=.5,g=.000012):
    """a cable of length L that starts along the waypoints W and settles under its own weight; hit(points, r) keeps it out of solid things"""
    W=np.array(W,float); s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(W,axis=0),axis=1))]; t=np.linspace(0,s[-1],n); Q=np.stack([np.interp(t,s,W[:,i]) for i in range(3)],1); V=np.zeros_like(Q); l=L/(n-1); a,b=hold; H0,H1=Q[:a].copy(),Q[-b:].copy()
    d=(W[1]-W[0])/np.linalg.norm(W[1]-W[0]); H0=W[0]+d*np.arange(a)[:,None]*l; m=np.ones(n); m[:a]=0; m[-b:]=0
    for q in range(it):
        O=Q.copy(); Q=Q+V*.985; Q[:,2]-=g; 
        for j,k in((1,stiff),(3,stiff*.8),(6,stiff*.5)): c=((Q[:-2*j]+Q[2*j:])/2-Q[j:-j])*k; Q[j:-j]+=c*.5; Q[:-2*j]-=c*.25; Q[2*j:]-=c*.25
        for _ in range(3):
            Q[:a]=H0; Q[-b:]=H1
            for o in(0,1):
                A=Q[o:-1:2]; B=Q[o+1::2]; e=B[:len(A)]-A[:len(B)]; f=np.linalg.norm(e,axis=1); ma=m[o:-1:2][:len(f)]; mb=m[o+1::2][:len(f)]; w=ma+mb+1e-9; c=e*((f-l)/np.maximum(f,1e-9)/w)[:,None]; Q[o:-1:2][:len(f)]+=c*ma[:,None]; Q[o+1::2][:len(f)]-=c*mb[:,None]
            if hit: Q=hit(Q,r)
            Q[:,2]=np.maximum(Q[:,2],r)
        fl=Q[:,2]<=r*1.02; V=Q-O; V[fl,:2]*=.35; v=np.linalg.norm(V,axis=1).max()
    print('cable settled, last step %.2e m, longest gap %.4f of %.4f'%(v,np.linalg.norm(np.diff(Q,axis=0),axis=1).max(),l)); return Q
def flat(name,outer,holes,mats,y=None,z=0,link=None,extra=()):
    """a plane figure with holes in the xy plane (or the xz plane when y is given)"""
    vs=[];es=[]
    for l in [outer]+list(holes): k=len(vs); vs+=[Vector(p) for p in l]; es+=[(k+i,k+(i+1)%len(l)) for i in range(len(l))]
    vs+= [Vector(p) for p in extra]; v,e,f,*_=geometry.delaunay_2d_cdt(vs,es,[],0,1e-7)
    def ins(P,x,y):
        P=np.asarray(P); a=P; b=np.roll(P,-1,0); c=(a[:,1]>y)!=(b[:,1]>y); 
        with np.errstate(divide='ignore',invalid='ignore'): return bool(np.sum(c&(x<(b[:,0]-a[:,0])*(y-a[:,1])/(b[:,1]-a[:,1])+a[:,0]))%2)
    K=[]
    for t in f:
        c=sum((v[i] for i in t),Vector((0,0)))/len(t)
        if ins(outer,*c) and not any(ins(h,*c) for h in holes): K.append(tuple(t))
    if y is None: return me(name,[(a.x,a.y,z) for a in v],K,mats,False,link=link)
    return me(name,[(a.x,y,a.y) for a in v],[t[::-1] for t in K],mats,False,link=link)
def holes(name,outer,loops,mats,y=0,link=None,extra=()):
    """a plane with many holes (xz plane): a triangle lies in a hole when its corners all belong to that hole; where a hole has notches its middle must be inside, too"""
    vs=[];es=[];own=[]
    for n_,l in enumerate([outer]+list(loops)): q=len(vs); vs+=[Vector(p) for p in l]; own+=[n_]*len(l); es+=[(q+i,q+(i+1)%len(l)) for i in range(len(l))]
    vs+= [Vector(p) for p in extra]; own+=[0]*len(extra); v,e,f,ov,*_=geometry.delaunay_2d_cdt(vs,es,[],0,1e-8); own=np.array([own[o[0]] if o else 0 for o in ov]); f=np.array([t for t in f if len(t)==3]); g=own[f]; gone=(g[:,0]>0)&(g[:,0]==g[:,1])&(g[:,1]==g[:,2]); C=np.array([(a.x,a.y) for a in v])[f].mean(1)
    for n_,l in enumerate(loops,1):
        l=np.array(l,float); e=np.roll(l,-1,0)-l; w=np.roll(e,-1,0); c=e[:,0]*w[:,1]-e[:,1]*w[:,0]
        if c.min()<-1e-12 and c.max()>1e-12:
            for t in np.nonzero(gone&(g[:,0]==n_))[0]: x,z=C[t]; a,b=l,np.roll(l,-1,0); q=(a[:,1]>z)!=(b[:,1]>z); gone[t]=(q&(x<(b[:,0]-a[:,0])*(z-a[:,1])/np.where(q,b[:,1]-a[:,1],1)+a[:,0])).sum()%2==1
    f=f[~gone]
    return me(name,[(a.x,y,a.y) for a in v],f[:,::-1],mats,False,link=link)
def normals(o,no):
    """exact vertex normals for a curved surface"""
    m=o.data; vi=np.empty(len(m.loops),'i4'); m.loops.foreach_get('vertex_index',vi); ls=np.empty(len(m.polygons),'i4'); m.polygons.foreach_get('loop_start',ls); fn=np.empty(len(m.polygons)*3,'f4'); m.polygons.foreach_get('normal',fn)
    if (fn.reshape(-1,3)*np.asarray(no)[vi[ls]]).sum()<0: m.flip_normals()
    m.polygons.foreach_set('use_smooth',np.ones(len(m.polygons),bool)); m.normals_split_custom_set_from_vertices([tuple(map(float,a)) for a in no]); return o
def text(s,size,mats,loc=(0,0,0),rot=(0,0,0),align='CENTER',font='/System/Library/Fonts/Helvetica.ttc',link=None,ext=0):
    c=bpy.data.curves.new('t','FONT'); c.body=s; c.size=size; c.align_x=align; c.align_y='CENTER'; c.extrude=ext
    try: c.font=bpy.data.fonts.load(font,check_existing=True)
    except Exception as e: print('font',e)
    for m in mats: c.materials.append(m.m if isinstance(m,M) else m)
    o=bpy.data.objects.new('t',c); (link or bpy.context.scene.collection).objects.link(o); o.location=loc; o.rotation_euler=rot; return o
def at(o,loc=(0,0,0),rot=(0,0,0),s=1): o.location=loc; o.rotation_euler=rot; o.scale=(s,s,s) if not hasattr(s,'__len__') else s; return o
def group(name,objs,loc=(0,0,0),rot=(0,0,0),link=None):
    e=bpy.data.objects.new(name,None); (link or bpy.context.scene.collection).objects.link(e); e.empty_display_size=.01
    for o in objs:
        if o.parent is None: o.parent=e
    e.location=loc; e.rotation_euler=rot; return e
def inst(c,loc,rot=(0,0,0),s=1,link=None): e=bpy.data.objects.new(c.name,None); e.instance_type='COLLECTION'; e.instance_collection=c; (link or bpy.context.scene.collection).objects.link(e); return at(e,loc,rot,s)
class New:
    """collects the objects made inside a with block"""
    def __enter__(s): s.a=set(bpy.data.objects); return s
    def __exit__(s,*x): s.o=[o for o in bpy.data.objects if o not in s.a]
def area(loc,to,size,power,col=(1,1,1),sy=None,spread=pi):
    l=bpy.data.lights.new('a','AREA'); l.energy=power; l.color=col; l.size=size; l.spread=spread
    if sy: l.shape='RECTANGLE'; l.size_y=sy
    o=bpy.data.objects.new('a',l); bpy.context.scene.collection.objects.link(o); o.location=loc; o.rotation_euler=(Vector(to)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); return o
def cam(eye,to,lens=50,fstop=None,focus=None,roll=0):
    c=bpy.data.cameras.new('c'); o=bpy.data.objects.new('c',c); bpy.context.scene.collection.objects.link(o); c.lens=lens; o.location=eye; o.rotation_euler=(Vector(to)-Vector(eye)).to_track_quat('-Z','Y').to_euler(); c.clip_start=.01
    if fstop: c.dof.use_dof=True; c.dof.aperture_fstop=fstop; c.dof.focus_distance=(Vector(focus if focus is not None else to)-Vector(eye)).length; c.dof.aperture_blades=9
    bpy.context.scene.camera=o; return o
def render(path,w=None,h=None,spp=None,exp=0):
    s=bpy.context.scene
    if w: s.render.resolution_x=w; s.render.resolution_y=h
    if spp: s.cycles.samples=spp
    s.view_settings.exposure=exp; s.render.filepath=path; s.render.image_settings.file_format='PNG'; bpy.ops.render.render(write_still=True); print('saved',path,flush=True)
