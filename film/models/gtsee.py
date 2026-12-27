"""gtsee.py: materials, neutral grey studio and cameras for checking the gentoo models.  blender -b --factory-startup -P gtsee.py -- [clay] [size=700] [spp=64] name:view ..."""
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK; import bpy,math,os,time,numpy as np
from mathutils import Vector
ART=WORK+'penguin/'
class NT:
    """short hand for shader nodes"""
    def __init__(s,m): m.use_nodes=True; s.t=m.node_tree; s.b=s.t.nodes.get('Principled BSDF')
    def n(s,k,**kw):
        q=s.t.nodes.new('ShaderNode'+k)
        for a,v in kw.items(): setattr(q,a,v)
        return q
    def l(s,a,b): s.t.links.new(a,b)
    def put(s,sock,v):
        if hasattr(v,'is_output') or hasattr(v,'links'): s.l(v,sock)
        else: sock.default_value=v
    def m(s,op,a,b=None,c=None,clamp=False):
        q=s.n('Math',operation=op,use_clamp=clamp)
        for i,v in enumerate((a,b,c)):
            if v is not None: s.put(q.inputs[i],v)
        return q.outputs[0]
    def mix(s,f,a,b): q=s.n('Mix',data_type='RGBA'); s.put(q.inputs[0],f); s.put(q.inputs[6],a if not isinstance(a,tuple) else (*a,1)); s.put(q.inputs[7],b if not isinstance(b,tuple) else (*b,1)); return q.outputs[2]
    def scale(s,col,k): q=s.n('VectorMath',operation='SCALE'); s.put(q.inputs[0],col); s.put(q.inputs[3],k); return q.outputs[0]
    def att(s,n): q=s.n('Attribute',attribute_name=n); return q.outputs['Fac']
    def step(s,x,lo,hi): q=s.n('MapRange',interpolation_type='SMOOTHSTEP'); s.put(q.inputs[0],x); q.inputs[1].default_value=lo; q.inputs[2].default_value=hi; return q.outputs[0]
    def noise(s,scale,detail=3,rough=.5,vec=None,dist=0.): q=s.n('TexNoise'); q.inputs['Scale'].default_value=scale; q.inputs['Detail'].default_value=detail; q.inputs['Roughness'].default_value=rough; q.inputs['Distortion'].default_value=dist; s.l(vec if vec is not None else s.obj(),q.inputs['Vector']); return q.outputs[0]
    def obj(s): 
        if not hasattr(s,'_o'): s._o=s.n('TexCoord').outputs['Object']
        return s._o
def new(n): m=bpy.data.materials.new(n); return m,NT(m)
def image(name,arr,half=True):
    h,w=arr.shape[:2]; a=np.ones((h,w,4),np.float32); a[...,:arr.shape[2]]=arr; im=bpy.data.images.new(name,w,h,alpha=True,float_buffer=True,is_data=True); im.colorspace_settings.name='Non-Color'; im.use_half_precision=half; im.pixels.foreach_set(a.ravel()); im.update(); im.pack(); return im
def solid(n,col,rough=.5,**kw):
    m,t=new(n); t.b.inputs['Base Color'].default_value=(*col,1); t.b.inputs['Roughness'].default_value=rough
    for k,v in kw.items(): t.b.inputs[k.replace('_',' ')].default_value=v
    return m
HMAX,DU,DV=.0007,.05,.024
def tex(f,closest=False):
    n=os.path.basename(f); im=bpy.data.images.get(n) or bpy.data.images.load(f); im.colorspace_settings.name='Non-Color'; im.alpha_mode='CHANNEL_PACKED'; return im
