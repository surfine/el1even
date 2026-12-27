// shipyard.swift: Shipyard v2 — portfolio-grade x86_64 3D DCC editor with real-time baked GI + PBR + wireframe + robot v2
import AppKit
import MetalKit
import simd

struct Uni {
    var vp = M4(1), ivp = M4(1), cv = M4(1), pv = M4(1), rv = M4(1)
    var eye = F4(), res = F4(), out = F4(), ex = F4()
    var cap = [F4](repeating: F4(), count: 8)
    var raw: [F4] {
        var a: [F4] = []
        for m in [vp, ivp, cv, pv, rv] { a += [m.columns.0, m.columns.1, m.columns.2, m.columns.3] }
        return a + [eye, res, out, ex] + cap
    }
}

final class Targets {
    let w: Int, h: Int, W: Int, H: Int
    let col, vel, dep, ao, a: MTLTexture
    var his: [MTLTexture] = [], blm: [MTLTexture] = []
    var fresh = true
    init(_ g: Gpu, _ w: Int, _ h: Int, _ W: Int, _ H: Int) {
        self.w = w; self.h = h; self.W = W; self.H = H
        col = g.target(.rgba16Float, w, h)
        vel = g.target(.rg16Float, w, h)
        dep = g.target(.depth32Float, w, h)
        ao  = g.target(.r8Unorm, (w + 1) / 2, (h + 1) / 2)
        a   = g.target(.rgba16Float, w, h)
        his = [g.target(.rgba16Float, W, H), g.target(.rgba16Float, W, H)]
        var X = (W + 1) / 2, Y = (H + 1) / 2
        for _ in 0..<7 {
            blm.append(g.target(.rgba16Float, X, Y))
            X = max(1, X / 2); Y = max(1, Y / 2)
        }
    }
}

final class BridgeEng: NSObject, MTKViewDelegate {
    let g: Gpu
    let P: [String: MTLRenderPipelineState]
    let dw, dr, dn: MTLDepthStencilState
    // Bridge geometry + wireframe cage + robot v2
    var brgV: MTLBuffer!, brgOpI: MTLBuffer!, brgEmI: MTLBuffer!, brgDcI: MTLBuffer!
    var opCount = 0, emCount = 0, dcCount = 0
    var lineV: MTLBuffer!, lineI: MTLBuffer!, lineCount = 0                                       // the edges of the bridge itself
    var robotLo: [Part] = [], cage: [(v: MTLBuffer, t: MTLBuffer, nt: Int, l: MTLBuffer, nl: Int)] = []
    var ms4C: MTLTexture?, ms4Z: MTLTexture?, samples = 1
    // Textures
    let envTex, scrTex, decTex, wearTex, grunTex, decaTex, bsh: MTLTexture
    // State
    var tar: Targets!
    var lastM: [M4] = [], lastV: M4?, frame = 0
    var t: Float = 0, lastT = CACurrentMediaTime(), fps: Float = 60
    var az: Float = -1.94, el: Float = 0.21, dist: Float = 5.15, tgt = F3(0.08, 0.20, 1.12)
    var goal: (az: Float, el: Float, dist: Float) = (-1.94, 0.21, 5.15)      // where the hand wants the view; the view follows it softly
    var fixCam: (F3, F3)?
    var wire = true, shadeAmt: Float = 0, wantShade: Float = 0, playing = false, animFrame: Float = 0
    var pose = Pose(), pos = F3(0, -0.55, 0)
    var onTick: (() -> Void)?
    var scale: Float = { if let s = getenv("EL11_SCALE"), let x = Float(String(cString: s)) { return x }; return 0.85 }()
    let wireScale: CGFloat = { if let s = getenv("EL11_WIRE"), let x = Double(String(cString: s)) { return CGFloat(x) }; return 0.8 }()
    let logF = getenv("EL11_FPS") != nil
    var nF = 0, tF = CACurrentMediaTime(), gpuMs: Double = 0
    var gate = DispatchSemaphore(value: 2)

    static func halton(_ i: Int, _ b: Int) -> Float {
        var f: Float = 1, r: Float = 0, k = i
        while k > 0 { f /= Float(b); r += f * Float(k % b); k /= b }
        return r
    }

    init(_ dev: MTLDevice, prefilterOnly: Bool = false) {
        g = Gpu(dev)
        let d = dev
        let lib: MTLLibrary
        if let u = Optional(res.appendingPathComponent("bridge.metallib")), FileManager.default.fileExists(atPath: u.path) {
            lib = try! d.makeLibrary(URL: u)
        } else {
            let src = String(decoding: blob("all_brg.metal"), as: UTF8.self)
            let opt = MTLCompileOptions(); opt.languageVersion = .version2_2
            lib = try! d.makeLibrary(source: src, options: opt)
        }
        var p: [String: MTLRenderPipelineState] = [:]
        let many = d.supportsTextureSampleCount(4) ? 4 : 1; samples = many
        func mk(_ n: String, _ v: String, _ f: String?, _ c: [MTLPixelFormat], _ z: Bool, _ bl: Int = 0, _ ms: Int = 1) {
            let r = MTLRenderPipelineDescriptor(); r.sampleCount = ms
            r.vertexFunction = lib.makeFunction(name: v)!
            if let f = f { r.fragmentFunction = lib.makeFunction(name: f)! }
            for (i, x) in c.enumerated() {
                let a = r.colorAttachments[i]!
                a.pixelFormat = x
                if bl > 0 {
                    a.isBlendingEnabled = true
                    a.sourceRGBBlendFactor = bl == 1 ? .sourceAlpha : .one
                    a.destinationRGBBlendFactor = bl == 3 ? .one : .oneMinusSourceAlpha
                    a.sourceAlphaBlendFactor = .zero
                    a.destinationAlphaBlendFactor = .one
                }
            }
            if z { r.depthAttachmentPixelFormat = .depth32Float }
            p[n] = try! d.makeRenderPipelineState(descriptor: r)
        }
        let H: [MTLPixelFormat] = [.rgba16Float, .rg16Float]
        mk("brg", "vbrg", "fbrg", H, true)
        mk("dec", "vbrg", "fdec", [.rgba16Float], true, 1)
        mk("bot", "vbot", "fbot", H, true)
        mk("sbot", "vsbot", nil, [], true)
        mk("bg", "vq", "fbg", [.rgba16Float], false)
        for (n, v, f, bl) in [("fill", "vfill", "ffill", 0), ("fillq", "vfillq", "ffill", 0), ("edge", "vedge", "fedge", 1), ("edgeq", "vedgeq", "fedge", 1)] { mk(n, v, f, [.bgra8Unorm], true, bl, many) }
        mk("ao", "vq", "fssao", [.r8Unorm], false)
        mk("comp", "vq", "fcomp", [.rgba16Float], false)
        mk("taa", "vq", "ftaa", [.rgba16Float], false)
        mk("down", "vq", "fdown", [.rgba16Float], false)
        mk("up", "vq", "fup", [.rgba16Float], false, 3)
        mk("post", "vq", "fpost", [.bgra8Unorm], false)
        mk("pref", "vq", "fpref", [.rgba16Float], false)
        P = p

        func ds(_ f: MTLCompareFunction, _ w: Bool) -> MTLDepthStencilState {
            let x = MTLDepthStencilDescriptor(); x.depthCompareFunction = f; x.isDepthWriteEnabled = w
            return d.makeDepthStencilState(descriptor: x)!
        }
        dw = ds(.less, true); dr = ds(.lessEqual, false); dn = ds(.always, false)
        bsh = g.target(.depth32Float, 1024, 1024)

        func dummy1(_ fmt: MTLPixelFormat) -> MTLTexture {
            let t = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: fmt, width: 1, height: 1, mipmapped: false)
            return d.makeTexture(descriptor: t)!
        }
        if prefilterOnly {
            envTex = dummy1(.rgba16Float); scrTex = dummy1(.rgba8Unorm)
            decTex = dummy1(.rgba8Unorm); wearTex = dummy1(.rgba8Unorm); grunTex = dummy1(.rgba8Unorm); decaTex = dummy1(.r8Unorm)
            super.init(); return
        }

