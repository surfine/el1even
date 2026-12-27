// coast <scene 0..4> <width> <first second> <frames> <samples> [picture.png]: draws one of the five views; without a picture the frames go to stdout as RGBA
import AppKit
import Metal
import MetalPerformanceShaders
import simd
typealias F2 = SIMD2<Float>; typealias F3 = SIMD3<Float>; typealias F4 = SIMD4<Float>
let a = CommandLine.arguments, scene = Int(a[1])!, W = Int(a[2])!, H = W*9/16, T0 = Float(a[3])!, NF = Int(a[4])!, SUB = Int(a[5])!, png = a.count > 6 ? a[6] : nil, FPS: Float = 30
let here = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent().path + "/"
let dev = MTLCreateSystemDefaultDevice()!, q = dev.makeCommandQueue()!
let op = MTLCompileOptions(); op.mathMode = .fast
let lib: MTLLibrary = { do { return try dev.makeLibrary(source: String(contentsOfFile: here + "coast.metal", encoding: .utf8), options: op) } catch { fputs("\(error)\n", stderr); exit(2) } }()
func K(_ n: String) -> MTLComputePipelineState { try! dev.makeComputePipelineState(function: lib.makeFunction(name: n)!) }
func T2(_ w: Int, _ h: Int, _ f: MTLPixelFormat, mip: Bool = false, shared: Bool = false) -> MTLTexture { let d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: f, width: w, height: h, mipmapped: mip); d.usage = [.shaderRead, .shaderWrite]; d.storageMode = shared ? .shared : .private; return dev.makeTexture(descriptor: d)! }
func T3(_ n: Int) -> MTLTexture { let d = MTLTextureDescriptor(); d.textureType = .type3D; d.pixelFormat = .rgba8Unorm; d.width = n; d.height = n; d.depth = n; d.usage = [.shaderRead, .shaderWrite]; d.storageMode = .private; return dev.makeTexture(descriptor: d)! }
func run(_ f: (MTLCommandBuffer) -> Void) { let b = q.makeCommandBuffer()!; f(b); b.commit(); b.waitUntilCompleted(); if let e = b.error { fputs("\(e)\n", stderr); exit(3) } }
func disp(_ b: MTLCommandBuffer, _ p: MTLComputePipelineState, _ t: [MTLTexture], _ s: MTLSize, _ set: (MTLComputeCommandEncoder) -> Void = { _ in }) { let e = b.makeComputeCommandEncoder()!; e.setComputePipelineState(p); for (i, x) in t.enumerated() { e.setTexture(x, index: i) }; set(e); let w = p.threadExecutionWidth; e.dispatchThreads(s, threadsPerThreadgroup: s.depth > 1 ? MTLSize(width: 4, height: 4, depth: 4) : MTLSize(width: w, height: p.maxTotalThreadsPerThreadgroup/w > 8 ? 8 : 1, depth: 1)); e.endEncoding() }
struct U { var res = F4(), eye = F4(), fx = F4(), fy = F4(), fz = F4(), sun = F4(), a = F4(), b = F4(), c = F4(), d = F4(), e = F4(1, 1, 1, 1), v = F4(), i = SIMD4<Int32>(), j = SIMD4<Int32>(0, 1, 0, 0) }
struct Wave { var k = F4(), q = F4() }
func dir(_ az: Float, _ el: Float) -> F3 { let A = az * .pi/180, E = el * .pi/180; return F3(cos(E)*cos(A), sin(E), cos(E)*sin(A)) }
// the land
var HM = [Float]()
let ridge: MTLTexture = { let n = 1536, d = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .r32Float, width: n, height: n, mipmapped: true); d.usage = [.shaderRead]; d.storageMode = .shared; let t = dev.makeTexture(descriptor: d)!; var h = [Float](repeating: 0, count: n*n); _ = h.withUnsafeMutableBytes { m in try! Data(contentsOf: URL(fileURLWithPath: here + "ridge.f32")).copyBytes(to: m) }; for i in h.indices { h[i] *= 0.86 }; t.replace(region: MTLRegionMake2D(0, 0, n, n), mipmapLevel: 0, withBytes: h, bytesPerRow: n*4)
    var s = n, l = 1; var p = h; while s > 1 { let m = s/2; if m == 0 { break }; var r = [Float](repeating: 0, count: m*m); for y in 0..<m { for x in 0..<m { r[y*m + x] = (p[2*y*s + 2*x] + p[2*y*s + 2*x + 1] + p[(2*y + 1)*s + 2*x] + p[(2*y + 1)*s + 2*x + 1])/4 } }; if l < t.mipmapLevelCount { t.replace(region: MTLRegionMake2D(0, 0, m, m), mipmapLevel: l, withBytes: r, bytesPerRow: m*4) }; p = r; s = m; l += 1 }; HM = h; return t }()
