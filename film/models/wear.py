import os,sys; sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); from paths import WORK; from tx import *
A=WORK+'robot/'; n=2048
fine=lines(n,2600,1,(30,420),curve=.0015,depth=(.08,.45)); deep=lines(n,130,2,(20,260),curve=.004,depth=(.5,1)); swirl=lines(n,1500,3,(60,300),curve=.006,depth=(.03,.16)); deep=np.maximum(deep,blur(deep,1.)*1.6)
d1,*_=wor(n,46,5); r=val(wor(n,46,5)[2],6); dent=np.where(r>.88,np.exp(-(d1/(4+7*r))**2),0); d2,_,i2,*_=wor(n,150,7); pit=np.where(val(i2,8)>.92,np.exp(-(d2/1.5)**2),0)
h=-(fine*.45+deep*.85+swirl*.35)*.024-dent*.030-pit*.020+spec(n,1.1,9,lo=60,hi=420)*.0010+spec(n,2.2,10,lo=3,hi=40)*.007
nx,ny=normal(h,18.); sm=spec(n,1.7,11,lo=2); st=np.zeros((n,n),F); y,x=np.mgrid[0:n,0:n]
for k in range(7):
    m=ss(.55,1.3,spec(n,2.2,30+k,lo=2,hi=9)); q=spec(n,1.0,50+k,1.,.05,lo=8); th=k*.9; u=(x-n/2)*np.cos(th)+(y-n/2)*np.sin(th); v=-(x-n/2)*np.sin(th)+(y-n/2)*np.cos(th); st+=m*samp(q,u%n,v%n)*.5
fp=np.zeros((n,n),F); R=np.random.default_rng(5)
for k in range(46):
    cx,cy,s,a=R.random()*n,R.random()*n,R.uniform(26,40),R.random()*3.1; w=90; X=np.arange(-w,w); gx,gy=np.meshgrid(X,X); u=gx*np.cos(a)+gy*np.sin(a); v=-gx*np.sin(a)+gy*np.cos(a); rr=np.hypot(u,v*.72); p=(.5+.5*np.sin(rr*1.25+.9*np.sin(u*.06)+.5*np.sin(v*.09)))*ss(s,s*.6,rr)*R.uniform(.5,1); fp[np.ix_((X+int(cy))%n,(X+int(cx))%n)]+=p.astype(F)
a=np.clip(.5+.13*sm+.13*st+.22*fp,0,1); b=np.clip(fine*.55+deep+swirl*.3+pit*.8+dent*.35,0,1); u8(nx,ny,b,a).tofile(A+'wear.rgba')
m=1024; g1=np.clip(.5+.2*spec(m,2.0,21,lo=2),0,1); d,_,i,*_=wor(m,120,22); sp=np.where(val(i,23)>.55,np.exp(-(d/(1.2+1.6*val(i,24)))**2),0); dr=ss(-.2,2.2,spec(m,1.2,25,1.,.045,lo=6)*.8+spec(m,1.6,26,lo=3)*.6); du=np.clip(.5+.22*spec(m,1.25,27,lo=3),0,1); u8(g1,sp,dr,du).tofile(A+'grunge.rgba'); print('wear ok',a.mean(),b.mean())