        // Load bridge geometry (BRG3: 48 bytes/vert with per-corner Cycles GI irradiance)
        let br = Rd("bridge.bin")
        br.o = 4
        let nv = br.u(); opCount = br.u(); emCount = br.u(); dcCount = br.u()
        brgV = g.buf(br.d, br.o, nv * 48); br.o += nv * 48
        brgOpI = g.buf(br.d, br.o, opCount * 4); br.o += opCount * 4
        brgEmI = g.buf(br.d, br.o, emCount * 4); br.o += emCount * 4
        brgDcI = g.buf(br.d, br.o, dcCount * 4)

        // The edges of that same mesh, without the diagonals of its quads
        let ln = Rd("lines.bin"); ln.o = 4
        let nl = ln.u(); lineCount = ln.u()
        lineV = g.buf(ln.d, ln.o, nl * 16); ln.o += nl * 16
        lineI = g.buf(ln.d, ln.o, lineCount * 4)

        // The robot: the smooth skin, and its cage of quads for the wireframe view
        robotLo = loadBot(g, "robotmid.el11")
        let rq = Rd("robotq.bin"); rq.o = 4
        for _ in 0..<rq.u() {
            let nv = rq.u(), nt = rq.u(), ne = rq.u()
            let v = g.buf(rq.d, rq.o, nv * 28); rq.o += nv * 28
            let t = g.buf(rq.d, rq.o, nt * 4); rq.o += nt * 4
            let l = g.buf(rq.d, rq.o, ne * 4); rq.o += ne * 4
            cage.append((v, t, nt, l, ne))
        }

