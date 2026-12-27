// bot.metal: the robot, shared by the game, the editor and the laboratory
#include <metal_stdlib>
using namespace metal;
constexpr sampler RS(filter::linear,mip_filter::linear,address::repeat,max_anisotropy(4));
float h1(float3 p){p=fract(p*.3183099+.1);p*=17.;return fract(p.x*p.y*p.z*(p.x+p.y+p.z));}
float vn(float3 x){float3 i=floor(x),f=fract(x);f=f*f*(3-2*f);return mix(mix(mix(h1(i),h1(i+float3(1,0,0)),f.x),mix(h1(i+float3(0,1,0)),h1(i+float3(1,1,0)),f.x),f.y),mix(mix(h1(i+float3(0,0,1)),h1(i+float3(1,0,1)),f.x),mix(h1(i+float3(0,1,1)),h1(i+float3(1,1,1)),f.x),f.y),f.z);}
float fb(float3 p){return vn(p)*.5+vn(p*2.1)*.27+vn(p*4.3)*.15+vn(p*8.7)*.08;}
float2 ab(float ro,float nv){float4 r=ro*float4(-1,-.0275,-.572,.022)+float4(1,.0425,1.04,-.04);float a=min(r.x*r.x,exp2(-9.28*nv))*r.x+r.y;return float2(-1.04,1.04)*a+r.zw;}
float ggx(float3 n,float3 v,float3 l,float ro){float a=ro*ro;float3 h=normalize(v+l);float nh=saturate(dot(n,h)),lh=saturate(dot(l,h));float d=nh*nh*(a*a-1)+1;return a*a/(d*d*max(.1,lh*lh)*(ro*4+2));}
struct BM{float3 b,n,em;float metal,ro,cc,ao,mic;};
#ifdef GAME
// in the game the figure is small on the screen: one or two projections, the mip level worked out by hand
constexpr sampler TS(filter::linear,mip_filter::linear,address::repeat);
float3 tw(float3 n){float3 w=pow(abs(n),float3(6));w/=w.x+w.y+w.z;w=max(w-.08,0.);return w/(w.x+w.y+w.z);}
float4 tr4n(texture2d<float>x,float3 p,float3 n,float s,thread float3&nn){float3 w=tw(n);float l=log2(max(length(fwidth(p))*s*float(x.get_width())*.55,1.));float4 c=0;nn=0;
 if(w.x>0){float4 a=x.sample(TS,p.yz*s,level(l));c+=a*w.x;nn+=float3(0,a.x-.5,a.y-.5)*w.x;}
 if(w.y>0){float4 a=x.sample(TS,p.xz*s+.31,level(l));c+=a*w.y;nn+=float3(a.x-.5,0,a.y-.5)*w.y;}
 if(w.z>0){float4 a=x.sample(TS,p.xy*s+.67,level(l));c+=a*w.z;nn+=float3(a.x-.5,a.y-.5,0)*w.z;}nn*=2;return c;}
#else
float4 tr4n(texture2d<float>x,float3 p,float3 n,float s,thread float3&nn){float3 w=pow(abs(n),float3(6));w/=w.x+w.y+w.z;float4 a=x.sample(RS,p.yz*s),b=x.sample(RS,p.xz*s+.31),c=x.sample(RS,p.xy*s+.67);nn=(float3(0,a.x-.5,a.y-.5)*w.x+float3(b.x-.5,0,b.y-.5)*w.y+float3(c.x-.5,c.y-.5,0)*w.z)*2;return a*w.x+b*w.y+c*w.z;}
#endif
float4 tr4(texture2d<float>x,float3 p,float3 n,float s){float3 q;return tr4n(x,p,n,s,q);}
// eyes and mouth: a grid of small lights.  p is in the frame of the head
float3 face(float3 p,float blink,float loud,float t,float fw){
 if(p.y>-.02)return 0;float P=.00205;float2 q=float2(p.x,p.z-.158);float2 c=(floor(q/P)+.5)*P;float2 f=(q-c)/P;float k=saturate(1.6-fw/P*2.2);float dotm=mix(.62,smoothstep(.50,.30,length(f))*1.45,k);float2 g=mix(q,c,k);
 float gx=.0022*sin(t*.37)+.0016*sin(t*.91+1.);g.x-=gx;float ex=abs(g.x)-.0315,ez=g.y-.0012*sin(t*.53);float op=max(.09,blink);float2 a=abs(float2(ex/.0118,ez/(.0158*op)));float d=pow(pow(a.x,2.7)+pow(a.y,2.7),1/2.7);float e=smoothstep(1.06,.94,d);float in=mix(1.,.72,smoothstep(.35,1.,d));float gl=exp(-max(0.,d-1)*2.6)*.055;
 float A=.0062*loud*saturate(1-g.x*g.x/(.0235*.0235));float ln=-.0400+7.5*g.x*g.x*(1-min(1.,loud*1.2));float w=A*(sin(g.x*330+t*17)*.6+sin(g.x*190-t*23)*.5);float m=smoothstep(.0022,.0012,abs(g.y-ln-w))*step(abs(g.x),.0225);m=max(m,smoothstep(.0010,-.0004,abs(g.y-ln)-abs(A)*.55)*step(abs(g.x),.0225)*.55*step(.05,loud));
 float3 col=float3(.30,.86,1.);return(col*(e*in*3.4+m*2.6)+float3(1.)*e*in*.7)*dotm+col*gl;}
