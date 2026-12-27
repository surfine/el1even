// Run macOS 11 with Virtualization.framework: its generic platform, its Linux boot loader and two
// custom Virtio devices. One carries what the guest's kernel wants from the GPU and the AES engine,
// see osfmk/arm64/vz_bridge.c in patches/xnu.patch. The other is the small disk of a virtual Mac.
//
// The only entitlement is com.apple.security.virtualization. The GPU is ParavirtualizedGraphics;
// its interface for macOS 11's IOSurface mapper is not in the SDK's headers, so it is declared here.
#import <Virtualization/Virtualization.h>
#import <ParavirtualizedGraphics/ParavirtualizedGraphics.h>
#import <AppKit/AppKit.h>
#import <IOSurface/IOSurface.h>
#import <QuartzCore/QuartzCore.h>
#import <poll.h>
#import <pthread/qos.h>
#import <stdatomic.h>
#import <CommonCrypto/CommonCrypto.h>
#import <mach/mach_time.h>
#import "../clipboard.h"

#define RAM_BASE 0x70000000ull
#define RING 256
#define CONSOLE 0x8000

typedef struct { _Atomic uint64_t sequence; uint32_t address, flags; uint64_t value; _Atomic uint64_t done; } Request;
typedef struct {
    uint64_t magic[2]; uint32_t enabled; _Atomic uint32_t host_idle, device_ready; uint32_t pad;
    _Atomic uint64_t tickets, console_head, faults; uint64_t pad2[8]; Request ring[RING]; char console[CONSOLE];
} Shared;

typedef struct { uint64_t physicalAddress, physicalLength; void *host; } PGRange;
@interface PGMemoryMapDescriptor : NSObject
- (void)addRange:(PGRange)range;
@end
@interface PGDeviceDescriptor (Mapper)
@property (readwrite, nonatomic) bool usingIOSurfaceMapper;
@property (nonatomic, retain) PGMemoryMapDescriptor *memoryMapDescriptor;
@end
@interface PGIOSurfaceHostDeviceDescriptor : NSObject
@property (nonatomic, retain) PGMemoryMapDescriptor *memoryMapDescriptor;
@property (readwrite, nonatomic) unsigned long long mmioLength;
@property (readwrite, nonatomic, copy) bool (^raiseInterrupt)(uint32_t);
@end
@interface PGIOSurfaceHostDevice : NSObject
- (instancetype)initWithDescriptor:(PGIOSurfaceHostDeviceDescriptor *)d;
- (uint64_t)mmioReadAtOffset:(size_t)o;
- (void)mmioWriteAtOffset:(size_t)o value:(uint64_t)v;
@end
@interface PGDisplayDescriptor (Hidden)
@property (readwrite, nonatomic) double scaleFactor;
@property (readwrite, nonatomic, copy) void (^cursorGlyphHandler2)(CGImageRef, PGDisplayCoord_t);
@end

__attribute__((noreturn)) static void fail(NSString *what, NSError *e) {
    fprintf(stderr, "%s: %s\n", what.UTF8String, (e.localizedFailureReason ?: e.localizedDescription ?: @"").UTF8String);
    usleep(200000);     // let the console's thread write the rest
    exit(1);
}
static double now(void) { return clock_gettime_nsec_np(CLOCK_UPTIME_RAW) / 1e9; }
static double t0;
static Shared *shared;
static dispatch_semaphore_t wake;
static VZCustomVirtioDevice *device;
static _Atomic int pending[3];
static id<PGDevice> gpu;
static PGIOSurfaceHostDevice *mapper;

// Runs on the device's queue.
static void deliver(void) {
    for (int i = 0; i < 3; i++) {
        if (!atomic_load(&pending[i])) continue;
        VZVirtioQueueElement *e = [[device queueAtIndex:i + 1] nextElement];
        if (!e) {       // the guest gives the buffers back with its next request
            dispatch_after(dispatch_time(0, NSEC_PER_MSEC), device.deviceQueue, ^{ deliver(); });
            continue;
        }
        // Clear this first: an interrupt that comes from now on needs a delivery of its own.
        atomic_store(&pending[i], 0);
        uint32_t one = 1;
        [e writeBuffer:&one exactLength:4 error:nil];
        [e returnToQueue];
    }
}
// Interrupts of one kind merge until the guest gets them, as on a wire.
static void interrupt(int i) {
    if (!atomic_exchange(&pending[i], 1)) dispatch_async(device.deviceQueue, ^{ deliver(); });
}

