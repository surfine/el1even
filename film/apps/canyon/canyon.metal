// canyon.metal (follows bot.metal)
struct U{float4x4 vp,ivp,cv,pv,sv,rv;float4 eye,sun,res,wat,p0,p1,pos,env;float4 cap[8],rip[8],fire[2];float4 ex;};
// eye: xyz time | sun: dir frame | res: w h 1/w 1/h | wat: under?,exposure,-,- | pos: robot xyz, wetness | env: layers a b mix | ex: wind, jitter xy, shadow texel
constexpr sampler LS(filter::linear,mip_filter::linear,address::clamp_to_edge);constexpr sampler PS(filter::nearest,address::clamp_to_edge);constexpr sampler SS(filter::linear,address::clamp_to_edge,compare_func::less_equal);
constexpr sampler WS(filter::linear,mip_filter::linear,s_address::repeat,t_address::clamp_to_edge);constexpr sampler AS(filter::linear,mip_filter::linear,address::clamp_to_edge,max_anisotropy(4));
constant float3 LUM=float3(.25,.60,.15);constant float3 SUNC=float3(3.82,3.55,3.05);                    // irradiance of the sun / pi
constant float3 SIG=float3(.215,.066,.054);                                                             // what water takes per metre

float ign(float2 p,float f){p+=5.588238*fract(f*.61803)*64;return fract(52.9829189*fract(dot(p,float2(.06711056,.00583715))));}
bool inpond(float3 w){return w.x<-3.6&&w.y>58;}
float wlev(float3 w){return inpond(w)?1.42:w.y>24.&&w.y<60?0.:-99.;}
// ---- light ------------------------------------------------------------------------------------------------------------------------
struct Pr{texture3d<float>a,b,c,d;};
float3 pc(float3 w,constant U&u){return(w-u.p0.xyz)/u.p0.w/u.p1.xyz+.5/u.p1.xyz;}
float lumd(float4 a,float4 b,float3 n){float3 q=n*n;return q.x*(n.x>0?a.x:a.y)+q.y*(n.y>0?a.z:a.w)+q.z*(n.z>0?b.x:b.y);}
float3 amb(float3 w,float3 n,Pr p,constant U&u,thread float&fire){float3 c=pc(w,u);float4 a=p.a.sample(LS,c,level(0)),b=p.b.sample(LS,c,level(0));fire=b.z;float3 ch=mix(p.d.sample(LS,c,level(0)).rgb,p.c.sample(LS,c,level(0)).rgb,smoothstep(-.8,.8,n.z));return ch*lumd(a,b,n);}
float shadow(depth2d<float>sh,float3 w,float3 n,constant U&u,float2 px,int N,float r){float nl=saturate(dot(n,u.sun.xyz));float3 q=w+n*(.03+.09*(1-nl))+u.sun.xyz*.02;float4 s=u.sv*float4(q,1);if(any(abs(s.xy)>1))return 1;float2 uv=s.xy*float2(.5,-.5)+.5;float a=ign(px,u.sun.w)*6.2832;float v=0;for(int i=0;i<N;i++){float t=(i+.5)/N;float l=sqrt(t)*r;float b=a+i*2.39996;v+=sh.sample_compare(SS,uv+float2(cos(b),sin(b))*l*float2(1,2)*u.ex.w,s.z-.0006);}return v/N;}
float botsh(depth2d<float>sh,float3 w,float3 n,constant U&u,float2 px){float4 s=u.rv*float4(w+n*.006,1);if(any(abs(s.xy)>.98)||s.z>1)return 1;float2 uv=s.xy*float2(.5,-.5)+.5;float a=ign(px,u.sun.w+3)*6.2832;float v=0;for(int i=0;i<6;i++){float l=sqrt((i+.5)/6)*2.2;float b=a+i*2.39996;v+=sh.sample_compare(SS,uv+float2(cos(b),sin(b))*l/1024,s.z-.0016);}return v/6;}
float caps(float3 w,float3 n,constant U&u){if(distance(w,u.pos.xyz+float3(0,0,.7))>3.2)return 1;float o=1;for(int i=0;i<8;i++){float3 d=u.cap[i].xyz-w;float l2=dot(d,d),r=u.cap[i].w;float nl=dot(n,d)/sqrt(l2+1e-5);o*=1-saturate(nl*.65+.35)*saturate(r*r/max(l2,r*r))*.82;}return o;}
float caust(float2 p,float t,texture2d<float>wv,float l){float a=wv.sample(RS,p*.19+float2(t*.021,t*.013)+.03*wv.sample(RS,p*.05+t*.01).xy,level(l)).w,b=wv.sample(RS,p*.23-float2(t*.017,t*-.022)+.37,level(l)).w;return pow(saturate(min(a,b)*1.25),2.2)*4.2;}
// light under water: dimmer, bluer, and drawn together in moving lines
float3 deep(float3 w,constant U&u,texture2d<float>wv,float3 sunv,thread float3&at){float d=wlev(w)-w.z;if(d<=0||w.z>1.42||(w.z>0&&!inpond(w))){at=1;return sunv;}at=exp(-SIG*d*1.15);float c=caust(w.xy+u.sun.xy/u.sun.z*d*.7,u.eye.w,wv,saturate(d*.35)*2.);return sunv*exp(-SIG*d*1.3)*mix(1.,.74+.42*c,saturate(d*2.2));}
float3 envs(texture2d_array<float>e,constant U&u,float3 d,float lod){float2 q=float2(.5+atan2(d.x,d.y)/6.2831853,.5-asin(clamp(d.z,-1.,1.))/3.1415927);float3 a=e.sample(WS,q,uint(u.env.x),level(lod)).rgb;return u.env.z>.001?mix(a,e.sample(WS,q,uint(u.env.y),level(lod)).rgb,u.env.z):a;}
float flick(float t,float k){return .80+.13*sin(t*11.3+k)+.09*sin(t*17.9+k*2.1)+.07*sin(t*29.7+k*.7)+.05*sin(t*5.1);}
constant float3 FIREC=float3(1.75,.78,.20);
// ---- stone ------------------------------------------------------------------------------------------------------------------------
struct VR{packed_float3 p;packed_short2 n;packed_half4 e;packed_uchar4 a,b,t;};
struct R{float4 pos[[position]];float3 w,n;float4 e,a,b,t;float2 uv;float3 c,q;};
float3 oct(float2 f){float3 n=float3(f,1-abs(f.x)-abs(f.y));float t=saturate(-n.z);n.xy+=float2(n.x>=0?-t:t,n.y>=0?-t:t);return normalize(n);}
vertex R vrock(uint i[[vertex_id]],const device VR*v[[buffer(0)]],constant U&u[[buffer(1)]]){VR a=v[i];R o;o.w=a.p;o.pos=u.vp*float4(o.w,1);o.n=oct(max(float2(short2(a.n))/32767.,-1.));o.e=float4(half4(a.e));uchar4 A=uchar4(a.a);o.a=float4(A)/255.;o.b=float4(uchar4(a.b))/255.;o.t=float4(uchar4(a.t))/255.;o.uv=float2(as_type<half2>(A));float4 c=u.cv*float4(o.w,1),p=u.pv*float4(o.w,1);o.c=c.xyw;o.q=p.xyw;return o;}
struct Fo{float4 c[[color(0)]];float2 v[[color(1)]];};
float2 vel(float3 c,float3 q){return(c.xy/c.z-q.xy/q.z)*float2(.5,-.5);}
struct SM{float3 al;float h;float3 n;float ro,ao;};
SM get(texture2d_array<float>A,texture2d_array<float>B,uint L,float2 uv,float2 dx,float2 dy){float4 a=A.sample(RS,uv,L,gradient2d(dx,dy)),b=B.sample(RS,uv,L,gradient2d(dx,dy));SM m;m.al=a.rgb*a.rgb;m.h=a.a;float2 n=b.xy*2-1;m.n=float3(n,sqrt(saturate(1-dot(n,n))));m.ro=b.z;m.ao=b.w;return m;}
SM mixs(SM a,SM b,float k){a.al=mix(a.al,b.al,k);a.h=mix(a.h,b.h,k);a.n=mix(a.n,b.n,k);a.ro=mix(a.ro,b.ro,k);a.ao=mix(a.ao,b.ao,k);return a;}
SM side(texture2d_array<float>A,texture2d_array<float>B,uint L,float s,float3 p,float3 ng,float3 n,float3 dx,float3 dy,float amp){            // two best projections
 float3 a=abs(ng);float3 w=pow(a,float3(6));float lo=min(w.x,min(w.y,w.z));w=max(w-lo*1.05,0.);w/=w.x+w.y+w.z;SM o;o.al=0;o.h=0;o.n=0;o.ro=0;o.ao=0;float k=1/s;
 if(w.x>.004){SM m=get(A,B,L,p.yz*float2(k,-k),dx.yz*float2(k,-k),dy.yz*float2(k,-k));float3 t=float3(abs(m.n.z)*n.x,m.n.x*amp+n.y,m.n.y*amp+n.z);o.al+=m.al*w.x;o.h+=m.h*w.x;o.n+=t*w.x;o.ro+=m.ro*w.x;o.ao+=m.ao*w.x;}
 if(w.y>.004){SM m=get(A,B,L,p.xz*float2(k,-k)+.31,dx.xz*float2(k,-k),dy.xz*float2(k,-k));float3 t=float3(m.n.x*amp+n.x,abs(m.n.z)*n.y,m.n.y*amp+n.z);o.al+=m.al*w.y;o.h+=m.h*w.y;o.n+=t*w.y;o.ro+=m.ro*w.y;o.ao+=m.ao*w.y;}
 if(w.z>.004){SM m=get(A,B,L,p.xy*float2(k,-k)+.67,dx.xy*float2(k,-k),dy.xy*float2(k,-k));float3 t=float3(m.n.x*amp+n.x,m.n.y*amp+n.y,abs(m.n.z)*n.z);o.al+=m.al*w.z;o.h+=m.h*w.z;o.n+=t*w.z;o.ro+=m.ro*w.z;o.ao+=m.ao*w.z;}
 return o;}
