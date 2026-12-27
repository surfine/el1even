// common.swift: small mathematics, files, and the robot, shared by both programs
import AppKit
import MetalKit
import simd
typealias F2 = SIMD2<Float>; typealias F3 = SIMD3<Float>; typealias F4 = SIMD4<Float>; typealias M4 = simd_float4x4
func T(_ v: F3) -> M4 { M4(F4(1,0,0,0),F4(0,1,0,0),F4(0,0,1,0),F4(v,1)) }
func Ro(_ a: Float,_ x: F3) -> M4 { M4(simd_quatf(angle: a,axis: x)) }
func E3(_ r: F3) -> M4 { Ro(r.z,F3(0,0,1))*Ro(r.y,F3(0,1,0))*Ro(r.x,F3(1,0,0)) }
func look(_ e: F3,_ t: F3,_ up: F3 = F3(0,0,1)) -> M4 { let f=normalize(t-e), s=normalize(cross(f,up)), u=cross(s,f); return M4(F4(s.x,u.x,-f.x,0),F4(s.y,u.y,-f.y,0),F4(s.z,u.z,-f.z,0),F4(-dot(s,e),-dot(u,e),dot(f,e),1)) }
let NEAR: Float=0.06
func persp(_ fov: Float,_ a: Float) -> M4 { let y=1/tan(fov/2); return M4(F4(y/a,0,0,0),F4(0,y,0,0),F4(0,0,-1,-1),F4(0,0,-NEAR,0)) }     // the far plane is at infinity
func mix(_ a: Float,_ b: Float,_ t: Float) -> Float { a+(b-a)*t }
func mix(_ a: F3,_ b: F3,_ t: Float) -> F3 { a+(b-a)*t }
func clamp(_ x: Float,_ a: Float = 0,_ b: Float = 1) -> Float { min(b,max(a,x)) }
func ss(_ a: Float,_ b: Float,_ x: Float) -> Float { let t=min(1,max(0,(x-a)/(b-a))); return t*t*(3-2*t) }
func fract(_ x: Float) -> Float { x-floor(x) }
extension M4 { var f: [Float] { [columns.0,columns.1,columns.2,columns.3].flatMap { [$0.x,$0.y,$0.z,$0.w] } }; func p(_ v: F3) -> F3 { let q=self*F4(v,1); return F3(q.x,q.y,q.z) }; func d(_ v: F3) -> F3 { let q=self*F4(v,0); return F3(q.x,q.y,q.z) } }
let res = Bundle.main.resourceURL!
func blob(_ n: String) -> Data { try! Data(contentsOf: res.appendingPathComponent(n),options: .alwaysMapped) }
final class Rd { let d: Data; var o=0; init(_ n: String) { d=blob(n) }
  func u() -> Int { var x: UInt32=0; let k=o; o+=4; d.withUnsafeBytes { b in memcpy(&x,b.baseAddress!+k,4) }; return Int(x) }; func f() -> Float { Float(bitPattern: UInt32(u())) }; func v() -> F3 { F3(f(),f(),f()) }
  func str() -> String { let n=u(); defer { o+=n }; return String(decoding: d[o..<o+n],as: UTF8.self) } }