// The AES engine of a virtual Mac. The key store needs it. The register layout and the built-in
// keys are those of QEMU's vmapple machine, so a disk can move between the two.
static struct { uint32_t irq, enable, flag, fifo[9], count; struct { uint8_t bytes[32]; uint32_t size; } key[2]; uint32_t iv[4][4]; BOOL encrypt, cbc; } aes;
static uint8_t *memory;
static uint64_t memory_size;
static uint8_t *guest(uint64_t at, uint64_t size) { return at >= RAM_BASE && size <= memory_size && at - RAM_BASE <= memory_size - size ? memory + (at - RAM_BASE) : NULL; }

static BOOL aes_command(void) {
    uint32_t *f = aes.fifo, c = f[0], n = aes.count - 1;
    switch (c >> 28) {
    case 1: {
        static const uint8_t sizes[] = {16, 24, 32, 0};
        uint32_t k = c >> 27 & 1, built_in = c >> 24 & 7, size = sizes[c >> 22 & 3];
        if (!built_in && (!size || n < size / 4)) return NO;
        aes.encrypt = c >> 20 & 1; aes.cbc = (c >> 16 & 3) == 1;
        memset(&aes.key[k], 0, sizeof aes.key[k]);
        if (built_in) { aes.key[k].bytes[0] = built_in; aes.key[k].size = 32; }
        else { memcpy(aes.key[k].bytes, f + 1, size); aes.key[k].size = size; }
        return YES;
    }
    case 2:
        if (n < 4) return NO;
        memcpy(aes.iv[c >> 26 & 3], f + 1, 16);
        return YES;
    case 5: {
        if (n < 3) return NO;
        uint32_t k = c >> 27 & 1, size = c & 0xffffff;
        uint8_t *from = guest(f[2] | ((uint64_t)f[1] << 16 & 0xffff00000000), size), *to = guest(f[3] | ((uint64_t)f[1] << 32 & 0xffff00000000), size);
        size_t done = 0;
        if (!from || !to || CCCrypt(aes.encrypt ? kCCEncrypt : kCCDecrypt, kCCAlgorithmAES, aes.cbc ? 0 : kCCOptionECBMode, aes.key[k].bytes, aes.key[k].size,
            aes.iv[c >> 25 & 3], from, size, to, size, &done)) fprintf(stderr, "aes: bad transfer\n");
        return YES;
    }
    case 6: {
        if (n < 1) return NO;
        uint8_t *to = guest(f[1] | ((uint64_t)c << 32 & 0xff00000000), 16);
        if (to) memcpy(to, aes.iv[c >> 26 & 3], 16);
        return YES;
    }
    case 8:
        if (c >> 27 & 1) aes.irq |= 1 << 5;
        aes.flag = c & 0xff;
        return YES;
    }
    aes.irq |= 1 << 2;
    return YES;
}
static uint32_t aes_read(uint32_t at) {
    switch (at) { case 0xc: return 0x3f80; case 0x18: return aes.irq; case 0x1c: return aes.enable; case 0x24: return 2; case 0x30: return aes.flag; }
    return 0;
}
static void aes_write(uint32_t at, uint32_t v) {
    BOOL raised = aes.irq & aes.enable;
    if (at == 0x18) aes.irq &= ~v;
    if (at == 0x1c) aes.enable = v;
    if (at == 0x200 && aes.count < 9) { aes.fifo[aes.count++] = v; if (aes_command()) aes.count = 0; }
    if (!raised && (aes.irq & aes.enable)) interrupt(2);
}

static void serve(void) {
    uint64_t next = 0;
    double busy = now();
    for (;;) {
        Request *r = &shared->ring[next % RING];
        if (atomic_load_explicit(&r->sequence, memory_order_acquire) == next + 1) {
            uint32_t at = r->address & 0xffff;
            BOOL write = r->flags & 0x100; uint32_t which = r->address >> 16;
            @autoreleasepool {
                if (which == 3) r->value = 0;
                else if (which == 2) { if (write) aes_write(at, (uint32_t)r->value); else r->value = aes_read(at); }
                else if (which == 1) { if (write) [mapper mmioWriteAtOffset:at value:r->value]; else r->value = [mapper mmioReadAtOffset:at]; }
                else if (write) [gpu mmioWriteAtOffset:at value:(uint32_t)r->value]; else r->value = [gpu mmioReadAtOffset:at];
            }
            atomic_store_explicit(&r->done, ++next, memory_order_release);
            busy = now();
            continue;
        }
        if (now() - busy < 50e-6) { __builtin_arm_yield(); continue; }
        if (!atomic_load(&shared->device_ready)) { usleep(50); continue; }
        atomic_store(&shared->host_idle, 1);
        atomic_thread_fence(memory_order_seq_cst);
        if (atomic_load(&r->sequence) != next + 1) { dispatch_semaphore_wait(wake, dispatch_time(0, NSEC_PER_SEC / 10)); }
        atomic_store(&shared->host_idle, 0);
        busy = now();
    }
}