SM flat_(texture2d_array<float>A,texture2d_array<float>B,uint L,float s,float3 p,float3 n,float3 dx,float3 dy,float amp){float k=1/s;SM m=get(A,B,L,p.xy*float2(k,-k),dx.xy*float2(k,-k),dy.xy*float2(k,-k));m.n=float3(m.n.x*amp+n.x,m.n.y*amp+n.y,abs(m.n.z)*n.z);return m;}
// earth and leaves lie flat; where the ground breaks off they hang down the side, and on a wall they do not hold at all
SM drape(texture2d_array<float>A,texture2d_array<float>B,uint L,float s,float3 p,float3 g,float3 n,float3 dx,float3 dy){SM m=flat_(A,B,L,s,p,n,dx,dy,1.);float v=smoothstep(.72,.50,abs(g.z));if(v>.01)m=mixs(m,side(A,B,L,s,p,normalize(float3(g.xy,g.z*.2)),n,dx,dy,1.),v);return m;}
float wvn(float3 p){return vn(p)*.65+vn(p*2.3+3)*.35;}
float cov(float w,float h,float c){return smoothstep(.5-c,.5+c,w+(h-.5)*.55*saturate(w*8)*saturate((1-w)*8));}
fragment Fo frock(R i[[stage_in]],bool ff[[front_facing]],constant U&u[[buffer(1)]],texture2d_array<float>A[[texture(0)]],texture2d_array<float>B[[texture(1)]],depth2d<float>sh[[texture(2)]],depth2d<float>rs[[texture(3)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]],texture2d_array<float>ev[[texture(8)]],texture2d<float>wv[[texture(9)]]){
 Pr pr{pa,pb,pq,pd};float3 w=i.w,N=normalize(i.n),V=u.eye.xyz-w;float dist=length(V);V/=dist;float3 dx=dfdx(w)*u.env.w,dy=dfdy(w)*u.env.w;bool wood=i.b.w>.5;SM m;float moss,wet;
 if(wood){float2 q=float2(i.uv.x*1.6,i.uv.y*.8);float2 x=dfdx(q)*u.env.w,y=dfdy(q)*u.env.w;m=get(A,B,7,q,x,y);bool vine=i.b.z>.15&&i.b.z<.7;float3 T=normalize(cross(N,float3(.13,.21,.96)));float3 b=cross(N,T);m.n=N*m.n.z+(T*m.n.x+b*m.n.y)*1.1;moss=i.b.x;wet=i.b.y;m.al*=mix(.75,1.25,i.t.x);if(i.b.z>1.5/255.*100.&&i.b.z>.7)m.al*=float3(1.15,1.1,1.);(void)vine;
  if(moss>.02){SM g=flat_(A,B,2,1.1,w+N*.1,N,dx,dy,1.);m=mixs(m,g,cov(moss,1-m.h*.8,.18));}}
 else{float cv=i.b.x,cu=i.b.z;wet=i.b.y;moss=i.a.z;uint L=cu>.5?6:cv>.5?5:4;float s=cu>.5?1.5:cv>.5?2.6:3.0;float3 Ng=normalize(cross(dx,dy));Ng=dot(Ng,N)<0?-Ng:Ng;Ng=normalize(mix(N,Ng,.55));m=side(A,B,L,s,w,Ng,N,dx,dy,1.15);if(cu<.5&&cv>.03&&cv<.97){SM b=side(A,B,cv>.5?4:5,cv>.5?3.0:2.6,w,Ng,N,dx,dy,1.);m=mixs(m,b,cv>.5?1-cv:cv);}
  // the same stone, seen eight times larger, so that no patch repeats
  {float3 a=abs(N);float2 q=(a.z>a.x&&a.z>a.y)?w.xy:a.x>a.y?w.yz:w.xz;float4 z=A.sample(RS,q*float2(1,-1)/(s*6.3),L);float3 k=z.rgb*z.rgb/(L==6?float3(.263,.251,.195):L==5?float3(.285,.227,.159):float3(.403,.358,.287));m.al*=mix(float3(1),k,.55);m.h=mix(m.h,z.a,.15);}
  float4 t=i.t;m.al*=mix(float3(1),float3(.30,.295,.285),t.x*smoothstep(.0,.6,t.x+.45*(.6-m.h)));m.al*=mix(float3(1),float3(1.12,.80,.52),t.y*.62);m.al*=1+.26*t.z;m.al=mix(m.al,m.al*float3(.36,.50,.20),t.w*.85);
  float hold_=smoothstep(.10,.42,abs(Ng.z));float k;if((k=i.a.y*hold_)>.02){SM g=drape(A,B,1,1.6,w,Ng,N,dx,dy);m=mixs(m,g,cov(k,1-m.h*.6,.16));}
  if((k=i.a.x*hold_)>.02){SM g=drape(A,B,0,1.6,w,Ng,N,dx,dy);m=mixs(m,g,cov(k,mix(g.h,1-m.h,.5),.15));}
  if((k=i.a.w)>.02){SM g=drape(A,B,3,1.2,w,Ng,N,dx,dy);if(w.z<-.05)g.al*=float3(1.25,1.2,1.05);m=mixs(m,g,cov(k,g.h,.10));}
  if(moss>.02){SM g=drape(A,B,2,1.3,w+N*.13,Ng,N,dx,dy);{float a=wvn(w*.9),b=wvn(w*3.1+7),f=wvn(w*11.3+3);g.al*=mix(float3(1.30,1.08,1.0),float3(.84,.90,.66),saturate(moss))*mix(.55,1.15,a)*mix(.72,1.18,b);float mv=saturate(moss*1.05-.42*(1-a)*(1-moss*.4)-.25*b*(1-moss)+(f-.5)*.75*saturate(4*moss*(1-moss)+.12));m.al*=mix(float3(1),float3(.56,.60,.42),smoothstep(.04,.45,mv)*.8);m=mixs(m,g,cov(mv,1-m.h*.8,mix(.13,.26,saturate(dist*.045))));}}}
 float3 n=normalize(m.n);if(dot(n,V)<.02)n=normalize(n+V*(.02-dot(n,V)));float fade=saturate(dist*.02);n=normalize(mix(n,N,fade*.5));
 float pud=wet*saturate(1.1-m.h*.5);m.al*=mix(1.,.50,pud);m.ro=mix(m.ro,.20,pud*.85);float ro=clamp(m.ro,.08,1.);
 float fi;float3 P0=amb(w+N*.55,N,pr,u,fi);float l0=dot(P0,LUM);float fj;float l1=dot(amb(w+N*.55,n,pr,u,fj),LUM);float dr=clamp((l1+.004)/(l0+.004),.35,2.2);float ca=caps(w,n,u);float3 E=i.e.rgb*dr*m.ao*ca;
 float s=dot(N,u.sun.xyz)>-.15?shadow(sh,w,N,u,i.pos.xy,8,2.1)*botsh(rs,w,N,u,i.pos.xy):0;float3 at;float3 S=deep(w,u,wv,SUNC*s,at);E*=mix(at,float3(1),.25);
 // light thrown back by the water on the walls above it
 if(w.z>0&&w.z<6&&w.y>27&&w.y<52){float c=caust(w.xy*.8+w.z*float2(.5,.33),u.eye.w*1.2,wv,0.);E+=float3(.55,.72,.62)*c*.20*exp(-w.z*.55)*saturate(.65-n.z)*dot(i.e.rgb,LUM);}
 float nl=saturate(dot(n,u.sun.xyz)),nv=saturate(dot(n,V))+1e-3;float3 c=m.al*(S*nl*mix(.55,1.,m.ao)+E);float ambf=dot(m.al*E,LUM);
 float2 fg=ab(ro,nv);float3 r=reflect(-V,n);float so=saturate(pow(nv+m.ao*ca,exp2(-16*ro-1))-1+m.ao*ca);float3 sp=envs(ev,u,r,ro*5.5);float el=dot(envs(ev,u,N,6.),LUM);sp*=clamp(dot(E,LUM)/max(el,.004),.05,2.2)*(.04*fg.x+fg.y)*so*at;c+=sp;ambf+=dot(sp,LUM);
 c+=S*nl*ggx(n,V,u.sun.xyz,max(ro,.16))*.04*3.1416*.32;
 if(w.y<28&&w.z>4)for(int j=0;j<2;j++){float3 d=u.fire[j].xyz+float3(0,0,.55)-w;float l=length(d);if(l<9){d/=l;float a=flick(u.eye.w,j*3.)*.55/(l*l*.35+.6)*smoothstep(9.,5.,l)*saturate(dot(n,d))*smoothstep(.0,.35,N.z+.25);float3 x=m.al*FIREC*a*m.ao*ca;c+=x;ambf+=dot(x,LUM)*.5;}}
 c+=m.al*i.e.w*FIREC*flick(u.eye.w,0.)*.16*mix(1.,.6+.8*saturate(dot(n,normalize((distance(w,u.fire[0].xyz)<distance(w,u.fire[1].xyz)?u.fire[0].xyz:u.fire[1].xyz)-w))),.8)*m.ao*ca;
 Fo o;o.c=float4(c,ambf/max(1e-4,dot(c,LUM)));o.v=vel(i.c,i.q);return o;}