BM botm(float id,float ao,float ed,float3 l,float3 ln,float3 x,texture2d<float>we,texture2d<float>gr,texture2d<float>dc,float ver,float blink,float loud,float t){
 BM m;int k=int(id+.5);float rn=x.x;float3 tn;float4 W=tr4n(we,l,ln,2.4,tn),W2=tr4(we,l+.37,ln,.9),G=tr4(gr,l,ln,1.6),G2=tr4(gr,l+.2,ln,5.);m.n=tn;m.em=0;m.cc=0;m.mic=1;float3 b;float me=1,ro=.3,wear=0,scr=.5,smu=.16,nk=.5;
 if(k==0){b=ver<.5?float3(.98,.68,.31):float3(.80,.815,.84);ro=.235;m.cc=1;wear=.8;}
 else if(k==1){b=ver<-.5?float3(.60,.31,.15):ver<.5?float3(.030,.095,.27):float3(.20,.020,.032);me=ver<-.5?1:.35;ro=.27;m.cc=1;wear=1;}
 else if(k==2){b=float3(.030,.031,.034);me=0;ro=.44;wear=.55;scr=.35;}
 else if(k==3){b=float3(.60,.605,.62);ro=.25;wear=0;scr=.7;}
 else if(k==4){b=float3(.017);me=0;ro=.70;scr=.1;nk=.25;}
 else if(k==5){b=float3(.003,.0035,.0045);me=0;ro=.035;scr=.12;smu=.05;nk=.05;if(x.x>1.5&&x.x<2.5)m.em=face(l,blink,loud,t,length(fwidth(l)));else if(x.x>2.5&&x.x<3.5){float2 q=l.yz*float2(1,1);float r=step(.5,fract(q.y*190));m.em=float3(.12,.75,.9)*(.10+.8*step(fract(h1(float3(floor(q.y*190),3,1))*7),.6)*r*step(abs(q.x),.0035+.009*h1(float3(floor(q.y*190),1,2))));}}
 else if(k==6){b=float3(.80,.81,.82);ro=.075;scr=.35;smu=.05;nk=.2;}
 else if(k==10){b=float3(.42,.085,.022);me=0;ro=.38;scr=.1;nk=.2;}
 else if(k==11){float cell=floor(x.x+.5);float2 uv=float2(x.y,1-x.z);uv=cell==4?float2(uv.x*.5,.5+uv.y*.5):(uv+float2(fmod(cell,2.),floor(cell*.5)))*float2(.5,.25);constexpr sampler s(filter::linear,mip_filter::linear,max_anisotropy(8));float a=dc.sample(s,uv).r*smoothstep(1.15,.55,W.z*.75+G.y*.35);if(a<.5)discard_fragment();b=ver<.5?float3(.018,.018,.020):float3(.03);if(ver>-.5&&cell==5)b=float3(.6);me=0;ro=.5;scr=.3;}
 else{b=.01;me=0;ro=.25;m.em=float3(.16,.78,1.)*4.;if(k==7)m.em*=.8+.2*smoothstep(.2,.8,W2.w);}
 b*=mix(.93,1.05,fract(rn*7.3));if(me>.5){b*=mix(float3(.96,.98,1.02),float3(1.03,1.,.96),fract(rn*3.7));}
 float sm=(W2.w-.5)+(W.w-.5)*.8;ro=clamp(ro+sm*smu*1.7+(fract(rn*5.1)-.5)*.05,.03,1.);
 float w=saturate(ed*1.15-.30+(G.x-.5)*1.5+(G2.w-.5)*.7)*wear;w=smoothstep(.28,.62,w);w=max(w,wear*smoothstep(.42,.75,W.z)*.55);
 float3 bare=k==2?float3(.20,.205,.215):float3(.70,.685,.655);b=mix(b,bare,w*.85);ro=mix(ro,.36,w*.8);me=mix(me,1.,w);m.cc*=1-w;
 ro=clamp(ro+W.z*scr*.30,.03,1.);
 float g=smoothstep(.78,.25,ao)*(k==5||k==6||k>6?.3:1.)*(.55+.9*G.x);g=saturate(g+smoothstep(.62,.95,G.z)*.25*(k<4?1:0));b=mix(b,float3(.045,.034,.024),g*.80);ro=mix(ro,.78,g*.75);me=mix(me,.0,g*.75);m.cc*=1-g;
 m.b=b;m.metal=me;m.ro=ro;m.ao=ao;m.mic=1-W.z*.3;m.n*=nk;return m;}
float socc(float nv,float ao,float ro){return saturate(pow(nv+ao,exp2(-16*ro-1))-1+ao);}