// The small disk of a virtual Mac: NVRAM and the storage of the key store. It speaks the block
// device protocol; the configuration carries Apple's type of disk (2: this one) in a reserved place.
@interface Aux : NSObject <VZCustomVirtioDeviceDelegate, VZCustomVirtioDeviceConfigurationDelegate>
@end
@implementation Aux {
@public
    int file;
    uint64_t size;
}
- (VZCustomVirtioDeviceConfiguration *)configuration:(NSString *)path {
    file = open(path.fileSystemRepresentation, O_RDWR | O_EXLOCK | O_NONBLOCK);
    if (file < 0) { fprintf(stderr, "%s: %s\n", path.fileSystemRepresentation, strerror(errno)); return nil; }
    size = lseek(file, 0, SEEK_END);
    struct __attribute__((packed)) {
        uint64_t sectors; uint32_t size_max, seg_max; uint16_t cylinders; uint8_t heads, per_track; uint32_t block;
        uint8_t physical, alignment; uint16_t minimum; uint32_t optimal; uint8_t writeback, unused; uint16_t queues;
        uint32_t discard_max, discard_seg, discard_align, zero_max, zero_seg; uint8_t unmap, unused2[3]; uint32_t apple_type, erase_seg, erase_align; uint8_t zoned[24];
    } g = { .sectors = size / 512, .seg_max = 126, .block = 512, .queues = 1, .apple_type = 2 };
    _Static_assert(sizeof g == 96, "layout");
    VZCustomVirtioDeviceConfiguration *c = [[VZCustomVirtioDeviceConfiguration alloc] init];
    c.deviceID = 61; c.PCIClassID = 1; c.PCISubclassID = 0; c.virtioQueueCount = 1;
    c.optionalFeatures.subset0 = 1 << 2 | 1 << 6 | 1 << 9;          // segments, block size, flush
    c.deviceSpecificConfiguration = [[VZVirtioDeviceSpecificConfiguration alloc] initWithConfigurationData:[NSData dataWithBytes:&g length:sizeof g]];
    c.provider = [[VZCustomVirtioDeviceDelegateProvider alloc] initWithDeviceQueue:dispatch_queue_create("aux", 0) delegate:self];
    return c;
}
- (void)customVirtioConfiguration:(id)c didCreateDevice:(VZCustomVirtioDevice *)d { d.delegate = self; }
- (void)customVirtioDeviceDidAcceptDriverOk:(VZCustomVirtioDevice *)d { fprintf(stderr, "%.2f aux disk ready\n", now() - t0); [self work:[d queueAtIndex:0]]; }
- (void)customVirtioDevice:(id)d didReceiveNotificationForQueue:(VZVirtioQueue *)q { [self work:q]; }
- (void)work:(VZVirtioQueue *)q {
    for (VZVirtioQueueElement *e; (e = [q nextElement]);) {
        struct { uint32_t type, reserved; uint64_t sector; } r;
        uint8_t status = 1;
        if ([e readBytesIntoBuffer:&r exactLength:16 error:nil] && e.writeBuffersAvailableByteCount) {
            size_t in = e.writeBuffersAvailableByteCount - 1, out = e.readBuffersAvailableByteCount, n = r.type == 1 ? out : in;
            BOOL fits = r.sector <= size / 512 && n <= size - r.sector * 512;
            NSMutableData *data = [NSMutableData dataWithLength:n];
            if (r.type == 0 && fits && pread(file, data.mutableBytes, n, r.sector * 512) == n) status = 0;
            else if (r.type == 1 && fits && [e readBytesIntoBuffer:data.mutableBytes exactLength:n error:nil] && pwrite(file, data.bytes, n, r.sector * 512) == n) status = 0;
            else if (r.type == 4) status = fsync(file) != 0;
            else if (r.type == 8) { if (n) strncpy(data.mutableBytes, "EL1EVEN-AUX", n); status = 0; }
            else if (r.type == 0x10000) status = 0;                 // barrier: requests are done in order
            // Discard is only a hint. Do not refuse it: macOS 11's driver does not wake the thread that
            // waits for a request when that request fails, and the kernel can stop later.
            else if (r.type == 11) status = 0;
            else if (r.type > 1) status = 2;
            if (in) [e writeBuffer:data.mutableBytes exactLength:in error:nil];
            [e writeBuffer:&status exactLength:1 error:nil];
        }
        [e returnToQueue];
    }
}
@end

