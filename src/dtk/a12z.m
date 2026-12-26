// The limits of the A12Z's GPU, from the release notes of the Developer Transition Kit, for programs in a virtual machine
// that shows an A12Z.  The window server is left alone: it draws the whole screen and needs what the display adapter has.
// The numbers are the answers of the A12Z's own driver in macOS 11.2.3 (AGXMetalA12.bundle, class AGXA12XDevice).
#import <Metal/Metal.h>
#import <objc/runtime.h>
#import <os/log.h>
#import <sys/sysctl.h>
#import <IOKit/IOKitLib.h>
#import <mach/machine.h>
#import <stdlib.h>
#import <ctype.h>
#import "a12z.h"

static bool float32(MTLPixelFormat f) { return f == MTLPixelFormatR32Float || f == MTLPixelFormatRG32Float || f == MTLPixelFormatRGBA32Float; }
static void say(const char *what) { os_log(OS_LOG_DEFAULT, "The Developer Transition Kit has no %{public}s", what); }

static NSString *name(id me, SEL s) { return @"Apple A12Z"; }
// featureProfile 6 is an iPad's GPU of the family Apple 5: Metal has a table with all limits and features for it
static const struct { const char *what; uint16_t value; } answers[] = {
    { "featureProfile", 6 }, { "singleFPConfig", 84 }, { "supports32BitMSAA", 0 }, { "supports32BitFloatFiltering", 0 }, { "supportsQueryTextureLOD", 0 },
    { "isMsaa32bSupported", 0 }, { "isFloat32FilteringSupported", 0 }, { "supports32bpcMSAATextures", 0 }, { "supportsTexture2DMultisampleArray", 0 },
    { "supportsMirrorClampToEdgeSamplerMode", 0 }, { "supportsBlackOrWhiteSamplerBorderColors", 0 }, { "supportsBufferlessClientStorageTexture", 0 },
    { "supportsFragmentOnlyEncoders", 1 }, { "supportsMemorylessRenderTargets", 1 }, { "areProgrammableSamplePositionsSupported", 1 }, { "isFramebufferReadSupported", 1 },
    { "isASTCPixelFormatsSupported", 1 }, { "supportsTileShaders", 1 }, { "maxComputeTextures", A12Z_TEXTURES }, { "maxFragmentTextures", A12Z_TEXTURES }, { "maxVertexTextures", A12Z_TEXTURES },
    { "maxIndirectTextures", A12Z_TEXTURES }, { "maxIndirectBuffers", 96 }, { "maxVisibilityQueryOffset", 65528 },
    { "linearTextureAlignmentBytes", 16 }, { "deviceLinearTextureAlignmentBytes", 16 }, { "deviceLinearReadOnlyTextureAlignmentBytes", 16 },
};
static bool a12z(void) {
    uint32_t family = 0; size_t size = sizeof family;
    if (!sysctlbyname("hw.cpufamily", &family, &size, NULL, 0) && family == CPUFAMILY_ARM_VORTEX_TEMPEST) return true;
#if __x86_64__ // programs for Intel processors see another processor, and in the first beta another model
    io_registry_entry_t chosen = IORegistryEntryFromPath(0, "IODeviceTree:/chosen"); uint32_t chip = 0;
    NSData *d = CFBridgingRelease(IORegistryEntryCreateCFProperty(chosen, CFSTR("chip-id"), NULL, 0)); IOObjectRelease(chosen);
    if ([d isKindOfClass:NSData.class]) [d getBytes:&chip length:sizeof chip];
    return chip == 0x8027;
#else
    return false;
#endif
}

static id (*newTexture)(id, SEL, MTLTextureDescriptor *);
static id texture(id me, SEL s, MTLTextureDescriptor *t) __attribute__((ns_returns_retained)) {
    if (t.sampleCount > 4) { say("MSAA with 8 samples"); return nil; }
    if (t.pixelFormat >= MTLPixelFormatASTC_4x4_HDR && t.pixelFormat <= MTLPixelFormatASTC_12x12_HDR) { say("ASTC HDR formats"); return nil; }
    if (t.textureType == MTLTextureType2DMultisampleArray) { say("MSAA texture arrays"); return nil; }
    if (t.sampleCount > 1 && float32(t.pixelFormat)) { say("MSAA with 32-bit floating-point formats"); return nil; }
    return newTexture(me, s, t);
}

