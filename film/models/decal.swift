import AppKit
let W=2048,H=1024; let c=CGContext(data: nil,width: W,height: H,bitsPerComponent: 8,bytesPerRow: W,space: CGColorSpaceCreateDeviceGray(),bitmapInfo: 0)!; NSGraphicsContext.current=NSGraphicsContext(cgContext: c,flipped: false)
c.setFillColor(gray: 0,alpha: 1); c.fill(CGRect(x: 0,y: 0,width: W,height: H)); let w=NSColor(white: 1,alpha: 1)
func cell(_ k: Int) -> CGRect { CGRect(x: (k%2)*1024,y: H-256-(k/2)*256,width: 1024,height: 256) }        // cell 0 is top left
func text(_ s: String,_ r: CGRect,_ z: CGFloat,_ we: NSFont.Weight,_ k: CGFloat=0,_ dy: CGFloat=0) { let f=NSFont.systemFont(ofSize: z,weight: we); let a=NSAttributedString(string: s,attributes: [.font: f,.foregroundColor: w,.kern: k]); let b=a.size(); a.draw(at: NSPoint(x: r.midX-b.width/2,y: r.midY-b.height/2+dy)) }
var r=cell(0); text("EL11",r,238,.black,10,0); r=cell(1); text("EL1EVEN",r,196,.heavy,26,0)
r=cell(2); w.setFill(); NSRect(x: r.minX+30,y: r.minY+30,width: 964,height: 196).frame(withWidth: 10); let t=NSBezierPath(); t.move(to: NSPoint(x: r.minX+70,y: r.minY+58)); t.line(to: NSPoint(x: r.minX+230,y: r.minY+58)); t.line(to: NSPoint(x: r.minX+150,y: r.minY+200)); t.close(); t.lineWidth=14; w.setStroke(); t.stroke(); text("!",CGRect(x: r.minX+70,y: r.minY+40,width: 160,height: 140),100,.black); text("PINCH POINT",CGRect(x: r.minX+240,y: r.minY+110,width: 740,height: 100),92,.bold,4); text("KEEP HANDS CLEAR OF THE JOINT",CGRect(x: r.minX+240,y: r.minY+40,width: 740,height: 70),42,.medium,2)
r=cell(3); text("SER. NO. 20A5299W",CGRect(x: r.minX,y: r.minY+128,width: 1024,height: 110),88,.semibold,4); text("BUILT 2020 – RESTORED 2026",CGRect(x: r.minX,y: r.minY+24,width: 1024,height: 90),64,.regular,3)
r=cell(5); text("TORQUE 2.4 N·m",r,110,.bold,4)
c.saveGState(); c.scaleBy(x: 2,y: 1); let q=CGRect(x: 0,y: 0,width: 512,height: 512); w.setStroke(); let o=NSBezierPath(ovalIn: q.insetBy(dx: 34,dy: 34)); o.lineWidth=20; o.stroke(); text("11",q,300,.black,2,4); c.restoreGState()
try! Data(bytes: c.data!,count: W*H).write(to: URL(fileURLWithPath: CommandLine.arguments[1]));