        // Load bridge & robot textures
        envTex  = g.tex("brg_env.bin", 512, 256, .rgba16Float, 8, levels: 7)[0]
        scrTex  = g.tex("brg_scr.rgba", 4096, 2048, .rgba8Unorm, 4, mips: true)[0]
        decTex  = g.tex("brg_dec.rgba", 2048, 1024, .rgba8Unorm, 4, mips: true)[0]
        wearTex = g.tex("wear.rgba", 2048, 2048, .rgba8Unorm, 4, mips: true)[0]
        grunTex = g.tex("grunge.rgba", 1024, 1024, .rgba8Unorm, 4, mips: true)[0]
        decaTex = g.tex("decal.r8", 2048, 1024, .r8Unorm, 1, mips: true)[0]
        super.init()
        edit(0)
    }

    func prefilter(_ inPath: String, _ outPath: String) {
        let data = try! Data(contentsOf: URL(fileURLWithPath: inPath))
        let td = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba16Float, width: 1024, height: 512, mipmapped: true)
        td.usage = [.shaderRead, .renderTarget]; td.storageMode = .private
        let src = g.d.makeTexture(descriptor: td)!
        let cb0 = g.q.makeCommandBuffer()!, b0 = cb0.makeBlitCommandEncoder()!
        let bf = data.withUnsafeBytes { g.d.makeBuffer(bytes: $0.baseAddress!, length: data.count, options: .storageModeShared)! }
        b0.copy(from: bf, sourceOffset: 0, sourceBytesPerRow: 1024 * 8, sourceBytesPerImage: 1024 * 512 * 8,
                sourceSize: MTLSize(width: 1024, height: 512, depth: 1), to: src, destinationSlice: 0, destinationLevel: 0, destinationOrigin: MTLOrigin())
        b0.generateMipmaps(for: src); b0.endEncoding(); cb0.commit(); cb0.waitUntilCompleted()

        let outDesc = MTLTextureDescriptor.texture2DDescriptor(pixelFormat: .rgba16Float, width: 512, height: 256, mipmapped: true)
        outDesc.mipmapLevelCount = 7; outDesc.usage = [.renderTarget, .shaderRead]; outDesc.storageMode = .private
        let dst = g.d.makeTexture(descriptor: outDesc)!
        let cb = g.q.makeCommandBuffer()!
        for l in 0..<7 {
            let rp = MTLRenderPassDescriptor()
            rp.colorAttachments[0].texture = dst; rp.colorAttachments[0].level = l
            rp.colorAttachments[0].loadAction = .dontCare; rp.colorAttachments[0].storeAction = .store
            let e = cb.makeRenderCommandEncoder(descriptor: rp)!
            e.setRenderPipelineState(P["pref"]!)
            e.setFragmentTexture(src, index: 0)
            var q = F4(l == 0 ? 0.0 : (l == 6 ? 1.0 : Float(l) / 5.5), 0, 0, 0)
            e.setFragmentBytes(&q, length: 16, index: 2)
            e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
            e.endEncoding()
        }
        cb.commit(); cb.waitUntilCompleted()
        var out = Data()
        for l in 0..<7 {
            let w = max(1, 512 >> l), h = max(1, 256 >> l)
            let b = g.d.makeBuffer(length: w * h * 8, options: .storageModeShared)!
            let c2 = g.q.makeCommandBuffer()!, bl = c2.makeBlitCommandEncoder()!
            bl.copy(from: dst, sourceSlice: 0, sourceLevel: l, sourceOrigin: MTLOrigin(),
                    sourceSize: MTLSize(width: w, height: h, depth: 1), to: b, destinationOffset: 0,
                    destinationBytesPerRow: w * 8, destinationBytesPerImage: w * h * 8)
            bl.endEncoding(); c2.commit(); c2.waitUntilCompleted()
            out.append(Data(bytes: b.contents(), count: w * h * 8))
        }
        try! out.write(to: URL(fileURLWithPath: outPath))
        print("prefiltered brg_env.bin:", out.count, "bytes")
    }

    func gait(_ f: Float, _ a: Float) -> Pose {
        let S = sin(f), C = cos(f)
        var p = Pose()
        p[.pelvis] = F3(0.08 * a, 0.03 * a * S, -0.09 * a * S)
        p[.chest]  = F3(0.08 * a, 0, 0.20 * a * S)
        p[.head]   = F3(-0.10 * a, 0, -0.08 * a * S)
        p[.thighL] = F3(-(0.62 * S + 0.12) * a, 0, 0)
        p[.thighR] = F3(-(-0.62 * S + 0.12) * a, 0, 0)
        p[.shinL]  = F3((0.18 + 0.95 * max(0, C)) * a + 0.02, 0, 0)
        p[.shinR]  = F3((0.18 + 0.95 * max(0, -C)) * a + 0.02, 0, 0)
        p[.footL]  = F3((0.20 * S - 0.45 * max(0, C) * 0.6 + 0.08) * a, 0, 0)
        p[.footR]  = F3((-0.20 * S - 0.45 * max(0, -C) * 0.6 + 0.08) * a, 0, 0)
        p[.armL]   = F3(0.65 * S * a, -0.14, 0)
        p[.armR]   = F3(-0.65 * S * a, 0.14, 0)
        p[.foreL]  = F3(-0.22 - 0.85 * a + 0.20 * S * a, 0, 0)
        p[.foreR]  = F3(-0.22 - 0.85 * a - 0.20 * S * a, 0, 0)
        return p
    }

    func edit(_ dt: Float) {
        t += dt
        if playing { animFrame += dt * 24; if animFrame >= 240 { animFrame = 0 } }
        let f = animFrame / 24.0
        let w = ss(0.2, 0.6, f) * (1 - ss(3.2, 3.8, f))
        let y = -1.45 * ss(0.2, 3.8, f)
        var p = gait(f * 5.2, w * 0.62)
        let h = ss(4.2, 4.9, f) * (1 - ss(7.8, 8.6, f))
        p[.armR]  = mix(p[.armR], F3(-0.1, 2.55, 0), h)
        p[.foreR] = mix(p[.foreR], F3(0, 0.45 + 0.48 * sin(f * 8.5), 0), h)
        p[.head]  = mix(p[.head], F3(-0.07, 0, -0.32), h)
        p[.chest] = p[.chest] + F3(0.014 * sin(t * 1.7), 0, 0)
        pose = p
        pos = F3(0, -0.15 + y * (1 - ss(8.9, 9.9, f)), 0)
    }

    func pass(_ cb: MTLCommandBuffer, _ c: [MTLTexture], _ z: MTLTexture? = nil, clear: Bool = false, keep: Bool = false, _ fn: (MTLRenderCommandEncoder) -> Void) {
        let r = MTLRenderPassDescriptor()
        for (i, x) in c.enumerated() {
            let a = r.colorAttachments[i]!
            a.texture = x
            a.loadAction = keep ? .load : (clear ? .clear : .dontCare)
            a.storeAction = .store
            a.clearColor = MTLClearColor(red: 0, green: 0, blue: 0, alpha: 0)
        }
        if let z = z {
            r.depthAttachment.texture = z
            r.depthAttachment.loadAction = keep ? .load : .clear
            r.depthAttachment.clearDepth = 1.0
            r.depthAttachment.storeAction = .store
        }
        let e = cb.makeRenderCommandEncoder(descriptor: r)!
        fn(e); e.endEncoding()
    }

    func full(_ e: MTLRenderCommandEncoder, _ name: String, _ t: [Int: MTLTexture]) {
        e.setRenderPipelineState(P[name]!)
        for (k, x) in t { e.setFragmentTexture(x, index: k) }
        e.drawPrimitives(type: .triangle, vertexStart: 0, vertexCount: 3)
    }

    func draw(_ cb: MTLCommandBuffer, to out: MTLTexture) {
        let iw = (Int(Float(out.width) * (wire ? 1.0 : scale)) + 1) & ~1
        let ih = (Int(Float(out.height) * (wire ? 1.0 : scale)) + 1) & ~1
        if tar == nil || tar.w != iw || tar.h != ih || tar.W != out.width || tar.H != out.height {
            tar = Targets(g, iw, ih, out.width, out.height)
        }
        let T_ = tar!
        frame += 1

        let eye: F3 = fixCam?.0 ?? (tgt + dist * F3(cos(el) * cos(az), cos(el) * sin(az), sin(el)))
        let lookT: F3 = fixCam?.1 ?? tgt
        let w = Float(T_.w), h = Float(T_.h)
        let P0 = persp(0.74, w / h)
        let view = look(eye, lookT)
        let k = frame % 16 + 1
        let j = wire ? F2(0, 0) : F2(BridgeEng.halton(k, 2) - 0.5, BridgeEng.halton(k, 3) - 0.5)
        var PJ = P0; PJ.columns.2.x -= 2 * j.x / w; PJ.columns.2.y += 2 * j.y / h

        var u = Uni()
        u.cv = P0 * view; u.vp = PJ * view; u.ivp = u.vp.inverse; u.pv = lastV ?? u.cv
        lastV = u.cv
        // Overhead key shadow camera centered on robot
        let c = pos + F3(0, 0, 0.9)
        let keyPos = F3(0.0, -0.2, 4.15)
        let L = look(keyPos, c)
        u.rv = M4(F4(1 / 1.9, 0, 0, 0), F4(0, 1 / 1.9, 0, 0), F4(0, 0, -1 / 6.5, 0), F4(0, 0, 0, 1)) * L
        u.eye = F4(eye, t)
        u.res = F4(T_.fresh ? -w : w, h, 1 / w, 1 / h)
        u.out = F4(Float(T_.W), Float(T_.H), shadeAmt, 1.12)
        u.ex  = F4(j.x, j.y, Float(frame % 64), wire ? 1 : 0)

        let ms = pose.mats(T(pos))
        func mp(_ idx: J, _ q: F3) -> F3 { ms[idx.rawValue].p(q) }
        u.cap = [
            F4(mp(.chest, F3(0, 0, 0.15)), 0.22), F4(mp(.pelvis, F3(0, 0, 0)), 0.19),
            F4(mp(.shinL, F3(0, 0, -0.18)), 0.11), F4(mp(.shinR, F3(0, 0, -0.18)), 0.11),
            F4(mp(.footL, F3(0, -0.05, -0.02)), 0.14), F4(mp(.footR, F3(0, -0.05, -0.02)), 0.14),
            F4(mp(.foreL, F3(0, 0, -0.26)), 0.10), F4(mp(.foreR, F3(0, 0, -0.26)), 0.10)
        ]

        let rawU = u.raw
        let botDraw = robotLo  // 295k tris = super crisp silhouette + 60 FPS under Rosetta 2!

        // 1. Robot shadow map
        pass(cb, [], bsh) { e in
            e.setDepthStencilState(dw); e.setDepthBias(1, slopeScale: 1.4, clamp: 0.01)
            e.setRenderPipelineState(P["sbot"]!)
            var sv = u.rv; e.setVertexBytes(&sv, length: 64, index: 1)
            for (idx, p) in botDraw.enumerated() {
                var m: [Float] = [ms[idx], ms[idx]].flatMap { $0.f } + [1, 0, 0, 0]
                e.setVertexBytes(&m, length: m.count * 4, index: 2)
                e.setVertexBuffer(p.v, offset: 0, index: 0)
                e.drawIndexedPrimitives(type: .triangle, indexCount: p.n, indexType: .uint32, indexBuffer: p.i, indexBufferOffset: 0)
            }
        }

        // 2. Main scene pass (opaque bridge + screens + emissives + robot v2)
        pass(cb, [T_.col, T_.vel], T_.dep, clear: true) { e in
            rawU.withUnsafeBytes { e.setVertexBytes($0.baseAddress!, length: $0.count, index: 1); e.setFragmentBytes($0.baseAddress!, length: $0.count, index: 1) }
            e.setDepthStencilState(dw)
            e.setFragmentTexture(envTex, index: 1)
            e.setFragmentTexture(scrTex, index: 2)
            e.setFragmentTexture(decTex, index: 3)
            e.setFragmentTexture(bsh, index: 4)
            e.setFragmentTexture(wearTex, index: 5)
            e.setFragmentTexture(grunTex, index: 6)
            e.setFragmentTexture(decaTex, index: 7)

            e.setRenderPipelineState(P["brg"]!)
            e.setVertexBuffer(brgV, offset: 0, index: 0)
            if opCount > 0 { e.drawIndexedPrimitives(type: .triangle, indexCount: opCount, indexType: .uint32, indexBuffer: brgOpI, indexBufferOffset: 0) }
            if emCount > 0 { e.drawIndexedPrimitives(type: .triangle, indexCount: emCount, indexType: .uint32, indexBuffer: brgEmI, indexBufferOffset: 0) }

            e.setRenderPipelineState(P["bot"]!)
            let bl = blink(t)
            for (idx, p) in botDraw.enumerated() {
                var m: [Float] = [ms[idx], lastM.isEmpty ? ms[idx] : lastM[idx]].flatMap { $0.f } + [bl, 0, 0, 0]
                e.setVertexBytes(&m, length: m.count * 4, index: 2)
                e.setFragmentBytes(&m, length: m.count * 4, index: 2)
                e.setVertexBuffer(p.v, offset: 0, index: 0)
                e.drawIndexedPrimitives(type: .triangle, indexCount: p.n, indexType: .uint32, indexBuffer: p.i, indexBufferOffset: 0)
            }
        }
        lastM = ms

        // 3. Half-res SSAO + bilateral composite
        pass(cb, [T_.ao]) { e in
            rawU.withUnsafeBytes { e.setFragmentBytes($0.baseAddress!, length: $0.count, index: 1) }
            full(e, "ao", [0: T_.dep])
        }
        pass(cb, [T_.a]) { e in
            rawU.withUnsafeBytes { e.setFragmentBytes($0.baseAddress!, length: $0.count, index: 1) }
            full(e, "comp", [0: T_.col, 1: T_.dep, 2: T_.ao])
        }

        // 4. Alpha-blended industrial decals on top of composited color (depth tested, no depth write)
        if dcCount > 0 && shadeAmt > 0.05 {
            pass(cb, [T_.a], T_.dep, keep: true) { e in
                rawU.withUnsafeBytes { e.setVertexBytes($0.baseAddress!, length: $0.count, index: 1); e.setFragmentBytes($0.baseAddress!, length: $0.count, index: 1) }
                e.setDepthStencilState(dr); e.setDepthBias(-1, slopeScale: -1, clamp: -0.002)
                e.setRenderPipelineState(P["dec"]!)
                e.setFragmentTexture(envTex, index: 1); e.setFragmentTexture(decTex, index: 3)
                e.setVertexBuffer(brgV, offset: 0, index: 0)
                e.drawIndexedPrimitives(type: .triangle, indexCount: dcCount, indexType: .uint32, indexBuffer: brgDcI, indexBufferOffset: 0)
            }
        }

        // 5. TAA + 7-level Kawase Bloom + Filmic Post
        T_.fresh = false
        let H = T_.his[frame % 2], O = T_.his[(frame + 1) % 2]
        pass(cb, [H]) { e in
            rawU.withUnsafeBytes { e.setFragmentBytes($0.baseAddress!, length: $0.count, index: 1) }
            full(e, "taa", [0: T_.a, 1: T_.dep, 2: T_.vel, 3: O])
        }
        var src = H
        for (i, b) in T_.blm.enumerated() {
            var k = F4(1 / Float(src.width), 1 / Float(src.height), i == 0 ? 1 : 0, 0)
            pass(cb, [b]) { e in e.setFragmentBytes(&k, length: 16, index: 2); full(e, "down", [0: src]) }
            src = b
        }
        for i in stride(from: T_.blm.count - 2, through: 0, by: -1) {
            let s = T_.blm[i + 1]; var k = F4(1 / Float(s.width), 1 / Float(s.height), 0, 0.85)
            pass(cb, [T_.blm[i]], keep: true) { e in e.setFragmentBytes(&k, length: 16, index: 2); full(e, "up", [0: s]) }
        }
        pass(cb, [out]) { e in
            rawU.withUnsafeBytes { e.setFragmentBytes($0.baseAddress!, length: $0.count, index: 1) }
            full(e, "post", [0: H, 1: T_.blm[0]])
        }
    }

    func drawMesh(_ cb: MTLCommandBuffer, to out: MTLTexture) {
        let W = out.width, H = out.height
        if ms4Z == nil || ms4Z!.width != W || ms4Z!.height != H {
            func big(_ f: MTLPixelFormat) -> MTLTexture {
                let x = MTLTextureDescriptor(); x.textureType = samples > 1 ? .type2DMultisample : .type2D; x.sampleCount = samples
                x.pixelFormat = f; x.width = W; x.height = H; x.usage = .renderTarget; x.storageMode = .private
                return g.d.makeTexture(descriptor: x)!
            }
            ms4Z = big(.depth32Float); ms4C = samples > 1 ? big(.bgra8Unorm) : nil
        }
        tar?.fresh = true; frame += 1
        let eye: F3 = fixCam?.0 ?? (tgt + dist * F3(cos(el) * cos(az), cos(el) * sin(az), sin(el)))
        let P0 = persp(0.74, Float(W) / Float(H)), view = look(eye, fixCam?.1 ?? tgt)
        var u = Uni()
        u.cv = P0 * view; u.vp = u.cv; u.ivp = u.vp.inverse; u.pv = u.cv; lastV = u.cv
        u.eye = F4(eye, t); u.res = F4(Float(W), Float(H), 1 / Float(W), 1 / Float(H))
        u.out = F4(Float(W), Float(H), 0, 1); u.ex = F4(Float(H) / (2 * tan(0.37)), 0, 0, 1)
        let rawU = u.raw, ms = pose.mats(T(pos)); lastM = ms
        let r = MTLRenderPassDescriptor(), a = r.colorAttachments[0]!
        a.texture = ms4C ?? out; a.loadAction = .clear; a.clearColor = MTLClearColor(red: 0.075, green: 0.077, blue: 0.082, alpha: 1)
        if ms4C != nil { a.resolveTexture = out; a.storeAction = .multisampleResolve } else { a.storeAction = .store }
        r.depthAttachment.texture = ms4Z; r.depthAttachment.loadAction = .clear; r.depthAttachment.clearDepth = 1; r.depthAttachment.storeAction = .dontCare
        let e = cb.makeRenderCommandEncoder(descriptor: r)!
        rawU.withUnsafeBytes { e.setVertexBytes($0.baseAddress!, length: $0.count, index: 1); e.setFragmentBytes($0.baseAddress!, length: $0.count, index: 1) }
        // the solids, pushed back by the slope of each face so that its own edges stay in front
        e.setDepthStencilState(dw); e.setDepthBias(1, slopeScale: 1.1, clamp: 0)
        e.setRenderPipelineState(P["fill"]!); e.setVertexBuffer(brgV, offset: 0, index: 0)
        e.drawIndexedPrimitives(type: .triangle, indexCount: opCount, indexType: .uint32, indexBuffer: brgOpI, indexBufferOffset: 0)
        if emCount > 0 { e.drawIndexedPrimitives(type: .triangle, indexCount: emCount, indexType: .uint32, indexBuffer: brgEmI, indexBufferOffset: 0) }
        e.setRenderPipelineState(P["fillq"]!)
        for (k, c) in cage.enumerated() {
            var m = ms[k]; e.setVertexBytes(&m, length: 64, index: 2); e.setVertexBuffer(c.v, offset: 0, index: 0)
            e.drawIndexedPrimitives(type: .triangle, indexCount: c.nt, indexType: .uint32, indexBuffer: c.t, indexBufferOffset: 0)
        }
        e.setDepthStencilState(dr); e.setDepthBias(0, slopeScale: 0, clamp: 0)
        e.setRenderPipelineState(P["edge"]!); e.setVertexBuffer(lineV, offset: 0, index: 0)
        e.drawIndexedPrimitives(type: .line, indexCount: lineCount, indexType: .uint32, indexBuffer: lineI, indexBufferOffset: 0)
        e.setRenderPipelineState(P["edgeq"]!)
        for (k, c) in cage.enumerated() {
            var m = ms[k]; e.setVertexBytes(&m, length: 64, index: 2); e.setVertexBuffer(c.v, offset: 0, index: 0)
            e.drawIndexedPrimitives(type: .line, indexCount: c.nl, indexType: .uint32, indexBuffer: c.l, indexBufferOffset: 0)
        }
        e.endEncoding()
    }

    func render(_ cb: MTLCommandBuffer, to out: MTLTexture) {
        if wire { drawMesh(cb, to: out) } else { draw(cb, to: out) }
    }

    var totalTris: Int {
        (opCount + emCount + dcCount) / 3 + (wire ? cage.reduce(0) { $0 + $1.nt / 3 } : robotLo.reduce(0) { $0 + $1.n / 3 })
    }

    func mtkView(_ v: MTKView, drawableSizeWillChange s: CGSize) {}
    func draw(in v: MTKView) {
        gate.wait()
        let ws = (v.window?.backingScaleFactor ?? 2) * (wire ? wireScale : 0.75)
        let want = CGSize(width: max(320, (v.bounds.width * ws).rounded()), height: max(200, (v.bounds.height * ws).rounded()))
        if v.autoResizeDrawable { v.autoResizeDrawable = false }
        if v.drawableSize != want { v.drawableSize = want }
        let now = CACurrentMediaTime(); let dt = Float(min(0.05, now - lastT))
        fps += (Float(1.0 / max(0.001, now - lastT)) - fps) * 0.08; lastT = now
        if logF {
            nF += 1
            if now - tF >= 2.0 {
                fputs(String(format: "fps %.1f  gpu %.1f ms  %dx%d  mode %@\n", Double(nF) / (now - tF), gpuMs, Int(v.drawableSize.width), Int(v.drawableSize.height), wire ? "wire" : (shadeAmt > 0.5 ? "tex" : "shaded")), stderr)
                nF = 0; tF = now
            }
        }
        shadeAmt += (wantShade - shadeAmt) * min(1, dt * 8.5)
        let kr = 1 - exp(-dt * 14), kd = 1 - exp(-dt * 7); az += (goal.az - az) * kr; el += (goal.el - el) * kr; dist += (goal.dist - dist) * kd
        edit(dt); onTick?()
        guard let dr = v.currentDrawable, let cb = g.q.makeCommandBuffer() else { gate.signal(); return }
        render(cb, to: dr.texture)
        let gt = gate
        cb.addCompletedHandler { [weak self] c in self?.gpuMs = (c.gpuEndTime - c.gpuStartTime) * 1000; gt.signal() }
        cb.present(dr); cb.commit()
    }
}

