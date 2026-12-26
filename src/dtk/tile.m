// Tile shaders on the virtual display adapter.  The A12Z has them, and so has the host's GPU, but the display driver of
// macOS 11 has no commands for them.  The command stream that the driver writes for the host does: this file adds the
// missing commands, with the numbers and layouts that the drivers of later macOS versions use.
#import <Metal/Metal.h>
#import <IOKit/IOKitLib.h>
#import <objc/runtime.h>
#import <objc/message.h>
#import <dlfcn.h>
#import "a12z.h"

enum { MEMORY = 0x9c, DISPATCH = 0x9b, BUFFERS = 0x9d, BUFFER_OFFSET, SAMPLERS, SAMPLERS_LOD, TEXTURES, DISPATCH_REGION, // commands of a render pass
       PASS_SAMPLE_COUNT = 0x1e, PASS_SAMPLE_POSITIONS = 0x20, PASS_SAMPLE_LENGTH = 0x22, PASS_MEMORY_LENGTH, PASS_TILE_SIZE, NEW_TILE_PIPELINE = 0x33 };
enum { MAX_BUFFERS = 31, MAX_TEXTURES = 128, MAX_SAMPLERS = 16 };

@protocol Encoder <MTLRenderCommandEncoder>
- (void *)getCommandBytes:(NSUInteger)size forCommand:(uint32_t)command;
- (void *)getCommandBytesRetry:(NSUInteger)size forCommand:(uint32_t)command;
- (BOOL)handleSplits;
- (void)setBuffers:(const id *)b offsets:(const NSUInteger *)o withRange:(NSRange)r withCommand:(uint32_t)c array:(void **)a rangeMax:(uint32_t)m;
- (void)setBytes:(const void *)b length:(NSUInteger)n atIndex:(NSUInteger)i withCommand:(uint32_t)c array:(void **)a rangeMax:(uint32_t)m;
- (void)setTextures:(const id *)t withRange:(NSRange)r withCommand:(uint32_t)c array:(void **)a rangeMax:(uint32_t)m;
- (void)setSamplerStates:(const id *)s withRange:(NSRange)r withCommand:(uint32_t)c array:(void **)a rangeMax:(uint32_t)m;
- (void)setSamplerStates:(const id *)s lodMinClamps:(const float *)l lodMaxClamps:(const float *)h withRange:(NSRange)r withCommand:(uint32_t)c array:(void **)a rangeMax:(uint32_t)m;
@end
@protocol Allocator - (void *)allocateOperationBytes:(NSUInteger)size; - (const void *)contents; - (NSUInteger)length; @end
@protocol Serializer - (uint32_t)newRenderPipelineStateRef; @end
@protocol Device <MTLDevice> - (id<Serializer>)serializer; - (void *)deviceRef; - (id)compiler; @end
@protocol Variant - (id)function; - (id)descriptorBuffer; @end
@protocol Function - (uint32_t)functionRef; @end
@protocol Compiler - (id)newComputePipelineStateWithDescriptor:(id)d options:(NSUInteger)o reflection:(id *)r error:(NSError **)e completionHandler:(id)h NS_RETURNS_RETAINED; @end

// What a render pass has bound for its tile shaders.  The driver's code keeps the objects in these arrays alive.
@interface A12ZBound : NSObject { @public void *buffers[MAX_BUFFERS], *textures[MAX_TEXTURES], *samplers[MAX_SAMPLERS]; } @end
@implementation A12ZBound
- (void)dealloc {
    for (int i = 0; i < MAX_BUFFERS; i++) if (buffers[i]) CFRelease(buffers[i]);
    for (int i = 0; i < MAX_TEXTURES; i++) if (textures[i]) CFRelease(textures[i]);
    for (int i = 0; i < MAX_SAMPLERS; i++) if (samplers[i]) CFRelease(samplers[i]);
}
@end
static A12ZBound *bound(id me) {
    static char key; A12ZBound *b = objc_getAssociatedObject(me, &key);
    if (!b) { b = [A12ZBound new]; objc_setAssociatedObject(me, &key, b, OBJC_ASSOCIATION_RETAIN_NONATOMIC); }
    return b;
}
// A tile shader may write to what it has: the driver finds out what is written only for vertex and fragment shaders
static void uses(id<Encoder> me, const id<MTLResource> *r, NSUInteger n) {
    for (NSUInteger i = 0; i < n; i++) if (r[i]) [me useResource:r[i] usage:MTLResourceUsageRead | MTLResourceUsageWrite];
}

