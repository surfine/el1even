"""gentoo.py: gentoo penguins measured from photographs (metres, facing -Y, +X is the bird's left).
The body is ONE continuous grid from the tail root to the edge of the bill: side outline, front width and pose are curves along one axis, so head, neck and trunk cannot be pinched off or come loose.
Adults carry no strands at all; their plumage is a relief map of short overlapping feathers (plumage.py).  Only chicks get down."""
import numpy as np, math, sys, time
import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK,args; OUT=WORK+'penguin/'
nz=lambda v:v/(np.linalg.norm(v,axis=-1,keepdims=True)+1e-12)
def ss(a,b,v): t=np.clip((np.asarray(v,float)-a)/(b-a),0,1); return t*t*(3-2*t)
def about(ax,a): ax=nz(np.asarray(ax,float)); K=np.array([[0,-ax[2],ax[1]],[ax[2],0,-ax[0]],[-ax[1],ax[0],0]]); return np.eye(3)+math.sin(a)*K+(1-math.cos(a))*K@K
def soft(r,n,s): g=np.exp(-.5*(np.arange(-n,n+1)/s)**2); g/=g.sum(); return np.convolve(np.pad(r,n,mode='edge'),g,'valid')
class Spl:
    """natural cubic spline, any number of columns"""
    def __init__(s,x,y):
        s.x=x=np.asarray(x,float); s.y=y=np.asarray(y,float); s.one=y.ndim==1; y=y[:,None] if s.one else y; n=len(x); h=np.diff(x); A=np.zeros((n,n)); r=np.zeros((n,y.shape[1])); A[0,0]=A[-1,-1]=1
        for i in range(1,n-1): A[i,i-1]=h[i-1]; A[i,i]=2*(h[i-1]+h[i]); A[i,i+1]=h[i]; r[i]=6*((y[i+1]-y[i])/h[i]-(y[i]-y[i-1])/h[i-1])
        s.m=np.linalg.solve(A,r); s.h=h; s.v=y
    def __call__(s,t,d=0):
        t=np.asarray(t,float); i=np.clip(np.searchsorted(s.x,t)-1,0,len(s.x)-2); h=s.h[i][...,None]; a=(s.x[i+1]-t)[...,None]/h; b=1-a; y0,y1,m0,m1=s.v[i],s.v[i+1],s.m[i],s.m[i+1]
        o=a*y0+b*y1+((a**3-a)*m0+(b**3-b)*m1)*h*h/6 if d==0 else (y1-y0)/h+((3*b*b-1)*m1-(3*a*a-1)*m0)*h/6
        return o[...,0] if s.one else o
def noise3(p,s,seed=0):
    q=p*s+seed*17.13; i=np.floor(q).astype(np.int64); f=q-i; f=f*f*f*(f*(f*6-15)+10); o=0
    for a in(0,1):
        for b in(0,1):
            for c in(0,1): h=(i[...,0]+a)*73856093^(i[...,1]+b)*19349663^(i[...,2]+c)*83492791; h=(h^(h>>13))*1274126177; h=((h^(h>>16))&0xffff)/65535.; o=o+h*(f[...,0] if a else 1-f[...,0])*(f[...,1] if b else 1-f[...,1])*(f[...,2] if c else 1-f[...,2])
    return o*2-1
_Q=[np.linalg.qr(np.random.default_rng(k).normal(size=(3,3)))[0] for k in range(8)]
def fbm(p,s,seed=0,o=4): return sum(noise3(p@_Q[k%8],s*2.03**k,seed+k)*.5**k for k in range(o))/1.9          # every octave turned, so no lattice shows
# ---- measured outlines: every station is a cut through the bird, given by its point on the front, its point on the back (y,z; forward is negative) and its half width.  Paired points cannot cross, however tightly the neck bends
HOOD=[(-.6,112),(0,118),(1,126),(2,127),(3,123),(4,117),(5,111),(6,105),(7,98.5),(8,91.5),(9,84),(9.8,77),(10.5,69.5),(11.0,60),(11.28,49),(11.46,35),(11.56,18),(11.60,0)]                      # station, angle from the breast bone: edge of the white front
HD=[((.0000,-.0580),(-.0643,-.0410),.0318),((.0012,-.0475),(-.0620,-.0125),.0326),((.0045,-.0392),(-.0495,.0178),.0349),((.0096,-.0325),(-.0200,.0263),.0339),((.0168,-.0265),(.0020,.0222),.0270),((.0262,-.0210),(.0200,.0153),.0164),((.0405,-.0148),(.0405,.0080),.0100),((.0580,-.0115),(.0580,.0056),.0078)]        # skull, stations 14-21, in head coordinates (forward, up)
HK=[((.0110,-.0380),(-.0703,-.0273),.0402),((.0120,-.0315),(-.0652,-.0049),.0394),((.0145,-.0262),(-.0534,.0178),.0390),((.0180,-.0232),(-.0315,.0325),.0362),((.0215,-.0216),(-.0090,.0328),.0286),((.0250,-.0203),(.0095,.0252),.0210),((.0300,-.0185),(.0230,.0165),.0147),((.0375,-.0158),(.0355,.0096),.0111),((.0490,-.0132),(.0475,.0070),.0090)]
def sk(E,H,r=0.): c,s=math.cos(r),math.sin(r); q=lambda p:(E[0]-p[0]*c+p[1]*s,E[1]+p[0]*s+p[1]*c); return [(q(f),q(b),w) for f,b,w in H]
E0=(-.029,.5790); E2=(-.178,.277); E3=(-.1055,.2641); E1=(-.030,.3655)
STAND=dict(rows=[((.0879,.0565),(.1050,.0894),.020),((.0600,.0520),(.0929,.1119),.047),((.0110,.0515),(.0863,.1386),.070),((-.0445,.0780),(.0834,.1634),.0870),((-.0808,.1285),(.0825,.1937),.0985),((-.0978,.1893),(.0832,.2312),.1050),((-.1026,.2457),(.0839,.2689),.1062),((-.0992,.3028),(.0834,.3032),.1028),((-.0912,.3500),(.0818,.3385),.0962),((-.0805,.3880),(.0776,.3750),.0862),((-.0680,.4225),(.0718,.4100),.0736),((-.0555,.4530),(.0605,.4430),.0590),((-.0450,.4790),(.0486,.4755),.0448),((-.0358,.5020),(.0398,.5065),.0358)]+sk(E0,HD),
 c=[.50,.56,.62,.615,.585,.56,.53,.51],hood=HOOD,E=E0,eye=.0008,eyeR=.0077,eyeV=.0051,bill=1.,deep=1.,base=.0405,flip=.250,t0=9.35,tail=.128,tdir=(.86,-.50),foot=1.,leg=(.046,.012),lying=False,ck=False)
LIE=dict(rows=[((.2440,.0440),(.2520,.0800),.021),((.2130,.0190),(.2310,.1030),.052),((.1720,.0075),(.2010,.1325),.080),((.1230,.0030),(.1610,.1640),.1000),((.0720,.0014),(.1180,.1895),.1130),((.0210,.0010),(.0750,.2080),.1185),((-.0290,.0020),(.0340,.2185),.1195),((-.0760,.0080),(-.0020,.2240),.1160),((-.1180,.0240),(-.0330,.2270),.1085),((-.1520,.0520),(-.0570,.2305),.0985),((-.1755,.0900),(-.0750,.2350),.0865),((-.1880,.1320),(-.0880,.2405),.0740),((-.1915,.1700),(-.0975,.2465),.0615),((-.1890,.2000),(-.1045,.2530),.0500),((-.1835,.2230),(-.1095,.2605),.0420),((-.1785,.2375),(-.1130,.2690),.0372)]+sk(E2,HD[2:]),
 c=[.50,.48,.46,.45,.45,.45,.45,.46,.48],hood=[(-.6,108),(0,110),(1,112),(2,108),(3,102),(4,97),(5,93),(6,90),(7,87),(8,84),(9,80),(9.8,75),(10.5,68.5),(11.0,60),(11.28,49),(11.46,35),(11.56,18),(11.60,0)],E=E2,eye=.0008,eyeR=.0077,eyeV=.0051,bill=1.,deep=1.,base=.0405,flip=.250,t0=9.0,tail=.128,tdir=(.985,-.10),foot=0,leg=None,lying=True,ck=False)