struct SV{float4 pos[[position]];float2 uv;float k;};
vertex SV vsrock(uint i[[vertex_id]],const device VR*v[[buffer(0)]],constant float4x4&m[[buffer(1)]]){SV o;o.pos=m*float4(float3(v[i].p),1);o.pos.z=max(o.pos.z,0.);o.uv=0;o.k=0;return o;}
// ---- plants -----------------------------------------------------------------------------------------------------------------------
struct VP{packed_float3 p,n;packed_float2 uv;float sw,x,ao,hue;};struct IN{packed_float3 p;float s;float4 q;float type,rnd,bend,sun;};
struct L{float4 pos[[position]];float3 w,n,e,b;float2 uv;float ao,hue,rnd;float3 c,q;};
float3 qr(float4 q,float3 v){return v+2*cross(q.xyz,cross(q.xyz,v)+q.w*v);}
float3 sway(float3 w,float3 base,float k,float t,constant U&u,float ty){if(k<=0)return w;if(ty>10.5&&ty<11.5){float a=t*.9+base.x*.7+base.y*.5+k*2.2;return w+float3(.22*sin(a),.14*cos(a*.8+1),-.03)*k;}
 float g=vn(float3(base.xy*.13-float2(t*.55,t*.30),t*.05));g=.25+1.6*g*g;float in=base.y<26?.12:1;float a=t*2.1+dot(base.xy,float2(1.3,.9));float3 d=float3(.055*sin(a)+.05*g,.040*sin(a*1.31+1)+.035*g,0)*g+.012*sin(t*7.3+w.x*9+float3(0,2,4)+w.z*7);w+=d*k*in*u.ex.x*(ty>8.5&&ty<10.5?.9:ty==8?2.4:1.);w.z-=length(d)*k*.25*in;
 float3 r=w-(u.pos.xyz+float3(0,0,.35));float l=length(r.xy);float q=saturate(1-l/.62)*saturate(1.6-abs(r.z));w.xy+=r.xy/max(l,.05)*q*.34*saturate(k*2+.1);w.z-=q*.12*saturate(k*2);return w;}
vertex L vplant(uint i[[vertex_id]],uint k[[instance_id]],const device VP*v[[buffer(0)]],constant U&u[[buffer(1)]],const device IN*ins[[buffer(2)]],const device uint*ids[[buffer(3)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]]){VP a=v[i];IN n=ins[ids[k]];L o;float3 p=float3(n.p);float3 w=p+qr(n.q,float3(a.p)*n.s);float3 w0=w;w=sway(w,p,a.sw*n.s,u.eye.w,u,n.type);float3 wo=w+(sway(w0,p,a.sw*n.s,u.eye.w-1./60,u,n.type)-w);o.w=w;o.n=qr(n.q,float3(a.n));o.pos=u.vp*float4(w,1);o.uv=a.uv;o.ao=a.ao;o.hue=a.hue;o.rnd=n.rnd;Pr pr{pa,pb,pq,pd};float f;float3 up=n.type>8.5&&n.type<10.5?o.n:normalize(o.n+float3(0,0,.7));o.e=amb(w+float3(0,0,.12),up,pr,u,f);o.b=amb(w+float3(0,0,.12),-o.n,pr,u,f);o.c=(u.cv*float4(w,1)).xyw;o.q=(u.pv*float4(wo,1)).xyw;return o;}
bool leafcut(float2 uv,texture2d<float>a,float2 px){if(uv.x>1.5)return false;return a.sample(AS,uv,bias(-.6)).a<.5;}
fragment Fo fplant(L i[[stage_in]],bool ff[[front_facing]],constant U&u[[buffer(1)]],texture2d<float>A[[texture(0)]],texture2d<float>B[[texture(1)]],depth2d<float>sh[[texture(2)]],depth2d<float>rs[[texture(3)]],texture2d_array<float>ev[[texture(8)]],texture2d<float>wv[[texture(9)]],texture2d_array<float>MA[[texture(10)]]){
 float3 al,n=normalize(i.n),V=u.eye.xyz-i.w;float dist=length(V);V/=dist;float ro=.48,tr=1,ao=i.ao;if(dist<.55&&ign(i.pos.xy,u.sun.w)>smoothstep(.22,.55,dist))discard_fragment();
 if(i.uv.x<1.5){float4 a=A.sample(AS,i.uv,bias(-.6));if(a.a<.5)discard_fragment();float4 b=B.sample(AS,i.uv,bias(-.4));al=a.rgb*a.rgb;float3 dp1=dfdx(i.w),dp2=dfdy(i.w);float2 d1=dfdx(i.uv),d2=dfdy(i.uv);float3 q=cross(dp2,n),r=cross(n,dp1);float3 T=q*d1.x+r*d2.x,Bt=-(q*d1.y+r*d2.y);float k=rsqrt(max(max(dot(T,T),dot(Bt,Bt)),1e-20));float2 t=b.xy*2-1;n=normalize(n+(T*t.x+Bt*t.y)*k*.85);ao*=mix(.6,1.,b.z);float h=fract(i.hue*3.7+i.rnd*5.1);if(i.hue<2)al*=mix(float3(.74,.92,.70),float3(1.30,1.12,.86),h)*(.80+.40*fract(i.rnd*9.7));else if(i.hue<2.99&&i.uv.y<.99)al*=mix(.7,1.3,h);if(i.hue>=2&&i.uv.x>.25&&i.uv.x<.5&&i.uv.y<1)al=dot(al,LUM)*float3(2.1,1.45,.62);tr=i.hue>=2?.35:1.;}
 else if(i.uv.x<2.5){al=MA.sample(RS,i.w.xy*.7+i.rnd,3).rgb;al*=al*mix(.75,1.35,fract(i.rnd*7));ro=.8;tr=0;if(i.w.z<.1&&i.w.y<60)ro=.35;}
 else{float y=i.uv.y;float h=fract(i.hue*3.1+i.rnd*3.3);if(i.hue>=3){al=mix(float3(.012,.030,.012),mix(float3(.050,.095,.022),float3(.085,.085,.020),h),y);ro=.4;}else{al=mix(float3(.030,.048,.012),mix(float3(.085,.135,.026),float3(.150,.150,.045),h*h),pow(y,.8));if(h>.93)al=mix(al,float3(.27,.21,.10),.8);ro=.42;}}
 if(i.uv.x>1.5&&i.uv.x<2.5){if(dot(n,V)<0)n=-n;}else if(!ff)n=-n;float s=shadow(sh,i.w,float3(0,0,1),u,i.pos.xy,5,2.4)*botsh(rs,i.w,float3(0,0,1),u,i.pos.xy);float3 at;float3 S=deep(i.w,u,wv,SUNC*s,at);float nl=dot(n,u.sun.xyz);float ca=mix(1.,caps(i.w,float3(0,0,1),u),.6);
 float3 E=i.e*ao*at*ca,Eb=i.b*ao*at*ca;float3 tc=al*float3(1.25,1.55,.45);float fw=pow(saturate(dot(-V,u.sun.xyz)),4.);float3 c=al*(S*saturate(nl)*mix(.45,1.,ao)+E)+tc*tr*(S*saturate(-nl)*(.62+1.3*fw)*mix(.5,1.,ao)+Eb*.5);float am=dot(al*E+tc*tr*Eb*.5,LUM);
 float nv=saturate(dot(n,V))+1e-3;float2 fg=ab(ro,nv);float3 r=reflect(-V,n);float3 sp=envs(ev,u,r,ro*5.5)*(.04*fg.x+fg.y)*ao*at;float el=dot(envs(ev,u,float3(0,0,1),6.),LUM);sp*=clamp(dot(i.e,LUM)/max(el,.004),.05,1.6)*.8;c+=sp+S*saturate(nl)*ggx(n,V,u.sun.xyz,ro)*.05;
 Fo o;o.c=float4(c,am/max(1e-4,dot(c,LUM)));o.v=vel(i.c,i.q);return o;}