static id (*newSampler)(id, SEL, MTLSamplerDescriptor *);
static MTLSamplerAddressMode mode(MTLSamplerAddressMode m) {
    return m == MTLSamplerAddressModeMirrorClampToEdge ? MTLSamplerAddressModeClampToEdge :
        m == MTLSamplerAddressModeClampToBorderColor ? MTLSamplerAddressModeClampToZero : m;
}
static char flat; // on a sampler: the same one without anisotropic filtering
static id sampler(id me, SEL s, MTLSamplerDescriptor *d) __attribute__((ns_returns_retained)) {
    if (mode(d.sAddressMode) != d.sAddressMode || mode(d.tAddressMode) != d.tAddressMode || mode(d.rAddressMode) != d.rAddressMode) {
        d = [d copy]; d.sAddressMode = mode(d.sAddressMode); d.tAddressMode = mode(d.tAddressMode); d.rAddressMode = mode(d.rAddressMode);
        d.borderColor = MTLSamplerBorderColorTransparentBlack;  // the adapter clamps to this colour in both modes
    }
    id one = newSampler(me, s, d);
    if (one && d.maxAnisotropy > 1) { d = [d copy]; d.maxAnisotropy = 1; objc_setAssociatedObject(one, &flat, newSampler(me, s, d), OBJC_ASSOCIATION_RETAIN); }
    return one;
}
// Only fragment shaders have anisotropic filtering
static id same(id sampler) { return (sampler ? objc_getAssociatedObject(sampler, &flat) : nil) ?: sampler; }
static void bindFlat(Class c, NSString *name) { // the four ways to bind samplers; those for one sampler do not call those for many
    SEL one = NSSelectorFromString([name stringByAppendingString:@":atIndex:"]), lod = NSSelectorFromString([name stringByAppendingString:@":lodMinClamp:lodMaxClamp:atIndex:"]);
    SEL many = NSSelectorFromString([name stringByAppendingString:@"s:withRange:"]), lods = NSSelectorFromString([name stringByAppendingString:@"s:lodMinClamps:lodMaxClamps:withRange:"]);
    #define EACH(from, to, n) __strong id to[16] = { nil }; if (n > 16) n = 16; for (NSUInteger i = 0; i < n; i++) to[i] = same(from[i])
    Method m;
    if ((m = class_getInstanceMethod(c, one))) { void (*was)(id, SEL, id, NSUInteger) = (void *)method_getImplementation(m); method_setImplementation(m, imp_implementationWithBlock(^(id me, id s, NSUInteger i) { was(me, one, same(s), i); })); }
    if ((m = class_getInstanceMethod(c, lod))) { void (*was)(id, SEL, id, float, float, NSUInteger) = (void *)method_getImplementation(m); method_setImplementation(m, imp_implementationWithBlock(^(id me, id s, float l, float h, NSUInteger i) { was(me, lod, same(s), l, h, i); })); }
    if ((m = class_getInstanceMethod(c, many))) { void (*was)(id, SEL, const id *, NSRange) = (void *)method_getImplementation(m); method_setImplementation(m, imp_implementationWithBlock(^(id me, const id *s, NSRange r) { EACH(s, to, r.length); was(me, many, to, r); })); }
    if ((m = class_getInstanceMethod(c, lods))) { void (*was)(id, SEL, const id *, const float *, const float *, NSRange) = (void *)method_getImplementation(m); method_setImplementation(m, imp_implementationWithBlock(^(id me, const id *s, const float *l, const float *h, NSRange r) { EACH(s, to, r.length); was(me, lods, to, l, h, r); })); }
}