def plumage(t,uv,f,dist,strength,offs=True):
    """relief and the numbers that belong to each feather"""
    A=t.n('TexImage',image=tex(ART+f+'A.png'),interpolation='Closest'); t.l(uv,A.inputs[0]); H=t.n('TexImage',image=tex(ART+f+'H.png'),interpolation='Linear'); t.l(uv,H.inputs[0]); sp=t.n('SeparateColor'); t.l(A.outputs[0],sp.inputs[0]); b=t.n('Bump'); b.inputs['Strength'].default_value=strength; b.inputs['Distance'].default_value=dist; t.l(H.outputs[0],b.inputs['Height']); R=sp.outputs[0]; G=sp.outputs[1]
    tip=t.step(G,.5,1.); cav=t.step(G,.5,.0); uv2=None
    if offs: c=t.n('CombineXYZ'); t.l(t.m('MULTIPLY',t.m('SUBTRACT',sp.outputs[2],.50196),2*DU),c.inputs[0]); t.l(t.m('MULTIPLY',t.m('SUBTRACT',A.outputs[1],.50196),2*DV),c.inputs[1]); v=t.n('VectorMath',operation='ADD'); t.l(uv,v.inputs[0]); t.l(c.outputs[0],v.inputs[1]); uv2=v.outputs[0]
    return R,tip,cav,b.outputs[0],uv2
def frac(t,x,k,o=0.): return t.m('FRACT',t.m('MULTIPLY_ADD',x,k,o))
def coat(t,w,R,tip,cav,low=None,dirt=0.,even=.55):
    """black and white feathers: colour, roughness, sheen.  w: 1 white"""
    R=t.m('MULTIPLY_ADD',t.m('SUBTRACT',R,.5),even,.5); k=t.mix(R,(.0105,.0112,.0132),(.0205,.0215,.0250)); k=t.mix(t.m('MULTIPLY',tip,.42),k,(.050,.055,.065)); k=t.mix(t.m('MULTIPLY',cav,.75),k,(.003,.0033,.004)); q=t.mix(R,(.770,.760,.735),(.835,.828,.810)); q=t.mix(t.m('MULTIPLY',cav,.16),q,(.42,.40,.37))
    k=t.mix(t.m('MULTIPLY',t.step(t.noise(15,4,.55),.46,.74),.17),k,(.030,.0245,.0205)); q=t.mix(t.m('MULTIPLY',t.step(t.noise(21,4,.6),.40,.78),.13),q,(.60,.575,.53))
    if low is not None and dirt: n=t.step(t.noise(34,5,.62),.42,.70); d=t.m('MULTIPLY',t.m('MULTIPLY',low,n),dirt); q=t.mix(d,q,(.36,.29,.20)); k=t.mix(t.m('MULTIPLY',d,.5),k,(.09,.07,.05))
    c=t.mix(w,k,q); t.l(c,t.b.inputs['Base Color']); t.l(t.m('MULTIPLY_ADD',w,.06,.58),t.b.inputs['Roughness']); t.b.inputs['Specular IOR Level'].default_value=.24; t.l(t.m('MULTIPLY_ADD',w,-.16,.34),t.b.inputs['Sheen Weight']); t.b.inputs['Sheen Roughness'].default_value=.42; t.b.inputs['Sheen Tint'].default_value=(.66,.76,.95,1); t.l(t.m('MULTIPLY',w,.10),t.b.inputs['Subsurface Weight']); t.b.inputs['Subsurface Radius'].default_value=(1,.8,.6); t.b.inputs['Subsurface Scale'].default_value=.0022; return c
def m_plume(n,mk,dirt=.3,st=.50,mp='plume'):
    m,t=new(n); uv=t.n('UVMap').outputs[0]; R,tip,cav,bmp,uv2=plumage(t,uv,mp,HMAX,st); mv=t.n('Mix',data_type='VECTOR'); mv.inputs[0].default_value=.55; t.l(uv,mv.inputs[4]); t.l(uv2,mv.inputs[5]); im=t.n('TexImage',image=mk,interpolation='Linear'); t.l(mv.outputs[1],im.inputs[0]); im2=t.n('TexImage',image=mk,interpolation='Linear'); t.l(uv,im2.inputs[0]); im3=t.n('TexImage',image=mk,interpolation='Linear'); t.l(uv2,im3.inputs[0]); s3=t.n('SeparateColor'); t.l(im3.outputs[0],s3.inputs[0]); sp=t.n('SeparateColor'); t.l(im.outputs[0],sp.inputs[0]); fz=t.m('MULTIPLY',t.m('SUBTRACT',t.noise(2600,2,.6),.5),.0014); R2=frac(t,R,7.13,.37); R3=frac(t,R,23.7,.11)
    wb=t.m('ADD',fz,t.m('MULTIPLY_ADD',t.m('SUBTRACT',R2,.5),.0012,sp.outputs[0])); hb=t.m('ADD',t.m('MULTIPLY',fz,.6),t.m('MULTIPLY_ADD',t.m('SUBTRACT',R3,.5),.0004,sp.outputs[1])); w=t.m('MAXIMUM',t.step(wb,-.00025,.00025),t.step(hb,-.0002,.0002)); w=t.m('MAXIMUM',w,t.m('LESS_THAN',R2,s3.outputs[2])); w=t.m('MAXIMUM',w,t.step(t.m('ADD',t.m('MULTIPLY',fz,.35),im2.outputs[1]),-.0002,.0003)); sz=t.n('SeparateXYZ'); t.l(t.obj(),sz.inputs[0]); coat(t,w,R,tip,cav,t.step(sz.outputs[2],.20,.03),dirt); t.l(bmp,t.b.inputs['Normal']); return m