vertex SV vsplant(uint i[[vertex_id]],uint k[[instance_id]],const device VP*v[[buffer(0)]],constant float4x4&m[[buffer(1)]],const device IN*ins[[buffer(2)]]){IN n=ins[k];SV o;o.pos=m*float4(float3(n.p)+qr(n.q,float3(v[i].p)*n.s),1);o.pos.z=max(o.pos.z,0.);o.uv=v[i].uv;o.k=0;return o;}
fragment void fsplant(SV i[[stage_in]],texture2d<float>a[[texture(0)]]){if(i.uv.x<1.5&&a.sample(AS,i.uv).a<.45)discard_fragment();}
// ---- the robot --------------------------------------------------------------------------------------------------------------------
struct VB{packed_float3 p,n,c,e;float g;};struct MB{float4x4 m,o;float4 q;};
struct Bo{float4 pos[[position]];float3 w,n,c,e,l,ln;float3 cc,qq;};
vertex Bo vbot(uint i[[vertex_id]],const device VB*v[[buffer(0)]],constant U&u[[buffer(1)]],constant MB&m[[buffer(2)]]){VB a=v[i];Bo o;float4 w=m.m*float4(float3(a.p),1);o.w=w.xyz;o.pos=u.vp*w;o.n=(m.m*float4(float3(a.n),0)).xyz;o.c=a.c;o.e=a.e;o.l=a.p;o.ln=a.n;o.cc=(u.cv*w).xyw;o.qq=(u.pv*(m.o*float4(float3(a.p),1))).xyw;return o;}
vertex SV vsbot(uint i[[vertex_id]],const device VB*v[[buffer(0)]],constant float4x4&s[[buffer(1)]],constant MB&m[[buffer(2)]]){SV o;o.pos=s*(m.m*float4(float3(v[i].p),1));o.uv=0;o.k=0;return o;}
fragment Fo fbot(Bo i[[stage_in]],constant U&u[[buffer(1)]],constant MB&m[[buffer(2)]],depth2d<float>sh[[texture(2)]],depth2d<float>rs[[texture(3)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]],texture2d_array<float>ev[[texture(8)]],texture2d<float>wv[[texture(9)]],texture2d<float>we[[texture(11)]],texture2d<float>gr[[texture(12)]],texture2d<float>dc[[texture(13)]]){
 Pr pr{pa,pb,pq,pd};BM k=botm(i.c.x,i.c.y,i.c.z,i.l,normalize(i.ln),i.e,we,gr,dc,-1.,m.q.x,m.q.y,u.eye.w);float3 N=normalize(i.n),V=normalize(u.eye.xyz-i.w);float3 n=normalize(N+(m.m*float4(k.n,0)).xyz);if(dot(n,V)<0)n=normalize(n-1.02*dot(n,V)*V);
 float wet=u.pos.w;if(wet>.01){float dr=gr.sample(RS,i.l.xz*3.1+i.l.y).x*.6+gr.sample(RS,i.l.xz*9.+i.l.y*3).y;k.ro=mix(k.ro,max(.05,k.ro*.45),wet*.8);k.b*=mix(1.,.82,wet*(1-k.metal));n=normalize(n+(dr-.5)*.10*wet*float3(.4,.5,.3));}
 float nv=saturate(dot(n,V))+1e-3;float3 f0=mix(float3(.045),k.b,k.metal),df=k.b*(1-k.metal);float s=shadow(sh,i.w,N,u,i.pos.xy,8,2.2)*botsh(rs,i.w,N,u,i.pos.xy);float3 at;float3 S=deep(i.w,u,wv,SUNC*s,at);
 float fi;float3 E=amb(i.w+N*.12,n,pr,u,fi)*at*k.ao;float so=saturate(pow(nv+k.ao,exp2(-16*k.ro-1))-1+k.ao);float3 r=reflect(-V,n);float ff;float3 lr=amb(i.w+r*.45,r,pr,u,ff);float2 q=ab(k.ro,nv);float el=dot(envs(ev,u,r,6.),LUM);float g=clamp(dot(lr,LUM)/max(el,.01),.12,2.6);float3 c=df*E;float3 sp=envs(ev,u,r,k.ro*5.5)*g*at*so;c+=sp*(f0*q.x+q.y);
 float nf=saturate(dot(N,V));float3 rf=reflect(-V,N);float fc=k.cc*(.04+.96*pow(1-nf,5.));c=c*(1-fc*.6)+envs(ev,u,rf,.4)*g*fc*so*at;float am=dot(c,LUM);
 float nl=saturate(dot(n,u.sun.xyz));float a=max(k.ro,.17);c+=(df+f0*ggx(n,V,u.sun.xyz,a)*.95*k.mic)*nl*S*mix(.6,1.,k.ao)+k.cc*.04*ggx(N,V,u.sun.xyz,.12)*saturate(dot(N,u.sun.xyz))*S;
 for(int j=0;j<2;j++){float3 d=u.fire[j].xyz-i.w;float l=length(d);d/=l;float at2=flick(u.eye.w,j*3.)*2.6/(l*l+.25)*smoothstep(8.,5.,l);c+=(df*saturate(dot(n,d))+f0*ggx(n,V,d,max(k.ro,.28))*saturate(dot(n,d))*.7)*FIREC*at2*k.ao;}
 // a soft light that travels with the camera keeps the figure readable
 float3 kl=normalize(V+float3(.3,-.1,.6));float kd=saturate(dot(n,kl));float3 ks=lr*.35+.012;c+=(df*.5+f0*ggx(n,V,kl,max(k.ro,.34))*.55)*kd*ks*at*k.ao;c+=k.em*mix(.55,1.3,saturate(dot(lr,LUM)));
 Fo o;o.c=float4(c,.75*am/max(1e-4,dot(c,LUM)));o.v=vel(i.cc,i.qq);return o;}
// ---- fish -------------------------------------------------------------------------------------------------------------------------
struct VF{packed_float3 p,n;float k,v;};
vertex Bo vfish(uint i[[vertex_id]],uint id[[instance_id]],const device VF*v[[buffer(0)]],constant U&u[[buffer(1)]],const device float4*f[[buffer(2)]]){VF a=v[i];float4 A=f[id*2],B=f[id*2+1];float3 p=float3(a.p)*A.w;float s=B.w;float ph=u.eye.w*s+id*1.7;float wv=sin(ph-p.y/A.w*7.)*(.02+.11*pow(saturate(.55-p.y/A.w),1.6))*A.w;p.x+=wv;float3 F=normalize(B.xyz);float3 X=normalize(cross(F,float3(0,0,1))),Z=cross(X,F);Bo o;o.w=A.xyz+X*p.x+F*p.y+Z*p.z;o.pos=u.vp*float4(o.w,1);float3 n=float3(a.n);o.n=X*n.x+F*n.y+Z*n.z;o.c=float3(a.k,a.v,fract(id*.377));o.e=0;o.l=float3(a.p);o.ln=n;o.cc=(u.cv*float4(o.w,1)).xyw;o.qq=(u.pv*float4(o.w,1)).xyw;return o;}
fragment Fo ffish(Bo i[[stage_in]],bool ff[[front_facing]],constant U&u[[buffer(1)]],depth2d<float>sh[[texture(2)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]],texture2d<float>wv[[texture(9)]]){Pr pr{pa,pb,pq,pd};float3 n=normalize(i.n);if(i.c.x>.5&&!ff)n=-n;float3 V=normalize(u.eye.xyz-i.w);float z=i.l.z;float kind=step(.62,i.c.z);float band=kind>.5?smoothstep(.45,.55,fract(i.l.y*5.2+.2)):smoothstep(.012,.0,abs(z-.012));float3 back=mix(float3(.10,.13,.12),float3(.55,.34,.04),kind),bel=mix(float3(.62,.66,.62),float3(.80,.66,.30),kind);float3 al=mix(bel,back,smoothstep(-.03,.045,z));al=mix(al,kind>.5?float3(.03,.03,.04):float3(.16,.42,.50),band*.85);float sc=vn(float3(i.l.y*190,i.l.z*150,0));al*=.8+.4*sc;if(i.c.x>.5){al=mix(back,bel,.4)*(.7+.5*fract(i.c.y*9.));}
 float e=length(i.l.yz-float2(.148,.012));al=mix(al,float3(.75,.7,.5),smoothstep(.0125,.0115,e));al=mix(al,float3(.004),smoothstep(.0085,.0075,e));float s=shadow(sh,i.w,float3(0,0,1),u,i.pos.xy,4,2.);float3 at;float3 S=deep(i.w,u,wv,SUNC*s,at);float f;float3 E=amb(i.w,n,pr,u,f)*at;float nl=saturate(dot(n,u.sun.xyz));float3 c=al*(S*nl+E*1.2)+(S*ggx(n,V,u.sun.xyz,.25)*nl+E*pow(1-saturate(dot(n,V)),3.)*.6)*.22;Fo o;o.c=float4(c,.5);o.v=vel(i.cc,i.qq);return o;}