// VZVirtualMachineView passes keys and the pointer to the guest; the picture is ours. The view
// converts the pointer's place with the frame of its own picture, which stays empty, because the
// guest has no driver for that display.
@interface Screen : VZVirtualMachineView
- (void)glyph:(NSImage *)image hotSpot:(NSPoint)at;
@property (nonatomic) BOOL pointerHidden;
@end
@implementation Screen {
    NSCursor *pointer, *none;
    NSTrackingArea *area;
}
- (void)layout {
    [super layout];
    for (NSView *v in self.subviews) v.frame = self.bounds;
    [CATransaction begin]; [CATransaction setDisableActions:YES];
    for (CALayer *l in self.layer.sublayers) if ([l.name isEqual:@"picture"]) l.frame = self.bounds;
    [CATransaction commit];
}
// This Mac's pointer takes the shape of the guest's, so it moves without delay.
- (void)glyph:(NSImage *)image hotSpot:(NSPoint)at {
    pointer = [[NSCursor alloc] initWithImage:image hotSpot:at];
    [self showPointer];
}
- (void)setPointerHidden:(BOOL)hidden { _pointerHidden = hidden; [self showPointer]; }
- (void)showPointer {
    if (!self.window.keyWindow || !NSApp.active || !NSPointInRect([self convertPoint:self.window.mouseLocationOutsideOfEventStream fromView:nil], self.bounds)) return;
    if (!none) none = [[NSCursor alloc] initWithImage:[[NSImage alloc] initWithSize:NSMakeSize(1, 1)] hotSpot:NSZeroPoint];
    [_pointerHidden ? none : pointer ?: NSCursor.arrowCursor set];
}
- (void)updateTrackingAreas {
    [super updateTrackingAreas];
    if (area) return;
    area = [[NSTrackingArea alloc] initWithRect:NSZeroRect options:NSTrackingCursorUpdate | NSTrackingActiveInKeyWindow | NSTrackingInVisibleRect owner:self userInfo:nil];
    [self addTrackingArea:area];
}
- (void)cursorUpdate:(NSEvent *)e { [self showPointer]; }
- (void)mouseMoved:(NSEvent *)e { [super mouseMoved:e]; [self showPointer]; }
@end

@interface Mac : NSObject <VZVirtualMachineDelegate, VZCustomVirtioDeviceDelegate, VZCustomVirtioDeviceConfigurationDelegate, NSApplicationDelegate, NSWindowDelegate>
@end
@implementation Mac {
    id<PGDisplay> display;
    id<MTLDevice> metal;
    id<MTLCommandQueue> commands;
    dispatch_queue_t frames;
    IOSurfaceRef surfaces[3];
    id<MTLTexture> textures[3];
    int current;
    BOOL drawing, again;
@public
    CALayer *layer;
    Screen *screen;
    VZGuestMemoryMapping *ram;
}
- (void)customVirtioConfiguration:(id)c didCreateDevice:(VZCustomVirtioDevice *)d { device = d; d.delegate = self; }
- (void)customVirtioDeviceDidAcceptDriverOk:(id)d { fprintf(stderr, "%.2f bridge ready\n", now() - t0); deliver(); }
- (void)customVirtioDevice:(id)d didReceiveNotificationForQueue:(VZVirtioQueue *)q { if (q.queueIndex == 0) dispatch_semaphore_signal(wake); else deliver(); }
- (void)guestDidStopVirtualMachine:(id)v { fprintf(stderr, "%.2f the guest stopped\n", now() - t0); usleep(200000); exit(0); }
- (void)virtualMachine:(id)v didStopWithError:(NSError *)e { fail(@"The virtual Mac stopped", e); }