final class Gpu { let d: MTLDevice, q: MTLCommandQueue; var held: [MTLBuffer]=[]; init(_ x: MTLDevice) { d=x; q=x.makeCommandQueue()! }
  // big things live in private memory: nothing has to be kept in step with the processor
  func buf(_ s: Data,_ o: Int,_ n: Int) -> MTLBuffer { let a=s.withUnsafeBytes { d.makeBuffer(bytes: $0.baseAddress!+o,length: n,options: .storageModeShared)! }; let p=d.makeBuffer(length: n,options: .storageModePrivate)!; let cb=q.makeCommandBuffer()!, b=cb.makeBlitCommandEncoder()!; b.copy(from: a,sourceOffset: 0,to: p,destinationOffset: 0,size: n); b.endEncoding(); cb.commit(); cb.waitUntilCompleted(); return p }
  func tex(_ n: String,_ w: Int,_ h: Int,_ f: MTLPixelFormat,_ bpp: Int,layers: Int=0,depth: Int=0,levels: Int=1,mips: Bool=false,skip: Int=0,count: Int=1) -> [MTLTexture] { let data=blob(n); var o=skip; var out: [MTLTexture]=[]
    for _ in 0..<count { let t=MTLTextureDescriptor(); t.textureType = depth>0 ? .type3D : layers>0 ? .type2DArray : .type2D; t.pixelFormat=f; t.width=w; t.height=h; if depth>0 { t.depth=depth }; if layers>0 { t.arrayLength=layers }; t.mipmapLevelCount = mips ? Int(log2(Double(max(w,h))))+1 : levels; t.usage = mips ? [.shaderRead,.renderTarget] : .shaderRead; t.storageMode = .private; let x=d.makeTexture(descriptor: t)!; let cb=q.makeCommandBuffer()!, b=cb.makeBlitCommandEncoder()!
      for s in 0..<max(1,layers) { for l in 0..<levels { let W=max(1,w>>l),H=max(1,h>>l),D=max(1,depth); let n=W*H*D*bpp; let bf=data.withUnsafeBytes { d.makeBuffer(bytes: $0.baseAddress!+o,length: n,options: .storageModeShared)! }; b.copy(from: bf,sourceOffset: 0,sourceBytesPerRow: W*bpp,sourceBytesPerImage: W*H*bpp,sourceSize: MTLSize(width: W,height: H,depth: D),to: x,destinationSlice: s,destinationLevel: l,destinationOrigin: MTLOrigin()); o+=n } }
      if mips { b.generateMipmaps(for: x) }; b.endEncoding(); cb.commit(); cb.waitUntilCompleted(); out.append(x) }
    return out }
  func target(_ f: MTLPixelFormat,_ w: Int,_ h: Int,layers: Int=0,mips: Int=1,shared: Bool=false) -> MTLTexture { let t=MTLTextureDescriptor(); t.textureType = layers>0 ? .type2DArray : .type2D; if layers>0 { t.arrayLength=layers }; t.pixelFormat=f; t.width=w; t.height=h; t.mipmapLevelCount=mips; t.usage=[.renderTarget,.shaderRead]; t.storageMode = shared ? .shared : .private; return d.makeTexture(descriptor: t)! } }