// ==============================================================================
// Polished AppKit 3D DCC Editor Window ("Flight Deck.scene — Shipyard")
// ==============================================================================
final class View3: MTKView {
    var eng: BridgeEng!; var onMode: ((Int) -> Void)?
    override var acceptsFirstResponder: Bool { true }
    override func mouseDragged(with e: NSEvent) {
        eng.goal.az -= Float(e.deltaX) * 0.0045
        eng.goal.el = min(1.15, max(0.04, eng.goal.el + Float(e.deltaY) * 0.004))
    }
    override func scrollWheel(with e: NSEvent) {
        eng.goal.dist = min(6.1, max(1.5, eng.goal.dist * (1 - Float(e.scrollingDeltaY) * 0.004)))
    }
    override func keyDown(with e: NSEvent) {
        if e.keyCode == 49 { eng.playing.toggle() }
        if let c = e.characters {
            if c == "4" { onMode?(0) }
            if c == "5" { onMode?(1) }
            if c == "6" { onMode?(2) }
        }
        if e.keyCode == 53 { NSApp.terminate(nil) }
    }
}

func lbl(_ s: String, _ z: CGFloat, _ c: NSColor = NSColor(white: 0.78, alpha: 1), _ w: NSFont.Weight = .regular, mono: Bool = false) -> NSTextField {
    let l = NSTextField(labelWithString: s)
    l.font = mono ? NSFont.monospacedDigitSystemFont(ofSize: z, weight: w) : NSFont.systemFont(ofSize: z, weight: w)
    l.textColor = c
    return l
}