SIT=dict(rows=[((.1400,.0520),(.1395,.0860),.021),((.1190,.0270),(.1350,.1120),.050),((.0870,.0085),(.1250,.1440),.076),((.0500,.0012),(.1040,.1730),.0925),((.0110,.0008),(.0770,.1965),.1010),((-.0270,.0070),(.0490,.2125),.1035),((-.0610,.0280),(.0250,.2225),.1005),((-.0890,.0580),(.0085,.2297),.0930),((-.1091,.0878),(-.0018,.2354),.0825),((-.1228,.1167),(-.0110,.2411),.0714),((-.1305,.1435),(-.0198,.2472),.0614),((-.1318,.1673),(-.0282,.2538),.0531),((-.1275,.1866),(-.0364,.2607),.0467),((-.1216,.2014),(-.0444,.2676),.0423),((-.1175,.2126),(-.0530,.2742),.0393),((-.1160,.2214),(-.0626,.2802),.0371),((-.1170,.2281),(-.0724,.2850),.0353)]+sk(E3,HD[3:],.14),rot=.14,
 c=[.50,.47,.43,.40,.39,.41,.44,.47],hood=[(-.6,112),(0,118),(1,127),(2,133),(3,136),(4,135),(4.6,131),(5.1,121),(5.6,109),(6.2,98),(6.8,90),(7.6,81),(8.4,73.5),(9.2,65.5),(9.7,58),(10.2,48),(10.7,36),(11.05,24),(11.3,12),(11.38,0)],E=E3,eye=.0008,eyeR=.0077,eyeV=.0051,bill=1.,deep=1.,base=.0405,flip=.242,t0=9.0,tail=.128,tdir=(.995,.04),foot=1.,leg=(.047,.030),thigh=False,press=.006,lying=True,ck=False,
 way=[(-.014,.198),(.004,.178),(.034,.147),(.066,.114),(.098,.081),(.128,.051)],hug=.34,fdir=(.03,.74,-.66),own='plumesit')
CHICK=dict(rows=[((.0576,.0451),(.0738,.0739),.016),((.0345,.0400),(.0701,.0916),.043),((.0000,.0440),(.0709,.1126),.064),((-.0340,.0640),(.0739,.1331),.076),((-.0616,.1032),(.0760,.1540),.0865),((-.0783,.1436),(.0768,.1751),.0905),((-.0834,.1845),(.0762,.1992),.0880),((-.0783,.2196),(.0733,.2245),.0810),((-.0679,.2489),(.0676,.2491),.0715),((-.0575,.2730),(.0604,.2708),.0612),((-.0495,.2925),(.0539,.2903),.0522),((-.0440,.3080),(.0490,.3055),.0458),((-.0412,.3195),(.0449,.3197),.0420)]+sk(E1,HK),
 c=[.50,.56,.62,.60,.57,.55,.52],hood=[(-.6,104),(0,108),(1,112),(2,112),(3,110),(4,107),(5,104),(6,101),(7,98),(8,96),(9,95),(10,95),(11,95),(12,95),(13,95),(14,93),(15,87),(16,77),(17,68),(18,63.5),(19,66),(20,78),(21,91),(22,92)],
 E=E1,eye=.0030,eyeR=.0078,eyeV=.0053,bill=.74,deep=1.10,base=.0365,flip=.195,t0=8.95,tail=.020,tdir=(.86,-.50),foot=.84,leg=(.040,.010),lying=False,ck=True)
TL=.052          # length of the rump that runs into the tail
FORMS={}
class Form:
    def __init__(s,D):
        s.D=D; R=D['rows']; s.K=K=len(R); k=np.arange(K); F=np.array([r[0] for r in R],float); B=np.array([r[1] for r in R],float); c=np.array(list(D['c'])+[.5]*(K-len(D['c'])))[:,None]; s.F0,s.B0=Spl(k,F),Spl(k,B); s.w=Spl(k,[r[2] for r in R]); s.cc=Spl(k,c[:,0]); s.kC=F+c*(B-F); s.ang=np.unwrap(np.arctan2(-(F-B)[:,1],-(F-B)[:,0])); s.len=np.linalg.norm(F-B,axis=1); t=np.linspace(0,K-1,1600); s.t=t; C=s.ctr(t); s.S=np.r_[0,np.cumsum(np.linalg.norm(np.diff(C,axis=0),axis=1))]
    def ctr(s,t): f,b=s.F0(t),s.B0(t); return f+s.cc(t)[...,None]*(b-f)
    def ext(s,t): t=np.clip(t,0,s.K-1); L=np.linalg.norm(s.F0(t)-s.B0(t),axis=-1); c=s.cc(t); return s.w(t),c*L,(1-c)*L
    def dirv(s,t): return nz(s.F0(t)-s.B0(t))                      # towards the front, in the plane of symmetry
    def arc(s,t): return np.interp(t,s.t,s.S)
    def v(s,t): q=s if s.D.get('own') else form('chick' if s.D['ck'] else 'stand'); return (q.arc(t)+TL)/(q.S[-1]+TL)          # lengthwise map coordinate: the same feather lies at the same place in every pose
def form(n):
    if n not in FORMS: FORMS[n]=Form(dict(stand=STAND,lie=LIE,sit=SIT,chick=CHICK)[n])
    return FORMS[n]
class Pose:
    """this bird's cuts: the measured ones, with the neck bent (pitch, yaw, roll) and stretched.  Every cut turns as a stiff ring, so markings and feathers travel with the skin"""
    def __init__(s,F,seed=0,pitch=0.,yaw=0.,roll=0.,neck=0.,wmul=None,fmul=None,bmul=None,xof=None,j=13):
        s.F=F; D=F.D; s.sd=seed; s.ck=D['ck']; s.lying=D['lying']; K=F.K; k=np.arange(K); t=np.linspace(0,K-1,2400); s.tt=t; C=F.ctr(t); V=F.dirv(t); w=ss(j-3.5,j+3.,t)
        if neck: C=C+ss(9.,14.,t)[:,None]*np.array([0,neck])
        d=np.diff(C,axis=0); a=pitch*.5*(w[:-1]+w[1:]); c_,s_=np.cos(a),np.sin(a); C=np.concatenate([C[:1],C[0]+np.cumsum(np.stack([d[:,0]*c_-d[:,1]*s_,d[:,0]*s_+d[:,1]*c_],-1),0)]); a=pitch*w; c_,s_=np.cos(a),np.sin(a); V=np.stack([V[:,0]*c_-V[:,1]*s_,V[:,0]*s_+V[:,1]*c_],-1)          # pitch > 0 looks down
        c=np.stack([0*t if xof is None else np.interp(t,*xof),C[:,0],C[:,1]],-1); V=np.stack([0*t,V[:,0],V[:,1]],-1); L=np.tile([1.,0,0],(len(t),1)); ps=yaw*w; cs,sn=np.cos(ps),np.sin(ps); i=int(np.searchsorted(t,j-1.)); piv=c[i].copy(); r=c-piv; Z=lambda q:np.stack([q[:,0]*cs-q[:,1]*sn,q[:,0]*sn+q[:,1]*cs,q[:,2]],-1); c=piv+Z(r); V,L=Z(V),Z(L); T=np.cross(V,L)
        rl=roll*ss(j-2.,j+3.,t); cr_,sr=np.cos(rl)[:,None],np.sin(rl)[:,None]; hd=nz(np.gradient(c,axis=0)); L,V=L*cr_+V*sr,V*cr_-L*sr; s.c,s.T,s.L,s.V=c,np.cross(V,L),L,V; s.mul=[Spl(k,np.ones(K) if m is None else np.interp(k,*m)) for m in(wmul,fmul,bmul)]; s.head()
    def at(s,t): f=lambda a:np.stack([np.interp(t,s.tt,a[:,i]) for i in range(3)],-1); return f(s.c),nz(f(s.T)),nz(f(s.L)),nz(f(s.V))
    def ext(s,t): w,f,b=s.F.ext(t); q=np.clip(t,0,s.F.K-1); return w*s.mul[0](q),f*s.mul[1](q),b*s.mul[2](q)
    def head(s):
        F=s.F; E=np.array(F.D['E']); t=np.linspace(15,19.5,4001); f,b=F.F0(t),F.B0(t); d=b-f; e=E-f; cr=d[:,0]*e[:,1]-d[:,1]*e[:,0]; te=t[int(np.argmin(np.abs(cr)))]; s.te=te; c,T,L,V=(a[0] for a in s.at(np.array([te]))); v0=F.dirv(np.array([te]))[0]; t0=np.array([-v0[1],v0[0]])*-1; c0=F.ctr(np.array([te]))[0]; t3=np.cross([0,v0[0],v0[1]],[1.,0,0])[1:]; M=lambda q:V*(q@v0)+T*(q@t3); r=F.D.get('rot',0.); s.X=nz(M(np.array([-math.cos(r),math.sin(r)]))); s.U=nz(M(np.array([math.sin(r),math.cos(r)]))); s.Lh=nz(L); s.O=c+M(E-c0)          # the skull is stiff: carry its measured frame along with the cut through the eye
    def hc(s,P): r=P-s.O; return r@s.X,r@s.U,r@s.Lh                                    # world -> forward, up, left
    def hw(s,x,u,a): return s.O+np.asarray(x)[...,None]*s.X+np.asarray(u)[...,None]*s.U+np.asarray(a)[...,None]*s.Lh