func land(_ x: Float, _ z: Float) -> Float { let n = 1536; let u = min(max(x/24000*Float(n) - 0.5, 0), Float(n) - 2), v = min(max(z/24000*Float(n) - 0.5, 0), Float(n) - 2); let i = Int(u), j = Int(v), f = u - Float(i), g = v - Float(j); return (HM[j*n + i]*(1 - f) + HM[j*n + i + 1]*f)*(1 - g) + (HM[(j + 1)*n + i]*(1 - f) + HM[(j + 1)*n + i + 1]*f)*g }
// the sea: wind waves (Pierson and Moskowitz) and one long swell
func waves(_ n: Int, wind: Float, az: Float, swell: Float, saz: Float, lmin: Float, lmax: Float) -> [Wave] { var r = SystemRandomNumberGeneratorSeeded(7), w = [Wave](); let kp = 0.855*9.81/(wind*wind); var ls = (0..<n).map { i in lmax*pow(lmin/lmax, (Float(i) + Float.random(in: 0..<1, using: &r))/Float(n)) }; ls.sort(by: >)
    for (i, l) in ls.enumerated() { let k = 2*Float.pi/l; let dk = k*log(lmax/lmin)/Float(n); let S = 0.0081/2*pow(k, -3)*exp(-1.25*pow(kp/k, 2)); let g = Float.random(in: 0..<1, using: &r) + Float.random(in: 0..<1, using: &r) + Float.random(in: 0..<1, using: &r) - 1.5; let sp: Float = l > 30 ? 26 : 26 + 38*min(1, log(30/l)/4); let th = (az + g*sp*1.35)*Float.pi/180; let amp = sqrt(2*S*dk)*Float.random(in: 0.75..<1.25, using: &r); let W_ = sqrt(9.81*k*(1 + pow(k/370, 2))); w.append(Wave(k: F4(k*cos(th), k*sin(th), amp, W_), q: F4(Float.random(in: 0..<6.2831853, using: &r), k, 0, 0))); _ = i }
    for (l, s, o) in [(Float(118), Float(1), Float(0)), (86, 0.62, 9), (61, 0.42, -11)] where swell > 0 { let k = 2*Float.pi/l, th = (saz + o)*Float.pi/180; w.append(Wave(k: F4(k*cos(th), k*sin(th), swell*s, sqrt(9.81*k)), q: F4(Float.random(in: 0..<6.2831853, using: &r), k, 0, 0))) }
    w.sort { $0.q.y < $1.q.y }; return w }
