"""score.py: the music of the film, written on its timetable (cues.json).

The tune has eleven notes: A A D E F#, B A F#, E D E (or F# E D when it comes home).  It starts when the presenter
turns to us, gets a phrase here and there between the words, is told in D minor while Rosetta translates, is played in
full on the top of the canyon and once more on the last card.  Piano, harp, glockenspiel, kalimba, marimba and vibraphone
are VCSL recordings (CC0); guitar, bass, strings, pads and drums are computed."""
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from place import OUT,LEN,CUES,COUNTER
import numpy as np, soundfile as sf, itertools
from scipy.signal import butter,sosfilt,fftconvolve
from mgaudio.samples import inst,hit
from mgaudio import pluck,drums,fx,master,synth,chip,sfx
SR=48000; A=CUES; N=int((LEN+4)*SR); R=np.random.default_rng(11)
stems={}; ev=[]; PV={}; G=1.; DIR=OUT+'stems/'
class Small(dict):
    def __setitem__(s,k,v): super().__setitem__(k,np.asarray(v,'f4'))
cache=Small()
if __name__=='__main__': os.makedirs(DIR,exist_ok=True); [os.remove(DIR+f) for f in os.listdir(DIR) if f.endswith('.npy')]
flt=lambda x,f,k,o=2:sosfilt(butter(o,f,k,fs=SR,output='sos'),x,axis=-1)
hz=lambda m:440*2**((m-69)/12)
def put(s,t,x,g=1,pan=0,h=.003):
    x=np.asarray(x.data if hasattr(x,'data') and not isinstance(x,np.ndarray) else x,float)
    if x.ndim==1: x=np.stack([x,x])
    if x.shape[0]!=2: x=x.T
    if s not in stems: stems[s]=np.lib.format.open_memmap(DIR+s+'.npy',mode='w+',dtype='f4',shape=(2,N))                             # on the disk, not in memory
    b=stems[s]; i=int(max(0,t+np.clip(R.normal(),-2,2)*h)*SR); x=x[:,:max(0,N-i)]; b[:,i:i+x.shape[1]]+=(x*g*G*np.array([[min(1,1-pan)],[min(1,1+pan)]])).astype('f4')
def log(s,m,t,d): ev.append((s,int(m),round(t,3),round(t+d,3)))
def note(name,m,d,v,rel=.3):
    k=(name,m,round(d,2),round(v,1))
    if k not in cache:
        x=np.asarray(inst(name).play(m,dur=d,vel=v,release=rel).data,float); a=int(.12*SR); cache[k]=x/np.sqrt((x[:,:a]**2).mean()+1e-12)*.1
    return cache[k]
def piano(m,t,d,g=1,s='piano',v=.7): log(s,m,t,d); put(s,t,note('piano',m,d,v),g*(1+R.normal()*.04),(m-68)*.007)
def bell(m,t,g=1,d=1.6): log('glock',m,t,.4); put('glock',t,note('glock',m,d,.6,.8),g,.16)
def harp(m,t,g=1,d=2.): log('harp',m,t,.4); put('harp',t,note('harp',m,d,.6,.7),g*(1+R.normal()*.05),-.2+(m-76)*.014)
def vib(m,t,d,g=1): log('vib',m,t,d); put('vib',t,note('vibraphone',m,d,.6,.9),g,-.14)
def kal(m,t,g=1,d=.9): log('kalimba',m,t,.35); put('kalimba',t,note('kalimba',m,d,.7,.4),g*(1+R.normal()*.07),.12+(m-76)*.01)
def mar(m,t,g=1,d=.45): log('marimba',m,t,.2); put('marimba',t,note('marimba',m,d,.7,.3),g*(1+R.normal()*.07),-.18)
def bass(m,t,d,g=1,v=.7):
    log('bass',m,t,d); k=('b',m,round(d,2),round(v,1))
    if k not in cache:
        y=np.asarray(pluck.ks(m,d+.08,v,decay=1.4,bright=.32,pos=.24,exc='finger',exc_lp=2200,body=[(95,2,.5),(190,2.5,.4),(420,2,.15)],release=.08,seed=m*7+1)); y=np.atleast_2d(y); y=y.mean(0) if y.shape[0]<=2 else y.mean(1); cache[k]=y/np.sqrt((y[:int(.25*SR)]**2).mean()+1e-9)*.1
    put('bass',t,cache[k],g*v/.7,0,.002)
def gtr(m,t,d,g=1,v=.55,pan=.2):
    log('guitar',m,t,min(d,.4)); k=('g',m,round(d,2),round(v,1))
    if k not in cache: x=np.asarray(pluck.guitar(m,d,v,'nylon',seed=m*3+2).data,float); x=np.stack([x,x]) if x.ndim==1 else(x if x.shape[0]==2 else x.T); cache[k]=x/np.sqrt((x[:,:int(.12*SR)]**2).mean()+1e-12)*.1
    put('guitar',t,cache[k],g*(1+R.normal()*.06),pan)