- (void)modeWidth:(int)w height:(int)h {
    MTLTextureDescriptor *d = [MTLTextureDescriptor texture2DDescriptorWithPixelFormat:MTLPixelFormatBGRA8Unorm width:w height:h mipmapped:NO];
    d.usage = display.minimumTextureUsage;
    d.storageMode = MTLStorageModeShared;
    for (int i = 0; i < 3; i++) {
        if (surfaces[i]) CFRelease(surfaces[i]);
        surfaces[i] = IOSurfaceCreate((__bridge CFDictionaryRef)@{(id)kIOSurfaceWidth: @(w), (id)kIOSurfaceHeight: @(h), (id)kIOSurfaceBytesPerElement: @4,
            (id)kIOSurfaceBytesPerRow: @(IOSurfaceAlignProperty(kIOSurfaceBytesPerRow, w * 4)), (id)kIOSurfacePixelFormat: @((uint32_t)'BGRA')});
        textures[i] = [metal newTextureWithDescriptor:d iosurface:surfaces[i] plane:0];
    }
    fprintf(stderr, "%.2f display mode %dx%d\n", now() - t0, w, h);
}
- (void)frame {
    if (!textures[0]) return;
    if (drawing) { again = YES; return; }
    drawing = YES;
    int i = (current + 1) % 3;
    id<MTLCommandBuffer> b = [commands commandBuffer];
    if (![display encodeCurrentFrameToCommandBuffer:b texture:textures[i] region:MTLRegionMake2D(0, 0, textures[i].width, textures[i].height)]) { drawing = NO; return; }
    [b addCompletedHandler:^(id<MTLCommandBuffer> x) {
        dispatch_async(self->frames, ^{
            self->current = i;
            IOSurfaceRef s = self->surfaces[i];
            [CATransaction begin]; [CATransaction setDisableActions:YES]; self->layer.contents = (__bridge id)s; [CATransaction commit]; [CATransaction flush];
            self->drawing = NO;
            if (self->again) { self->again = NO; [self frame]; }
        });
    }];
    [b commit];
}
- (BOOL)applicationShouldTerminateAfterLastWindowClosed:(NSApplication *)app { return YES; }
- (NSApplicationTerminateReply)applicationShouldTerminate:(NSApplication *)app { return [self mayStop] ? NSTerminateNow : NSTerminateCancel; }
- (BOOL)windowShouldClose:(NSWindow *)w { if ([self mayStop]) exit(0); return NO; }
- (BOOL)mayStop {
    NSAlert *a = [NSAlert new];
    a.messageText = @"Stop Big Sur without shutting it down?";
    a.informativeText = @"You lose changes that are not saved. To shut it down, choose Shut Down from its Apple menu.";
    [a addButtonWithTitle:@"Cancel"]; [a addButtonWithTitle:@"Stop"].hasDestructiveAction = YES;
    return [a runModal] == NSAlertSecondButtonReturn;
}
- (void)graphicsWidth:(int)w height:(int)h size:(uint64_t)size {
    metal = MTLCreateSystemDefaultDevice(); commands = [metal newCommandQueue];
    frames = dispatch_queue_create("frames", 0);
    PGMemoryMapDescriptor *map = [PGMemoryMapDescriptor new];
    [map addRange:(PGRange){RAM_BASE, size, ram.mutableBytes}];
    PGIOSurfaceHostDeviceDescriptor *m = [PGIOSurfaceHostDeviceDescriptor new];
    m.memoryMapDescriptor = map; m.mmioLength = 0x10000;
    m.raiseInterrupt = ^bool(uint32_t v) { interrupt(1); return true; };
    mapper = [[PGIOSurfaceHostDevice alloc] initWithDescriptor:m];
    PGDeviceDescriptor *g = [PGDeviceDescriptor new];
    g.device = metal; g.usingIOSurfaceMapper = true; g.memoryMapDescriptor = map;
    g.raiseInterrupt = ^(uint32_t v) { interrupt(0); };
    gpu = PGCreateDeviceWithDescriptor(g);
    PGDisplayDescriptor *d = [PGDisplayDescriptor new];
    double ppi = w >= 2048 ? 220 : 110;
    d.name = @"Big Sur"; d.sizeInMillimeters = NSMakeSize(w * 25.4 / ppi, h * 25.4 / ppi);
    if (ppi >= 200 && [d respondsToSelector:@selector(setScaleFactor:)]) [d setValue:@2 forKey:@"scaleFactor"];
    d.queue = dispatch_queue_create("display", 0);
    d.newFrameEventHandler = ^{ dispatch_async(self->frames, ^{ [self frame]; }); };
    d.modeChangeHandler = ^(PGDisplayCoord_t s, OSType f) { dispatch_sync(self->frames, ^{ [self modeWidth:s.x height:s.y]; }); };
    // Without these, the guest's pointer is part of the picture.
    double k = ppi / 110;
    if ([d respondsToSelector:@selector(setCursorGlyphHandler2:)]) {
        d.cursorGlyphHandler2 = ^(CGImageRef glyph, PGDisplayCoord_t hot) {
            NSImage *image = [[NSImage alloc] initWithCGImage:glyph size:NSMakeSize(CGImageGetWidth(glyph) / k, CGImageGetHeight(glyph) / k)];
            dispatch_async(dispatch_get_main_queue(), ^{ [self->screen glyph:image hotSpot:NSMakePoint(hot.x / k, hot.y / k)]; });
        };
        d.cursorShowHandler = ^(BOOL show) { dispatch_async(dispatch_get_main_queue(), ^{ self->screen.pointerHidden = !show; }); };
        d.cursorMoveHandler = ^{};
    } else dispatch_async(dispatch_get_main_queue(), ^{ self->screen.pointerHidden = YES; });
    display = [gpu newDisplayWithDescriptor:d port:0 serialNum:1];
    display.modeList = @[[[PGDisplayMode alloc] initWithSizeInPixels:(PGDisplayCoord_t){w, h} refreshRateInHz:60]];
    fprintf(stderr, "%.2f gpu %s mapper %s\n", now() - t0, gpu ? "ok" : "failed", mapper ? "ok" : "failed");
}
@end