// ---- sky --------------------------------------------------------------------------------------------------------------------------
struct Qv{float4 pos[[position]];float2 uv;};
vertex Qv vq(uint i[[vertex_id]]){Qv o;float2 p=float2((i<<1)&2,i&2);o.pos=float4(p*2-1,1,1);o.uv=float2(p.x,1-p.y);return o;}
float3 skyc(float3 d,texture2d<float>s,float l){float az=atan2(d.x,d.y)/6.2831853+.5,el=asin(clamp(d.z,-1.,1.));return s.sample(WS,float2(az,(1.5707963-el)/1.7453293),level(l)).rgb;}
fragment Fo fsky(Qv i[[stage_in]],constant U&u[[buffer(1)]],texture2d<float>s[[texture(0)]]){float4 a=u.ivp*float4(i.uv*float2(2,-2)+float2(-1,1),.995,1);float3 d=normalize(a.xyz/a.w-u.eye.xyz);float3 c=min(skyc(d,s,0.),30.)*float3(.86,.93,1.06);float4 w=float4(u.eye.xyz+d*900,1);float4 x=u.cv*w,y=u.pv*w;Fo o;o.c=float4(c,0);o.v=vel(x.xyw,y.xyw);return o;}
// ---- after the solid things -------------------------------------------------------------------------------------------------------
float3 wpos(float2 uv,float z,constant U&u){z=min(z,.99995);float4 a=u.ivp*float4(uv*float2(2,-2)+float2(-1,1),z,1);return a.xyz/a.w;}
float lz(float z){return .06/(max(1-z,1e-7));}                                                          // far plane is far away: reversed not needed
fragment float fssao(Qv i[[stage_in]],constant U&u[[buffer(1)]],depth2d<float>dp[[texture(0)]]){i.uv+=u.res.zw*.25;float z=dp.sample(PS,i.uv);if(z>=1)return 1;float3 p=wpos(i.uv,z,u);float2 e=u.res.zw*1.5;float3 r1=wpos(i.uv+float2(e.x,0),dp.sample(PS,i.uv+float2(e.x,0)),u)-p,l1=p-wpos(i.uv-float2(e.x,0),dp.sample(PS,i.uv-float2(e.x,0)),u);float3 r2=wpos(i.uv+float2(0,e.y),dp.sample(PS,i.uv+float2(0,e.y)),u)-p,l2=p-wpos(i.uv-float2(0,e.y),dp.sample(PS,i.uv-float2(0,e.y)),u);float3 a=dot(r1,r1)<dot(l1,l1)?r1:l1,b=dot(r2,r2)<dot(l2,l2)?r2:l2;float3 n=normalize(cross(b,a));float d=distance(p,u.eye.xyz);if(dot(n,u.eye.xyz-p)<0)n=-n;float R=clamp(d*.12,.18,.75);float rs=R/d*.95;rs=min(rs,.16);float an=ign(i.pos.xy,u.sun.w)*6.2832,o=0;for(int k=0;k<10;k++){float t=(k+.5)/10;float2 q=float2(cos(an+k*2.39996),sin(an+k*2.39996)*u.res.x*u.res.w)*rs*t;float2 v=i.uv+q;float3 s=wpos(v,dp.sample(PS,v),u)-p;float l=length(s);o+=saturate(dot(s,n)/l-.10-.004*d/max(l,.02))*saturate(1.3-l/R);}return saturate(1-o*.20);}
float3 amb2(float3 w,float3 d,Pr p,constant U&u,thread float&fire){float3 c=pc(w,u);float4 a=p.a.sample(LS,c,level(0)),b=p.b.sample(LS,c,level(0));fire=b.z;float3 C=p.c.sample(LS,c,level(0)).rgb,D=p.d.sample(LS,c,level(0)).rgb;return .5*(C*lumd(a,b,float3(0,0,1))+mix(D,C,smoothstep(-.8,.8,-d.z))*lumd(a,b,-d));}
float hg(float c,float g){return(1-g*g)/(12.566*pow(1+g*g-2*g*c,1.5));}
float haze(float3 p,constant U&u,thread float&fire){fire=0;float t=u.eye.w;if(p.y<27.5&&p.z>4){float n=vn(p*float3(.9,.9,1.4)+float3(t*.06,-t*.10,t*.02));return .010+.034*n*n;}
 float d=.0016+.0050*exp(-max(p.z-.3,0.)*.7)*(p.y<56?1.:.45)*(.4+1.2*vn(p*.35+float3(t*.05,t*.12,0)));float3 q=p-float3(-16.6,70.3,2.6);d+=.16*exp(-dot(q*float3(.30,.26,.36),q*float3(.30,.26,.36)))*(.5+vn(p*.8-float3(0,0,t*.7)));q=float3(p.x+18.2+max(p.z-2,0.)*.47,p.y-70,0);d+=.055*exp(-dot(q.xy*float2(.55,.42),q.xy*float2(.55,.42)))*smoothstep(20.5,17.,p.z);return d;}
struct Vf{float4 c[[color(0)]];};
fragment float4 fvol(Qv i[[stage_in]],constant U&u[[buffer(1)]],depth2d<float>dp[[texture(0)]],depth2d<float>sh[[texture(2)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]],texture2d<float>wv[[texture(9)]]){
 Pr pr{pa,pb,pq,pd};i.uv+=u.res.zw*.25;float z=dp.sample(PS,i.uv);float3 e=u.eye.xyz;float3 p=wpos(i.uv,min(z,.99995),u);float3 d=p-e;float L=length(d);d/=L;bool un=u.wat.x>.5;float mx=un?22.:75.;float far=min(L,mx);if(un&&d.z>.001)far=min(far,-e.z/d.z);int N=un?16:14;float j=ign(i.pos.xy,u.sun.w);float mu=dot(d,u.sun.xyz);float3 c=0;float T=1;float a0=0;
 for(int k=0;k<N&&T>.02;k++){float s=(k+j)/N;float t=far*mix(s,s*s,un?.55:.75),t2=far*mix((k+1+j)/N,((k+1+j)/N)*((k+1+j)/N),un?.55:.75);float dt=t2-t;float3 q=e+d*t;float4 v=u.sv*float4(q,1);float vis=any(abs(v.xy)>1)?1:sh.sample_compare(SS,v.xy*float2(.5,-.5)+.5,v.z-.0004);float fi;float3 A=amb2(q,d,pr,u,fi);
  if(un){float dz=max(-q.z,0.);float3 S=SUNC*3.1416*vis*exp(-SIG*dz*1.4)*(.10+2.1*pow(caust(q.xy*.55+u.sun.xy/u.sun.z*dz*.38,u.eye.w*.7,wv,1.),1.3));float den=.030;float3 ex=exp(-SIG*t);c+=T*ex*den*(S*(hg(dot(d,normalize(u.sun.xyz*float3(.75,.75,1.2))),.55)*1.1+.03)+A*.9*exp(-SIG*dz*1.1))*dt;T*=exp(-den*dt*.8);}
  else{if(q.z<wlev(q))break;float f;float den=haze(q,u,f);float3 S=SUNC*3.1416*vis*(hg(mu,.55)*.75+hg(mu,-.15)*.25);float3 F=FIREC*fi*.10*flick(u.eye.w,0.);c+=T*den*(S+A+F)*dt;T*=exp(-den*dt);}
 }(void)a0;return float4(c,T);}
// the noise of both passes is spread so that every 3 x 3 block holds all its values: their mean, taken where the depth agrees, has none of it
struct So{float a[[color(0)]];float4 v[[color(1)]];};
fragment So fsoft(Qv i[[stage_in]],constant U&u[[buffer(1)]],texture2d<float>ao[[texture(0)]],depth2d<float>dp[[texture(1)]],texture2d<float>vo[[texture(3)]]){float2 h=u.res.zw*2,q=i.uv,e=u.res.zw*.25;float D=lz(dp.sample(PS,q+e));float a=0,w=0;float4 v=0;for(int y=-1;y<2;y++)for(int x=-1;x<2;x++){float2 p=q+float2(x,y)*h;float d=lz(dp.sample(PS,p+e));float k=saturate(1.6-abs(d-D)/(D*.035+.03));if(x==0&&y==0)k=1;a+=k*ao.sample(PS,p).r;v+=k*vo.sample(PS,p);w+=k;}So o;o.a=a/w;o.v=v/w;return o;}
fragment float4 fcomp(Qv i[[stage_in]],constant U&u[[buffer(1)]],texture2d<float>c0[[texture(0)]],depth2d<float>dp[[texture(1)]],texture2d<float>ao[[texture(2)]],texture2d<float>vo[[texture(3)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]]){
 float4 c=c0.sample(PS,i.uv);float z=dp.sample(PS,i.uv);float D=lz(z);float a=0,ws=0;float4 V=0;float2 h=u.res.zw*2;float2 b=(floor(i.uv/h-.5)+.5)*h;for(int k=0;k<4;k++){float2 q=b+h*float2(k&1,k>>1);float d=lz(dp.sample(PS,q+u.res.zw*.25));float2 f=1-abs(i.uv-q)/h;float w=(f.x*f.y+.02)/(2e-3+abs(d-D)/D);a+=w*ao.sample(PS,q).r;V+=w*vo.sample(PS,q);ws+=w;}a/=ws;V/=ws;float3 o=c.rgb*(1-saturate(c.a)*(1-a))*mix(1.,.5+.5*a,.35);
 float3 e=u.eye.xyz,p=wpos(i.uv,z,u),d=p-e;float L=length(d);d/=L;float lw=0;float lv=0;if(u.wat.x>.5){lw=L;if(d.z>.001)lw=min(lw,-e.z/d.z);}else{float3 q=p;lv=wlev(q);if(z<1&&q.z<lv&&e.z>lv)lw=(lv-q.z)/max(.02,-d.z);}
 if(lw>0){Pr pr{pa,pb,pq,pd};float f;float3 m=u.wat.x>.5?e:p+float3(0,0,.5);float3 A=amb(float3(m.xy,lv+.6),float3(0,0,1),pr,u,f);float3 T=exp(-SIG*lw*1.05);float3 sc=float3(.013,.074,.100)*(A*2.2+.35);if(inpond(p))sc=float3(.05,.12,.10)*(A*2.+.3);o=o*T+sc*(1-exp(-lw*float3(.10,.13,.13)))*(u.wat.x>.5?1.:.95);}
 return float4(o*V.a+V.rgb,1);}