def m_flip(n,st=.34):
    m,t=new(n); q=t.n('VectorMath',operation='SCALE'); t.l(t.n('UVMap').outputs[0],q.inputs[0]); q.inputs[3].default_value=1/.032; R,tip,cav,bmp,_=plumage(t,q.outputs[0],'scale',HMAX,st,False); w=t.step(t.m('MULTIPLY_ADD',t.m('SUBTRACT',R,.5),.0016,t.att('wb')),-.00012,.00012); coat(t,w,R,t.m('MULTIPLY',tip,.45),t.m('MULTIPLY',cav,.6),even=.30); t.l(bmp,t.b.inputs['Normal']); return m
def bump(t,h,dist,strength=1.,prev=None): b=t.n('Bump'); b.inputs['Strength'].default_value=strength; b.inputs['Distance'].default_value=dist; t.l(h,b.inputs['Height']); (t.l(prev,b.inputs['Normal']) if prev is not None else None); return b.outputs[0]
def m_eye():
    m,t=new('eye'); r=t.att('er'); n=t.noise(1400,3,.6); iris=t.mix(n,(.009,.0034,.0016),(.040,.0135,.0048)); iris=t.mix(t.step(r,.70,1.0),iris,(.003,.0016,.0012)); t.l(t.mix(t.step(r,.50,.54),(.0012,.0012,.0014),iris),t.b.inputs['Base Color']); t.b.inputs['Roughness'].default_value=.35; t.b.inputs['Coat Weight'].default_value=1.; t.b.inputs['Coat Roughness'].default_value=.015; t.b.inputs['Coat IOR'].default_value=1.38; t.b.inputs['Specular IOR Level'].default_value=.2; return m
def m_bill(ck=False):
    m,t=new('bill'); f=t.att('ora'); mp=t.n('Mapping'); t.l(t.obj(),mp.inputs[0]); c=t.n('CombineXYZ'); t.l(t.att('bx'),c.inputs[0]); t.l(t.att('bu'),c.inputs[1]); sc=t.n('VectorMath',operation='MULTIPLY'); t.l(c.outputs[0],sc.inputs[0]); sc.inputs[1].default_value=(90,1900,1); st=t.noise(1.,4,.6,sc.outputs[0]); n=t.noise(900,4,.6); f=t.m('MULTIPLY_ADD',t.m('SUBTRACT',n,.5),.0010,f); o=t.mix(st,(.56,.066,.010),(.74,.150,.030)); o=t.mix(t.step(t.att('bx'),-.004,-.015),o,(.46,.060,.018)); d=t.mix(st,(.0075,.0068,.0068),(.030,.026,.024)); d=t.mix(t.m('MULTIPLY',t.step(t.att('bx'),.040,.052),.5),d,(.10,.075,.055)); w=t.step(f,-.0003,.0003); w=t.m('MULTIPLY',w,.55) if ck else w; t.l(t.mix(w,d,o),t.b.inputs['Base Color']); t.l(t.m('MULTIPLY_ADD',st,.22,.24),t.b.inputs['Roughness']); t.l(t.m('MULTIPLY',w,.16),t.b.inputs['Subsurface Weight']); t.b.inputs['Subsurface Radius'].default_value=(1,.35,.15); t.b.inputs['Subsurface Scale'].default_value=.0025; t.l(bump(t,n,.00006,.7,bump(t,st,.00012,.8)),t.b.inputs['Normal']); return m