#ifdef TEST
#include "test.m"
#endif

// The clipboard. Its text goes through a serial port of its own to src/guest/clipboard.m.
static int clipboard_in, clipboard_out;
static void broken(void) { for (;;) sleep(1000); }      // go on without the clipboard
static void confused(void) {
    char rest[4096];
    fprintf(stderr, "%.2f clipboard: starting again\n", now() - t0);
    for (struct pollfd p = {clipboard_in, POLLIN}; poll(&p, 1, 100) > 0 && read(clipboard_in, rest, sizeof rest) > 0;) {}
}
static void connected(void) { offer(); }

// The shared folder. The guest's src/guest/relay.c connects to this port, and each connection gets a server of its own.
@interface Folder : NSObject <VZVirtioSocketListenerDelegate>
@end
@implementation Folder { @public NSString *command; }
- (BOOL)listener:(VZVirtioSocketListener *)l shouldAcceptNewConnection:(VZVirtioSocketConnection *)c fromSocketDevice:(VZVirtioSocketDevice *)d {
    NSTask *server = [NSTask new];
    server.executableURL = [NSURL fileURLWithPath:@"/bin/sh"];
    server.arguments = @[@"-c", [@"exec " stringByAppendingString:command]];
    server.standardInput = [[NSFileHandle alloc] initWithFileDescriptor:c.fileDescriptor closeOnDealloc:NO];
    server.standardOutput = NSFileHandle.fileHandleWithNullDevice;
    server.terminationHandler = ^(NSTask *t) { dispatch_async(dispatch_get_main_queue(), ^{ [c close]; }); };
    return [server launchAndReturnError:nil];
}
@end

// Everything the guest's kernel writes to its serial port, from the start.
static void copy_console(NSString *path) {
    FILE *out = fopen(path.fileSystemRepresentation, "w");
    if (!out) return;
    for (uint64_t at = 0;; usleep(5000)) {
        uint64_t head = atomic_load(&shared->console_head);
        if (head == at) continue;
        if (head - at > CONSOLE) at = head - CONSOLE;
        for (; at < head; at++) fputc(shared->console[at % CONSOLE], out);
        fflush(out);
    }
}