static void setBuffers(id<Encoder> me, SEL s, const id *b, const NSUInteger *o, NSRange r) { [me setBuffers:b offsets:o withRange:r withCommand:BUFFERS array:bound(me)->buffers rangeMax:MAX_BUFFERS]; uses(me, b, r.length); }
static void setBuffer(id<Encoder> me, SEL s, id b, NSUInteger o, NSUInteger i) { setBuffers(me, s, &b, &o, NSMakeRange(i, 1)); }
static void setBytes(id<Encoder> me, SEL s, const void *b, NSUInteger n, NSUInteger i) { [me setBytes:b length:n atIndex:i withCommand:BUFFERS array:bound(me)->buffers rangeMax:MAX_BUFFERS]; }
static void setOffset(id<Encoder> me, SEL s, NSUInteger o, NSUInteger i) {
    struct __attribute__((packed)) { uint32_t index; uint64_t offset; } *c = [me getCommandBytesRetry:sizeof *c forCommand:BUFFER_OFFSET];
    if (c) { c->index = (uint32_t)i; c->offset = o; }
}
static void setTextures(id<Encoder> me, SEL s, const id *t, NSRange r) {
    if (NSMaxRange(r) > A12Z_TEXTURES) r.length = r.location < A12Z_TEXTURES ? A12Z_TEXTURES - r.location : 0;
    if (r.length) { [me setTextures:t withRange:r withCommand:TEXTURES array:bound(me)->textures rangeMax:MAX_TEXTURES]; uses(me, t, r.length); }
}
static void setTexture(id<Encoder> me, SEL s, id t, NSUInteger i) { setTextures(me, s, &t, NSMakeRange(i, 1)); }
static void setSamplers(id<Encoder> me, SEL s, const id *a, NSRange r) { [me setSamplerStates:a withRange:r withCommand:SAMPLERS array:bound(me)->samplers rangeMax:MAX_SAMPLERS]; }
static void setSampler(id<Encoder> me, SEL s, id a, NSUInteger i) { setSamplers(me, s, &a, NSMakeRange(i, 1)); }
static void setSamplersLod(id<Encoder> me, SEL s, const id *a, const float *l, const float *h, NSRange r) { [me setSamplerStates:a lodMinClamps:l lodMaxClamps:h withRange:r withCommand:SAMPLERS_LOD array:bound(me)->samplers rangeMax:MAX_SAMPLERS]; }
static void setSamplerLod(id<Encoder> me, SEL s, id a, float l, float h, NSUInteger i) { setSamplersLod(me, s, &a, &l, &h, NSMakeRange(i, 1)); }
static void setMemory(id<Encoder> me, SEL s, NSUInteger length, NSUInteger offset, NSUInteger i) {
    struct __attribute__((packed)) { uint64_t length, offset; uint32_t index; } *c = [me getCommandBytesRetry:sizeof *c forCommand:MEMORY];
    if (c) { c->length = length; c->offset = offset; c->index = (uint32_t)i; }
}
static void *work(id<Encoder> me, NSUInteger size, uint32_t command) { // a command that may start a new part of the render pass
    void *c = NULL;
    for (int i = 0; i < 2 && !c; i++) if ([me handleSplits]) c = [me getCommandBytes:size forCommand:command];
    return c;
}
static void dispatch(id<Encoder> me, SEL s, MTLSize threads) { MTLSize *c = work(me, sizeof threads, DISPATCH); if (c) memcpy(c, &threads, sizeof threads); }
static void dispatchLayer(id<Encoder> me, SEL s, MTLSize threads, MTLRegion region, NSUInteger layer) {
    struct __attribute__((packed)) { MTLSize threads; MTLRegion region; uint32_t layer; } *c = work(me, sizeof *c, DISPATCH_REGION), v = { threads, region, (uint32_t)layer };
    if (c) memcpy(c, &v, sizeof v);
}
static void dispatchRegion(id<Encoder> me, SEL s, MTLSize threads, MTLRegion region) { dispatchLayer(me, s, threads, region, 0); }