def ad(th): return np.degrees(np.abs((th+np.pi)%(2*np.pi)-np.pi))                     # 0 breast, 180 back
def surf(po,T,TH,full=True):
    """the skin.  T station, TH angle (0 breast, +90 the bird's left)"""
    T,TH=np.broadcast_arrays(np.asarray(T,float),np.asarray(TH,float)); c,Tn,L,V=po.at(T); w,f,b=po.ext(T); C,Sn=np.cos(TH),np.sin(TH); ck=po.ck
    n=2.12+((.45 if not po.F.D.get('way') else .16)*ss(8.5,6,T)*ss(0,2,T) if po.lying else 0); d=np.where(C>0,f,b); r=((np.abs(C)/d)**n+(np.abs(Sn)/w)**n)**(-1/n); al=ad(TH)
    if full:
        if not ck: r=r+.0052*np.exp(-((T-9.0)/.95)**2-((al-104)/20)**2)+.0030*np.exp(-((T-7.6)/1.5)**2-((al-112)/22)**2)                                      # shoulder that carries the flipper
        sitting=po.F.D.get('way') is not None; r=r-(.0006 if ck else .0055 if sitting else .0024)*np.exp(-(al/(9. if sitting else 6.))**2)*ss(.8,3,T)*ss(8.8,4.2,T)+(0 if ck else (.0042 if sitting else .0016)*np.exp(-((al-36)/19)**2)*ss(.8,3,T)*ss(7.5,4.5,T)+.0018*np.exp(-((al-38)/20)**2)*ss(6,8,T)*ss(11,9,T))+.0007*np.exp(-((al-150)/16)**2)*ss(5,8,T)*ss(11,9,T)                    # parting low on the belly, shoulder blades
        r=r+((.0003 if sitting else .0010)*np.exp(-((T-16.4)/.8)**2-((al-62)/20)**2) if not ck else .0022*np.exp(-((T-16.6)/1.0)**2-((al-66)/24)**2))                                 # cheeks
    P=c+r[...,None]*(C[...,None]*V+Sn[...,None]*L); D=po.F.D
    if full and D['leg'] and D.get('thigh',True):
        k=D['foot']; lx,ly=D['leg']; rr=np.sqrt((np.abs(P[...,0])-lx)**2+(P[...,1]-ly)**2)/k; g=np.exp(-(rr/.0300)**4); lo=ss(.150*k,.070*k,P[...,2])*ss(8,5,T); fold=np.exp(-(P[...,0]/(.0105*k))**2-((P[...,1]-ly+.004)/.045)**2); P=P+np.stack([0*g,-.002*g*lo,(-.0270*k*g+.0060*k*fold)*lo],-1)     # feathered thighs, a fold between them
    if po.lying: z=P[...,2]-D.get('press',.013)*ss(.13,.02,P[...,2]); e=.0055; P=P.copy(); P[...,2]=.0012+e*np.logaddexp(0,(z-.0012)/e)-e*math.log(2)*np.exp(-np.maximum(z,0)/.012)*.6          # the belly spreads on the ground
    return P
def section_n(P): du=np.gradient(P,axis=0); q=np.concatenate([P[:,-2:-1],P,P[:,1:2]],1); return nz(np.cross(q[:,2:]-q[:,:-2],du))
_sa=np.arange(-180,181.)
SEAM=[[0,22,45,62,76,86,92,98,106,118,134,150,166,180],[.0125,.0112,.0062,-.0008,-.0082,-.0136,-.0150,-.0136,-.0060,.0050,.0098,.0082,.0036,.0015]]
_se=np.interp(np.abs(_sa),*SEAM); _se=np.convolve(np.r_[_se[-25:-1],_se,_se[1:25]],(lambda g:g/g.sum())(np.exp(-.5*(np.arange(-24,25)/6.)**2)),'valid')
def seam(th): return np.interp(ad(th),_sa[180:],_se[180:])            # where the feathers end, metres forward of the ridge line: forward beside the ridge and under the chin, back to a point at the gape
_sm=np.interp(np.abs(_sa),*SEAM); _sm=np.convolve(np.r_[_sm[-73:-1],_sm,_sm[1:73]],(lambda g:g/g.sum())(np.exp(-.5*(np.arange(-72,73)/30.)**2)),'valid')
def seam_soft(th): return np.interp(ad(th),_sa[180:],_sm[180:])
_BR={}
def horn(k,deep):
    """radius of the closed bill round its mouth line, against x and angle"""
    if (k,deep) not in _BR:
        x=np.linspace(-.016,.046,63); f=np.linspace(-np.pi,np.pi,181); R=np.zeros((63,181)); q1,q2=mandible(BU,UPS,400),mandible(BL,LOS,400)
        for i,v in enumerate(x):
            for q in(q1,q2):
                j=min(int(np.searchsorted(q[:,0,0],v)),399); a,u=np.append(q[j,:,2],q[j,0,2]),np.append(q[j,:,1],q[j,0,1])+.0012
                aa=np.interp(np.linspace(0,len(a)-1,1400),np.arange(len(a)),a); uu=np.interp(np.linspace(0,len(u)-1,1400),np.arange(len(u)),u); ph=np.arctan2(aa,uu); r=np.hypot(aa,uu); m=np.round((ph+np.pi)/(2*np.pi)*180).astype(int); np.maximum.at(R[i],m,r)
            z=R[i]==0; R[i][z]=np.interp(f[z],f[~z],R[i][~z],period=2*np.pi); R[i][0]=R[i][-1]=max(R[i][0],R[i][-1])
        _BR[k,deep]=(x*k,f,R)
    x,f,R=_BR[k,deep]
    def at(X,PH): i=np.clip((X-x[0])/(x[1]-x[0]),0,61.999); j=np.clip((PH+np.pi)/(2*np.pi)*180,0,179.999); a,b=i.astype(int),j.astype(int); u,v=i-a,j-b; return ((R[a,b]*(1-u)+R[a+1,b]*u)*(1-v)+(R[a,b+1]*(1-u)+R[a+1,b+1]*u)*v)*deep
    return at
def body(po,ns=(170,250),nt=360):
    """the plumage as one grid.  -> points, station, angle, map coordinates"""
    F=po.F; D=F.D; K=F.K; base=20.; tm=base-2.4; n1=int(ns[1]*.68); t=np.r_[np.linspace(0,12.,ns[0],endpoint=False),np.linspace(12.,tm,n1,endpoint=False),np.linspace(tm,21,ns[1]-n1)]; th=np.linspace(0,2*np.pi,nt+1); TT,TH=np.meshgrid(t,th,indexing='ij')
    se=seam(TH)*D['bill']; s1=F.arc(tm); s2=F.arc(base)+se; q=np.clip((TT-tm)/(21-tm),0,1); S=np.where(TT>tm,s1+q*(s2-s1),F.arc(TT)); T=np.interp(S,F.S,F.t); P=surf(po,T,TH); c=po.at(T)[0]; O=nz(P-c)
    g=np.stack([F.arc(T),np.cos(TH)*.09,np.sin(TH)*.09],-1); P=P+(.0009*fbm(g*[.45,1,1],26,3+po.sd,3)*ss(.5,3,T)*ss(12.5,8.5,T)+.0002*fbm(g*[.5,1,1],90,9+po.sd,2)*ss(.5,3,T)*ss(15,12,T))[...,None]*O          # plumage never lies perfectly even
    x,u,a=po.hc(P); dd=np.clip(s2-S,0,1); ds_=np.clip(F.arc(base)+seam_soft(TH)*D['bill']-S,0,1); w=(1-(1-ss(.0062,.0002,dd))*(1-.86*ss(.0300,.0010,ds_)))*(TT>tm); m=w>0; Y=x-D['base']; ph=np.arctan2(a,u+.0012*D['deep']); R0=np.hypot(a,u+.0012*D['deep']); Rb=horn(D['bill'],D['deep'])(Y,ph)+(.00018+.0010*ss(.0,.0045,dd) if not po.ck else .00006+.0004*ss(.0,.0045,dd)); R1=R0+(Rb-R0)*w; Pn=po.hw(x,R1*np.cos(ph)-.0012*D['deep'],R1*np.sin(ph)); P=np.where(m[...,None],Pn,P)          # towards the bill the plumage closes onto the horn all round
    E=eyes(po); d=0
    for e in E: r=np.linalg.norm(P-e['P'],axis=-1); up=((P-e['P'])@po.U); d=d-.0016*np.exp(-(r/.0078)**2)+.0011*np.exp(-((r-.0112)/.0036)**2)*ss(-.003,.006,up)
    P=P+np.asarray(d)[...,None]*O
    Tn=po.at(T)[1]; ed=P[-1]; inn=nz(c[-1]-ed); P=np.concatenate([P,(ed+inn*.0004+Tn[-1]*.00025)[None],(ed+inn*.0016-Tn[-1]*.0012)[None]]); ex=lambda a:np.concatenate([a,a[-1:],a[-1:]]); T,TH,S=ex(T),ex(TH),ex(S)          # the last edge turns in: feathers end in a thin lip on the horn
    c0,T0,L0_,V0_=(a[0] for a in po.at(np.array([0.]))); D0=nz(np.array([0,D['tdir'][0],D['tdir'][1]])); U0=np.cross(D0,[1.,0,0]); U0=U0*np.sign(U0[2]); q0=P[0]-c0; X0,Z0=q0[:,0],q0@U0; cap=[]; Lc=TL if not po.ck else .016          # flattens to the width of the tail
    for u in np.linspace(1,0,15)[:-1]:
        h=(1-u**1.6)**.72; wd=1-.30*u if u<.8 else (1-.24)*np.sqrt(max(1-((u-.8)/.2)**2,.0)); mid=c0+D0*(Lc*u); ring=mid+np.outer(X0*wd,[1.,0,0])+np.outer(Z0*max(h,.02),U0); w_=ss(0,.35,u); cap.append((P[0]-T0*0+(mid-c0)+0)*(1-w_)+ring*w_ if u<.35 else ring)
    P=np.concatenate([np.array(cap),P]); n0=len(cap); T=np.concatenate([np.full((n0,nt+1),0.),T]); TH=np.concatenate([np.repeat(TH[:1],n0,0),TH]); S=np.concatenate([np.zeros((n0,nt+1)),S]); P[:,-1]=P[:,0]; V=F.v(T); V[:n0]=V[n0][None]*(1-np.linspace(1,0,15)[:-1])[:,None]; return dict(P=P,N=section_n(P),T=T,TH=TH,V=V,eyes=E,n0=n0)