def chop(ms,t,g=1,d=.24): [gtr(m,t+i*.009,d,g*.8) for i,m in enumerate(ms)]
def snap(t,g=1): put('snap',t,drums.snap(1).data,g*(1+R.normal()*.07),-.1)
def shake(t,g=1): put('shaker',t,drums.shaker(.6,.07).data,g*(1+R.normal()*.1),.28)
def wood(t,g=1,p=.8,pan=-.05): put('wood',t,hit('woodblock',vel=p).data,g,pan)
def tom(t,g=1,p='mid',tune=0.): put('tom',t,drums.tom(p,.7,'acoustic',tune).data,g*(1+R.normal()*.06),{'low':-.12,'mid':.05,'high':.18}.get(p,0))
def kick(t,g=1): put('kick',t,drums.kick('soft',.8).data,g)
def hat(t,g=1): put('hat',t,drums.hat('closed',.6).data,g*(1+R.normal()*.1),.2)
def clap(t,g=1): put('snap',t,drums.clap('tight',.7).data,g*.5,.05)
def cym(t,g=1): put('cym',t,hit('crash',vel=.55).data[...,:int(5*SR)] if hit('crash',vel=.55).data.shape[0]==2 else hit('crash',vel=.55).data[:int(5*SR)],g,.1)
def rev(t,d,g=1):
    x=sfx.reverse_cymbal(d); put('cym',t-x.sync,x.data,g,0,0)
def strings(ms,t,d,a=.5,r=.6,g=1,s='strings'):
    n=int((d+r)*SR); T=np.arange(n)/SR; e=np.sin(np.clip(T/a,0,1)*np.pi/2)**2*np.cos(np.clip((T-d)/r,0,1)*np.pi/2)**2
    for m in ms:
        log(s,m,t+a*.4,d-a*.4); f=hz(m); y=np.zeros((2,n))
        for c in range(10):
            w=2*np.pi*f*2**((c-4.5)*2.2/1200)*(T+.0022*np.sin(2*np.pi*(4.6+.19*c)*T+c*1.7)/27); q=0
            for h in range(1,14):
                if f*h>9000: break
                q=q+np.sin(h*w+c*h*1.3)/h/(1+(f*h/2300)**2)
            y[c%2]+=q
        put(s,t,y*e/10,g,0,0)
def pad(ms,t,d,g=1,kind='glass',a=.8,r=1.2):
    for m in ms: log('pad',m,t+.2,d-.2)
    x=synth.pad([int(m) for m in ms],d,.7,kind,attack=a,release=r); put('pad',t,x.data,g,0,0)
def sbass(m,t,d,g=1): log('sbass',m,t,d); put('sbass',t,synth.bass(int(m),d,.8,'analog').data,g*(1+R.normal()*.04),0,.001)
def plk(m,t,d,g=1,cut=6000,pan=0.): log('arp',m,t,.12); put('arp',t,synth.pluck(int(m),d,.7,'soft').lpf(cut).data,g*(1+R.normal()*.06),pan,.001)
def tube(m,t,d,g=1): log('chip',m,t,d); put('chip',t,chip.pulse(int(m),d,duty=.25,vel=.7,env='decay').lpf(3600).data,g,-.1,0)
def fxs(x,t,g=1,pan=0.):
    x2=x.data; put('fx',t-getattr(x,'sync',0.),x2,g,pan,0)
# chords: bass note, tones in order of weight -------------------------------------------------------------------------------
CH={'D':(50,[2,6,9]),'D9':(50,[2,6,9,4]),'G':(43,[7,11,2,6]),'G9':(43,[7,11,2,9]),'Em7':(52,[4,7,11,2]),'A7s':(45,[9,2,4,7]),'A7':(45,[9,1,4,7]),'Bm7':(47,[11,2,6,9]),'F#m7':(42,[6,9,1,4]),'D/F#':(42,[2,6,9]),
    'Dm9':(50,[2,5,9,0,4]),'Dm':(50,[2,5,9]),'Bb':(46,[10,2,5,9]),'C':(48,[0,4,7]),'C6':(48,[0,4,7,9]),'C/E':(40,[0,4,7]),'F':(41,[5,9,0]),'F9':(41,[5,9,0,7]),'F/A':(45,[5,9,0]),'Gm':(43,[7,10,2,5]),'G/D':(50,[7,11,2,4])}
UP=dict(G=[11,2,6],Bb=[2,5,9]); STR=dict(UP,A7s=[9,2,4],Dm9=[2,5,9],C=[0,7,2])                                 # above the bass: no root next to its major seventh; strings leave the colour to others
def vo(who,ch,lo,hi,n=3):
    """the voicing that moves least from the last one"""
    T=(STR if who=='str' else UP).get(ch,CH[ch][1]); P=[m for m in range(lo,hi+1) if m%12 in T]; pv=PV.get(who); mid=(lo+hi)/2; best=None
    for c in itertools.combinations(P,n):
        pc=[m%12 for m in c]
        if len(set(pc))<n or (n>1 and T[1] not in pc) or any(b-a<2 for a,b in zip(c,c[1:])): continue
        k=(sum(abs(a-b) for a,b in zip(c,pv)) if pv and len(pv)==n else 0)+.25*abs(sum(c)/n-mid)+sum(.8*T.index(p) for p in pc)*.5
        if best is None or k<best[0]: best=(k,c)
    PV[who]=best[1]; return list(best[1])
def ladder(ch,lo,hi): return [m for m in range(lo,hi+1) if m%12 in UP.get(ch,CH[ch][1])]
class Sec:
    """a stretch of music: beat -> second of the film"""
    def __init__(s,t0,beats,t1): s.t0,s.q,s.n=t0,(t1-t0)/beats,beats
    def __call__(s,b): return s.t0+b*s.q