struct SystemRandomNumberGeneratorSeeded: RandomNumberGenerator { var s: UInt64; init(_ x: UInt64) { s = x &* 0x9E3779B97F4A7C15 | 1 }; mutating func next() -> UInt64 { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s &* 0x2545F4914F6CDD1D } }
var u = U(), film = F4(1, 1.25, 1.12, 0.016), W_ = [Wave]()
func look(_ e: F3, _ to: F3, _ fov: Float, _ roll: Float = 0) { let z = normalize(to - e); var x = normalize(cross(z, F3(0, 1, 0))); var y = cross(x, z); let c = cos(roll), s = sin(roll); (x, y) = (x*c + y*s, y*c - x*s); u.eye = F4(e, tan(fov * .pi/360)); u.fx = F4(x, 0); u.fy = F4(y, 0); u.fz = F4(z, 0) }
func soft(_ x: Float) -> Float { let t = min(1, max(0, x)); return t*t*(3 - 2*t) }
func setup() { switch scene {
    case 0: W_ = waves(150, wind: 6.6, az: 172, swell: 0.62, saz: 186, lmin: 0.10, lmax: 60); u.sun = F4(dir(3, 5.4), 1.5); u.a = F4(0.030, 1.0, 1.0, 1/52000); u.b = F4(1500, 3300, 0.44, 7000); u.c = F4(9, 3, 1, 0); u.d = F4(2.2, 0.9, 1, 1); film = F4(7.8, 1.32, 1.24, 0.012); u.e = F4(1.03, 0.975, 1.09, 1.2)
    case 1: u.sun = F4(dir(236, 11), 0.9); u.a = F4(0.0062, 1.0, 1.0, 1/62000); u.b = F4(860, 1200, 0, 5200); u.c = F4(7, 3, 0, 0); u.d = F4(0, 0, 0, 1); film = F4(8.6, 1.45, 1.24, 0.011); u.e = F4(1.05, 0.985, 1.03, 0.9)
    case 2: W_ = waves(90, wind: 1.6, az: 80, swell: 0, saz: 0, lmin: 0.06, lmax: 4); u.sun = F4(dir(0, -20), 1); u.a = F4(0, 0, 0, 0); u.d = F4(5.5, 0, 0, 1); film = F4(9.6, 1.36, 1.20, 0.014)
    case 3: u.sun = F4(dir(6, 4.2), 1.3); u.a = F4(0.030, 1.0, 1.0, 1/70000); u.b = F4(1300, 4100, 0.66, 7600); u.c = F4(14, 4, 260, 60); u.d = F4(0, 0, 0, 1); film = F4(10.0, 1.42, 1.26, 0.011); u.e = F4(1.08, 0.955, 1.05, 2.0)
    default: W_ = waves(150, wind: 4.4, az: 70, swell: 0.05, saz: 60, lmin: 0.08, lmax: 30); u.sun = F4(dir(142, 27), 1.0); u.a = F4(0.0050, 1, 1, 1/52000); u.b = F4(560, 330, 0, 5200); u.c = F4(6, 2, 1, 0); u.d = F4(0.55, 0.9, 1.35, 1); film = F4(9.6, 1.46, 1.24, 0.010); u.e = F4(1.02, 1, 1.01, 0.7) } }
func camera(_ t: Float) { switch scene {
    case 0: let e = F3(t*21, 7.4 + 1.3*sin(t*0.62 + 0.4), 1.6*sin(t*0.4)); look(e, e + F3(100, -5.0 + 1.0*sin(t*0.5), 2 + 3*sin(t*0.33)), 50, 0.020*sin(t*0.7))
    case 1: let p = CAM(t); look(p.0, p.1, 44, 0.03*sin(t*0.45 - 0.6))
    case 2: let e = F3(NIGHT.x + t*4, 66, NIGHT.y - t*3); look(e, e + F3(NDIR.x*100, 36 - t*0.4, NDIR.y*100), 70)
    case 3: let e = F3(t*92, 4060 - 14*t, 60*sin(t*0.25)); look(e, e + F3(100, -9.5 + 0.7*t*0.4, 7 - t*0.9), 52, 0.05*sin(t*0.36))
    default: let e = F3(NIGHT.x + t*3, 75 + 0.5*sin(t*0.5), NIGHT.y - t*15); look(e, e + F3(NDIR.x*100 - 3 + t*0.5, 7.5 - t*0.25, NDIR.y*100), 50, 0.012*sin(t*0.6)); u.fx.w = NIGHT.x; u.fy.w = NIGHT.y } }