def eyes(po):
    D=po.F.D; o=[]
    for sg in(1,-1): a=np.radians(np.linspace(50,130,641)); P=surf(po,np.full(641,po.te),a*sg); i=int(np.argmin(np.abs((P-po.O)@po.U-D['eye']))); p=P[i]; q=surf(po,np.array([po.te-.12,po.te+.12]),a[i]*sg); n=nz(np.cross(q[1]-q[0],P[min(i+6,640)]-P[max(i-6,0)])); n=n*np.sign(n@(p-po.O)); o.append(dict(P=p,n=n,s=sg))
    return o
def pline(P,L):
    q=P.reshape(-1,3).astype(np.float32); d=np.full(len(q),9.,np.float32); L=L.astype(np.float32); a,b=L[:-1],L[1:]; ab=b-a; l2=(ab*ab).sum(1)+1e-12
    for i in range(0,len(q),20000): w=q[i:i+20000,None]-a[None]; t=np.clip((w*ab).sum(-1)/l2,0,1); d[i:i+20000]=np.sqrt(((w-t[...,None]*ab)**2).sum(-1).min(1))
    return d.reshape(P.shape[:-1])
def marks(po,B,band=1.):
    """signed distances in metres, positive is white: edge of the white front, edge of the white band over the head; and the chance of a white fleck"""
    D=po.F.D; h=np.array(D['hood'],float); T,TH,P=B['T'],B['TH'],B['P']; al=ad(TH); hs=Spl(np.arange(len(h)),h)(np.linspace(0,len(h)-1,420)); lim=np.interp(T,hs[:,0],hs[:,1],right=None if po.ck else -1.); wb=np.full(T.shape,9.)
    for sg in(1,-1): wb=np.minimum(wb,pline(P,surf(po,np.clip(hs[:,0],0,21),np.radians(hs[:,1])*sg)))
    wb=wb*np.where(al<lim,1,-1); x,u,a=po.hc(P); a=np.abs(a)
    if po.ck: return wb,np.full(T.shape,-1.),np.zeros(T.shape)
    ps=np.degrees(np.arctan2(a,u+.0035)); R=np.hypot(a,u+.0035); xf=Spl([0,20,40,55,68,80,92],[-.0122,-.0096,-.0046,-.0002,.0028,.0044,.0048])(np.clip(ps,0,92)); xr=Spl([0,20,40,55,68,80,92],[-.0172,-.0204,-.0232,-.0216,-.0156,-.0080,-.0054])(np.clip(ps,0,92)); m=(xf+xr)/2; k=(xf-xr)/2*band; low=np.interp(x,[-.022,-.0165,-.010,-.0055,0,.0045],[80,82,84,82,75,71])
    hb=np.minimum(np.minimum((m+k)-x,x-(m-k)),np.radians(low-ps)*R); on=(T>14.2)&(u>-.012); hb=np.where(on,hb,-1.); bh=np.clip((m-k)-x,0,1); fk=(.26*np.exp(-bh/.0019)+.075*np.exp(-bh/.011))*(ps<88)*(T>13.2)*(hb<0)*(x<m); return wb,hb,fk
# ---- bill, in head coordinates (forward from the feather line on the ridge, up, sideways) ------------------------------------------
BU=dict(x=[-.016,-.004,.008,.020,.031,.040,.0465,.0505,.0530],top=[.0098,.0090,.0083,.0073,.0059,.0040,.0018,-.0008,-.0038],bot=[-.0006,-.0008,-.0010,-.0013,-.0018,-.0026,-.0036,-.0046,-.0052],w=[.0146,.0112,.0088,.0071,.0055,.0040,.0027,.0016,.0005])
BL=dict(x=[-.016,-.004,.008,.020,.031,.039,.0445,.0470],top=[-.0012,-.0014,-.0016,-.0019,-.0024,-.0031,-.0038,-.0043],bot=[-.0112,-.0104,-.0093,-.0082,-.0071,-.0062,-.0055,-.0049],w=[.0140,.0106,.0083,.0067,.0052,.0038,.0022,.0006])
UPS=[(0,1.),(.20,.975),(.42,.86),(.62,.68),(.80,.46),(.94,.22),(1.,.06),(.965,-.03),(.80,.02),(.45,.10),(0,.12)]            # half cross-section of the upper half: across, up
LOS=[(0,.90),(.45,.92),(.80,.98),(.93,1.02),(.97,.90),(.95,.66),(.84,.36),(.64,.13),(.38,.02),(0,0)]
def mandible(M,shape,n=130,m=36,k=1.):
    u=np.linspace(0,1,n); x=M['x'][0]+(M['x'][-1]-M['x'][0])*(1-(1-u)**1.5); tp,bt,w=(Spl(M['x'],M[q])(x) for q in('top','bot','w')); w=np.maximum(w,.0003); h=np.array(shape); l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(h,axis=0),axis=1))]; c=Spl(l,h)(np.linspace(0,l[-1],m)); c=np.concatenate([c,(c*[-1,1])[-2:0:-1]]); A=c[None,:,0]*w[:,None]; U=bt[:,None]+(tp-bt)[:,None]*c[None,:,1]; return np.stack([np.repeat(x[:,None],len(c),1),U,A],-1)*k
# ---- flippers --------------------------------------------------------------------------------------------------------------------------
FLE=[(0,.0150),(.10,.0205),(.22,.0275),(.32,.0318),(.42,.0322),(.55,.0298),(.70,.0238),(.85,.0150),(1,.0030)]; FTE=[(0,-.0200),(.10,-.0240),(.22,-.0285),(.32,-.0312),(.42,-.0328),(.55,-.0338),(.70,-.0330),(.85,-.0290),(1,-.0215)]; FTH=[(0,.0085),(.15,.0072),(.35,.0052),(.6,.0036),(.8,.0025),(1,.0014)]
def way(po,D,tt,ang,th,sg):
    """stations and angles of the points of the skin that lie on a line drawn in the side view"""
    if not D.get('way'): return tt,ang,th
    W=np.array(D['way']); l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(W,axis=0),axis=1))]; W=Spl(l,W)(np.linspace(0,l[-1],500)); G,A=np.meshgrid(np.linspace(.2,12,240),np.radians(np.linspace(48,150,180)),indexing='ij'); Q=surf(po,G,A)[...,1:]; i=[int(np.argmin(((Q-q)**2).sum(-1))) for q in W[::20]]+[int(np.argmin(((Q-W[-1])**2).sum(-1)))]; k=np.r_[np.arange(0,500,20),499]; f=lambda a:soft(np.interp(np.arange(500),k,a.ravel()[i]),40,16.)
    t=f(G); a=f(np.degrees(A)); t=np.minimum.accumulate(t-np.arange(500)*1e-6); return t,a,np.radians(a)*sg