def groove(S,b,ch,beats,parts,g=1.,nx=None):
    """B bass  C guitar off the beat  S snap  H shaker  h light shaker  M marimba riff  K kick  A kalimba eighths  P piano eighths  V strings  G guitar eighths"""
    lo,T=CH[ch]; q=S.q; fifth=lo+7 if lo+7<=52 else lo-5; v=vo('comp',ch,57,71); hi=ladder(ch,67,86)
    if 'V' in parts: strings(vo('str',ch,66,79,2),S(b),beats*q,.28,.4,g)
    if 'B' in parts:
        for i in range(0,beats,4):
            bass(lo,S(b+i),q*1.6,g);
            if beats-i>2: bass(fifth,S(b+i+2),q*1.4,g*.85)
            if nx is not None and i+4>=beats and beats-i>=4: bass(CH[nx][0]+(2 if CH[nx][0]<fifth else -2),S(b+beats-.5),q*.42,g*.6)
    for i in range(beats):
        if 'C' in parts and i%2: chop(v,S(b+i),g*(1 if i%4==1 else .88))
        if 'C' in parts and i%4==3: chop(v[1:],S(b+i+.5),g*.5,.14)
        if 'S' in parts and i%2: snap(S(b+i),g)
        if 'K' in parts and i%2==0: kick(S(b+i),g*(1 if i%4==0 else .85))
        if 'K' in parts and i%4==2: kick(S(b+i+.5),g*.5)
        if 'H' in parts: shake(S(b+i),g*(.62 if i%2 else .42)); shake(S(b+i+.5),g*.34)
        if 'h' in parts: shake(S(b+i+.5),g*.34)
    if 'M' in parts:
        for i in range(0,beats,4):
            for o,k in (((0,0),(1.5,1),(2,2),(3,1),(3.5,0)) if (i//4)%2==0 else ((.5,1),(1.5,2),(2.5,1),(3,0),(3.5,2))):
                if i+o<beats: mar(hi[k+1],S(b+i+o),g*(.9 if o%1==0 else .72))
    if 'A' in parts:
        for i in range(beats*2): kal(hi[[0,2,1,2,3,2,1,2][i%8]],S(b+i/2),g*(.9 if i%4==0 else .62))
    if 'G' in parts:
        w=ladder(ch,57,76)
        for i in range(beats*2): gtr(w[[0,2,1,3,2,4,3,1][i%8]%len(w)],S(b+i/2),.5,g*(.8 if i%4==0 else .55))
    if 'P' in parts:
        w=ladder(ch,50,69)
        for i in range(beats*2): piano(w[[0,2,3,4,5,4,3,2][i%8]%len(w)],S(b+i/2),q*1.2,g*(.7 if i%8==0 else .48),v=.5)
M1=[(69,0,.5),(69,.5,.5),(74,1,1),(76,2,1),(78,3,1)]; M2=[(83,0,1.5),(81,1.5,.5),(78,2,2)]; M3=[(76,0,1),(74,1,1),(76,2,2)]; M3c=[(78,0,1),(76,1,1),(74,2,2)]
def tune(S,b,ph,g=1.,by='p',k=0,oct_=0.):
    """p piano  g glockenspiel an octave up  v vibraphone  k kalimba  h harp  m marimba  s strings"""
    for m,o,d in ph:
        m+=k; t=S(b+o); L=d*S.q
        if 'p' in by: piano(m,t,L*.98+.1,g,'tune',.8); (piano(m+12,t,L*.9,g*oct_,'tune',.6) if oct_ else None)
        if 'g' in by: bell(m+12,t,g*.55)
        if 'v' in by: vib(m if m<80 else m-12,t,L+.3,g*.7)
        if 'k' in by: kal(m if m>=72 else m+12,t,g*.9,1.2)
        if 'h' in by: harp(m if m>=69 else m+12,t,g*.6)
        if 'm' in by: mar(m,t,g*.8,.6)
        if 's' in by: strings([m],t,L*.96,.07,.18,g*.9)
def sweep(ms,t0,t1,g=.6,a=.5):
    for i,m in enumerate(ms): harp(m,t0+(t1-t0)*i/len(ms),g*(a+(1-a)*i/len(ms)))
# ---------------------------------------------------------------------------------------------------------------------------
# 1  the presenter turns round: the first five notes, then the words
P=Sec(.10,4,A['intro']+.10); tune(P,0,M1,1.,'pkg'); bass(50,P(1),P.q*2.6,.9); chop([66,69,74],P(2),.6); chop([66,69,74],P(3),.5); strings([62,66],P(1),P.q*3,.6,.4,.7); harp(74,P(1),.5); harp(78,P(1)+.05,.45); harp(81,P(1)+.1,.4)
I=Sec(A['intro']+.10,21,A['clock']-.55); G=.9; tune(I,0,M2,.7,'kv')
for b,c,p in((0,'G','Bh'),(4,'D/F#','ABCh'),(8,'Em7','ABCH'),(12,'Bm7','ABCH'),(16,'G','ABCH')): groove(I,b,c,4 if b<16 else 3,p,1.)
strings(vo('str','A7s',64,79,3),I(19),1.5,.2,1.2,1.1); bass(45,I(19),1.4,1.); sweep(ladder('A7s',69,88),I(19),I(20.4),.45); rev(A['clock'],1.4,.30)
# 2  black: the machine gets its power, one tick for each second of the counter, and the desktop comes on the next chord
C=A['clock']; G=1.; D0=A['desk']; Z=C-COUNTER; U=D0-Z      # Z the zero of the counter, U the seconds until the desktop
tom(Z,.75,'low',-5); bass(35,Z,1.0,.62); kal(78,Z+.02,.42); vib(66,Z,1.4,.5)
for s in range(1,int(U)+1):
    c=['Bm7','G','A7s','A7s'][min(s-1,3)]; wood(Z+s,.55+.12*s,.6); piano(CH[c][0] if CH[c][0]>45 else CH[c][0]+12,Z+s,.9,.55+.12*s,v=.5); bass(CH[c][0],Z+s,.7,.50+.14*s)
q=U/16
for i in range(2,16): c=['Bm7','Bm7','G','A7s'][i//4]; h=ladder(c,67,91); kal(h[[0,1,2,3,2,3,4,3][i%8]+i//6],Z+i*q,.36+.034*i)
for i in range(12): h=ladder('A7s',69,90); harp(h[min(i*len(h)//12,len(h)-1)],D0-1.26+i*.105,.26+.042*i)
for t,d,c,g in((0,U*.36,'Bm7',.45),(U*.34,U*.36,'G',.7),(U*.68,U*.32,'A7s',1.05)): strings(vo('str',c,62,79,3),Z+t,d-.03,.35 if t<U*.6 else .25,.12 if t>U*.6 else .3,g)
for i in range(6): shake(D0-1.26+i*.21,.26+.07*i); shake(D0-1.155+i*.21,.16+.05*i)
rev(D0,1.8,.5)
# 3  the desktop
G=1.12; [piano(m,D0+i*.007,3.6,g,v=.8) for i,(m,g) in enumerate(((38,.9),(50,.8),(57,.7),(62,.7),(66,.75),(69,.75),(76,.6)))]; bass(38,D0,2.2,1.05); strings([62,66,69,74,76],D0,3.6,.05,2.2,1.15); cym(D0,.55); [bell(m,D0+.04*i,.5) for i,m in enumerate((86,93))]; [(piano(m,D0+.26+t,1.7,1.25,'tune',.85),bell(m+12,D0+.26+t,.75),harp(m+12 if m<74 else m,D0+.26+t,.7)) for m,t in zip((69,69,74,76,78),(0,.14,.28,.56,.84))]    # the first five notes of the tune, as a start-up sound
S=Sec(D0,26,D0+14.6); G=1.
for b,c,n in((3,'D9',3),(6,'D9',4),(10,'G',4),(14,'Bm7',4),(18,'Em7',4),(22,'A7s',4)):
    h=ladder(c,69,88)
    for i in range(n): kal(h[[0,2,3,1][i%4]],S(b+i),.6); (kal(h[2],S(b+i+.5),.35) if i%2 else None)
    if b>3: strings(vo('str',c,62,76,2),S(b),n*S.q,.5,.6,.55); bass(CH[c][0],S(b),S.q*2.4,.62)
w=D0+7.72; [harp(m,w+i*.055,.62) for i,m in enumerate((78,81,86))]; bell(90,w+.17,.6)
# 4  a confession: on tiptoe, and then nothing
K=A['confess']; G=1.
for t,m in((.02,50),(.60,45),(1.18,46),(1.76,45)): log('pizz',m,K+t,.2); put('pizz',K+t,pluck.pizz(m,.5,.8,seed=m).data,1.,-.1); put('pizz',K+t,pluck.pizz(m+12,.5,.6,seed=m+1).data,.45,.15)
wood(K+5.32,.8,.7); put('pizz',K+5.33,pluck.pizz(38,.6,.9,seed=5).data,1.1); put('pizz',K+5.33,pluck.pizz(50,.6,.9,seed=6).data,.8)
# 5  what it is
E=A['eleven']; pad([62,66,69,76],E+.1,4.9,.75,'glass',1.2,1.); pad([59,62,66,69],E+5.0,3.7,.8,'glass',.6,.8); strings([62,66],E+5.0,3.4,1.8,.5,.7)
for t,m in((2.4,74),(3.44,78),(4.31,81)): vib(m-12,E+t,1.5,.8); harp(m,E+t,.6); kal(m,E+t,.5)
bell(81,E+8.36,.9); bell(81,E+8.36+.279,.9); kal(81,E+8.36,.6); kal(81,E+8.36+.279,.6)
S=Sec(E,26,E+14.5); groove(S,16,'D',4,'BCh',.95,'G'); groove(S,20,'G',4,'BCSH',1.,'A7s'); groove(S,24,'A7s',2,'BCSH',1.)
# 6  documents
W=A['writer']; S=Sec(W,16,W+8.95)
for b,c,n in((0,'D','G'),(4,'G','Bm7'),(8,'Bm7','A7s'),(12,'A7s','D/F#')): groove(S,b,c,4,'BCSHM' if b else 'BCSHMV',1.,n)
sweep([69,74,76,79,81],S(15),S(15.9),.4); X=A['sheet?']; S=Sec(X,28,A['layers'])
for b,c,p,n in((0,'D/F#','BCh','G'),(4,'G','BCSHM','Em7'),(8,'Em7','BCSHM','A7s'),(12,'A7s','BCSHV','Bm7'),(16,'Bm7','BCSHM','G'),(20,'G','BCh','A7s'),(24,'A7s','BAV',None)): groove(S,b,c,4,p,1.,n)
[(piano(m,S(b),d*S.q,.95,'tune',.8),vib(m-12,S(b),d*S.q,.6)) for m,b,d in((83,13,1),(81,14,.5),(78,14.5,1),(76,15.5,.9))]
# 7  the layers: every label that lights up adds an instrument
Y=A['layers']; h=ladder('G',71,88); pad([55,62,66],Y,7.4,.6,'air',.5,.7)
for i in range(33): t=.6+i*.2; harp(h[[0,2,1,3,2,4,3,1][i%8]],Y+t,.16+.007*i,.9)
fxs(sfx.whoosh(1.1,'air',level=-30),Y+.95,.8); bass(43,Y+1.5,1.5,1.); piano(55,Y+1.5,2.6,.8,v=.6); piano(62,Y+1.5,2.6,.7,v=.6); bell(83,Y+1.5,.45)
bass(50,Y+3.1,.75,.8); chop([59,62,66],Y+3.1,.9,.9); vib(66,Y+3.1,1.6,.7); bell(86,Y+3.1,.5); strings([66,69],Y+3.9,3.4,.12,.5,.8); bass(43,Y+3.9,.75,.9); bell(90,Y+3.9,.55)
strings([74,78],Y+4.7,2.6,.1,.5,.8); bass(38,Y+4.7,2.2,1.); bell(93,Y+4.7,.8); [piano(m,Y+4.7+i*.012,2.8,.75) for i,m in enumerate((62,66,69,74))]; sweep([74,78,81,83,86,88],Y+4.7,Y+5.0,.8); cym(Y+4.7,.22)
# 8  photos: warm, the piano leads
H=A['photos?']; S=Sec(H,8,A['photos']); groove(S,0,'D9',4,'PB',1.); groove(S,4,'Bm7',2,'PB',1.); groove(S,6,'A7s',2,'P',1.); strings([66,69],S(0),4*S.q,1.,.5,.5)
Q=A['photos']; S=Sec(Q,33,A['big?']); F=Q+7.72
for b,c,n in((0,'G',4),(4,'D/F#',4),(8,'Em7',4),(16,'Bm7',4),(20,'Em7',2),(22,'D9',4),(26,'G',4),(30,'A7s',3)): groove(S,b,c,n,'PV' if b<22 else 'PVh',.95); bass(CH[c][0],S(b),S.q*min(n,3),.75)
[piano(m,F+i*.01,2.2,.8) for i,m in enumerate((50,57,62,66,69,76))]; bass(50,F,1.8,.8); strings([66,69,74],F,2.0,.08,.6,.8); sweep([69,74,76,78,81,86,88],F-.30,F+.02,.8); bell(90,F,.8); bell(93,F+.09,.6)
tune(S,22,M1,1.1,'pv'); tune(S,26,M2,1.1,'pv'); B2=A['photos2']+1.27; tune(S,30,[(76,0,1),(74,1,1),(76,2,1)],1.,'pv'); sweep([69,71,74,76,78,81,83,86,88],B2-.5,B2+.02,.85); [bell(m,B2+i*.06,.7) for i,m in enumerate((88,93,95))]; strings([74,76,81],B2,1.6,.06,.5,.8)
# 9  the big picture: small steps, one more bird, and then everybody
Z=A['big?']; S=Sec(Z,30,A['video?']); cv=A['canvas']; bird=cv+7.50; z0,z1=cv+9.23,cv+12.37
groove(S,0,'Bm7',4,'PB',.9); strings([66,69],S(0),4*S.q,.6,.5,.5)
for b,c,n in((5,'G',4),(9,'D/F#',4),(13,'A7s',3)):
    h=ladder(c,62,81)
    for i in range(n): bass(CH[c][0] if i%2==0 else CH[c][0]+7,S(b+i),.22,.62); mar(h[2+i%2],S(b+i+.5),.8); mar(h[3+i%2],S(b+i+.75),.55); (wood(S(b+i+.5),.3,.5,.2) if i%2 else None)
wood(bird,.75,.7); bell(98,bird+.01,1.); kal(86,bird+.01,.9); mar(74,bird+.01,.9); put('pizz',bird+.01,pluck.pizz(50,.5,.9,seed=9).data,.9)
strings([64,69,74],z0,z1-z0,2.4,.25,1.05); h=ladder('A7s',69,88); [harp(h[min(i*len(h)//26,len(h)-1)],z0+(z1-z0)*i/26,.25+.02*i) for i in range(26)]; bass(45,z0,2.,.7); rev(z1,1.6,.35)
[piano(m,z1+i*.009,2.9,.9) for i,m in enumerate((38,50,57,62,66,69,76))]; bass(38,z1,2.4,1.); strings([62,66,69,74,78],z1,2.4,.05,.7,1.); cym(z1,.3); [bell(m,z1+.05*i,.75) for i,m in enumerate((86,90,93))]
# 10  video: one stream, then three
V=A['video?']; play=A['cutroom']+1.84; three=A['cutroom']+11.95; end=A['rosetta']; S=Sec(V,12,play)
groove(S,0,'G',4,'Bh',.9); groove(S,4,'Em7',4,'BCHM',.95); groove(S,8,'A7s',4,'BCHM',1.05)
for i in range(8): snap(S(10+i/4),.25+.07*i)
rev(play,1.4,.35); S=Sec(play,20,three)
for b,c,n in((0,'Bm7','A7s'),(4,'A7s','D'),(8,'D','G'),(12,'G','A7s'),(16,'A7s','Bm7')): groove(S,b,c,4,'BCSHMK' if b<8 else 'BCSHMKV',1.05,n)
cym(play,.25); tune(S,8,M1,1.1,'pg'); tune(S,12,M2,1.1,'pg'); rev(three,1.2,.4); S=Sec(three,14,end); G=1.08
for b,c,n,k in((0,'Bm7','D',4),(4,'D','G',4),(8,'G','A7s',4),(12,'A7s',None,2)):
    groove(S,b,c,k,'BCSHK'+('V' if b else ''),1.05,n); h=ladder(c,66,86); w=ladder(c,57,74)
    for i in range(k*4): mar(h[[0,2,1,3][i%4]],S(b+i/4),.5+.12*(i%4==0),.25)                                   # first lane
    if b>=0:
        for i in range(k*2): gtr(w[[1,3,2,4,3,4,2,3][i%8]%len(w)],S(b+i/2+.25) if False else S(b+i/2),.4,.6,.6,.45)          # second lane
cym(three,.35); tune(S,4,M1,1.25,'pgs',0,.3); tune(S,8,M2,1.25,'pgs',0,.3); tune(S,12,[(76,0,1),(81,1,1)],1.2,'pg')            # third lane: the tune
# 11  what about everything else?
G=1.; T=A['rosetta']; [piano(m,T+i*.012,3.4,.8,v=.7) for i,m in enumerate((50,57,62,66,69,76))]; bass(38,T,2.4,.9); cym(T,.2); strings([62,66,69],T,3.2,.05,1.2,.7); pad([59,62,66,69],T+2.9,2.1,.7,'glass',.6,.7); pad([57,62,64,67],T+4.9,1.9,.7,'glass',.5,.5)
for t,m in((2.9,71),(3.9,74),(4.9,69),(5.8,67)): vib(m,T+t,1.4,.55)
# 12  Rosetta: the tune in another key, first by the machine, then by hand
O=A['card']; fxs(sfx.whoosh(.8,'soft',direction=-1,level=-27),O+.14,.9); fxs(sfx.impact('soft',.7,level=-24),O+.62,.7)
pad([57,62,65,72],O+.1,6.0,.8,'glass',.7,1.); pad([58,62,65,69],O+6.15,2.5,.8,'glass',.4,.6); pad([58,62,65,67],O+8.6,1.7,.8,'glass',.3,.5); pad([57,62,64,67],O+10.2,5.0,.8,'glass',.3,.6)
for i,(m,b) in enumerate(((69,0),(69,.5),(74,1),(76,2),(77,3))): tube(m,O+2.1+b*.36,.17 if b<1 else .3,.9); kal(m+12 if m<72 else m,O+4.05+b*.36,.8); harp(m if m>=74 else m+12,O+4.05+b*.36,.45)
for t,m,b in((7.0,77,46),(8.62,74,43),(10.22,69,45)): vib(m-12,O+t,1.7,.9); kal(m,O+t,.7); bass(b,O+t,1.5,.9); piano(b+12,O+t,1.5,.5,v=.5)
for i in range(15): h=[ladder('Bb',69,86),ladder('Gm',69,86),ladder('A7s',69,86)][0 if i<4 else 1 if i<8 else 2]; plk(h[[1,2,3,2][i%4]],O+7.0+i*.4037,.3,.45+.02*i,1500,.2*(-1)**i)
J=A['handoff']; rev(A['sable'],1.5,.4)
for i in range(12): hat(J+.1+i*.25,.2+.04*i)
# 13  the colleague: another machine, another band
U=A['sable']; tex=A['shipyard']+9.10; S=Sec(U,28,tex)
def machine(S,b,ch,k,g,arp=0,full=0,cut=1500,vibes=1):
    lo=CH[ch][0]; lo=lo-12 if lo>=46 else lo; T=ladder(ch,60,79)
    for i in range(k*2):
        o=[0,None,12,0,None,0,12,7][i%8]
        if o is not None: sbass(lo+o if CH[ch][1][0]==lo%12 or o!=7 else lo+12,S(b+i/2),S.q*(.42 if i%8!=4 else .8),g*(.9 if i%8==0 else .7))
    v=vo('mach',ch,60,74,3)
    for i in range(k):
        if i%2==0 or full: kick(S(b+i),g*(.9 if i%4==0 else .75))
        hat(S(b+i+.5),g*.8); hat(S(b+i),g*.4); (hat(S(b+i+.25),g*.3),hat(S(b+i+.75),g*.35)) if full else None
        if i%2 and (full or b>=8): snap(S(b+i),g*.9); (clap(S(b+i),g*.8) if full else None)
        if vibes and i%4 in(1,3): [vib(m,S(b+i+(.5 if i%4==1 else 0)),.35,g*.5) for m in v]
    if arp:
        T=ladder(ch,69,88)
        for i in range(k*4): plk(T[[0,2,4,1,3,5,2,4][i%8]%len(T)],S(b+i/4),.22,g*arp*(.75 if i%4 else 1),cut*(1+.5*np.sin(i*.4)),.3*(-1)**i)
for b,c in enumerate(('Dm9','G/D','Bb','C6','Dm9','G/D')): machine(S,b*4,c,4,.95,0. if b*4+4<=8 else .5 if b<3 else .7,0,900+260*b,b<3)
machine(S,24,'Bb',2,1.,.8,0,2400,0); machine(S,26,'C6',2,1.,.85,0,3000,0); shade=A['shipyard']+7.92; pad([62,65,69,74],shade,tex-shade,.8,'air',.2,.3); rev(tex,1.1,.42)
S=Sec(tex,22,A['game?']); cym(tex,.35)
for b,c,k in((0,'Dm9',4),(4,'Bb',4),(8,'F',4),(12,'C6',4),(16,'Dm9',4),(20,'A7s',2)): machine(S,b,c,k,1.05,.8,1,5200,0); strings(vo('str',c,62,76,3),S(b),k*S.q,.15,.3,.75)
tune(S,14.5,[(69,0,.5),(69,.5,.5),(74,1,1),(76,2,1),(77,3,1.4)],1.1,'vk'); hello=A['shipyard']+17.6; [(bell(m,hello+t,.9),kal(m,hello+t,.7)) for m,t in((81,0),(86,.25))]
# 14  before the game
L=A['game?']; S=Sec(L,8,A['canyon']); pad([57,62,64,69],L,3.8,.8,'air',.2,.2); sbass(33,L,3.6,.6); rev(A['canyon'],2.2,.5)
for i in range(16): hat(S(i/2),.2+.03*i)
for i in range(8): tom(S(6+i/4),.35+.07*i,'mid' if i%2 else 'low')
# 15  Canyon
Y0=A['canyon']; wet_in,wet_out=Y0+8.48,Y0+16.33; S=Sec(Y0,16,Y0+8.2)
def drumset(S,b,k,g,busy=0):
    for i in range(k):
        tom(S(b+i),g*(.95 if i%4==0 else .55),'low' if i%2==0 else 'mid'); shake(S(b+i+.5),g*.5); shake(S(b+i),g*.35)
        if i%4==1: tom(S(b+i+.5),g*.5,'mid');
        if i%4==3: tom(S(b+i+.5),g*.55,'high'); wood(S(b+i),g*.4,.6,.2)
        if busy: [tom(S(b+i+o),g*.36,p) for o,p in((.25,'high'),(.75,'mid'))]
cym(Y0,.4)
for b,c,k in((0,'Dm9',4),(4,'Dm9',4),(8,'Bb',4),(12,'C',2)):
    drumset(S,b,k,.9); h=ladder(c,60,79); bass(CH[c][0]-12 if CH[c][0]>=50 else CH[c][0],S(b),S.q*2.4,.9); strings(vo('str',c,62,76,2),S(b),k*S.q,.4,.3,.6)
    for i in range(k*4):
        if i%8 not in(2,5): mar(h[[0,2,1,3,2,4,3,1][i%8]%len(h)],S(b+i/4),.5+.16*(i%4==0),.3)
rev(wet_in,1.4,.45)
S=Sec(wet_in,16,wet_out); G=1.1                                                                                  # under water
for b,c in((0,'Bb'),(4,'F/A'),(8,'Gm'),(12,'C')):
    h=ladder(c,65,89); pad(vo('wat',c,58,74,3),S(b),4*S.q+.2,.95,'glass',.5,.8); bass(CH[c][0],S(b),S.q*3,.7)
    for i in range(8): kal(h[[0,2,4,3,5,4,2,1][i%8]%len(h)],S(b+i/2),.75,1.4); (harp(h[-1-(i//2)%3],S(b+i/2),.4,1.6) if i%2==0 else None)
rev(wet_out,1.2,.45)
top=Y0+38.5; climb=Y0+27.0; S=Sec(wet_out,20,climb); G=1.05; cym(wet_out,.35); sweep([69,72,77,79,81,84,89],wet_out,wet_out+.35,.7)     # out into the light
for b,c,n in((0,'F9','C/E'),(4,'C/E','Dm'),(8,'Dm','Bb'),(12,'Bb','C'),(16,'C','Dm')): groove(S,b,c,4,'BGHMV',.95,n); drumset(S,b,4,.62)
tune(S,15,[(72,0,.5),(72,.5,.5),(77,1,1),(79,2,1),(81,3,1.8)],1.1,'pg')
S=Sec(climb,24,top); G=1.                                                                                          # hand over hand
for j,(b,c) in enumerate(((0,'Dm'),(4,'C/E'),(8,'F'),(12,'Gm'),(16,'A7s'),(20,'A7'))):
    g=.72+.09*j; drumset(S,b,4,g*1.05,j>=2); h=ladder(c,66,88); lo=[50,52,53,55,57,57][j]
    for i in range(8): bass(lo-12 if lo>=52 else lo,S(b+i/2),S.q*.45,g*(.95 if i%2==0 else .7))
    for i in range(16): mar(h[[0,2,1,3,2,4,3,5][i%8]%len(h)],S(b+i/4),g*(.62 if i%4==0 else .44),.25)
    for i in range(8): (harp(h[(i+j)%len(h)],S(b+i/2),g*.42,1.1) if j>=1 else None)
    strings(vo('str',c,62+j*2,76+j*2,3),S(b),4*S.q,.2,.25,g*.95); (chop(vo('comp',c,57,71),S(b+1),g*.8),chop(vo('comp',c,57,71),S(b+3),g*.8))
for i in range(16): tom(S(20+i/4),.4+.035*i,['low','mid','high','mid'][i%4])
for i in range(16): snap(S(20+i/4),.12+.035*i)
rev(top,2.0,.75)
S=Sec(top,20,top+10.9); G=1.2; cym(top,.8); [piano(m,top+i*.008,3.,.95,v=.85) for i,m in enumerate((38,50,57,62,66,69))]; sweep([66,69,74,78,81,86,88],top,top+.3,.9)   # the top: the whole tune
for b,c,n in((0,'D','G'),(4,'G','A7s'),(8,'A7s','D')): groove(S,b,c,4 if b<8 else 2,'BCSHKPV' if b<8 else 'BPVH',1.,n)
tune(S,0,M1,1.4,'pgs',0,.45); tune(S,4,M2,1.4,'pgs',0,.45); tune(S,8,M3c,1.35,'pgs',0,.4)
for b in(0,2,4,6): tom(S(b),.8,'low'); tom(S(b+1.5),.45,'mid')
G=1.; [piano(m,S(10)+i*.012,3.2,.85) for i,m in enumerate((38,50,57,62,66,69))]; bass(38,S(10),2.4,1.); strings([62,66,69,74],S(10),2.6,.06,1.2,.95); cym(S(10),.3); bell(98,S(10),.6)
strings([59,62,66,71],S(14.4),1.5,.4,.6,.65); bass(43,S(14.4),1.5,.7); strings([57,62,66,69],S(17.2),1.3,.4,1.2,.6); bass(50,S(17.2),1.4,.6)
for i in range(11): h=ladder('G' if 4<=i<9 else 'D9',69,90); harp(h[[1,3,5,4,2,4,6,5,3,2,1][i]%len(h)],S(11.2+i*.72),.55-.025*i,2.4)
# 16  back in the laboratory: the piano alone
G=.95; B=A['outro']; q=.6275
for b,ms in((0,(43,55,62,66,71)),(3,(42,54,62,66,69)),(6,(40,52,62,67,71)),(9,(45,52,62,64,69))): [piano(m,B+.05+b*q+i*.05,q*3.1,.72 if i==0 else .6,v=.6) for i,m in enumerate(ms)]
for b,m in((2,74),(5,73) if False else (5,74),(8,71),(11,73)): piano(m,B+.05+b*q,q*1.1,.55,v=.55)
strings([62,66],B,3.6,1.2,.8,.32); strings([62,64],B+3.8,3.4,.8,.5,.32)
# 17  the last card: the tune once more, home, and two ones
G=1.; e0=A['end']+.10; q=.585; rit=lambda b: e0+q*(b+(.022*max(0,b-5)**2));
class Rit: q=q; __call__=lambda s,b:rit(b)
S=Rit(); tune(S,0,M1,1.15,'pgh'); tune(S,4,M2,1.15,'pgh'); tune(S,8,M3c,1.1,'pgh')
for b,c,d in((0,'D9',4),(4,'G',4),(8,'A7s',2)): strings(vo('str',c,62,74,3),rit(b),rit(b+d)-rit(b),.35,.4,.75); bass(CH[c][0],rit(b),1.8,.85); [piano(m,rit(b)+.02*i,rit(b+d)-rit(b),.6,v=.6) for i,m in enumerate(vo('end',c,50,66,3))]
f=rit(10); [piano(m,f+i*.02,3.2,.72,v=.7) for i,m in enumerate((38,50,57,62,66))]; bass(38,f,2.4,.9); strings([62,66,69],f,1.7,.08,1.0,.75); sweep([69,74,76,78,81,86,88],f+.25,f+.75,.5)
bell(93,f+1.05,.75); bell(93,f+1.05+.29,.75); kal(81,f+1.05,.5); kal(81,f+1.05+.29,.5)
json.dump(dict(end=f,ones=f+1.05,film=LEN),open(OUT+'score.json','w'))
if __name__=='__main__':
    [v.flush() for v in stems.values()]
    json.dump(dict(water=[wet_in,wet_out],notes=len(ev)),open(OUT+'score2.json','w')); bad={}; e2=sorted(ev,key=lambda x:x[2])
    for i,(s1,m1,a1,b1) in enumerate(e2):
        for s2,m2,a2,b2 in e2[i+1:]:
            if a2>=b1: break
            if abs(m1-m2) in(1,13) and min(b1,b2)-a2>.24: bad.setdefault((s1,s2),[]).append((round(a2,1),m1,m2,round(min(b1,b2)-a2,2)))
    print(len(ev),'notes, rubbing semitones:',sum(map(len,bad.values())))
    for k,v in sorted(bad.items(),key=lambda q:-len(q[1]))[:14]: print('  ',k,len(v),v[:6])