def m_foot():
    m,t=new('foot'); web=t.att('web'); ao=t.att('ao'); v=t.n('TexVoronoi',feature='DISTANCE_TO_EDGE'); v.inputs['Scale'].default_value=760; t.l(t.obj(),v.inputs['Vector']); e=t.step(v.outputs[0],.0,.16); s_=t.m('SINE',t.m('MULTIPLY',t.att('toe'),6.2832/.0026)); sc=t.step(s_,-.98,-.45); h=t.m('MULTIPLY',e,t.m('MAXIMUM',sc,web)); n=t.noise(70,5,.62); n2=t.noise(420,4,.6); c=t.mix(n,(.68,.215,.070),(.86,.365,.160)); c=t.mix(t.m('MULTIPLY',web,.55),c,(.86,.42,.23)); c=t.mix(t.m('MULTIPLY',t.m('SUBTRACT',1.,h),.42),c,(.26,.070,.028)); g=t.m('MULTIPLY',t.step(n2,.50,.72),.45); g=t.m('ADD',g,t.m('MULTIPLY',t.step(t.att('lz'),.006,.0),.7),clamp=True); c=t.mix(g,c,(.17,.115,.075)); c=t.mix(t.m('MULTIPLY',t.step(ao,.75,.25),.6),c,(.13,.045,.022)); t.l(c,t.b.inputs['Base Color']); t.l(t.m('MULTIPLY_ADD',n2,.30,.34),t.b.inputs['Roughness']); t.b.inputs['Subsurface Weight'].default_value=.18; t.b.inputs['Subsurface Radius'].default_value=(1,.32,.16); t.b.inputs['Subsurface Scale'].default_value=.0040; t.l(bump(t,n2,.0003,.5,bump(t,h,.00035,.9)),t.b.inputs['Normal']); return m
def m_claw(): m,t=new('claw'); n=t.noise(500,4,.6); t.l(t.mix(n,(.010,.008,.007),(.050,.036,.026)),t.b.inputs['Base Color']); t.l(t.m('MULTIPLY_ADD',n,.3,.25),t.b.inputs['Roughness']); t.l(bump(t,n,.0002,.6),t.b.inputs['Normal']); return m
def m_quill():
    m,t=new('quill'); q,w,r=t.att('qt'),t.att('qw'),t.att('qr'); aw=t.m('ABSOLUTE',w); b=t.m('SINE',t.m('ADD',t.m('MULTIPLY',q,900.),t.m('MULTIPLY',aw,-34.))); sh=t.step(aw,.10,.03); c=t.mix(r,(.0070,.0076,.0092),(.0150,.0155,.0180)); c=t.mix(t.m('MULTIPLY',t.step(q,.84,1.),.45),c,(.045,.038,.032)); c=t.mix(t.m('MULTIPLY',sh,.4),c,(.030,.027,.026)); t.l(c,t.b.inputs['Base Color']); t.b.inputs['Roughness'].default_value=.56; t.b.inputs['Specular IOR Level'].default_value=.28; t.b.inputs['Sheen Weight'].default_value=.10; t.l(bump(t,t.m('ADD',t.m('MULTIPLY',b,.25),t.m('MULTIPLY',sh,2.)),.00012,.8),t.b.inputs['Normal']); return m
def m_covert():
    m,t=new('covert'); q,w,r=t.att('qt'),t.att('qw'),t.att('qr'); aw=t.m('ABSOLUTE',w); b=t.m('SINE',t.m('ADD',t.m('MULTIPLY',q,240.),t.m('MULTIPLY',aw,-26.))); tip=t.step(q,.72,1.); coat(t,t.step(t.att('wb'),-.0002,.0002),r,t.m('MULTIPLY',tip,.9),t.m('MULTIPLY',t.step(q,.34,.05),.8)); t.l(bump(t,t.m('ADD',t.m('MULTIPLY',b,.20),t.step(aw,.10,.02)),.00006,.6),t.b.inputs['Normal']); return m