// ---- water ------------------------------------------------------------------------------------------------------------------------
struct Wv{float4 pos[[position]];float3 w;float3 c,q;};
vertex Wv vwater(uint i[[vertex_id]],constant U&u[[buffer(1)]],constant float4&r[[buffer(2)]],constant float&z[[buffer(3)]]){float2 k=float2(i==1||i==2||i==4,i==2||i==4||i==5);Wv o;o.w=float3(mix(r.xy,r.zw,k),z);o.pos=u.vp*float4(o.w,1);o.c=(u.cv*float4(o.w,1)).xyw;o.q=(u.pv*float4(o.w,1)).xyw;return o;}
float sq_(float x){return x*x;}
float2 rip(float2 p,constant U&u,thread float&foam){float2 g=0;foam=0;for(int k=0;k<8;k++){float4 r=u.rip[k];if(r.w<=0)continue;float2 d=p-r.xy;float l=length(d)+1e-3;float R=r.z*1.05;float x=l-R;float a=r.w*exp(-x*x*3.5)*exp(-r.z*.85)/(1+.35*l);g+=d/l*cos(x*11.)*a*.55;foam+=min(r.w*r.w*.30,1.6)*exp(-r.z*1.5)*exp(-sq_(l-R*.6)*2.5);}return g;}
fragment Fo fwater(Wv i[[stage_in]],constant U&u[[buffer(1)]],texture2d<float>c0[[texture(0)]],depth2d<float>dp[[texture(1)]],depth2d<float>sh[[texture(2)]],texture2d<float>vo[[texture(3)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]],texture2d_array<float>ev[[texture(8)]],texture2d<float>wv[[texture(9)]],texture2d<float>sk[[texture(10)]]){
 Pr pr{pa,pb,pq,pd};float2 uv=i.pos.xy*u.res.zw;float z=dp.sample(PS,uv);if(i.pos.z>z)discard_fragment();float3 V=u.eye.xyz-i.w;float dist=length(V);V/=dist;float t=u.eye.w;float2 p=i.w.xy;bool pond=i.w.z>.5;float am=pond?1.5:.85;
 float2 s=(wv.sample(RS,p*.055+float2(.006,.011)*t).xy-.5)*.55+(wv.sample(RS,p*.17-float2(.013,-.009)*t+.3).yx-.5)*.42+(wv.sample(RS,p*.53+float2(-.03,.026)*t).xy-.5)*.20;if(pond){float2 d=p-float2(-17.2,70);float l=length(d);s+=d/l*cos(l*9-t*9.)*.22*exp(-l*.38);}float fo;s=s*am*.62+rip(p,u,fo);s*=1/(1+dist*.018);float3 n=normalize(float3(-s,1));bool under=u.wat.x>.5;if(under)n=-n;
 float3 P=wpos(uv,z,u);float th=distance(P,i.w);float2 off=(u.cv*float4(n.x*1.,n.y*1.,0,0)).xy*float2(.5,-.5);float k=under?.42:saturate(th*.9)*.16;float2 q=uv+off*k/max(1.2,dist*(under?.35:.5));float zq=dp.sample(PS,q);float3 Pq=wpos(q,zq,u);if(!under&&Pq.z>i.w.z+.02){q=uv;Pq=P;}float3 R0=c0.sample(LS,q).rgb;
 float nv=saturate(dot(n,V));float fr;float3 r=reflect(-V,n);float3 rc;float3 out;
 if(under){float3 rd=refract(-V,n,1.333);float tir=dot(rd,rd)<.5?1:0;fr=tir>.5?1:.02+.98*pow(1-sqrt(saturate(1-1.777*(1-nv*nv))),5.);float f;float3 A=amb(float3(p,-.8),float3(0,0,1),pr,u,f);rc=float3(.018,.150,.160)*(A*2.4+.2);float4 h=u.cv*float4(i.w+r*3.,1);float2 hq=h.xy/h.w*float2(.5,-.5)+.5;if(h.w>0&&all(hq>0)&&all(hq<1))rc=mix(rc,c0.sample(LS,hq).rgb,.75*saturate(min(min(hq.x,1-hq.x),min(hq.y,1-hq.y))*8));float3 sky=zq>=1||tir<.5?mix(R0,skyc(tir>.5?float3(0,0,1):normalize(rd),sk,2.)*.9,zq>=1?1.:.0):R0;out=mix(sky*float3(.80,.97,1.),rc,saturate(fr));float3 vol=vo.sample(LS,uv).rgb;(void)vol;}
 else{fr=.02+.98*pow(1-nv,5.);r.z=abs(r.z);float f;float3 lr=amb(i.w+float3(0,0,.7)+r*1.2,r,pr,u,f);float el=dot(envs(ev,u,r,6.),LUM);rc=envs(ev,u,r,.6)*clamp(dot(lr,LUM)/max(el,.01),.3,2.);
  float3 o=i.w+float3(0,0,.01);float st=.35+dist*.02;float tt=st*ign(i.pos.xy,u.sun.w);float hit=0;float2 hq=0;for(int k=0;k<18;k++){tt+=st;st*=1.23;float4 h=u.cv*float4(o+r*tt,1);if(h.w<=.05)break;float2 a=h.xy/h.w*float2(.5,-.5)+.5;if(any(a<0)||any(a>1))break;float dz=lz(dp.sample(PS,a)),hz=h.w;if(hz>dz+.02&&hz<dz+st*1.6+.4){hq=a;hit=saturate(min(min(a.x,1-a.x),min(a.y,1-a.y))*12);break;}}if(hit>0)rc=mix(rc,c0.sample(LS,hq).rgb,hit);
  out=mix(R0,rc,fr);float sv=shadow(sh,i.w,float3(0,0,1),u,i.pos.xy,4,2.);out+=SUNC*3.*sv*ggx(n,V,u.sun.xyz,.10)*.02*saturate(dot(n,u.sun.xyz));
  float vd=max(0.,i.w.z-P.z);float fn=wv.sample(RS,p*.42+float2(t*.02,-t*.013)).z*.6+wv.sample(RS,p*1.3-float2(t*.03,t*.01)).z*.4;float edge=smoothstep(.16,.0,vd+.04*sin(t*1.3+p.x*2+p.y))*.55;if(pond){float l=length((p-float2(-17.4,70))*float2(1,.75));edge=max(edge,smoothstep(4.6,.6,l+1.4*fn-.6));}fo=saturate(edge*smoothstep(.35,.75,fn+edge*.35)+saturate(fo)*smoothstep(.30,.8,fn+fo*.4));float f2;float3 Ea=amb(i.w+float3(0,0,.5),float3(0,0,1),pr,u,f2);out=mix(out,(Ea+SUNC*sv*u.sun.z)*.82,fo*.85);}
 Fo o;o.c=float4(out,1);o.v=vel(i.c,i.q);return o;}
// ---- falling water, spray, dust ---------------------------------------------------------------------------------------------------
struct VW{packed_float3 p,n;float a,l,v,k;};struct Fv{float4 pos[[position]];float3 w,n;float4 k;};
vertex Fv vfall(uint i[[vertex_id]],const device VW*v[[buffer(0)]],constant U&u[[buffer(1)]]){VW a=v[i];Fv o;o.w=a.p;o.n=a.n;o.k=float4(a.a,a.l,a.v,a.k);o.pos=u.vp*float4(o.w,1);return o;}
fragment float4 ffall(Fv i[[stage_in]],constant U&u[[buffer(1)]],depth2d<float>dp[[texture(1)]],depth2d<float>sh[[texture(2)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]],texture2d<float>wv[[texture(9)]],texture2d<float>gr[[texture(12)]]){
 float t=u.eye.w;float ly=i.k.x,l=i.k.y,v=i.k.z,ed=i.k.w;float tau=l-t;float wob=.05*sin(tau*2.1+ly*3.)+.03*sin(tau*5.3+ly*9.);float x=ly+wob;
 float n1=gr.sample(RS,float2(x*.55,tau*.42)).x,n2=gr.sample(RS,float2(x*1.55+.31,tau*.95+.17)).x,n3=gr.sample(RS,float2(x*4.2+.6,tau*1.55)).x,n4=wv.sample(RS,float2(x*2.6,tau*2.3)).z;
 float fast=smoothstep(2.,9.,v);float d0=.34*n1+.36*n2+.30*n3;float body=smoothstep(.36+.06*fast,.62+.05*fast,d0);float lace=smoothstep(.45,.95,n4*.7+n3*.5)*.75;float a=saturate(mix(body,max(body*.85,lace),.45+.25*fast));
 a*=smoothstep(.02,.70,ed+(n2-.5)*.75);a=saturate(a*1.15);float d=lz(dp.sample(PS,i.pos.xy*u.res.zw))-(1/i.pos.w);a*=saturate(d*2.5);if(a<.006)discard_fragment();
 Pr pr{pa,pb,pq,pd};float f;float3 N=normalize(i.n);float3 E=amb(i.w+N*.7,N,pr,u,f)*1.25+amb(i.w+N*.4,float3(0,0,1),pr,u,f)*.55;float s=shadow(sh,i.w+N*.3,float3(1,0,0),u,i.pos.xy,4,3.);float th=saturate(d0*1.6-.35);
 float3 c=mix(float3(.52,.66,.68),float3(.97,.985,.99),smoothstep(.12,.55,th))*(E*(.75+.55*th)+SUNC*s*(.40+.38*saturate(dot(N,u.sun.xyz))));return float4(c,a*mix(.97,.80,fast));}