// What the driver leaves out goes in front of the render pass: how many samples a pass without targets has, where they are,
// the size of the tiles and of what each of them keeps
static BOOL (*writePass)(id, SEL); static ptrdiff_t passDescriptor;
static BOOL pass(id<Encoder> me, SEL s) {
    MTLRenderPassDescriptor *d = (__bridge id)*(void **)((char *)(__bridge void *)me + passDescriptor);
    if (d.defaultRasterSampleCount) { uint32_t *c = [me getCommandBytes:4 forCommand:PASS_SAMPLE_COUNT]; if (!c) return NO; *c = (uint32_t)d.defaultRasterSampleCount; }
    MTLSamplePosition at[8]; NSUInteger n = [d getSamplePositions:NULL count:0];
    if (n && n <= 8) { uint32_t *c = [me getCommandBytes:4 + 8 * n forCommand:PASS_SAMPLE_POSITIONS]; if (!c) return NO; [d getSamplePositions:at count:n]; *c = (uint32_t)n; memcpy(c + 1, at, 8 * n); }
    if (d.imageblockSampleLength) { uint32_t *c = [me getCommandBytes:4 forCommand:PASS_SAMPLE_LENGTH]; if (!c) return NO; *c = (uint32_t)d.imageblockSampleLength; }
    if (d.threadgroupMemoryLength) { uint32_t *c = [me getCommandBytes:4 forCommand:PASS_MEMORY_LENGTH]; if (!c) return NO; *c = (uint32_t)d.threadgroupMemoryLength; }
    if (d.tileWidth || d.tileHeight) { uint16_t *c = [me getCommandBytes:4 forCommand:PASS_TILE_SIZE]; if (!c) return NO; c[0] = d.tileWidth; c[1] = d.tileHeight; }
    return writePass(me, s);
}
static NSUInteger tileWidth(id me, SEL s) { MTLRenderPassDescriptor *d = (__bridge id)*(void **)((char *)(__bridge void *)me + passDescriptor); return d.tileWidth ?: 32; }
static NSUInteger tileHeight(id me, SEL s) { MTLRenderPassDescriptor *d = (__bridge id)*(void **)((char *)(__bridge void *)me + passDescriptor); return d.tileHeight ?: 32; }

// A descriptor as Metal's serializer writes it: how many fields, then for each its number, the type 4 and 32 bits
static void field(NSMutableData *d, uint8_t tag, uint32_t value) { uint8_t b[6] = { tag, 4 }; memcpy(b + 2, &value, 4); [d appendBytes:b length:6]; }
static NSData *pairs(const uint32_t (*p)[2], uint32_t n) { // a list of [index, value]
    NSMutableData *d = [NSMutableData data]; [d appendBytes:&n length:4];
    for (uint32_t i = 0; i < n; i++) { uint32_t at = 4 + 4 * n + 13 * i; [d appendBytes:&at length:4]; }
    for (uint32_t i = 0; i < n; i++) { [d appendBytes:"\2" length:1]; field(d, 0, p[i][0]); field(d, 1, p[i][1]); }
    return d;
}
static NSData *describe(MTLTileRenderPipelineDescriptor *t, uint32_t function) {
    uint32_t colours[8][2], buffers[MAX_BUFFERS][2], nc = 0, nb = 0;
    for (uint32_t i = 0; i < 8; i++) if (t.colorAttachments[i].pixelFormat) { colours[nc][0] = i; colours[nc++][1] = (uint32_t)t.colorAttachments[i].pixelFormat; }
    for (uint32_t i = 0; i < MAX_BUFFERS; i++) if (t.tileBuffers[i].mutability) { buffers[nb][0] = i; buffers[nb++][1] = (uint32_t)t.tileBuffers[i].mutability; }
    NSMutableData *head = [NSMutableData dataWithLength:1], *body = [NSMutableData data]; const char *label = t.label.UTF8String;
    uint8_t n = !!label + (t.maxTotalThreadsPerThreadgroup != 0) + (t.rasterSampleCount > 1) + !!nc + t.threadgroupSizeMatchesTileSize + !!nb + 1; uint32_t at = 1 + 6 * n;
    if (label) { field(head, 0, at); [body appendBytes:label length:strlen(label) + 1]; }
    #define LIST(tag, data) do { while ((at + body.length) & 3) [body increaseLengthBy:1]; field(head, tag, at + (uint32_t)body.length); [body appendData:data]; } while (0)
    if (t.maxTotalThreadsPerThreadgroup) field(head, 6, (uint32_t)t.maxTotalThreadsPerThreadgroup);
    if (t.rasterSampleCount > 1) field(head, 2, (uint32_t)t.rasterSampleCount);
    if (nc) LIST(3, pairs(colours, nc));
    if (t.threadgroupSizeMatchesTileSize) field(head, 4, 1);
    if (nb) LIST(5, pairs(buffers, nb));
    field(head, 1, function); *(uint8_t *)head.mutableBytes = n; [head appendData:body]; return head;
}