def flipper(po,sg,lift=0.,swing=0.,na=190,nb=80,t0=None,a0=101.,gap=.0016):
    """the root is part of the shoulder: its cross-sections follow the skin and rise out of it; from there it becomes a stiff blade that hangs free from the widest point.  lift: raised sideways, swing: forward (+) or back (-)"""
    D=po.F.D; L=D['flip']; k=L/.250; t0=t0 or D['t0']; tt=np.linspace(t0,2.4,500); ang=np.interp(tt,[2.4,6,t0],[a0+(9 if not po.lying else -3),a0+(6 if not po.lying else -2),a0]); th=np.radians(ang)*sg; tt,ang,th=way(po,D,tt,ang,th,sg); p=surf(po,tt,th); c=po.at(tt)[0]; tg=nz(np.gradient(p,axis=0)); q=surf(po,tt,th+.02*sg)-p; ds=np.linalg.norm(q,axis=1)/.02; n=nz(np.cross(tg,q)); n=n*np.sign((n*(p-c)).sum(1,keepdims=True)); l0=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; out=np.array([sg,0,0.]); iw=max(int(np.argmax(p@out)),60) if not po.lying else int(np.searchsorted(l0,L*D.get('hug',.86))); u=np.linspace(0,1,iw+1); g=np.interp(u,[0,.30,.65,1],[-.0010,.0022,.0046,.0052])*k+gap*u; Q=p[:iw+1]+n[:iw+1]*g[:,None]; dr=nz(Q[-1]-Q[-12]); dn=nz(np.array([.10*sg,.06,-1.]) if not po.lying else np.array(D.get('fdir',(-.10,1.,-.22)))*[sg,1,1]); ln=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Q,axis=0),axis=1))]; ex=max(L*1.02-ln[-1],0); m=np.linspace(0,1,80)[1:]; n1=n[:iw+1]
    if ex>0: st=nz(dr*(1-ss(0,.6,m))[:,None]+dn*ss(0,.6,m)[:,None]); Q=np.concatenate([Q,Q[-1]+np.cumsum(st*ex/79,0)]); n1=np.concatenate([n1,np.repeat(n1[-1:],79,0)])
    ln=np.r_[0,np.cumsum(np.linalg.norm(np.diff(Q,axis=0),axis=1))]; ch0=np.cross(nz(np.gradient(Q,axis=0)),n1); ch0=ch0*np.sign(ch0[len(Q)//2]@(np.array([0,-1.,0]) if not po.lying else np.array([0,-.75,-.66] if D.get('way') else [0,-.2,-1.]))); a=1-(1-np.linspace(0,1,na))**1.25; C=Spl(np.linspace(0,1,9),np.stack([np.interp(np.linspace(0,1,9)*L,ln,Q[:,i]) for i in range(3)],-1))(a); nn=np.stack([soft(np.interp(a*L,ln,n1[:,i]),18,8.) for i in range(3)],-1); T=nz(np.gradient(C,axis=0)); nn=nz(nn-T*(nn*T).sum(1,keepdims=True)); ch=np.cross(T,nn); ch=ch*np.sign(ch[na//2]@(np.array([0,-1.,0]) if not po.lying else np.array([0,-.75,-.66] if D.get('way') else [0,-.2,-1.])))          # leading edge forward (down when lying)
    tip=np.sqrt(np.clip(1-np.clip((a-.82)/.18,0,1)**3.2,0,1)); le=Spl(*zip(*FLE))(a)*k; te=Spl(*zip(*FTE))(a)*k; mid=(le+te)/2; hf=np.maximum((le-te)/2*np.maximum(tip,.015),.0002); tk=Spl(*zip(*FTH))(a)*k*np.maximum(tip**.5,.10); b=np.linspace(0,2*np.pi,nb+1); X,Y=np.cos(b),np.sin(b); prof=np.sign(Y)*np.abs(Y)**.9*(.60+.40*np.clip(X+.55,-1,1))*(1-.30*np.clip(-X,0,1)); cam=.0040*k*np.sin(np.pi*np.clip(a*1.1,0,1))[:,None]*(1-X[None]**2); w_=mid[:,None]+hf[:,None]*X[None]; hgt=tk[:,None]*prof[None]+cam*.4; P=C[:,None]+ch[:,None]*w_[...,None]+nn[:,None]*hgt[...,None]
    ta=np.interp(a*L,l0,tt); tb=np.radians(np.interp(ta,tt[::-1],ang[::-1])); q0=surf(po,ta,tb*sg); PT=(surf(po,ta+.05,tb*sg)-q0)/.05; PA=(surf(po,ta,(tb+.02)*sg)-q0)/.02; g11,g12,g22=(PT*PT).sum(1),(PT*PA).sum(1),(PA*PA).sum(1); chs=np.stack([soft(np.interp(a*L,ln,ch0[:,i]),18,8.) for i in range(3)],-1); h1,h2=(chs*PT).sum(1),(chs*PA).sum(1); de=g11*g22-g12**2; kT,kA=(h1*g22-h2*g12)/de,(h2*g11-h1*g12)/de; S=lambda dT,dA:surf(po,np.clip(ta[:,None]+kT[:,None]*w_+dT,.05,14),(tb[:,None]+kA[:,None]*w_+dA)*sg); p0=S(0,0); nb_=nz(np.cross(S(.05,0)-p0,S(0,.02)-p0)); nb_=nb_*np.sign((nb_*(p0-po.at(ta)[0][:,None])).sum(-1,keepdims=True)); rise=np.interp(np.clip(a[:,None]-.115*np.abs(X[None])**2.2,0,1),*(([0,.12,.30,.46,1],[-1.5,-1.05,-.18,.50,.75]) if D.get('way') else ([0,.07,.20,.36,1],[-1.45,-1.0,-.12,.62,.85])))*tk[:,None]+gap*ss(.2,.5,a)[:,None]; Pc=p0+nb_*(hgt+rise)[...,None]; Pc=Pc+nz(p[-1]-p[-40])[None,None]*np.maximum(a*L-l0[-1],0)[:,None,None]; hug=ss(.16,.46,a) if not po.lying else ss(.45,.95,a)*.55; P=Pc+(P-Pc)*hug[:,None,None]
    if lift or swing:
        J=C[0]-nn[0]*.004
        for i in range(na): e=ss(.02,.22,a[i]); R=about([0,1.,0],-sg*lift*e)@about([1.,0,0],swing*e); P[i]=J+(P[i]-J)@R.T; nn[i]=R@nn[i]
    P[:,-1]=P[:,0]; N=section_n(P); f=np.sign(np.sum(N[na//2,nb//4]*nn[na//2])); aa=np.repeat(a[:,None],nb+1,1); dt=(X[None]+1)*hf[:,None]; dl=(1-X[None])*hf[:,None]; wid=.0040*k*ss(.06,.26,aa)*ss(1.,.86,aa); trail=wid-dt; inn=np.minimum(np.minimum(dl-.0070*k,(.88-aa)*L),1.); wb=np.where(Y[None]>=0,trail,np.maximum(inn,trail)); wb=np.where(aa<.05,-1.,wb); return dict(P=P,N=N*f,wb=wb,a=aa,uv=np.stack([w_+np.where(Y[None]<0,.2,0),aa*L],-1),rev=f<0)
# ---- feet: one solid, made once (left foot, facing -Y, ankle over the origin) --------------------------------------------------------
def foot_solid(h=.0008):
    import sdf; from sdf import smin,smax,cap,ell,ss as S,un,mn,mx,ab,mesh
    J=[[(-.004,.000,.0150),(-.0150,-.0230,.0100),(-.0235,-.0425,.0078),(-.0300,-.0580,.0066)],[(0,-.002,.0155),(-.0010,-.0300,.0108),(-.0014,-.0560,.0082),(-.0010,-.0790,.0068)],[(.004,.000,.0150),(.0160,-.0255,.0102),(.0270,-.0470,.0080),(.0355,-.0650,.0066)]]; R=[.0086,.0066,.0061,.0052]
    def fn(x,y,z):
        t=[]; cl_=[]
        for q in J:
            f=None
            for i in range(3): g=cap(x,y,z,q[i],q[i+1],R[i]*.93,R[i+1]*.93); f=g if f is None else smin(f,g,.0016)
            for i in(1,2): f=smin(f,ell(x,y,z,np.array(q[i])+[0,0,.0002],(R[i]*1.10,R[i]*1.05,R[i]*1.06)),.0025)          # knuckles
            f=smin(f,ell(x,y,z,np.array(q[3])+[0,0,-.0018],(R[3]*1.02,R[3]*1.25,.0040)),.0025); t.append(f); d=nz(np.array(q[3])-np.array(q[2])); d[2]=0; a=np.array(q[3])+d*.0025+[0,0,.0014]; b=a+d*.0070+[0,0,.0006]; e=a+d*.0145+[0,0,-.0046]; cl_.append(smin(cap(x,y,z,a,b,.0036,.0026),cap(x,y,z,b,e,.0026,.0005),.002))
        f=un(.0045,*t); w=None
        for p,q in((J[0],J[1]),(J[1],J[2])):
            P0,P1,P2=np.array(p[0]),np.array(p[3]),np.array(q[3]); ex=lambda A,B:((x-A[0])*(B[1]-A[1])-(y-A[1])*(B[0]-A[0]))/math.hypot(B[0]-A[0],B[1]-A[1]); hb=np.array([0,.004]); m=(P1+P2)/2; e1,e2,e3=ex(hb,P1),ex(P1,P2),ex(P2,hb); sg=-np.sign(((m[0]*.6-hb[0])*(P1[1]-hb[1])-(m[1]*.6-hb[1])*(P1[0]-hb[0]))/1.); L=np.hypot(*(P2-P1)[:2]); al=((x-P1[0])*(P2[0]-P1[0])+(y-P1[1])*(P2[1]-P1[1]))/L; sag=.0062*np.clip(4*al/L*(1-al/L),0,1); edge=sg*e2+sag; g=smax(smax(sg*e1,sg*e3,.002),edge,.002); zt=.0040+.0048*S(-.075,-.005,y)+.0007*np.sin(al*520.)*S(0,-.02,edge); v=smax(g,ab(z-zt)-.00085,.0012); w=v if w is None else mn(w,v)
        f=smin(f,w,.0032); f=smin(f,ell(x,y,z,(0,-.001,.0125),(.0135,.0160,.0110)),.006); f=smin(f,cap(x,y,z,(0,.007,.020),(0,.012,.088),.0112,.0135),.008); f=smin(f,cap(x,y,z,(-.0070,.0060,.0150),(-.0150,.0030,.0090),.0044,.0033),.004); h_=cap(x,y,z,(-.0150,.0030,.0092),(-.0205,.0000,.0058),.0021,.0005); f=smax(f,.0006-z,.0012); return {'foot':f,'claw':mn(un(0,*cl_),h_)}
    M=mesh(fn,(-.045,-.105,-.002),(.052,.032,.070),h,{'foot':.35,'claw':.3,'':.3},(.003,.008,.018),.003); o={}
    for k,(P,n,T,ao,lap) in M.items():
        ta=np.zeros(len(P)); dm=np.full(len(P),9.); L0=0
        for q in J:
            q=np.array(q); c=0
            for i in range(3): e=q[i+1]-q[i]; l=np.linalg.norm(e); u=np.clip((P-q[i])@e/l/l,0,1); d=np.linalg.norm(P-(q[i]+u[:,None]*e),axis=1); m=d<dm; dm[m]=d[m]; ta[m]=(c+u*l)[m]; c+=l
        o[k]=(P,n,T,ao,ta,ss(.0085,.0115,dm)*(P[:,2]<.02))
    return o
_FT=None
def feet(po,turn=(.16,.16),step=(0,0),lift=(0,0),seed=0):
    global _FT; import os; f=OUT+'_foot.npz'
    if _FT is None:
        if not os.path.exists(f): o=foot_solid(); np.savez(f,**{k+'|%d'%i:a for k,v in o.items() for i,a in enumerate(v)})
        z=np.load(f); _FT={k:[z[k+'|%d'%i] for i in range(6)] for k in('foot','claw')}
    D=po.F.D; k=D['foot']; lx,ly=D['leg']; o=[]
    for i,sg in enumerate((1,-1)):
        for nm in('foot','claw'):
            P,n,T,ao,ta,wb=_FT[nm]; m=np.array([sg,1,1.]); Q=P*m*k*(1 if not D['ck'] else np.array([1.12,1,1.08])); a=turn[i]*sg; c,s_=math.cos(a),math.sin(a); R=np.array([[c,-s_,0],[s_,c,0],[0,0,1]]); Q=Q@R.T+[lx*sg,ly+step[i],lift[i]]; N_=(n*m)@R.T; o.append(dict(name='%s%d'%(nm,i),mat=nm,P=Q,N=N_,F=T if sg>0 else T[:,::-1],att=dict(ao=ao,toe=ta,web=wb,lz=P[:,2])))
    return o
def tail(po,rng,n=16,fan=.24):
    D=po.F.D; L=D['tail']-.040; c0,T0,L0,V0=(a[0] for a in po.at(np.array([0.]))); d0=nz(np.array([0,D['tdir'][0],D['tdir'][1]])); sd=np.array([1.,0,0]); up=np.cross(d0,sd); up=up*np.sign(up[2]); o=[]; rows=18; V=[];F=[];A=[];nv=0
    fan=.29; lay=[(L*1.16,n,fan*.8,.0098,-.0062),(L*1.36,n+2,fan,.0102,-.0030),(L*1.28,n,fan*.92,.0100,.0002),(L*.98,n-1,fan*1.0,.0096,.0058)] if not D['ck'] else [(.030,9,.30,.006,0.)]          # tail feathers, then shorter coverts that carry the plumage into them
    for l0,m,fa,wd,hi in lay:
        for q in range(m):
            u=q/(m-1)*2-1; an=u*fa+rng.normal()*.022; el=-.05*abs(u)+rng.normal()*.026-hi*4.; d=nz(d0*math.cos(an)*math.cos(el)+sd*math.sin(an)+up*math.sin(el)); l=l0*(1-.24*u*u)*rng.uniform(.90,1.04); e=nz(np.cross(up,d)); nn=np.cross(d,e); nn=nn*np.sign(nn@up); o0=c0+sd*u*.0135+d0*.006+up*(hi*.55-.0055*u*u+rng.normal()*.0007-.0006*((q%2)*2-1)); w=wd*.5*rng.uniform(.88,1.08); t=np.linspace(0,1,rows); ww=w*np.minimum(ss(-.4,.25,t),1)*np.sqrt(np.clip(1-ss(.45,1.03,t)**1.2,0,1)); cv=l*(.030*t*t+.0*t); mid=o0+d*(l*t)[:,None]+nn*cv[:,None]*(-1 if po.lying else 1); wob=e*(rng.normal()*.0012*np.sin(t*5+rng.uniform(0,6)))[:,None]; mid=mid+wob; ro=rng.normal()*.30+u*.35; e,nn=e*math.cos(ro)-nn*math.sin(ro),nn*math.cos(ro)+e*math.sin(ro); cr_=np.stack([mid-e*ww[:,None]-nn*(ww*.34)[:,None],mid-e*(ww*.5)[:,None]-nn*(ww*.09)[:,None],mid+nn*.0005,mid+e*(ww*.5)[:,None]-nn*(ww*.09)[:,None],mid+e*ww[:,None]-nn*(ww*.34)[:,None]],1); V.append(cr_.reshape(-1,3)); j=(np.arange(rows-1)[:,None]*5+np.arange(4)[None]).ravel()+nv; F.append(np.stack([j,j+1,j+6,j+5],1)); A.append(np.stack([np.repeat(t,5),np.tile([-1,-.5,0,.5,1],rows),np.full(rows*5,rng.random())],1)); nv+=rows*5
    V=np.concatenate(V); V[:,2]=np.maximum(V[:,2],.0030+.0*V[:,2]); A=np.concatenate(A); return [dict(name='tail',mat='quill',P=V,F=np.concatenate(F),att=dict(qt=A[:,0],qw=A[:,1],qr=A[:,2]))]
def coverts(po,B,wb,rng):
    """longer feathers over the rump and the root of the tail.  Every one follows the skin under it, its root below the skin and its tip over the next row, so the small feathers of the back run into the quills without an edge"""
    D=po.F.D; d0=nz(np.array([0,D['tdir'][0],D['tdir'][1]])); n0=B['n0']; nt=B['P'].shape[1]-1; k1=int(np.searchsorted(B['T'][n0:-2,0],3.2))+n0; S=np.linspace(-.075,.085,161); Q=np.zeros((161,nt,3)); M=np.zeros((161,nt)); kc=3          # rows below kc: the closing end of the cap, not used
    for j in range(nt):
        p=B['P'][kc:k1,j][::-1]; w=wb[kc:k1,j][::-1]; l=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]; l=l-l[k1-1-n0]; over=np.maximum(S-l[-1],0)[:,None]; Q[:,j]=np.stack([np.interp(S,l,p[:,i]) for i in range(3)],-1)+nz(nz(p[-1]-p[-4])*.52+d0*.48)*np.minimum(over,.018)+d0*np.maximum(over-.018,0); M[:,j]=np.interp(S,l,w)
    for i in range(3): Q[...,i]=np.apply_along_axis(lambda a:soft(a,9,3.),0,Q[...,i])
    q=np.concatenate([Q[:,-1:],Q,Q[:,:1]],1); N=nz(np.cross(q[:,2:]-q[:,:-2],np.gradient(Q,axis=0))); c=Q.mean(1,keepdims=True); N=N*np.sign((N*(Q-c)).sum(-1,keepdims=True)); G=np.concatenate([Q,N,M[...,None]],-1); G=np.concatenate([G,G[:,:1]],1)
    def at(s_,a): i=np.clip((s_+.075)/.001,0,159.999); j=np.mod(a,2*np.pi)/(2*np.pi)*nt; i0,j0=i.astype(int),np.minimum(j.astype(int),nt-1); u,v=(i-i0)[...,None],(j-j0)[...,None]; return (G[i0,j0]*(1-u)+G[i0+1,j0]*u)*(1-v)+(G[i0,j0+1]*(1-u)+G[i0+1,j0+1]*u)*v
    V=[];F=[];A=[];nv=0; rows=10; t=np.linspace(0,1,rows); row=0; s=-.056
    while s<.041:
        l=np.interp(s,[-.056,-.02,.01,.041],[.0125,.0190,.0290,.0360]); w0=np.interp(s,[-.056,-.02,.01,.041],[.0040,.0054,.0068,.0072]); up=np.interp(s,[-.056,-.02,.02],[.00025,.0007,.0012]); a=np.linspace(np.radians(78),np.radians(282),400); g=at(np.full(400,s),a)[:,:3]; cum=np.r_[0,np.cumsum(np.linalg.norm(np.diff(g,axis=0),axis=1))]; n=max(int(cum[-1]/(w0*.66)),7)
        for i in rng.permutation(n):
            a0=np.interp((i+.5*(row%2)+.25+rng.normal()*.10)/n*cum[-1],cum,a); s0=s+rng.normal()*.0009; ln=l*rng.uniform(.88,1.12); q=at(s0+ln*t,a0+rng.normal()*.03*t); mid,nn,wv=q[:,:3],nz(q[:,3:6]),q[:,6]; d=nz(np.gradient(mid,axis=0)); e=nz(np.cross(nn,d)); lf=-.0007+(.0007+up*rng.uniform(.8,1.25))*t**.75; ww=w0*.5*rng.uniform(.9,1.1)*np.minimum(ss(-.25,.30,t),1)*np.sqrt(np.clip(1-ss(.42,1.03,t)**1.3,0,1)); mid=mid+nn*lf[:,None]; X=np.array([-1,-.5,0,.5,1]); V.append((mid[:,None]+e[:,None]*(ww[:,None]*X)[...,None]-nn[:,None]*(ww[:,None]*.20*X*X)[...,None]).reshape(-1,3)); j=(np.arange(rows-1)[:,None]*5+np.arange(4)[None]).ravel()+nv; F.append(np.stack([j,j+1,j+6,j+5],1)); A.append(np.stack([np.repeat(t,5),np.tile(X,rows),np.full(rows*5,rng.random()),np.full(rows*5,wv[3]+rng.normal()*.0008)],1)); nv+=rows*5
        s+=l*.27; row+=1
    A=np.concatenate(A); return [dict(name='coverts',mat='covert',P=np.concatenate(V),F=np.concatenate(F),att=dict(qt=A[:,0],qw=A[:,1],qr=A[:,2],wb=A[:,3]))]
def grid_part(name,mat,P,uv=None,att=None,rev=False,wrap=True):
    """a closed strip of quads; the last column repeats the first one and only exists in the map coordinates"""
    a,b=P.shape[:2]; i,j=np.meshgrid(np.arange(a-1),np.arange(b-1),indexing='ij'); i,j=i.ravel(),j.ravel(); m=b-1 if wrap else b; ix=lambda i,j:i*m+(j%m if wrap else j); F=np.stack([ix(i,j),ix(i,j+1),ix(i+1,j+1),ix(i+1,j)],1); g=lambda q:np.stack([q[i,j],q[i,j+1],q[i+1,j+1],q[i+1,j]],1); U=None if uv is None else g(uv)
    if rev: F=F[:,::-1]; U=None if U is None else U[:,::-1]
    return dict(name=name,mat=mat,P=P[:,:m].reshape(-1,3),F=F,uv=U,att={k:v[:,:m].ravel() for k,v in (att or {}).items()})
def eye_parts(po,B):
    D=po.F.D; R,V=D['eyeR'],D['eyeV']; o=[]
    for e in B['eyes']:
        n=e['n']; a=nz(np.cross(n,po.U)); b=np.cross(n,a); sink=.0013; dep=math.sqrt(R*R-V*V); c=e['P']-n*(dep+sink); u=np.linspace(0,1.25,40); v=np.linspace(0,2*np.pi,65); q=n*np.cos(u)[:,None,None]+(a[None,None]*1.05*np.cos(v)[None,:,None]+b[None,None]*.93*np.sin(v)[None,:,None])*np.sin(u)[:,None,None]; o.append(grid_part('eye','eye',c+q*R,att=dict(er=np.repeat((np.sin(u)*R/V)[:,None],65,1)),rev=True)); o[-1]['ctr']=c
        t=np.linspace(0,2*np.pi,21); r1=.00036*(R/.008)*(1 if not po.ck else .62); rr=V+.00002; w=np.linspace(0,2*np.pi,97); fl=1+.22*np.sin(w*2+.6)+.10*np.sin(w*5+2)+(0 if not po.ck else .16*np.sin(w*11+.7)+.10*np.sin(w*17+1.9)); ring=e['P']+n*(-sink*.45+.0002); cr_=a[None]*1.05*np.cos(w)[:,None]+b[None]*.93*np.sin(w)[:,None]; P=ring+cr_[:,None]*(rr+r1*np.cos(t)[None]*fl[:,None])[...,None]+n*(r1*.62*np.sin(t)[None]*fl[:,None])[...,None]; o.append(grid_part('lid','lid',P,att=dict(lt=np.repeat(np.cos(t)[None],97,0))))
    return o
def bill_parts(po,gape=0.):
    D=po.F.D; k=D['bill']; o=[]
    for nm,M,sh in(('upper',BU,UPS),('lower',BL,LOS)):
        q=mandible(M,sh,k=1.); x,u,a=q[...,0].copy(),q[...,1].copy(),q[...,2].copy(); X=x.copy()
        if nm=='upper': g=np.exp(-((u-np.interp(x,[-.016,.004,.020,.034],[.0052,.0050,.0036,.0016]))/.00065)**2)*ss(-.004,.004,x)*ss(.036,.026,x); a=a-np.sign(a)*.00042*g; or_=np.interp(x,[-.016,-.008,.004,.018,.030,.037,.0415],[.0008,.0030,.0040,.0036,.0022,.0002,-.0024])-u; or_=np.minimum(or_,(.0400-x)*.6)
        else: g=np.exp(-((u-np.interp(x,[-.016,.004,.020,.034],[-.0074,-.0062,-.0052,-.0046]))/.0006)**2)*ss(-.004,.004,x)*ss(.032,.022,x); a=a-np.sign(a)*.00030*g; or_=(.0300+.9*(u+.0035)-x)*.6; hw=np.interp(x,BL['x'],BL['w']); or_=np.minimum(or_,(np.abs(a)/hw-.56)*hw*.8)
        x=x*k; a=a*k*D['deep']; u=u*D['deep']
        if gape and nm=='lower': c,s_=math.cos(gape),math.sin(gape); px,pu=-.020*k,-.002; x,u=px+(x-px)*c+(u-pu)*s_,pu-(x-px)*s_+(u-pu)*c
        W=po.hw(x+D['base'],u,a); W[-1]=W[-1].mean(0); W=np.concatenate([W,W[:,:1]],1); e=lambda r:np.concatenate([r,r[:,:1]],1); N=section_n(W); cc=W.mean(1,keepdims=True); rev=((N*(W-cc)).sum(-1)[20:60].mean()>0); o.append(grid_part(nm,'bill',W,uv=np.stack([e(X),e(u*1.)],-1),att=dict(ora=e(or_),bx=e(X),bu=e(q[...,1])),rev=not rev))
    return o
def raster(B,ch,W=1024,H=2048):
    """marking fields on the plumage map (rows run from tail to bill)"""
    V=B['V']; v=(np.arange(H)+.5)/H; nt=V.shape[1]-1; o=np.zeros((H,nt+1,len(ch)),np.float32)
    for j in range(nt+1):
        x=np.maximum.accumulate(V[:-2,j]+np.arange(V.shape[0]-2)*1e-9)
        for c,q in enumerate(ch): o[:,j,c]=np.interp(v,x,q[:-2,j])
    u=(np.arange(W)+.5)/W*nt; i=np.floor(u).astype(int); f=(u-i)[None,:,None].astype(np.float32); return o[:,i]*(1-f)+o[:,i+1]*f
def down(po,B,parts,n,rng,k=1.):
    """the chick's down: short tufts, stored in the same frame as the skin.  -> points (n,5,3), colour at root and tip"""
    D=po.F.D; O=[]; m=12; per=n//m
    def tufts(P,Nn,FW,W,cnt,fn):
        a,b=P.shape[:2]; p00,p01,p10,p11=P[:-1,:-1],P[:-1,1:],P[1:,:-1],P[1:,1:]; ar=(np.linalg.norm(np.cross(p01-p00,p10-p00),axis=-1)*W[:-1,:-1]).ravel(); i=rng.choice(len(ar),cnt,p=ar/ar.sum()); r,c=np.unravel_index(i,(a-1,b-1)); u,v=rng.random(cnt)[:,None],rng.random(cnt)[:,None]; L=lambda q:(q[r,c]*(1-u)+q[r,c+1]*u)*(1-v)+(q[r+1,c]*(1-u)+q[r+1,c+1]*u)*v; pt,nn,fw=L(P),nz(L(Nn)),L(FW); fw=nz(fw-nn*(fw*nn).sum(1,keepdims=True)); fn(pt,nn,fw,r,c,u[:,0],v[:,0],L)
    c,Tn,_,_=po.at(B['T']); P=B['P']; N_=B['N']; sg=np.sign((N_*(P-c)).sum(-1)[40:-40].mean()); N_=N_*sg; hx,hu,ha=po.hc(P); hd=np.sqrt(hx**2+hu**2+ha**2); seamd=np.zeros(P.shape[:2]); seamd[:]=np.linalg.norm(P-P[-3][None],axis=-1); eye=np.min([np.linalg.norm(P-e['P'],axis=-1) for e in B['eyes']],0); ln=np.interp(hd,[.03,.055,.09,.14],[.0062,.0070,.0092,.0118])*k; ln=ln*ss(.0,.022,seamd)**.8+.0016; ahead=np.max([(P-e['P'])@po.X*(np.linalg.norm(P-e['P'],axis=-1)<.012) for e in B['eyes']],0); ln=np.where(eye<.026,np.minimum(ln,.0014+.26*np.maximum(eye-.0056,0)),ln)*(1-.45*ss(.001,.004,ahead)*ss(.0085,.0060,eye)); ln=ln*(1-.35*ss(.05,.03,P[...,2])); W=ss(.0050,.0055,eye)*(1+3.2*ss(.026,.007,eye))*(1+1.6*ss(.085,.05,hd))*(1+2.5*ss(.02,.004,seamd)); W[-3:]=0; W[P[...,2]<.030]=0
    wb=B['wb']; back=-Tn
    hf=hu
    def tone(pt,w,h,al,fl):
        """root and tip colour: near black cap, white face and front, grey back with pale tips, a grey shade across the lower neck"""
        t=len(pt); r=rng.random(t)[:,None]; q=ss(-.0045,.0045,w+.0045*noise3(pt,95,71)+rng.normal(size=t)*.0012)[:,None]; cap=(ss(.098,.066,h)*(1-fl))[:,None]; pat=(.5+.5*fbm(pt,17,31,3))[:,None]; mixc=lambda f,a,b:a*(1-f)+b*f; C=lambda *v:np.array(v)[None]
        dr=mixc(cap,mixc(pat,C(.052,.051,.053),C(.090,.088,.090)),C(.026,.023,.0215)); dt=mixc(cap,mixc(pat,C(.140,.138,.141),C(.270,.265,.267)),C(.082,.072,.065)); nk=(np.exp(-((h-.112)/.020)**2)*(1-fl))[:,None]*.30; wr=mixc(nk,C(.86,.845,.81),C(.40,.39,.395)); wt=mixc(nk,C(.95,.945,.93),C(.60,.595,.60)); v=(.86+.24*r); return np.clip(mixc(q,dr,wr)*v,0,1).astype(np.float32),np.clip(mixc(q,dt,wt)*v,0,1).astype(np.float32)
    def body_(pt,nn,fw,r,c_,u,v,L):
        q=L(np.stack([ln,wb,hd,seamd],-1)); emit(pt,nn,fw,q[:,0],q[:,1],q[:,2],np.interp(q[:,2],[.03,.10],[.70,1.05]),.0017,0.)
    def emit(pt,nn,fw,l,w,h,lift,rad,fl):
        t=len(pt); nf=np.stack([noise3(pt,50,60+j)+.35*noise3(pt,170,80+j) for j in range(3)],-1); fw=nz(fw+.30*nf-nn*((fw+.30*nf)*nn).sum(1,keepdims=True)); sd=np.cross(nn,fw); tw=rng.normal(size=(t,1))*.20; fw2=nz(fw+sd*tw); lf=(lift*rng.uniform(.65,1.45,t))[:,None]; cl=rng.uniform(.80,1.15,t); tip=nz(fw2+nn*lf)*(l*cl)[:,None]
        for j in range(m):
            a=rng.random(t)*6.283; rr=np.sqrt(rng.random(t))*np.minimum(rad,l*.42); o=(fw*np.cos(a)[:,None]+sd*np.sin(a)[:,None])*rr[:,None]; root=pt+o-nn*.0004; ll=rng.uniform(.50,1.12,t)[:,None]*(.55 if j<m*.38 else 1.); g=nz(fw2+nn*lf*1.25+o/(l[:,None]+1e-6)*1.1+rng.normal(size=(t,3))*.34)*l[:,None]*ll; end=pt+tip*ll+o*.85; bend=rng.normal(size=(t,3))*l[:,None]*.10; S=[]
            for s_ in(0,.28,.55,.80,1.): e=root+g*s_; S.append(e+(end-e)*(s_**1.6*.42)+bend*math.sin(s_*5.5)*(s_>0)+fw*l[:,None]*.14*s_*s_)
            cr_,ct=tone(root,w,h,None,fl); O.append((np.stack(S,1).astype(np.float32),cr_,ct))
    nf=int(per*.16); tufts(P,N_,back,W,per-2*nf,body_)
    def lip_(pt,nn,fw,r,c_,u,v,L): q=L(np.stack([wb,hd],-1)); emit(pt,nn,fw,np.full(len(pt),.00135),q[:,0],q[:,1],np.full(len(pt),.75),.0005,0.)
    Wl=(seamd<.0016)*1.*(W>0); tufts(P,N_,Tn,Wl,420,lip_)          # a few barbs reach over the edge of the horn
    for q in [p for p in parts if p['name'].startswith('flip')]:
        G=q['grid']; Nn=q['gn']; fw=np.gradient(G,axis=0); wbf=q['gwb']; aa=q['ga']; Wf=ss(.02,.16,aa)*ss(1.,.985,aa)+.02
        def fl_(pt,nn,fw_,r,c_,u,v,L,wbf=wbf,aa=aa): z=L(np.stack([wbf,aa],-1)); emit(pt,nn,fw_,np.interp(z[:,1],[0,.25,1],[.0075,.0040,.0028]),z[:,0],np.full(len(pt),.3),np.full(len(pt),.34),.0011,1.)
        tufts(G,Nn,fw,Wf,nf,fl_)
    S=np.concatenate([o[0] for o in O]); S[...,2]=np.maximum(S[...,2],.0012); return S,np.concatenate([o[1] for o in O]),np.concatenate([o[2] for o in O])
def make(name,fm='stand',seed=0,yaw=0.,pitch=0.,roll=0.,neck=0.,fl=((0,0),(0,0)),gape=0.,turn=(.16,.16),step=(0,0),lift=(0,0),dirt=.22,band=1.,save=True,strands=1300000,**kw):
    F=form(fm); po=Pose(F,seed,pitch,yaw,roll,neck,**kw); rng=np.random.default_rng(500+seed); B=body(po); wb,hb,fk=marks(po,B,band); ring=np.full(wb.shape,-1.)
    for e in B['eyes']: q=B['P']-e['P']; V=F.D['eyeV']; r=np.sqrt((q@po.X/1.05)**2+(q@po.U/.93)**2+(q@po.Lh*.6)**2); an=np.arctan2(q@po.U,q@po.X); hw_=.00026+.00020*np.cos(an-3.9)+.00020*noise3(np.stack([np.cos(an),np.sin(an),0*an+e['s']],-1),2.6,5+seed); ring=np.maximum(ring,hw_-np.abs(r-(V+.0008))) if not po.ck else ring
    P=B['P']; low=np.clip((.20-P[...,2])/.17,0,1) if not po.lying else np.clip((.10-P[...,2])/.09,0,1); parts=[grid_part('body','plume',P,uv=np.stack([B['TH']/(2*np.pi),B['V']],-1),att=dict(st=B['T'],wb=wb,hb=hb,sd=np.linalg.norm(P-P[-3][None],axis=-1)),rev=True)]; mk=raster(B,[wb,hb,fk,ring]); O=[]
    for i,sg in enumerate((1,-1)): f=flipper(po,sg,*fl[i]); parts.append(grid_part('flip%d'%i,'flip',f['P'],uv=f['uv'],att=dict(wb=f['wb'],fa=f['a']),rev=f['rev'])); parts[-1].update(grid=f['P'],gn=f['N'],gwb=f['wb'],ga=f['a'])
    parts+=eye_parts(po,B)+bill_parts(po,gape)+(tail(po,rng)+coverts(po,B,wb,rng) if not po.ck else [])+(feet(po,turn,step,lift) if F.D['foot'] else [])
    if save:
        z={'plume':np.array(F.D.get('own','plume')),'mk':mk.astype(np.float32),'dirt':np.float32(dirt),'names':np.array([q['name'] for q in parts]),'mats':np.array([q['mat'] for q in parts])}
        for i,q in enumerate(parts):
            z['%d|P'%i]=q['P'].astype(np.float32); z['%d|F'%i]=q['F'].astype(np.int32)
            if q.get('uv') is not None: z['%d|uv'%i]=q['uv'].astype(np.float32)
            for k,v in q['att'].items(): z['%d|a|%s'%(i,k)]=v.astype(np.float32)
        if po.ck: B['wb']=wb; S,c0,c1=down(po,B,parts,strands,rng); z.update(S=S,Sc=c0,St=c1,Sk=np.float32(math.sqrt(1300000/strands)))
        np.savez(OUT+name+'.npz',**z)
    return po,B,parts
LIST={'stand':dict(fm='stand',seed=1),'sit':dict(fm='sit',seed=2,turn=(.10,.10),fl=((.05,.0),(.02,.0))),'chick':dict(fm='chick',seed=3)}
if __name__=='__main__':
    t0=time.time(); w=args() or list(LIST)
    for n in w: po,B,parts=make(n,**LIST[n]); print(n,len(parts),'parts',sum(len(q['F']) for q in parts),'faces','%.1fs'%(time.time()-t0),flush=True)