final class Panel: NSView {
    var bg: NSColor; var paint: ((NSRect) -> Void)?
    init(_ f: NSRect, _ bg: NSColor) { self.bg = bg; super.init(frame: f) }
    required init?(coder: NSCoder) { fatalError() }
    override func draw(_ r: NSRect) { bg.setFill(); bounds.fill(); paint?(bounds) }
}

final class ShipyardApp: NSObject, NSApplicationDelegate {
    var win: NSWindow!, v: View3!, eng: BridgeEng!
    var seg: NSSegmentedControl!, playBtn: NSButton!, hud: NSTextField!, timeView: Panel!, frameLbl: NSTextField!, posLbl: NSTextField!
    var modeIdx = 0

    @objc func segChanged(_ s: Any?) { setMode(seg.selectedSegment) }
    func setMode(_ m: Int) {
        modeIdx = m; seg.selectedSegment = m
        eng.wire = (m == 0)
        eng.wantShade = (m == 2) ? 1.0 : 0.0
        if m == 1 { eng.shadeAmt = 0.0 }
        eng.tar?.fresh = true
        win.makeFirstResponder(v)
    }
    @objc func togglePlay() { eng.playing.toggle(); win.makeFirstResponder(v) }
    @objc func resetCam() { eng.goal = (-1.94, 0.21, 5.15); eng.tgt = F3(0.08, 0.20, 1.12); win.makeFirstResponder(v) }