// along the crest: the points were picked on the map
var KEY: [F3] = [], LOOK: [F3] = []
var NIGHT = F2(9000, 23000), NDIR = F2(0.2, -1)
func CAM(_ t: Float) -> (F3, F3) { let e0 = KEY[0], e1 = KEY[1], l0 = LOOK[0], l1 = LOOK[1]; let s = (t + 0.6)/7.2; return (e0 + (e1 - e0)*s, l0 + (l1 - l0)*s) }
_ = ridge
if let s = try? String(contentsOfFile: here + "path.txt", encoding: .utf8) { let v = s.split(whereSeparator: { " \n,".contains($0) }).compactMap { Float($0) }; if v.count >= 16 { KEY = [F3(v[0], v[1], v[2]), F3(v[3], v[4], v[5])]; LOOK = [F3(v[6], v[7], v[8]), F3(v[9], v[10], v[11])]; NIGHT = F2(v[12], v[13]); NDIR = normalize(F2(v[14], v[15])) } }
setup(); if let e = ProcessInfo.processInfo.environment["FILM"] { let v = e.split(separator: ",").compactMap { Float($0) }; film = F4(v[0], v[1], v[2], v[3]) }
let shape = T3(128), fine = T3(64), pano0 = T2(1024, 1024, .rgba16Float, mip: true), pano1 = T2(1024, 512, .rgba16Float, mip: true), acc = T2(W, H, .rgba32Float), res = T2(W, H, .rgba8Unorm, shared: true), qw = W/4, qh = H/4, br = T2(qw, qh, .rgba16Float), g0 = T2(qw, qh, .rgba16Float), g1 = T2(qw, qh, .rgba16Float)
run { b in disp(b, K("mkshape"), [shape], MTLSize(width: 128, height: 128, depth: 128)); disp(b, K("mkfine"), [fine], MTLSize(width: 64, height: 64, depth: 64)) }
if let e = ProcessInfo.processInfo.environment["SUN"] { let v = e.split(separator: ",").compactMap { Float($0) }; u.sun = F4(dir(v[0], v[1]), v[2]) }; if let e = ProcessInfo.processInfo.environment["WB"] { let v = e.split(separator: ",").compactMap { Float($0) }; u.e = F4(v[0], v[1], v[2], v[3]) }
camera(T0); u.res = F4(Float(W), Float(H), T0, 0); let mips: (MTLCommandBuffer, MTLTexture) -> Void = { b, t in let e = b.makeBlitCommandEncoder()!; e.generateMipmaps(for: t); e.endEncoding() }
run { b in disp(b, K("pano0"), [pano0], MTLSize(width: 1024, height: 1024, depth: 1)) { $0.setBytes(&u, length: MemoryLayout<U>.stride, index: 0) }; mips(b, pano0) }
let pP1 = K("pano1")
let panoTilt: () -> Void = { for y in stride(from: 0, to: 512, by: 128) { run { b in let e = b.makeComputeCommandEncoder()!; let p = pP1; e.setComputePipelineState(p); for (i, x) in [pano1, pano0, shape, fine].enumerated() { e.setTexture(x, index: i) }; e.setBytes(&u, length: MemoryLayout<U>.stride, index: 0); if y == 0 { e.dispatchThreads(MTLSize(width: 1024, height: 512, depth: 1), threadsPerThreadgroup: MTLSize(width: 32, height: 8, depth: 1)) }; e.endEncoding() } }; run { mips($0, pano1) } }
if scene == 0 || scene == 4 { panoTilt() } else { run { b in let e = b.makeBlitCommandEncoder()!; e.fill(buffer: dev.makeBuffer(length: 16)!, range: 0..<16, value: 0); e.endEncoding() } }
let wb = dev.makeBuffer(bytes: W_.isEmpty ? [Wave()] : W_, length: MemoryLayout<Wave>.stride*max(1, W_.count))!, pS = K("shade"), pB = K("bright"), pD = K("develop"), zero = lib.makeFunction(name: "wipe").map { try! dev.makeComputePipelineState(function: $0) }!
let b0 = MPSImageGaussianBlur(device: dev, sigma: Float(W)/640), b1 = MPSImageGaussianBlur(device: dev, sigma: Float(W)/110); b0.edgeMode = .clamp; b1.edgeMode = .clamp
let bands = W > 2000 ? 12 : W > 1200 ? 4 : 2; var buf = [UInt8](repeating: 0, count: W*H*4); let t0 = Date()
for f in 0..<NF {
    run { disp($0, zero, [acc], MTLSize(width: W, height: H, depth: 1)) }
    let t = T0 + Float(f)/FPS
    for s in 0..<SUB { let ts = t + (Float(s) + 0.5)/Float(SUB)*0.5/FPS; camera(ts); u.res = F4(Float(W), Float(H), ts, Float(s + (f*SUB)%64)); let bh = ((H + bands - 1)/bands + 7)/8*8
        let e0 = u.eye; camera(ts + 0.01); let v = (u.eye - e0)/0.01; camera(ts); u.v = F4(v.x, v.y, v.z, 0.5/FPS/Float(SUB))
        for k in 0..<bands { let y = k*bh, h = min(bh, H - y); if h <= 0 { continue }; u.i = SIMD4(Int32(scene), Int32(y), Int32(f), Int32(W_.count)); run { b in
            func part(_ x0: Int, _ x1: Int, _ B: Int) { u.j = SIMD4(Int32(x0), Int32(B), 0, 0); disp(b, pS, [acc, pano0, pano1, shape, fine, ridge], MTLSize(width: (x1 - x0)/B, height: (h + B - 1)/B, depth: 1)) { $0.setBytes(&u, length: MemoryLayout<U>.stride, index: 0); $0.setBuffer(wb, offset: 0, index: 1) } }
            part(0, W, 1) } } }
    let keep = u.d.w; u.d.w = film.x*0.35; run { b in disp(b, pB, [acc, br], MTLSize(width: qw, height: qh, depth: 1)) { $0.setBytes(&u, length: MemoryLayout<U>.stride, index: 0) }; b0.encode(commandBuffer: b, sourceTexture: br, destinationTexture: g0); b1.encode(commandBuffer: b, sourceTexture: br, destinationTexture: g1) }; u.d.w = keep
    var fm = film; run { b in disp(b, pD, [acc, g0, g1, res], MTLSize(width: W, height: H, depth: 1)) { $0.setBytes(&u, length: MemoryLayout<U>.stride, index: 0); $0.setBytes(&fm, length: 16, index: 2) } }
    res.getBytes(&buf, bytesPerRow: W*4, from: MTLRegionMake2D(0, 0, W, H), mipmapLevel: 0)
    if let p = png { let r = NSBitmapImageRep(bitmapDataPlanes: nil, pixelsWide: W, pixelsHigh: H, bitsPerSample: 8, samplesPerPixel: 4, hasAlpha: true, isPlanar: false, colorSpaceName: .deviceRGB, bytesPerRow: W*4, bitsPerPixel: 32)!; memcpy(r.bitmapData!, buf, buf.count); try! r.representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: NF > 1 ? p.replacingOccurrences(of: ".png", with: "_\(f).png") : p)) }
    else { buf.withUnsafeBytes { p in var o = 0; while o < p.count { let n = write(1, p.baseAddress! + o, p.count - o); if n <= 0 { exit(1) }; o += n } } }
}
fputs(String(format: "scene %d: %d frames, %.2f s each\n", scene, NF, Date().timeIntervalSince(t0)/Double(NF)), stderr)