def m_lid():
    m,t=new('lid'); n=t.step(t.noise(620,3,.6),.42,.66); t.l(t.mix(n,(.030,.026,.024),(.165,.150,.138)),t.b.inputs['Base Color']); t.b.inputs['Roughness'].default_value=.6; t.l(bump(t,t.noise(2600,3,.6),.00005,.7),t.b.inputs['Normal']); return m
def mats(name,z,clay=False):
    if clay: c=solid('clay',(.45,.45,.45),.6); return {k:c for k in('plume','flip','eye','lid','bill','quill','covert','foot','claw')}
    mk=image(name+'mk',z['mk']); ck='S' in z.files; return dict(plume=m_under(name+'under',mk) if ck else m_plume(name+'plume',mk,float(z['dirt']),mp=str(z['plume'])),flip=m_underf(name+'uflip') if ck else m_flip(name+'flip'),eye=m_eye(),lid=m_lid() if ck else solid('lid',(.016,.0135,.013),.5),bill=m_bill(ck),quill=m_quill(),covert=m_covert(),foot=m_foot(),claw=m_claw())
def m_down():
    """soft barbs: light passes through them"""
    m,t=new('down'); i=t.n('HairInfo'); a0=t.n('Attribute',attribute_name='Sc'); a1=t.n('Attribute',attribute_name='St'); c=t.mix(t.m('POWER',i.outputs['Intercept'],1.4),a0.outputs['Color'],a1.outputs['Color']); d=t.n('BsdfDiffuse'); t.l(c,d.inputs[0]); tr=t.n('BsdfTranslucent'); t.l(c,tr.inputs[0]); a=t.n('MixShader'); a.inputs[0].default_value=.45; t.l(d.outputs[0],a.inputs[1]); t.l(tr.outputs[0],a.inputs[2]); t.l(a.outputs[0],t.t.nodes['Material Output'].inputs[0]); return m
def m_under(n,mk):
    m,t=new(n); im=t.n('TexImage',image=mk,interpolation='Linear'); t.l(t.n('UVMap').outputs[0],im.inputs[0]); sp=t.n('SeparateColor'); t.l(im.outputs[0],sp.inputs[0]); c=t.mix(t.step(sp.outputs[0],-.001,.001),(.050,.048,.048),(.84,.82,.78)); c=t.mix(t.step(t.att('sd'),.0016,.0004),c,(.030,.020,.017)); t.l(c,t.b.inputs['Base Color']); t.b.inputs['Roughness'].default_value=.9; t.b.inputs['Specular IOR Level'].default_value=.1; return m
def m_underf(n): m,t=new(n); t.l(t.mix(t.step(t.att('wb'),-.001,.001),(.050,.048,.048),(.84,.82,.78)),t.b.inputs['Base Color']); t.b.inputs['Roughness'].default_value=.9; return m
def load(name,clay=False):
    z=np.load(ART+name+'.npz'); M=mats(name,z,clay); root=bpy.data.objects.new(name,None); bpy.context.scene.collection.objects.link(root)
    for i,(n,mt) in enumerate(zip(z['names'],z['mats'])):
        P,F=z['%d|P'%i],z['%d|F'%i]; me=bpy.data.meshes.new('%s_%s'%(name,n)); me.vertices.add(len(P)); me.vertices.foreach_set('co',P.ravel()); me.loops.add(F.size); me.loops.foreach_set('vertex_index',F.ravel()); me.polygons.add(len(F)); me.polygons.foreach_set('loop_start',np.arange(0,F.size,F.shape[1],dtype=np.int32)); me.polygons.foreach_set('use_smooth',np.ones(len(F),bool))
        if '%d|uv'%i in z: l=me.uv_layers.new(name='UVMap'); l.uv.foreach_set('vector',z['%d|uv'%i].ravel())
        for k in z.files:
            if k.startswith('%d|a|'%i): a=me.attributes.new(k.split('|')[2],'FLOAT','POINT'); a.data.foreach_set('value',z[k])
        me.update(); me.validate(); me.materials.append(M[str(mt)]); o=bpy.data.objects.new(me.name,me); bpy.context.scene.collection.objects.link(o); o.parent=root
    if 'S' in z.files and not clay:
        S=z['S']; c=bpy.data.hair_curves.new(name+'down'); c.add_curves([S.shape[1]]*len(S)); c.attributes['position'].data.foreach_set('vector',S.ravel()); r=c.attributes.get('radius') or c.attributes.new('radius','FLOAT','POINT'); r.data.foreach_set('value',np.tile(np.array([.027,.026,.024,.018,.007],np.float32)*1e-3*(float(z['Sk']) if 'Sk' in z.files else 1.),len(S)))
        for k in('Sc','St'): a=c.attributes.new(k,'FLOAT_COLOR','CURVE'); a.data.foreach_set('color',np.concatenate([z[k],np.ones((len(S),1),np.float32)],1).ravel())
        c.materials.append(m_down()); o=bpy.data.objects.new(c.name,c); bpy.context.scene.collection.objects.link(o); o.parent=root
    return root,z