struct Pv{float4 pos[[position]];float2 q;float4 c;float3 w;float k;};
vertex Pv vpart(uint i[[vertex_id]],uint id[[instance_id]],const device float4*b[[buffer(0)]],constant U&u[[buffer(1)]]){float4 a=b[id*3],c=b[id*3+1],s=b[id*3+2];float2 q=float2(i==1||i==2||i==4,i==2||i==4||i==5)*2-1;float4 p=u.vp*float4(a.xyz,1);float4 p2=u.vp*float4(a.xyz+s.xyz*.018,1);float2 d=(p2.xy/p2.w-p.xy/p.w)*u.res.xy;float l=((s.w>.5&&s.w<1.5)||s.w>2.5)?0:length(d);float2 D=l>1.5?d/l:float2(0,1);float2 S=float2(-D.y,D.x);float px=a.w*u.cv[1][1]*0+a.w*1.9*u.res.y*.5/p.w;float w=max(px,.8);float2 o=S*q.x*w+D*q.y*(w+l*.5);Pv r;r.pos=p;r.pos.xy+=o*2/u.res.xy*p.w;r.q=q;r.c=c;r.c.a*=min(1.,px/.8)*smoothstep(.35,1.3,p.w);if(s.w<1.5)r.c.a*=smoothstep(26.,9.,px);r.w=a.xyz;r.k=s.w;return r;}
fragment float4 fpart(Pv i[[stage_in]],constant U&u[[buffer(1)]],depth2d<float>dp[[texture(1)]],depth2d<float>sh[[texture(2)]],texture3d<float>pa[[texture(4)]],texture3d<float>pb[[texture(5)]],texture3d<float>pq[[texture(6)]],texture3d<float>pd[[texture(7)]],texture2d<float>gr[[texture(12)]]){
 float r=dot(i.q,i.q);if(r>1)discard_fragment();float d=lz(dp.sample(PS,i.pos.xy*u.res.zw))-(1/i.pos.w);Pr pr{pa,pb,pq,pd};float f;float a=i.c.a;float3 c;
bool un=u.wat.x>.5;
 if(i.k>2.5&&un){ // a swarm of small bubbles
  float2 g=i.q*3.1+float2(i.c.r*53.7,i.c.r*91.3),ci=floor(g),cf=g-ci;float A=0,B=0;for(int y=-1;y<2;y++)for(int x=-1;x<2;x++){float2 o=float2(x,y),h=fract(sin(float2(dot(ci+o,float2(127.1,311.7)),dot(ci+o,float2(269.5,183.3))))*43758.5453);float rr=mix(.13,.46,h.x*h.y);float2 e=(o+.2+.6*h-cf)/rr;float q=dot(e,e);if(q>1)continue;float z=sqrt(1-q);A=max(A,smoothstep(1.,.8,q)*(.22+.78*pow(1-z,1.3)));B=max(B,smoothstep(.42,.12,length(e-float2(-.30,.42))));}
  a*=saturate(max(A,B))*smoothstep(1.,.55,r)*saturate(d*6);c=float3(.74,.96,1.)*(amb(i.w,float3(0,0,1),pr,u,f)*(1.5+2.2*B)+.05+.35*B);}
 else if(i.k>2.5){ // torn water: clumps that the noise eats away as they thin out, bright above, dark below
  float2 k=float2(i.c.r*53.7,i.c.r*91.3)+i.w.xy*.10;float m=gr.sample(RS,i.q*.21+k).x,g=gr.sample(RS,i.q*.62+k*1.7).y,h=gr.sample(RS,i.q*1.7+k*.6).x;float e=m*.45+g*.33+h*.22;float cut=mix(.66,.30,saturate((1-r)*1.5))+(1-a)*.30;a=smoothstep(cut,cut+.13,e)*saturate((1-r)*4)*.92*saturate(d*4);
  float s=shadow(sh,i.w,float3(0,0,1),u,i.pos.xy,1,1.);float li=saturate(.50+.42*i.q.y+(e-.5)*1.5);c=float3(.95,.98,1.)*(amb(i.w,float3(0,0,1),pr,u,f)*(.55+1.35*li)+SUNC*s*(.20+.55*li));}
 else if(i.k>1.5){float n=gr.sample(RS,i.q*.16+i.w.xy*.07+float2(0,u.eye.w*.03)).x;float s=shadow(sh,i.w,float3(0,0,1),u,i.pos.xy,2,6.);if(un){float m=gr.sample(RS,i.q*.55+i.w.xy*.31+i.w.z*.17).x,g=gr.sample(RS,i.q*1.9+i.w.xz*.9).y;a*=pow(1-r,1.2)*smoothstep(.30,.72,n*.5+m*.6)*(.45+1.1*g)*saturate(d*.9);c=float3(.55,.86,.95)*(amb(i.w,float3(0,0,1),pr,u,f)*1.5+SUNC*s*.30);}else{a*=pow(1-r,1.4)*smoothstep(.2,.75,n)*saturate(d*.9);c=i.c.rgb*(amb(i.w,float3(0,0,1),pr,u,f)+SUNC*s*.42);}}
 else if(i.k>.5){float z=sqrt(1-r);float rim=pow(1-z,2.2);float up=.5+.5*i.q.y;float hl=smoothstep(.16,.03,length(i.q-float2(-.30,.45)))+.45*smoothstep(.12,.02,length(i.q-float2(.34,-.40)));a*=saturate(rim*(.35+.65*up)*1.3+hl+.05)*smoothstep(1.,.90,r)*saturate(d*8);c=float3(.70,.95,1.)*(amb(i.w,float3(0,0,1),pr,u,f)*(1.2+1.3*up)+.05+hl*1.2);}
 else{a*=smoothstep(1.,.1,r)*saturate(d*10);float s=shadow(sh,i.w,float3(0,0,1),u,i.pos.xy,1,1.);c=i.c.rgb*(amb(i.w,float3(0,0,1),pr,u,f)+SUNC*s*.75);}
 if(un){float L=(1/i.pos.w);float3 A=amb(float3(u.eye.xy,.6),float3(0,0,1),pr,u,f);float3 T=exp(-SIG*L*1.05);c=c*T*exp(-SIG*max(-i.w.z,0.)*.8)+float3(.013,.074,.100)*(A*2.2+.35)*(1-exp(-L*float3(.10,.13,.13)));}
 return float4(c,a);}