static VZVirtualMachineConfiguration *configuration(NSUserDefaults *o, Mac *mac, Aux *aux, dispatch_queue_t queue) {
    NSError *e;
    VZVirtualMachineConfiguration *c = [[VZVirtualMachineConfiguration alloc] init];
    c.CPUCount = [o integerForKey:@"cpus"];
    c.memorySize = (uint64_t)[o integerForKey:@"memory"] << 20;
    c.platform = [[VZGenericPlatformConfiguration alloc] init];
    c.bootLoader = [[VZLinuxBootLoader alloc] initWithKernelURL:[NSURL fileURLWithPath:[o stringForKey:@"image"]]];

    VZDiskImageStorageDeviceAttachment *disk = [[VZDiskImageStorageDeviceAttachment alloc] initWithURL:[NSURL fileURLWithPath:[o stringForKey:@"disk"]]
        readOnly:NO cachingMode:VZDiskImageCachingModeCached synchronizationMode:VZDiskImageSynchronizationModeFsync error:&e];
    if (!disk) fail(@"The disk does not open", e);
    c.storageDevices = @[[[VZVirtioBlockDeviceConfiguration alloc] initWithAttachment:disk]];

    // macOS numbers its network interfaces by address, so keep the one that QEMU gives.
    VZVirtioNetworkDeviceConfiguration *net = [[VZVirtioNetworkDeviceConfiguration alloc] init];
    net.attachment = [[VZNATNetworkDeviceAttachment alloc] init];
    net.MACAddress = [[VZMACAddress alloc] initWithString:@"52:54:00:12:34:56"];
    c.networkDevices = @[net];

    VZVirtioSoundDeviceConfiguration *sound = [[VZVirtioSoundDeviceConfiguration alloc] init];
    VZVirtioSoundDeviceOutputStreamConfiguration *speaker = [[VZVirtioSoundDeviceOutputStreamConfiguration alloc] init];
    speaker.sink = [[VZHostAudioOutputStreamSink alloc] init];
    sound.streams = @[speaker];
    c.audioDevices = @[sound];

    c.usbControllers = @[[[VZXHCIControllerConfiguration alloc] init]];
    c.keyboards = @[[[VZUSBKeyboardConfiguration alloc] init]];
    c.pointingDevices = @[[[VZUSBScreenCoordinatePointingDeviceConfiguration alloc] init]];
    // The guest does not use this display. Without one, the view does not pass the pointer on.
    VZVirtioGraphicsDeviceConfiguration *graphics = [[VZVirtioGraphicsDeviceConfiguration alloc] init];
    graphics.scanouts = @[[[VZVirtioGraphicsScanoutConfiguration alloc] initWithWidthInPixels:[o integerForKey:@"width"] heightInPixels:[o integerForKey:@"height"]]];
    c.graphicsDevices = @[graphics];

    // macOS 11 sets up the queues of a port with a name too late for this framework, and no data goes through. It is in
    // time for this older kind of port, which VZSpiceAgentPortAttachment does not work with. So this program does its part.
    if ([o boolForKey:@"clipboard"]) {
        NSPipe *in = [NSPipe pipe], *out = [NSPipe pipe];
        VZVirtioConsoleDeviceSerialPortConfiguration *port = [[VZVirtioConsoleDeviceSerialPortConfiguration alloc] init];
        port.attachment = [[VZFileHandleSerialPortAttachment alloc] initWithFileHandleForReading:out.fileHandleForReading fileHandleForWriting:in.fileHandleForWriting];
        c.serialPorts = @[port];
        clipboard_in = dup(in.fileHandleForReading.fileDescriptor); clipboard_out = dup(out.fileHandleForWriting.fileDescriptor);
    }

    if ([o stringForKey:@"share"]) c.socketDevices = @[[[VZVirtioSocketDeviceConfiguration alloc] init]];

    VZCustomVirtioDeviceConfiguration *bridge = [[VZCustomVirtioDeviceConfiguration alloc] init];
    bridge.deviceID = 60; bridge.PCIClassID = 0xff; bridge.PCISubclassID = 0; bridge.virtioQueueCount = 4;
    bridge.provider = [[VZCustomVirtioDeviceDelegateProvider alloc] initWithDeviceQueue:queue delegate:mac];
    VZCustomVirtioDeviceConfiguration *small = [aux configuration:[o stringForKey:@"aux"]];
    if (!small) exit(1);
    c.customVirtioDevices = @[bridge, small];
    if (![c validateWithError:&e]) fail(@"This Mac can not run the virtual Mac", e);
    return c;
}

