// A library that bigsur adds to Big Sur's driver for the virtual graphics chip (see lib/gpudriver.py).
// It corrects two errors of getBytes, the call that copies a texture to the program's memory:
//
// - With a compressed texture (BC, ASTC), the driver exchanges source and destination. The program
//   gets nothing, and its own memory goes over the texture.
// - On Apple silicon, processor and GPU share one memory. Programs read what the GPU drew without
//   asking for a copy. The driver says that this works, but the host has its own copy of each
//   texture, so programs get old data. For example, pictures that SceneKit takes are black.
#import <Metal/Metal.h>
#import <objc/runtime.h>
#import <stdatomic.h>
#import <stdlib.h>
#import <string.h>

typedef struct __attribute__((packed)) {        // the driver's _dimension
    uint16_t flags, unused;
    uint64_t offset, slice;
    uint8_t width, height, depth, bytes;        // of one block
    struct __attribute__((packed)) {
        uint64_t offset, unknown, row;
        uint32_t more[3];
    } level[];
} Layout;

@protocol Texture <MTLTexture>
- (void *)virtualAddress;
- (NSUInteger)parentRelativeSlice;
@end

enum { COMPRESSED = 0x8000 };

static ptrdiff_t dimension;
static id<MTLCommandQueue> queue;               // for the copies from the host
static _Atomic uint64_t commits, ends;          // of the program's command buffers
static char copied;                             // on a texture: the value of commits at its last copy
static void (*oldCommit)(id, SEL);
static void (*oldEnd)(id, SEL, uint64_t, uint64_t, id);
static void (*oldGet)(id, SEL, void *, NSUInteger, NSUInteger, MTLRegion, NSUInteger, NSUInteger);

static void newCommit(id<MTLCommandBuffer> me, SEL s) {
    if (me.commandQueue != queue) commits++;
    oldCommit(me, s);
}

static void newEnd(id<MTLCommandBuffer> me, SEL s, uint64_t from, uint64_t to, id error) {
    if (me.commandQueue != queue) ends++;
    oldEnd(me, s, from, to, error);
}

static void copyFromHost(id<MTLTexture> t) {
    while (t.parentTexture) t = t.parentTexture;
    uint64_t e = ends, c = commits;
    NSNumber *last = objc_getAssociatedObject(t, &copied);
    // Buffers and IOSurfaces have one memory with the host already.
    if (!c || t.buffer || t.iosurface || t.storageMode > MTLStorageModeManaged ||
        (last && last.unsignedLongLongValue == c))
        return;
    static dispatch_once_t once;
    dispatch_once(&once, ^{ queue = [t.device newCommandQueue]; });
    id<MTLCommandBuffer> b = [queue commandBuffer];
    id<MTLBlitCommandEncoder> blit = [b blitCommandEncoder];
    [blit synchronizeResource:t];
    [blit endEncoding];
    dispatch_semaphore_t done = dispatch_semaphore_create(0);
    [b addCompletedHandler:^(id<MTLCommandBuffer> _) { dispatch_semaphore_signal(done); }];
    [b commit];
    // Do not wait forever: the GPU may be waiting for this program.
    if (!dispatch_semaphore_wait(done, dispatch_time(DISPATCH_TIME_NOW, NSEC_PER_SEC)) && e == c)
        objc_setAssociatedObject(t, &copied, @(c), OBJC_ASSOCIATION_RETAIN);
}

static void newGet(id<Texture> me, SEL s, void *to, NSUInteger row, NSUInteger image, MTLRegion r,
                   NSUInteger level, NSUInteger slice) {
    if (oldEnd) copyFromHost(me);
    const Layout *l = *(void **)((char *)(__bridge void *)me + dimension);
    if (!(l->flags & COMPRESSED)) {
        oldGet(me, s, to, row, image, r, level, slice);
        return;
    }
    const uint8_t *from = me.virtualAddress;
    if (!from) return;
    NSUInteger height = MAX(me.height >> level, 1), rows = (height + l->height - 1) / l->height;
    NSUInteger theirRow = l->level[level].row;
    from += l->offset + (me.parentRelativeSlice + slice) * l->slice + l->level[level].offset +
            r.origin.x / l->width * l->bytes;
    for (NSUInteger z = 0; z * l->depth < r.size.depth; z++)
        for (NSUInteger y = 0; y * l->height < r.size.height; y++)
            memcpy((uint8_t *)to + z * image + y * row,
                   from + (r.origin.z / l->depth + z) * rows * theirRow + (r.origin.y / l->height + y) * theirRow,
                   (r.size.width + l->width - 1) / l->width * l->bytes);
}

__attribute__((constructor)) static void start(void) {
    Class texture = objc_getClass("AppleParavirtTexture"), buffer = objc_getClass("AppleParavirtCommandBuffer");
    if (!texture || !buffer) return;
    Ivar layout = class_getInstanceVariable(texture, "_dimension");
    Method get = class_getInstanceMethod(
        texture, @selector(getBytes:bytesPerRow:bytesPerImage:fromRegion:mipmapLevel:slice:));
    Method commit = class_getInstanceMethod(buffer, @selector(commit));
    Method end = class_getInstanceMethod(buffer, sel_registerName("didCompleteWithStartTime:endTime:error:"));
    if (!layout || !get || !commit || !end) return;
    dimension = ivar_getOffset(layout);
    oldGet = (void *)method_setImplementation(get, (IMP)newGet);
    // WindowServer draws all the time and asks for its copies itself.
    if (strcmp(getprogname() ?: "", "WindowServer")) {
        oldCommit = (void *)method_setImplementation(commit, (IMP)newCommit);
        oldEnd = (void *)method_setImplementation(end, (IMP)newEnd);
    }
}