// Shaders with functions that this GPU lacks: the A12Z's compiler ends with this message.  The host's GPU would run them.
static char lacks;
static NSString *missing(NSData *code) {
    static const char *const no[] = { "simd_", "barycentric_coord", "primitive_id", "calculate_clamped_lod", "calculate_unclamped_lod" };
    const char *at = code.bytes, *end = at + code.length;
    while (at && at < end && (at = memmem(at, end - at, "air.", 4))) {
        for (size_t i = 0; i < sizeof no / sizeof *no; i++) if (end - at > 40 && !strncmp(at + 4, no[i], strlen(no[i]))) {
            size_t n = 4 + strlen(no[i]); while (i == 0 && n < 40 && (isalpha(at[n]) || at[n] == '_')) n++; // the names stand one after the other, without an end
            return [NSString stringWithFormat:@"Encountered unlowered function call to %.*s", (int)n, at];
        }
        at += 4;
    }
    return nil;
}
typedef id (*Variant)(id __attribute__((ns_consumed)), SEL, id, id, NSUInteger) NS_RETURNS_RETAINED;
static Variant newVariant;
static id variant(id __attribute__((ns_consumed)) me, SEL s, id code, id device, NSUInteger type) NS_RETURNS_RETAINED {
    NSString *why = missing(code); id v = newVariant(me, s, code, device, type);
    if (v && why) objc_setAssociatedObject(v, &lacks, why, OBJC_ASSOCIATION_RETAIN);
    return v;
}
NSString *a12z_lacks(id variant) { return variant ? objc_getAssociatedObject(variant, &lacks) : nil; }
static id (*newRender)(id, SEL, id, id, id, id *);
static id render(id me, SEL s, id d, id vertex, id fragment, id *message) __attribute__((ns_returns_retained)) {
    NSString *why = a12z_lacks(vertex) ?: a12z_lacks(fragment);
    if (why) { if (message) *message = why; return nil; }
    return newRender(me, s, d, vertex, fragment, message);
}
static BOOL samples(id me, SEL s, NSUInteger n) { return n == 1 || n == 2 || n == 4; }

// Several encoders and selectors: each keeps its own original
static void bind(Class c, SEL one, SEL many) {
    Method m = class_getInstanceMethod(c, one);
    if (m) {
        void (*was)(id, SEL, id, NSUInteger) = (void *)method_getImplementation(m);
        method_setImplementation(m, imp_implementationWithBlock(^(id me, id t, NSUInteger at) { if (at < A12Z_TEXTURES) was(me, one, t, at); else say("texture bind points from 118 on"); }));
    }
    if ((m = class_getInstanceMethod(c, many))) {
        void (*was)(id, SEL, const id *, NSRange) = (void *)method_getImplementation(m);
        method_setImplementation(m, imp_implementationWithBlock(^(id me, const id *t, NSRange r) {
            if (NSMaxRange(r) > A12Z_TEXTURES) { say("texture bind points from 118 on"); r.length = r.location < A12Z_TEXTURES ? A12Z_TEXTURES - r.location : 0; }
            if (r.length) was(me, many, t, r);
        }));
    }
}
IMP a12z_put(Class c, SEL s, IMP new) { Method m = class_getInstanceMethod(c, s); return m ? method_setImplementation(m, new) : NULL; }

__attribute__((constructor)) static void start(void) {
    if (!strcmp(getprogname() ?: "", "WindowServer") || !a12z()) return;
    Class d = objc_getClass("AppleParavirtDevice");
    if (!d) return;
    a12z_put(d, @selector(name), (IMP)name);
    for (size_t i = 0; i < sizeof answers / sizeof *answers; i++) { NSUInteger v = answers[i].value; class_replaceMethod(d, sel_registerName(answers[i].what), imp_implementationWithBlock(^NSUInteger(id me) { return v; }), "Q@:"); }
    newTexture = (void *)a12z_put(d, @selector(newTextureWithDescriptor:), (IMP)texture); newSampler = (void *)a12z_put(d, @selector(newSamplerStateWithDescriptor:), (IMP)sampler);
    Class r = objc_getClass("MTLSerializerRenderCommandEncoder"), k = objc_getClass("MTLSerializerComputeCommandEncoder");
    bind(r, @selector(setVertexTexture:atIndex:), @selector(setVertexTextures:withRange:));
    bind(r, @selector(setFragmentTexture:atIndex:), @selector(setFragmentTextures:withRange:));
    bind(k, @selector(setTexture:atIndex:), @selector(setTextures:withRange:));
    bindFlat(r, @"setVertexSamplerState"); bindFlat(k, @"setSamplerState");
    a12z_put(d, @selector(supportsTextureSampleCount:), (IMP)samples); a12z_put(d, sel_registerName("supportsSampleCount:"), (IMP)samples);
    newVariant = (Variant)a12z_put(objc_getClass("AppleParavirtFunctionVariant"), sel_registerName("initWithCompilerOutput:device:functionType:"), (IMP)variant);
    newRender = (void *)a12z_put(d, sel_registerName("newRenderPipelineWithDescriptor:vertexVariant:fragmentVariant:errorMessage:"), (IMP)render);
    a12z_tile(d);
}