struct Fl{float4 pos[[position]];float2 q;float3 w;float k;};
vertex Fl vfire(uint i[[vertex_id]],uint id[[instance_id]],constant U&u[[buffer(1)]]){float2 q=float2(i==1||i==2||i==4,i==2||i==4||i==5);float3 b=u.fire[id].xyz-float3(0,0,.13);float3 e=normalize(float3(u.eye.xy-b.xy,0));float3 s=float3(-e.y,e.x,0);Fl o;o.w=b+s*(q.x*2-1)*.42+float3(0,0,q.y*1.15-.08);o.pos=u.vp*float4(o.w,1);o.q=float2(q.x*2-1,q.y);o.k=id*7.3;return o;}
fragment float4 ffire(Fl i[[stage_in]],constant U&u[[buffer(1)]],depth2d<float>dp[[texture(1)]]){float t=u.eye.w;float2 q=i.q;float y=q.y;float n=fb(float3(q.x*2.6+i.k,y*2.2-t*1.9,t*.6+i.k)),m=fb(float3(q.x*5.+i.k,y*4.2-t*3.1,t*.9));float x=q.x+(n-.5)*1.1*y;float w=.62*pow(saturate(1-y),.7)*smoothstep(-.02,.13,y);float f=smoothstep(w,w*.15,abs(x)+.28*(m-.35)*(.4+y));f*=smoothstep(1.,.35,y+.55*(m-.3));float d=lz(dp.sample(PS,i.pos.xy*u.res.zw))-(1/i.pos.w);f*=saturate(d*12+.4);float3 c=mix(float3(1.3,.16,.012),mix(float3(2.6,.85,.12),float3(3.6,2.3,.85),smoothstep(.55,1.,f)),smoothstep(.12,.6,f))*f*3.4;return float4(c,f*.35);}
// ---- the picture ------------------------------------------------------------------------------------------------------------------
float3 yc(float3 c){return float3(.25*c.r+.5*c.g+.25*c.b,.5*c.r-.5*c.b,-.25*c.r+.5*c.g-.25*c.b);}float3 rgb(float3 c){float t=c.x-c.z;return float3(t+c.y,c.x+c.z,t-c.y);}
float3 tm(float3 c){return c/(1+max(c.r,max(c.g,c.b)));}float3 itm(float3 c){return c/max(1e-3,1-max(c.r,max(c.g,c.b)));}
#ifndef T_K
#define T_K 2.1
#endif
#ifndef T_G0
#define T_G0 1.45
#endif
#ifndef T_G1
#define T_G1 1.10
#endif
#ifndef T_B0
#define T_B0 .085
#endif
#ifndef T_B1
#define T_B1 .35
#endif
#ifndef T_A
#ifndef T_D
#define T_D .8
#endif
#ifndef T_J0
#define T_J0 2.
#endif
#ifndef T_J1
#define T_J1 0.
#endif
#ifndef T_M
#define T_M .65
#endif
#define T_A -.65
#endif
#ifndef T_R
#define T_R 1.0
#endif
#ifndef T_S
#define T_S .2
#endif
fragment float4 ftaa(Qv i[[stage_in]],constant U&u[[buffer(1)]],texture2d<float>c0[[texture(0)]],depth2d<float>dp[[texture(1)]],texture2d<float>ve[[texture(2)]],texture2d<float>hi[[texture(3)]]){
 float ex=u.wat.y;float2 e=u.res.zw,rs=float2(abs(u.res.x),u.res.y),O=u.wat.zw,oe=1/O;float R=O.x*e.x;float2 s0=i.uv*rs,b0=floor(s0)+.5,fr=b0-s0;float3 m1=0,m2=0,c=0;float bz=2,fz=0;float2 bo=(b0)*e;float ws=0,wm=0,wq=-1,z0=1,bf=2;float2 of=(b0)*e;
 for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++){float2 o=float2(x,y);float2 q=(b0+o)*e;float3 a=yc(tm(max(c0.sample(PS,q).rgb,0.)*ex));m1+=a;m2+=a*a;float2 d=(o+fr-u.ex.yz)*R;float dd=dot(d,d);float w=exp(-T_K*dd);c+=a*w;ws+=w;float z=dp.sample(PS,q);fz=max(fz,z);if(w>wq){wq=w;z0=z;}if(z<bz&&dd<T_R*R*R){bz=z;bo=q;}if(z<bf){bf=z;of=q;}}
 // beside the outline of something that stands well in front, the history moves with that: its edge stays whole
 if(lz(bf)<T_D*lz(bz)){bz=bf;bo=of;}
 // the depth that is kept is the one of the point itself, not the nearest around it: else a ring of ground around everything that walks counts as just uncovered
 z0=min(lz(z0),999.);
 wm=wq;c/=max(ws,1e-5);m1/=9;m2=sqrt(max(m2/9-m1*m1,0.));float zc=min(lz(bz),999.),zf=min(lz(fz),999.);float2 v=ve.sample(PS,bo).xy;float2 p=i.uv-v;if(any(p<0)||any(p>1)||u.res.x<0)return float4(rgb(mix(c,m1,.6)),z0);float hz=hi.sample(PS,p).a;
 float2 s=p*O,tc=floor(s-.5)+.5,f=s-tc;const float K=T_A;float2 w0=K*f*(1+f*(f-2)),w1=1+f*f*((K+2)*f-K-3),w2=f*(-K+f*(2*K+3-(K+2)*f)),w3=K*f*f*(1-f),w12=w1+w2;float2 t0=(tc-1)*oe,t3=(tc+2)*oe,t12=(tc+w2/w12)*oe;float3 h=0;float k=0;
 {float a=w12.x*w0.y;h+=hi.sample(LS,float2(t12.x,t0.y)).rgb*a;k+=a;a=w0.x*w12.y;h+=hi.sample(LS,float2(t0.x,t12.y)).rgb*a;k+=a;a=w12.x*w12.y;h+=hi.sample(LS,t12).rgb*a;k+=a;a=w3.x*w12.y;h+=hi.sample(LS,float2(t3.x,t12.y)).rgb*a;k+=a;a=w12.x*w3.y;h+=hi.sample(LS,float2(t12.x,t3.y)).rgb*a;k+=a;}h=yc(max(h/k,0.));
 float sp=length(v*O);float3 g=m2*mix(float(T_G0),float(T_G1),saturate(sp*.2))+.0008;float3 d=(h-m1)/g;float mx=max(abs(d.x),max(abs(d.y),abs(d.z)));if(mx>1)h=m1+(h-m1)/mx;
 float b=mix(float(T_B0),float(T_B1),saturate(sp*T_S))*clamp(wm*1.3,.12,1.);float lost=saturate((smoothstep(1.25,1.6,hz/zf)+smoothstep(.80,.62,hz/zc))*saturate(sp*.6));lost=max(lost,saturate((mx-float(T_J0))*float(T_J1))*saturate(sp*.6));return float4(rgb(mix(mix(h,c,b),mix(c,m1,float(T_M)),lost)),z0);}
fragment float4 fdown(Qv i[[stage_in]],texture2d<float>t[[texture(0)]],constant float4&k[[buffer(2)]]){float2 e=k.xy;float3 a=t.sample(LS,i.uv).rgb*.25;float3 s=0;for(int y=-1;y<=1;y+=2)for(int x=-1;x<=1;x+=2)s+=t.sample(LS,i.uv+float2(x,y)*e).rgb;a+=s*.125;s=0;for(int y=-1;y<=1;y+=2)for(int x=-1;x<=1;x+=2)s+=t.sample(LS,i.uv+float2(x,y)*e*2.).rgb;a+=s*.0625;if(k.z>.5){a=itm(min(a,.985));float l=dot(a,LUM);a*=smoothstep(.35,2.2,l);a=min(a,24.);}return float4(a,1);}
fragment float4 fup(Qv i[[stage_in]],texture2d<float>t[[texture(0)]],constant float4&k[[buffer(2)]]){float2 e=k.xy;float3 a=t.sample(LS,i.uv).rgb*4;for(int y=-1;y<=1;y++)for(int x=-1;x<=1;x++)if(x||y)a+=t.sample(LS,i.uv+float2(x,y)*e).rgb*((x&&y)?1:2);return float4(a/16*k.w,1);}
float3 film(float3 x){x=max(x,0.);const float P=1.,a=1.06,m=.24,l=.30,c=1.12,b=.0;float l0=(P-m)*l/a;float S0=m+l0,S1=m+a*l0,C2=a*P/(P-S1),CP=-C2/P;float3 w0=1-smoothstep(0.,m,x),w2=step(m+l0,x),w1=1-w0-w2;float3 T=m*pow(x/m,float3(c))+b,S=P-(P-S1)*exp(CP*(x-S0)),L=m+a*(x-m);return saturate(T*w0+L*w1+S*w2);}
fragment float4 fpost(Qv i[[stage_in]],constant U&u[[buffer(1)]],texture2d<float>c0[[texture(0)]],texture2d<float>bl[[texture(1)]],constant float4&k[[buffer(2)]]){float2 e=u.res.zw;float3 c=c0.sample(LS,i.uv).rgb,a=c0.sample(LS,i.uv+float2(e.x,0)).rgb,b=c0.sample(LS,i.uv-float2(e.x,0)).rgb,d=c0.sample(LS,i.uv+float2(0,e.y)).rgb,f=c0.sample(LS,i.uv-float2(0,e.y)).rgb;float3 mn=min(c,min(min(a,b),min(d,f))),mx=max(c,max(max(a,b),max(d,f)));float3 am=sqrt(saturate(min(mn,1-mx)/max(mx,1e-4)));float3 w=am*-.150;c=saturate((c+(a+b+d+f)*w)/(1+4*w));c=itm(min(c,.992));c+=bl.sample(LS,i.uv).rgb*.055;
 float2 q=(i.uv-.5)*float2(1.,.86);float vg=1-dot(q,q)*.62;c*=vg;c=mix(dot(c,LUM)*float3(1),c,1.10);c*=k.rgb;float3 o=film(c*1.02);o+=float3(-.004,.000,.007)*(1-o);o=pow(max(o,0.),1/2.2);o+=(ign(i.pos.xy,u.sun.w)-.5)/255.;o*=k.w;return float4(o,1);}
struct Hv{float4 pos[[position]];float2 uv;};
vertex Hv vhud(uint i[[vertex_id]],constant float4&r[[buffer(0)]]){float2 q=float2(i==1||i==2||i==4,i==2||i==4||i==5);Hv o;o.pos=float4(mix(r.xy,r.zw,q),0,1);o.uv=float2(q.x,1-q.y);return o;}
fragment float4 fhud(Hv i[[stage_in]],texture2d<float>t[[texture(0)]],constant float&a[[buffer(1)]]){float4 c=t.sample(LS,i.uv);return c*a;}
// ---- blur a captured surround for rough reflections -------------------------------------------------------------------------------
fragment float4 fcube(Qv i[[stage_in]],constant float4x4*m[[buffer(1)]],texture2d_array<float>f[[texture(0)]],constant float4&k[[buffer(2)]]){float az=(i.uv.x-.5)*6.2831853,el=(.5-i.uv.y)*3.1415927;float3 d=float3(cos(el)*sin(az),cos(el)*cos(az),sin(el));if(k.x<=0){for(int s=0;s<6;s++){float4 p=m[s]*float4(d,1);if(p.w>0&&all(abs(p.xy)<=p.w*1.0001))return float4(f.sample(LS,p.xy/p.w*float2(.5,-.5)+.5,s,level(0)).rgb,1);}return 0;}
 float a=k.x*k.x;float3 T=normalize(cross(d,abs(d.z)<.9?float3(0,0,1):float3(1,0,0))),B=cross(d,T);float3 c=0;float w=0;for(int j=0;j<900;j++){float x=(j+.5)/900.,y=fract(j*.61803399);float co=sqrt((1-x)/(1+(a*a-1)*x)),si=sqrt(1-co*co);float3 h=d*co+(T*cos(y*6.2831853)+B*sin(y*6.2831853))*si;float3 l=reflect(-d,h);float nl=dot(d,l);if(nl<=0)continue;for(int s=0;s<6;s++){float4 p=m[s]*float4(l,1);if(p.w>0&&all(abs(p.xy)<=p.w*1.0001)){c+=min(f.sample(LS,p.xy/p.w*float2(.5,-.5)+.5,s,level(k.x*5)).rgb,14.)*nl;w+=nl;break;}}}return float4(c/max(w,1e-4),1);}