int main(void) { @autoreleasepool {
    NSUserDefaults *o = NSUserDefaults.standardUserDefaults;
    [o registerDefaults:@{@"memory": @8192, @"cpus": @4, @"width": @2560, @"height": @1600}];
    for (NSString *name in @[@"image", @"disk", @"aux"])
        if (![o stringForKey:name]) { fprintf(stderr, "needs -image, -disk and -aux\n"); return 1; }
    NSString *image = [o stringForKey:@"image"];
    // The image says where the page is that the kernel shares with this program.
    uint64_t bridge = 0;
    int f = open(image.fileSystemRepresentation, O_RDONLY);
    if (pread(f, &bridge, 8, 0x1000 + 16 * 8) != 8) { perror("the start image"); return 1; }
    close(f);

    int w = (int)[o integerForKey:@"width"], h = (int)[o integerForKey:@"height"];
    dispatch_queue_t queue = dispatch_queue_create("bridge", dispatch_queue_attr_make_with_qos_class(0, QOS_CLASS_USER_INTERACTIVE, 0));
    Mac *mac = [Mac new];
    Aux *aux = [Aux new];
    wake = dispatch_semaphore_create(0);
    VZVirtualMachineConfiguration *c = configuration(o, mac, aux, queue);
    VZVirtualMachine *vm = [[VZVirtualMachine alloc] initWithConfiguration:c];
    vm.delegate = mac;
    Folder *folder = [Folder new];
    VZVirtioSocketListener *listener = [[VZVirtioSocketListener alloc] init];
    if ((folder->command = [o stringForKey:@"share"])) {
        listener.delegate = folder;
        [(VZVirtioSocketDevice *)vm.socketDevices[0] setSocketListener:listener forPort:2049];
    }
    mac->layer = [CALayer layer];
    t0 = now();
    [vm startWithCompletionHandler:^(NSError *e) {
        unlink(image.fileSystemRepresentation);     // it is in the virtual Mac's memory now
        if (e) fail(@"The virtual Mac did not start", e);
        dispatch_async(queue, ^{
            mac->ram = [device guestMemoryMappingAtPhysicalAddress:RAM_BASE length:c.memorySize];
            if (!mac->ram) fail(@"The virtual Mac's memory is not available", nil);
            memory = mac->ram.mutableBytes; memory_size = c.memorySize;
            shared = (Shared *)(memory + bridge - RAM_BASE);
            [mac graphicsWidth:w height:h size:c.memorySize];
            [NSThread detachNewThreadWithBlock:^{ pthread_set_qos_class_self_np(QOS_CLASS_USER_INTERACTIVE, 0); serve(); }];
            if ([o stringForKey:@"console"]) [NSThread detachNewThreadWithBlock:^{ copy_console([o stringForKey:@"console"]); }];
        });
    }];

    NSApplication *app = NSApplication.sharedApplication;
    app.delegate = mac;
    app.activationPolicy = NSApplicationActivationPolicyRegular;
    NSMenu *bar = [NSMenu new], *menu = [NSMenu new];
    [bar addItem:[NSMenuItem new]]; bar.itemArray[0].submenu = menu;
    [menu addItemWithTitle:@"Enter Full Screen" action:@selector(toggleFullScreen:) keyEquivalent:@""];
    [menu addItemWithTitle:@"Quit" action:@selector(terminate:) keyEquivalent:@""];
    app.mainMenu = bar;
    double k = w >= 2048 ? 2 : 1;
    NSWindow *window = [[NSWindow alloc] initWithContentRect:NSMakeRect(0, 0, w / k, h / k)
        styleMask:NSWindowStyleMaskTitled | NSWindowStyleMaskClosable | NSWindowStyleMaskMiniaturizable | NSWindowStyleMaskResizable backing:NSBackingStoreBuffered defer:NO];
    window.releasedWhenClosed = NO; window.delegate = mac;
    window.contentAspectRatio = NSMakeSize(w, h);
    window.collectionBehavior = NSWindowCollectionBehaviorFullScreenPrimary;
    window.title = @"macOS Big Sur";
    Screen *view = [[Screen alloc] initWithFrame:window.contentView.bounds];
    mac->screen = view;
    view.virtualMachine = vm; view.capturesSystemKeys = YES; view.wantsLayer = YES;
    mac->layer.name = @"picture"; mac->layer.zPosition = 1; mac->layer.frame = view.bounds; mac->layer.contentsGravity = kCAGravityResize;
    [view.layer addSublayer:mac->layer];
    window.contentView = view; [window makeFirstResponder:view]; [window center];
#ifdef TEST
    if (test(mac->layer, window, view)) { [app run]; return 0; }
#endif
    if ([o boolForKey:@"clipboard"]) share_clipboard(clipboard_in, clipboard_out);
    [window makeKeyAndOrderFront:nil];
    [app activateIgnoringOtherApps:YES];
    [app run];
} return 0; }