// Metal in macOS 11 has no way to compile a tile shader for this driver, but it is a kernel function: it is compiled as one,
// and taken before the driver makes a compute pipeline of it.
static char taken;
typedef id (*Init)(id __attribute__((ns_consumed)), SEL, id, id) NS_RETURNS_RETAINED;
static id (*newCompute)(id, SEL, MTLComputePipelineDescriptor *, id, id *);
static id compute(id me, SEL s, MTLComputePipelineDescriptor *d, id variant, id *message) NS_RETURNS_RETAINED {
    NSString *why = a12z_lacks(variant); if (why) { if (message) *message = why; return nil; }
    NSMutableArray *box = objc_getAssociatedObject(d.computeFunction, &taken);
    if (!box) return newCompute(me, s, d, variant, message);
    @synchronized (box) { [box addObject:variant]; }
    return ((Init)objc_msgSend)([objc_getClass("_MTLComputePipelineState") alloc], sel_registerName("initWithDevice:pipelineStateDescriptor:"), me, d);
}
static void *ivar(id o, const char *name) { Ivar v = class_getInstanceVariable(object_getClass(o), name); return v ? (char *)(__bridge void *)o + ivar_getOffset(v) : NULL; }
static NSError *failed(NSString *why) { return [NSError errorWithDomain:MTLLibraryErrorDomain code:MTLLibraryErrorCompileFailure userInfo:@{ NSLocalizedDescriptionKey: why }]; }

static id newTile(id<Device> me, SEL s, MTLTileRenderPipelineDescriptor *t, MTLPipelineOption options, MTLRenderPipelineReflection **reflection, NSError **error) NS_RETURNS_RETAINED {
    NSError *e = nil; id<MTLFunction> f = t.tileFunction; if (reflection) *reflection = nil;
    if (!f) { if (error) *error = failed(@"tileFunction must not be nil."); return nil; }
    NSMutableArray *box; MTLComputePipelineReflection *r = nil;
    @synchronized (f) { if (!(box = objc_getAssociatedObject(f, &taken))) { box = [NSMutableArray array]; objc_setAssociatedObject(f, &taken, box, OBJC_ASSOCIATION_RETAIN); } }
    MTLComputePipelineDescriptor *c = [MTLComputePipelineDescriptor new]; c.computeFunction = f; if (t.label) c.label = t.label;
    id unused = [(id<Compiler>)[me compiler] newComputePipelineStateWithDescriptor:c options:options reflection:reflection ? &r : NULL error:&e completionHandler:nil]; (void)unused;
    id variant; @synchronized (box) { variant = box.lastObject; }
    if (!variant) { if (error) *error = e ?: failed(@"The tile function could not be compiled."); return nil; }

    id p = ((Init)objc_msgSend)([objc_getClass("AppleParavirtRenderPipelineState") alloc], sel_registerName("initWithDeviceAndTileDesc:tilePipelineStateDescriptor:"), me, t);
    if (!p) { if (error) *error = failed(@"The tile pipeline could not be made."); return nil; }
    *(void **)ivar(p, "_resource1") = (void *)CFBridgingRetain([(id<Variant>)variant descriptorBuffer]); *(void **)ivar(p, "_vertexFunction") = (void *)CFBridgingRetain(variant); // the pipeline lets both go

    id<Allocator> a = [objc_getClass("AppleParavirtAllocator") new]; uint32_t one = 1; [a allocateOperationBytes:4];
    NSData *d = describe(t, [(id<Function>)[(id<Variant>)variant function] functionRef]); uint32_t size = 16 + (((uint32_t)d.length + 3) & ~3), *o = [a allocateOperationBytes:size];
    o[0] = NEW_TILE_PIPELINE; o[1] = size; o[2] = [[me serializer] newRenderPipelineStateRef]; o[3] = (uint32_t)d.length; memcpy(o + 4, d.bytes, d.length);
    *(uint32_t *)ivar(p, "_stateRef") = o[2];
    static io_connect_t (*connection)(void *); if (!connection) connection = dlsym(RTLD_DEFAULT, "IOGPUDeviceGetConnect");
    *(uint32_t *)[a contents] = o[2];  // the kernel's own part: which object this is
    if (IOConnectCallMethod(connection([me deviceRef]), 0x101, NULL, 0, [a contents], [a length], ivar(p, "_objectIndex"), &one, NULL, NULL)) { *(uint32_t *)ivar(p, "_stateRef") = 0; if (error) *error = failed(@"The display adapter did not take the tile pipeline."); return nil; }
    if (reflection && r) { MTLRenderPipelineReflection *x = [objc_getClass("MTLRenderPipelineReflectionInternal") new]; void **v = ivar(x, "_tileArguments"); if (v) { *v = (void *)CFBridgingRetain(r.arguments); *reflection = x; } }
    return p;
}
static void newTileLater(id<Device> me, SEL s, MTLTileRenderPipelineDescriptor *t, MTLPipelineOption options, void (^done)(id, id, NSError *)) {
    t = [t copy];
    dispatch_async(dispatch_get_global_queue(QOS_CLASS_USER_INITIATED, 0), ^{ MTLRenderPipelineReflection *r = nil; NSError *e = nil; id p = newTile(me, s, t, options, &r, &e); done(p, r, e); });
}

