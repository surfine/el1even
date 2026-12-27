"""bal.py: the balance of the score: level, range and room of every part"""
import sys,os,json; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from place import OUT,LEN,CUES
import numpy as np,soundfile as sf; from scipy.signal import butter,sosfilt,fftconvolve; from mgaudio import fx,master
SR=48000; F=OUT; flt=lambda x,f,k,o=2:sosfilt(butter(o,f,k,fs=SR,output='sos'),x,axis=-1)
LV=dict(tune=0,piano=-6,guitar=-8.5,bass=-7,harp=-7.5,vib=-11,glock=-11,kalimba=-7.5,marimba=-8.5,strings=-10,pad=-11.5,snap=-14.5,shaker=-21,wood=-14,tom=-11,kick=-13,hat=-21,cym=-15,sbass=-12,arp=-11.5,chip=-13,pizz=-7,fx=-13)
EQ=dict(tune=(120,14000),piano=(85,11000),guitar=(170,11000),bass=(46,3600),harp=(220,13000),vib=(170,8000),glock=(700,12500),kalimba=(260,12000),marimba=(200,10000),strings=(300,10500),pad=(170,10000),snap=(500,10000),shaker=(3500,12500),wood=(400,9000),tom=(66,7000),kick=(46,5000),hat=(5000,14000),cym=(420,13500),sbass=(48,3600),arp=(260,10000),chip=(260,4200),pizz=(60,7000),fx=(110,10000))
SEND=dict(tune=.17,piano=.17,guitar=.14,bass=.03,harp=.28,vib=.26,glock=.26,kalimba=.24,marimba=.18,strings=.28,pad=.24,snap=.20,shaker=.10,wood=.25,tom=.20,kick=.03,hat=.06,cym=.22,sbass=.02,arp=.20,chip=.22,pizz=.26,fx=.2)
def pk(x,f,g,Q):
    a_=10**(g/40); w=2*np.pi*f/SR; al=np.sin(w)/2/Q; b=np.array([1+al*a_,-2*np.cos(w),1-al*a_]); a=np.array([1+al/a_,-2*np.cos(w),1-al/a_]); return sosfilt(np.r_[b/a[0],1,a[1:]/a[0]][None],x,axis=-1)
def shelf(x,f,g):
    a_=10**(g/40); w=2*np.pi*f/SR; al=np.sin(w)/2*np.sqrt(2); c=np.cos(w); k=2*np.sqrt(a_)*al
    b=np.array([a_*((a_+1)+(a_-1)*c+k),-2*a_*((a_-1)+(a_+1)*c),a_*((a_+1)+(a_-1)*c-k)]); a=np.array([(a_+1)-(a_-1)*c+k,2*((a_-1)-(a_+1)*c),(a_+1)-(a_-1)*c-k]); return sosfilt(np.r_[b/a[0],1,a[1:]/a[0]][None],x,axis=-1)
if __name__=='__main__':
    keep={}; out=wet=None; J=json.load(open(F+'score2.json'))
    for f in sorted(os.listdir(F+'stems')):
        if not f.endswith('.npy') or f.startswith('._'): continue
        s=f[:-4]; x=np.load(F+'stems/'+f).astype(float); lo,hi=EQ[s]; x=flt(flt(x,lo,'high'),hi,'low'); L=master.lufs(x); x=x*10**((-23+LV[s]-L)/20) if np.isfinite(L) else x*0
        if s=='tune': x=shelf(pk(x,470,-1.,.7),2200,2.)
        if s in('guitar','piano','strings','marimba'): x=pk(x,420,-2.5,.8)
        if s=='sbass': x=np.tanh(x*6)/6; x=pk(x,900,3.,.7)
        keep[s]=x[:,::16].mean(0).astype('f4'); out=x if out is None else out+x; wet=x*SEND[s] if wet is None else wet+x*SEND[s]
    N=out.shape[1]; ir=fx.make_ir('hall',decay=1.5,predelay=.022,damp=.35,seed=9); w=np.stack([fftconvolve(wet[c],ir[c])[:N] for c in(0,1)]); out=out+flt(w,260,'high')*2.2; out=pk(out,235,-3.,.9); out=pk(out,130,-1.5,.8); out=shelf(out,3500,1.5)
    a,b=J['water']; T=np.arange(N)/SR; m=np.interp(T,[a-.02,a+.05,b-.10,b+.05],[0,1,1,0]); low=flt(out,620,'low')*1.5+flt(w,1500,'low')*1.6; out=out*(1-m)+low*m                                      # the water closes over the music
    sf.write(F+'music.wav',out[:,:int(LEN*SR)].T.astype('f4'),SR,subtype='FLOAT'); np.savez_compressed(F+'stems.npz',**keep); print('music',round(master.lufs(out[:,:int(LEN*SR)]),2),'LUFS, peak',round(20*np.log10(np.abs(out).max()),2),'dB')