def area(loc,look,size,e,col=(1,1,1),sy=None):
    d=bpy.data.lights.new('a','AREA'); d.energy=e; d.color=col; d.size=size
    if sy: d.shape='RECTANGLE'; d.size_y=sy
    o=bpy.data.objects.new('a',d); o.location=loc; o.rotation_euler=(Vector(look)-Vector(loc)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o); return o
def studio(c,H,spp):
    bpy.ops.wm.read_factory_settings(use_empty=True); s=bpy.context.scene; s.render.engine='CYCLES'; p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.get_devices()
    for d in p.devices: d.use=d.type=='METAL'
    s.cycles.device='GPU'; s.cycles.samples=spp; s.cycles.use_adaptive_sampling=True; s.cycles.adaptive_threshold=.012; s.cycles.use_denoising=True; s.cycles.denoiser='OPENIMAGEDENOISE'; s.cycles.max_bounces=8; s.cycles.transparent_max_bounces=16; s.render.use_persistent_data=True; s.cycles_curves.shape='RIBBONS'; s.cycles_curves.subdivisions=2; s.view_settings.view_transform='AgX'; s.view_settings.look='AgX - Medium High Contrast'; w=bpy.data.worlds.new('w'); s.world=w; w.use_nodes=True; w.node_tree.nodes['Background'].inputs[0].default_value=(.60,.63,.68,1); w.node_tree.nodes['Background'].inputs[1].default_value=.22; s.view_settings.exposure=.80; return s
def lights(c,H,ang=0.):
    """soft key from the front left of the picture, wide weak fill, two strips behind for the edge of the dark plumage; turned with the camera so every view is lit alike"""
    o=[]; R=lambda x,y,z:(c[0]+(x*math.cos(ang)-y*math.sin(ang))*H,c[1]+(x*math.sin(ang)+y*math.cos(ang))*H,z*H); t=(c[0],c[1],H*.55)
    o.append(area(R(-2.0,-2.3,2.6),t,1.6*H,62*H*H,(1,.980,.955))); o.append(area(R(2.8,-1.6,1.3),t,2.2*H,16*H*H,(.90,.95,1))); o.append(area(R(1.7,2.0,1.9),t,.55*H,36*H*H,(.95,.98,1),1.9*H)); o.append(area(R(-2.1,1.7,1.5),t,.45*H,14*H*H,(1,.98,.95),1.7*H)); return o
def cyclo(c,ang,H,col=(.36,.36,.365)):
    n=40; R=1.2*H; D=3.0*H; W=14*H; pr=[(-9*H,0.)]+[(D+R*math.sin(a),R*(1-math.cos(a))) for a in np.linspace(0,math.pi/2,n)]+[(D+R,12*H)]; V=[]; F=[]
    for i,(d,z) in enumerate(pr):
        for x in(-W,W): V.append((c[0]+x*math.cos(ang)-d*math.sin(ang),c[1]+x*math.sin(ang)+d*math.cos(ang),z))
        if i: F.append((2*i-2,2*i-1,2*i+1,2*i))
    me=bpy.data.meshes.new('cy'); me.from_pydata(V,[],F); [setattr(p,'use_smooth',True) for p in me.polygons]; me.materials.append(solid('cy',col,.85)); o=bpy.data.objects.new('cy',me); bpy.context.scene.collection.objects.link(o); return o