void a12z_tile(Class device) {
    Class e = objc_getClass("MTLSerializerRenderCommandEncoder"); Ivar v = class_getInstanceVariable(e, "renderPassDescriptor"); if (!e || !v) return;
    passDescriptor = ivar_getOffset(v);
    #define SET(sel, f) class_replaceMethod(e, @selector(sel), (IMP)f, method_getTypeEncoding(class_getInstanceMethod(e, @selector(sel))) ?: "v@:")
    SET(setTileBuffer:offset:atIndex:, setBuffer); SET(setTileBuffers:offsets:withRange:, setBuffers); SET(setTileBufferOffset:atIndex:, setOffset); SET(setTileBytes:length:atIndex:, setBytes);
    SET(setTileTexture:atIndex:, setTexture); SET(setTileTextures:withRange:, setTextures); SET(setTileSamplerState:atIndex:, setSampler); SET(setTileSamplerStates:withRange:, setSamplers);
    SET(setTileSamplerState:lodMinClamp:lodMaxClamp:atIndex:, setSamplerLod); SET(setTileSamplerStates:lodMinClamps:lodMaxClamps:withRange:, setSamplersLod);
    SET(setThreadgroupMemoryLength:offset:atIndex:, setMemory); SET(dispatchThreadsPerTile:, dispatch); SET(tileWidth, tileWidth); SET(tileHeight, tileHeight);
    class_replaceMethod(e, sel_registerName("dispatchThreadsPerTile:inRegion:"), (IMP)dispatchRegion, "v@:"); class_replaceMethod(e, sel_registerName("dispatchThreadsPerTile:inRegion:withRenderTargetArrayIndex:"), (IMP)dispatchLayer, "v@:");
    writePass = (void *)a12z_put(e, sel_registerName("writeDescriptor"), (IMP)pass);
    newCompute = (void *)a12z_put(device, sel_registerName("newComputePipelineWithDescriptor:variant:errorMessage:"), (IMP)compute);
    class_replaceMethod(device, @selector(newRenderPipelineStateWithTileDescriptor:options:reflection:error:), (IMP)newTile, "@48@0:8@16Q24^@32^@40");
    class_replaceMethod(device, @selector(newRenderPipelineStateWithTileDescriptor:options:completionHandler:), (IMP)newTileLater, "v40@0:8@16Q24@?32");
}