// ---- the robot: thirteen stiff parts ----------------------------------------------------------------------------------------------
enum J: Int { case pelvis,chest,head,armL,foreL,armR,foreR,thighL,shinL,footL,thighR,shinR,footR }
let PIV: [F3]=[F3(0,0,0.98),F3(0,0,1.08),F3(0,0,1.55),F3(0.27,0,1.44),F3(0.285,0,1.14),F3(-0.27,0,1.44),F3(-0.285,0,1.14),F3(0.12,0,0.92),F3(0.12,0,0.5),F3(0.12,0,0.095),F3(-0.12,0,0.92),F3(-0.12,0,0.5),F3(-0.12,0,0.095)]
let PAR=[-1,0,1,1,3,1,5,0,7,8,0,10,11]
struct Pose { var r=[F3](repeating: F3(),count: 13); var lift=F3(); subscript(_ j: J) -> F3 { get { r[j.rawValue] } set { r[j.rawValue]=newValue } }
  static func mixed(_ a: Pose,_ b: Pose,_ t: Float) -> Pose { var p=Pose(); for i in 0..<13 { p.r[i]=mix(a.r[i],b.r[i],t) }; p.lift=mix(a.lift,b.lift,t); return p }
  // the same on the shortest way round, for poses whose angles come from a reach
  static func turned(_ a: Pose,_ b: Pose,_ t: Float) -> Pose { var p=Pose(); for i in 0..<13 { p.r[i]=angles(M4(simd_slerp(simd_quatf(E3(a.r[i])),simd_quatf(E3(b.r[i])),t))) }; p.lift=mix(a.lift,b.lift,t); return p }
  // shoulder, hand and a turn: where the elbow is. Turn 0 is straight out to the side, a quarter turn more is down (or, with the hand overhead, forward)
  static func elbow(_ S: F3,_ hand: F3,_ sx: Float,_ turn: Float) -> (F3,F3,F3) { var d=hand-S; let L=clamp(length(d),0.08,0.636); d=normalize(d); let ka=(0.30*0.30+L*L-0.34*0.34)/(2*L), kh=sqrt(max(0,0.30*0.30-ka*ka)); let n0=normalize(F3(sx,0,0)-d*(d.x*sx)), n1=cross(d,n0)*(-sx); let n=n0*cos(turn)+n1*sin(turn); return (S+d*ka+n*kh,S+d*L,n) }
  mutating func arm(_ left: Bool,_ hand: F3,_ turn: Float) { let M=T(PIV[0]+lift)*E3(r[0])*T(PIV[1]-PIV[0])*E3(r[1]); let i = left ? 3:5; let S=M.p(PIV[i]-PIV[1]); let (K,H,n)=Pose.elbow(S,hand,left ? 1:-1,turn); let u=normalize(K-S); let y=normalize(n-u*dot(n,u)), z = -u; let x=cross(y,z); let q=M.transpose; r[i]=Pose.angles(M4(F4(q.d(x),0),F4(q.d(y),0),F4(q.d(z),0),F4(0,0,0,1))); r[i+1]=F3(-acos(clamp(dot(u,normalize(H-K)),-1,1)),0,0) }
  func mats(_ root: M4) -> [M4] { var w=[M4](repeating: M4(1),count: 13); for i in 0..<13 { let k=PAR[i]; w[i] = k<0 ? root*T(PIV[i]+lift)*E3(r[i]) : w[k]*T(PIV[i]-PIV[k])*E3(r[i]) }; return w }
  // two bones and a hinge: the angles that bring the end of a limb to a point (given in the frame of the parent part)
  static func reach(_ d0: F3,_ a: Float,_ b: Float,leg: Bool) -> (F3,F3) { var d=d0; if !leg && d.z>0 { d.y=min(d.y,-0.03) }; let L=clamp(length(d),abs(a-b)+0.02,(a+b)*0.998); d=normalize(d); let up = !leg && d.z>0; let h=sqrt(d.x*d.x+d.z*d.z); let c = up ? -h:h; let th=atan2(d.y,c), be = up ? atan2(d.x,d.z):atan2(-d.x,-d.z); let al=acos(clamp((a*a+L*L-b*b)/(2*a*L),-1,1)), k = Float.pi-acos(clamp((a*a+b*b-L*L)/(2*a*b),-1,1)); return leg ? (F3(th-al,be,0),F3(k,0,0)):(F3(th+al,be,0),F3(-k,0,0)) }
  mutating func plant(_ left: Bool,_ ankle: F3,_ pitch: Float) { let M=T(PIV[0]+lift)*E3(r[0]); let i = left ? 7:10; let hip=M.p(PIV[i]-PIV[0]); let (u,l)=Pose.reach(M.transpose.d(ankle-hip),0.42,0.405,leg: true); r[i]=u; r[i+1]=l; r[i+2]=F3(pitch-(r[0].x+u.x+l.x),-u.y-r[0].y*0.5,0) }
  static func angles(_ m: M4) -> F3 { let c=m.columns; return F3(atan2(c.1.z,c.2.z),asin(clamp(-c.0.z,-1,1)),atan2(c.0.y,c.0.x)) }      // the inverse of E3
  // turn a planted leg about the line from hip to ankle: the knee goes to the side, the foot stays and points a little outward
  mutating func splay(_ left: Bool,_ ankle: F3,_ pitch: Float,_ a: Float) { let i = left ? 7:10; let M=T(PIV[0]+lift)*E3(r[0]); let ax=normalize(M.transpose.d(ankle-M.p(PIV[i]-PIV[0]))); r[i]=Pose.angles(Ro(left ? -a:a,ax)*E3(r[i])); let W=E3(r[0])*E3(r[i])*E3(r[i+1]); r[i+2]=Pose.angles(W.transpose*Ro(left ? a*0.45:-a*0.45,F3(0,0,1))*Ro(pitch,F3(1,0,0))) }
  mutating func hold(_ left: Bool,_ hand: F3) { let M=T(PIV[0]+lift)*E3(r[0])*T(PIV[1]-PIV[0])*E3(r[1]); let i = left ? 3:5; let sh=M.p(PIV[i]-PIV[1]); let (u,l)=Pose.reach(M.transpose.d(hand-sh),0.30,0.34,leg: false); r[i]=u; r[i+1]=l }
}
struct Part { var v: MTLBuffer, i: MTLBuffer, n: Int }
func loadBot(_ g: Gpu,_ n: String) -> [Part] { let r=Rd(n); r.o=4; var o: [Part]=[]; for _ in 0..<r.u() { _=r.str(); _=r.str(); _=r.v(); let nv=r.u(), ni=r.u(); let a=g.buf(r.d,r.o,nv*52); r.o+=nv*52; let b=g.buf(r.d,r.o,ni*4); r.o+=ni*4; o.append(Part(v: a,i: b,n: ni)) }; return o }
func blink(_ t: Float) -> Float { let k=floor(t/3.4); let x=abs(t-k*3.4-1.1-0.4*sin(k*2.4)); return 1-0.93*max(0,1-x/0.08) }