def camera(eye,look,lens,fstop=None,focus=None):
    c=bpy.data.cameras.new('c'); c.lens=lens; c.sensor_width=36; o=bpy.data.objects.new('c',c); o.location=eye; o.rotation_euler=(Vector(look)-Vector(eye)).to_track_quat('-Z','Y').to_euler(); bpy.context.scene.collection.objects.link(o); bpy.context.scene.camera=o
    if fstop: c.dof.use_dof=True; c.dof.aperture_fstop=fstop; c.dof.focus_distance=focus or (Vector(look)-Vector(eye)).length
    c.clip_start=.01; return o
# view: angle of the camera round the bird (0 front, 90 the bird's right side so that it faces left), height, target, field in metres
VIEWS={'stand':dict(front=(0,.33,(0,.0,.306),.68),side=(-90,.33,(0,.045,.306),.68),back=(180,.33,(0,.02,.312),.70),q=(-38,.40,(0,.0,.312),.70),close=(-52,.62,(0,-.030,.537),.250),face=(-8,.60,(0,-.03,.565),.20),prof=(-90,.60,(0,-.045,.553),.20),feet=(-35,.30,(0,.0,.055),.30),mac=(-62,.60,(0,-.062,.574),.128)),
 'sit':dict(front=(0,.22,(0,-.02,.145),.40),side=(-90,.22,(0,.030,.145),.52),back=(180,.26,(0,.02,.145),.40),q=(-40,.28,(0,.02,.145),.46),close=(-52,.33,(0,-.120,.235),.215),prof=(-90,.28,(0,-.125,.250),.20),mac=(-62,.32,(0,-.135,.270),.085)),
 'lie':dict(front=(0,.22,(0,-.02,.155),.42),side=(-90,.22,(0,.055,.155),.72),back=(180,.30,(0,.02,.155),.42),q=(-40,.30,(0,.03,.150),.60),close=(-52,.34,(0,-.165,.235),.30),prof=(-90,.29,(0,-.19,.265),.22)),
 'chick':dict(front=(0,.22,(0,0,.205),.46),side=(-90,.22,(0,.0,.205),.46),back=(180,.22,(0,0,.205),.46),q=(-38,.28,(0,0,.205),.46),close=(-50,.40,(0,-.02,.322),.215),prof=(-90,.36,(0,-.03,.345),.18),mac=(-58,.40,(0,-.055,.350),.105),feet=(-35,.20,(0,0,.050),.24))}
def shoot(s,b,v,w,h,out,dist=3.2):
    if v[0]=='@': q=[float(i) for i in v.split('=')[-1][1:].split(',')]; a,z,t,f=q[0],q[1],tuple(q[2:5]),q[5]          # @angle,height,x,y,z,field
    else: a,z,t,f=VIEWS[b][v]
    r=math.radians(a); d=dist*(1 if f>.25 else .6); e=(t[0]+math.sin(r)*d,t[1]-math.cos(r)*d,t[2]+(z-t[2])*1.+(.10 if f>.3 else 0)); f=f*(1 if w<=h else 1.); c=camera(e,t,36*d/f/(1 if w>=h else h/w)); L=lights((0,0,0),.46 if b in('sit','chick') or b[:4] in('p_li','p_ch') else .62,r); cy=cyclo((0,0,0),r,.46 if b in('sit','chick') or b[:4] in('p_li','p_ch') else .62); s.render.resolution_x=w; s.render.resolution_y=h; s.render.filepath=out; s.render.image_settings.file_format='PNG'; bpy.ops.render.render(write_still=True)
    for o in [c,cy]+L: bpy.data.objects.remove(o,do_unlink=True)
if __name__=='__main__':
    A=sys.argv[sys.argv.index('--')+1:]; K=dict(q.split('=') for q in A if '=' in q); W=int(K.get('size',700)); t0=time.time(); by={}
    for q in A:
        if ':' in q: b,v=q.split(':'); by.setdefault(b,[]).append(v)
    for b,vs in by.items():
        s=studio((0,0,0),.62,int(K.get('spp',64))); load(b,'clay' in A)
        for i,v in enumerate(vs): shoot(s,b,v,W,W,ART+'t_%s_%s.png'%(b,v if v[0]!='@' else 'x%d'%i)); print('shot',b,v,'%.1fs'%(time.time()-t0),flush=True)