    func applicationDidFinishLaunching(_ n: Notification) {
        let mb = NSMenu()
        for t in ["Shipyard", "File", "Edit", "Create", "Mesh", "Rigging", "Animation", "Lighting", "Render", "Window"] {
            let i = NSMenuItem(); let m = NSMenu(title: t)
            if t == "Shipyard" { m.addItem(withTitle: "Quit Shipyard", action: #selector(NSApplication.terminate(_:)), keyEquivalent: "q") }
            if t == "Window" { m.addItem(withTitle: "Reset Camera", action: #selector(resetCam), keyEquivalent: "r") }
            i.submenu = m; mb.addItem(i)
        }
        NSApp.mainMenu = mb
        NSApp.appearance = NSAppearance(named: .darkAqua)
        let dev = MTLCreateSystemDefaultDevice()!
        eng = BridgeEng(dev)

        let S = NSScreen.main!.visibleFrame
        let W = S.width, H = S.height - 28
        win = NSWindow(contentRect: NSRect(x: S.minX, y: S.minY, width: W, height: H),
                       styleMask: [.titled, .closable, .miniaturizable, .resizable], backing: .buffered, defer: false)
        win.title = "Flight Deck.scene — Shipyard"
        let root = Panel(NSRect(x: 0, y: 0, width: W, height: H), NSColor(red: 0.11, green: 0.12, blue: 0.135, alpha: 1))
        win.contentView = root

        let railW: CGFloat = 46, sideW: CGFloat = 276, topH: CGFloat = 44, botH: CGFloat = 82
        v = View3(frame: NSRect(x: railW, y: botH, width: W - railW - sideW, height: H - botH - topH), device: dev)
        v.wantsLayer = true; root.addSubview(v)

        // Top shelf bar
        let bar = Panel(NSRect(x: 0, y: H - topH, width: W, height: topH), NSColor(red: 0.155, green: 0.165, blue: 0.18, alpha: 1))
        bar.paint = { b in NSColor(white: 0.06, alpha: 1).setFill(); NSRect(x: 0, y: 0, width: b.width, height: 1).fill() }
        root.addSubview(bar)
        var tx: CGFloat = 14
        for tab in ["Modeling", "Polygons", "Rigging", "Animation", "Lighting", "Rendering"] {
            let act = (tab == "Polygons")
            let l = lbl(tab, 12, act ? NSColor.white : NSColor(white: 0.62, alpha: 1), act ? .semibold : .regular)
            l.sizeToFit(); l.setFrameOrigin(NSPoint(x: tx, y: 14)); bar.addSubview(l)
            if act {
                let u = Panel(NSRect(x: tx, y: 1, width: l.frame.width, height: 2), NSColor(red: 0.25, green: 0.62, blue: 0.96, alpha: 1))
                bar.addSubview(u)
            }
            tx += l.frame.width + 18
        }
        seg = NSSegmentedControl(labels: ["Wireframe", "Shaded", "Textured"], trackingMode: .selectOne, target: self, action: #selector(segChanged(_:)))
        seg.frame = NSRect(x: (W - sideW) / 2 - 140, y: 9, width: 280, height: 26)
        seg.selectedSegment = 0; bar.addSubview(seg)
        let arch = lbl("x86_64 · Metal 2.2", 11, NSColor(red: 0.56, green: 0.78, blue: 0.92, alpha: 0.85), .medium, mono: true)
        arch.sizeToFit(); arch.setFrameOrigin(NSPoint(x: W - arch.frame.width - 16, y: 14)); bar.addSubview(arch)

        // Left tool rail
        let rail = Panel(NSRect(x: 0, y: botH, width: railW, height: H - botH - topH), NSColor(red: 0.135, green: 0.145, blue: 0.16, alpha: 1))
        rail.paint = { b in
            NSColor(white: 0.06, alpha: 1).setFill(); NSRect(x: b.width - 1, y: 0, width: 1, height: b.height).fill()
            for k in 0..<8 {
                let r = NSRect(x: 12, y: b.height - 42 - CGFloat(k) * 40, width: 20, height: 20)
                if k == 0 {
                    NSColor(red: 0.22, green: 0.48, blue: 0.82, alpha: 0.28).setFill()
                    NSBezierPath(roundedRect: r.insetBy(dx: -6, dy: -6), xRadius: 5, yRadius: 5).fill()
                }
                (k == 0 ? NSColor(red: 0.42, green: 0.74, blue: 1, alpha: 1) : NSColor(white: 0.66, alpha: 1)).setStroke()
                let p = NSBezierPath(); p.lineWidth = 1.5
                switch k {
                case 0: p.move(to: NSPoint(x: r.minX + 3, y: r.maxY)); p.line(to: NSPoint(x: r.minX + 3, y: r.minY + 3)); p.line(to: NSPoint(x: r.minX + 8, y: r.minY + 8)); p.line(to: NSPoint(x: r.maxX - 3, y: r.minY + 8)); p.close()
                case 1: p.move(to: NSPoint(x: r.midX, y: r.minY)); p.line(to: NSPoint(x: r.midX, y: r.maxY)); p.move(to: NSPoint(x: r.minX, y: r.midY)); p.line(to: NSPoint(x: r.maxX, y: r.midY))
                case 2: p.appendOval(in: r.insetBy(dx: 1, dy: 1))
                case 3: p.appendRect(r.insetBy(dx: 4, dy: 4)); p.move(to: NSPoint(x: r.maxX - 4, y: r.maxY - 4)); p.line(to: NSPoint(x: r.maxX, y: r.maxY))
                case 4: p.appendRect(r.insetBy(dx: 1, dy: 1)); p.move(to: NSPoint(x: r.midX, y: r.minY + 1)); p.line(to: NSPoint(x: r.midX, y: r.maxY - 1))
                case 5: p.appendOval(in: r.insetBy(dx: 1, dy: 5)); p.appendOval(in: r.insetBy(dx: 5, dy: 1))
                case 6: p.move(to: NSPoint(x: r.minX + 1, y: r.minY + 2)); p.curve(to: NSPoint(x: r.maxX - 1, y: r.maxY - 2), controlPoint1: NSPoint(x: r.midX, y: r.minY + 2), controlPoint2: NSPoint(x: r.midX, y: r.maxY - 2))
                default: p.appendRoundedRect(r.insetBy(dx: 2, dy: 4), xRadius: 3, yRadius: 3)
                }
                p.stroke()
            }
        }
        root.addSubview(rail)

        // Right Outliner & Channel Box inspector
        let side = Panel(NSRect(x: W - sideW, y: botH, width: sideW, height: H - botH - topH), NSColor(red: 0.14, green: 0.15, blue: 0.165, alpha: 1))
        side.paint = { b in NSColor(white: 0.06, alpha: 1).setFill(); NSRect(x: 0, y: 0, width: 1, height: b.height).fill() }
        root.addSubview(side)
        let SH = side.frame.height
        let rows: [(String, Int, Bool, Bool)] = [
            ("OUTLINER", 0, true, false),
            ("▾  flightDeck", 1, false, false),
            ("   deckPlates", 2, false, false),
            ("   commandRailing", 2, false, false),
            ("   bulkheadConsoles", 2, false, false),
            ("   forwardViewport", 2, false, false),
            ("   captainsChair", 2, false, false),
            ("   tacticalPedestals", 2, false, false),
            ("   ceilingDome", 2, false, false),
            ("▾  robot_EL11", 1, true, true),
            ("   pelvis", 2, false, false),
            ("   chest", 2, false, false),
            ("   head", 2, false, false),
            ("   armL / foreL", 2, false, false),
            ("   armR / foreR", 2, false, false),
            ("   legs_IK", 2, false, false),
            ("   bakedLightmap_GI", 1, false, false),
            ("   bridgeEnv_IBL", 1, false, false),
            ("", 0, false, false),
            ("CHANNEL BOX", 0, true, false),
            ("Translate   0.000   -0.150   0.000", 1, false, false),
            ("Rotate      0.000    0.000   0.000", 1, false, false),
            ("Scale       1.000    1.000   1.000", 1, false, false),
            ("Material    brushedGold_PBR", 1, false, false),
            ("Roughness   0.235", 1, false, false),
            ("Metallic    1.000", 1, false, false),
            ("Clearcoat   1.000", 1, false, false),
        ]
        for (i, r) in rows.enumerated() {
            let y = SH - 30 - CGFloat(i) * 22
            if y < 12 { break }
            if r.3 {
                let hl = Panel(NSRect(x: 6, y: y - 2, width: sideW - 12, height: 20), NSColor(red: 0.18, green: 0.36, blue: 0.56, alpha: 0.55))
                side.addSubview(hl)
            }
            let isHdr = r.2 && r.1 == 0
            let l = lbl(r.0, isHdr ? 10.5 : 11.5, isHdr ? NSColor(white: 0.52, alpha: 1) : (r.2 ? .white : NSColor(white: 0.72, alpha: 1)), r.2 ? .semibold : .regular, mono: r.0.contains("0.000") || r.0.contains("0.235") || r.0.contains("1.000"))
            l.frame = NSRect(x: 12 + CGFloat(r.1) * 12, y: y, width: sideW - 24, height: 18)
            side.addSubview(l)
            if r.0.hasPrefix("Translate") { posLbl = l }
        }

        // Bottom timeline
        let tl = Panel(NSRect(x: 0, y: 0, width: W, height: botH), NSColor(red: 0.15, green: 0.16, blue: 0.175, alpha: 1))
        tl.paint = { b in NSColor(white: 0.06, alpha: 1).setFill(); NSRect(x: 0, y: b.height - 1, width: b.width, height: 1).fill() }
        root.addSubview(tl)
        playBtn = NSButton(title: "Play", target: self, action: #selector(togglePlay))
        playBtn.frame = NSRect(x: 14, y: 38, width: 78, height: 28); playBtn.bezelStyle = .rounded; tl.addSubview(playBtn)
        frameLbl = lbl("000 / 240", 11, NSColor(white: 0.72, alpha: 1), .medium, mono: true)
        frameLbl.frame = NSRect(x: 16, y: 14, width: 82, height: 18); tl.addSubview(frameLbl)

        timeView = Panel(NSRect(x: 106, y: 14, width: W - 126, height: 54), NSColor(red: 0.10, green: 0.11, blue: 0.125, alpha: 1))
        let eRef = eng!
        timeView.paint = { b in
            let attr: [NSAttributedString.Key: Any] = [.font: NSFont.monospacedDigitSystemFont(ofSize: 10.5, weight: .regular), .foregroundColor: NSColor(white: 0.50, alpha: 1)]
            for k in 0...240 where k % 5 == 0 {
                let x = 10 + (b.width - 42) * CGFloat(k) / 240.0
                NSColor(white: k % 20 == 0 ? 0.42 : 0.26, alpha: 1).setFill()
                NSRect(x: x, y: 0, width: 1, height: k % 20 == 0 ? 18 : 9).fill()
                if k % 20 == 0 { ("\(k)" as NSString).draw(at: NSPoint(x: x + 3, y: 20), withAttributes: attr) }
            }
            for k in [5, 48, 88, 114, 180, 206, 238] {
                let x = 10 + (b.width - 42) * CGFloat(k) / 240.0
                NSColor(red: 0.88, green: 0.28, blue: 0.22, alpha: 0.92).setFill()
                NSRect(x: x - 1, y: 0, width: 2.5, height: 34).fill()
            }
            let px = 10 + (b.width - 42) * CGFloat(eRef.animFrame) / 240.0
            NSColor(red: 0.28, green: 0.66, blue: 1.0, alpha: 1).setFill()
            NSRect(x: px - 1.5, y: 0, width: 3, height: b.height).fill()
        }
        tl.addSubview(timeView)

        // Subtle viewport HUD stats pill (top-left inside viewport)
        let hudBg = Panel(NSRect(x: railW + 12, y: H - topH - 76, width: 224, height: 64), NSColor(red: 0.06, green: 0.07, blue: 0.09, alpha: 0.68))
        hudBg.wantsLayer = true; hudBg.layer?.cornerRadius = 7
        root.addSubview(hudBg)
        hud = lbl("", 11.5, NSColor(white: 0.88, alpha: 1), .regular, mono: true)
        hud.maximumNumberOfLines = 3; hud.frame = NSRect(x: 10, y: 6, width: 204, height: 52); hudBg.addSubview(hud)

        let nf = NumberFormatter(); nf.numberStyle = .decimal
        var tick = 0
        eng.onTick = { [unowned self] in
            tick += 1
            if self.eng.playing { self.timeView.needsDisplay = true }
            if tick % 8 == 0 {
                self.playBtn.title = self.eng.playing ? "Pause" : "Play"
                self.frameLbl.stringValue = String(format: "%03d / 240", Int(self.eng.animFrame))
                self.posLbl?.stringValue = String(format: "Translate   0.000  %6.3f   0.000", self.eng.pos.y)
                let mStr = self.eng.wire ? "Wireframe" : (self.eng.shadeAmt > 0.5 ? "Textured" : "Shaded")
                self.hud.stringValue = "Triangles  \(nf.string(from: NSNumber(value: self.eng.totalTris))!)\nMode       \(mStr)\nFPS        \(Int(self.eng.fps.rounded()))"
            }
        }
        v.eng = eng; v.delegate = eng; v.onMode = { [unowned self] in self.setMode($0) }
        v.colorPixelFormat = .bgra8Unorm; v.framebufferOnly = true; v.preferredFramesPerSecond = 60
        win.makeKeyAndOrderFront(nil); win.makeFirstResponder(v); NSApp.activate(ignoringOtherApps: true)
    }
    func applicationShouldTerminateAfterLastWindowClosed(_ s: NSApplication) -> Bool { true }
}

// ==============================================================================
// CLI entrypoints: --env, --shots, --bench, --clip, or interactive AppKit window
// ==============================================================================
func bitmap(_ tx: MTLTexture, _ path: String) {
    let W = tx.width, H = tx.height
    var px = [UInt8](repeating: 0, count: W * H * 4)
    tx.getBytes(&px, bytesPerRow: W * 4, from: MTLRegionMake2D(0, 0, W, H), mipmapLevel: 0)
    let c = CGContext(data: &px, width: W, height: H, bitsPerComponent: 8, bytesPerRow: W * 4,
                      space: CGColorSpace(name: CGColorSpace.sRGB)!,
                      bitmapInfo: CGImageAlphaInfo.noneSkipFirst.rawValue | CGBitmapInfo.byteOrder32Little.rawValue)!
    try! NSBitmapImageRep(cgImage: c.makeImage()!).representation(using: .png, properties: [:])!.write(to: URL(fileURLWithPath: path))
}
func envInt(_ k: String, _ v: Int) -> Int { if let s = getenv(k), let n = Int(String(cString: s)) { return n }; return v }

let args = CommandLine.arguments
if let i = args.firstIndex(of: "--env") {
    let e = BridgeEng(MTLCreateSystemDefaultDevice()!, prefilterOnly: true)
    e.prefilter(args[i + 1], args[i + 2])
    exit(0)
}

if let i = args.firstIndex(of: "--shots") {
    let W = envInt("EL11_W", 1280), H = envInt("EL11_H", 720)
    let e = BridgeEng(MTLCreateSystemDefaultDevice()!)
    e.scale = 1.0
    let tx = e.g.target(.bgra8Unorm, W, H, shared: true)
    let dir = args[i + 1]
    let cams: [String: (Bool, Float, Float, (F3, F3)?)] = [
        "wire":   (true,  0.0, 20.0, (F3(-1.75, -4.45, 1.78), F3(0.12, 0.35, 1.15))),
        "shaded": (false, 0.0, 20.0, (F3(-1.75, -4.45, 1.78), F3(0.12, 0.35, 1.15))),
        "tex":    (false, 1.0, 20.0, (F3(-1.75, -4.45, 1.78), F3(0.12, 0.35, 1.15))),
        "wave":   (false, 1.0, 145.0, (F3(-1.20, -4.15, 1.65), F3(0.10, -0.55, 1.12))),
        "chair":  (false, 1.0, 20.0, (F3(1.55, -1.25, 1.42), F3(1.00, 0.55, 0.88))),
        "cons":   (false, 1.0, 20.0, (F3(2.35, 1.65, 1.62), F3(4.65, 4.35, 1.18))),
    ]
    for name in args[(i + 2)...] {
        guard let cfg = cams[name] else { continue }
        e.wire = cfg.0; e.shadeAmt = cfg.1; e.wantShade = cfg.1; e.animFrame = cfg.2; e.fixCam = cfg.3; e.tar?.fresh = true
        e.edit(0)
        var ms = 0.0
        let nAcc = cfg.0 ? 2 : 18
        for _ in 0..<nAcc {
            let cb = e.g.q.makeCommandBuffer()!; e.render(cb, to: tx); cb.commit(); cb.waitUntilCompleted()
            ms = (cb.gpuEndTime - cb.gpuStartTime) * 1000
        }
        bitmap(tx, dir + "/s_" + name + ".png")
        print(String(format: "shot %-7s  %.2f ms  tris=%d", (name as NSString).utf8String!, ms, e.totalTris))
    }
    exit(0)
}

if args.contains("--bench") {
    let e = BridgeEng(MTLCreateSystemDefaultDevice()!)
    let tx = e.g.target(.bgra8Unorm, 1920, 1080)
    for (name, w_, sh_) in [("wire", true, Float(0)), ("shaded", false, Float(0)), ("tex", false, Float(1))] {
        e.wire = w_; e.shadeAmt = sh_; e.wantShade = sh_; e.playing = true; e.tar?.fresh = true
        var ms: [Double] = []
        for f in 0..<180 {
            autoreleasepool {
                e.edit(1 / 60); e.az = -2.1 + Float(f) * 0.005
                let cb = e.g.q.makeCommandBuffer()!; e.render(cb, to: tx); cb.commit(); cb.waitUntilCompleted()
                if f >= 10 { ms.append((cb.gpuEndTime - cb.gpuStartTime) * 1000) }
            }
        }
        ms.sort()
        print(String(format: "bench %-7s median %.2f  p95 %.2f  max %.2f ms  (1920x1080, scale=%.2f)",
                     (name as NSString).utf8String!, ms[ms.count / 2], ms[Int(Double(ms.count) * 0.95)], ms.last!, e.scale))
    }
    exit(0)
}

if let i = args.firstIndex(of: "--clip") {
    let W = 3840, H = 2160
    let e = BridgeEng(MTLCreateSystemDefaultDevice()!)
    e.scale = 1.0; e.wire = false; e.shadeAmt = 1.0; e.wantShade = 1.0
    let tx = e.g.target(.bgra8Unorm, W, H, shared: true)
    let P = Process(), pi = Pipe()
    P.executableURL = URL(fileURLWithPath: "/opt/homebrew/bin/ffmpeg")
    P.arguments = ["-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", "3840x2160", "-r", "30", "-i", "pipe:0"] + Array(args[(i + 3)...]) + [args[i + 2]]
    P.standardInput = pi; try! P.run()
    let N = Int(Float(args[i + 1])! * 30)
    var px = [UInt8](repeating: 0, count: W * H * 4)
    for f in 0..<N {
        autoreleasepool {
            let u = Float(f) / Float(max(1, N - 1))
            e.az = -2.35 + u * 0.95; e.dist = 4.9 - 0.85 * u; e.el = 0.18 + 0.04 * sin(u * Float.pi)
            e.animFrame = Float(f) * 24.0 / 30.0; e.edit(1 / 30)
            let cb = e.g.q.makeCommandBuffer()!; e.render(cb, to: tx); cb.commit(); cb.waitUntilCompleted()
            tx.getBytes(&px, bytesPerRow: W * 4, from: MTLRegionMake2D(0, 0, W, H), mipmapLevel: 0)
            pi.fileHandleForWriting.write(Data(px))
        }
    }
    pi.fileHandleForWriting.closeFile(); P.waitUntilExit(); print("clip", N, "frames"); exit(0)
}

let app = NSApplication.shared
let del = ShipyardApp()
app.setActivationPolicy(.regular)
app.delegate = del
app.run()
