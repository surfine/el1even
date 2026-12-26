// The first macOS 11 beta blurs what is behind the Dock, the menu bar and toolbars in place: its shaders read the
// texture that they are drawing to.  On the virtual display adapter QuartzCore reads it as an ordinary texture,
// which gives zeros there.  The host's GPU can read the pixel directly, and QuartzCore's shaders have a switch for it.
#import <Metal/Metal.h>
#import <objc/runtime.h>
typedef void (*Set)(id, SEL, const void *, MTLDataType, NSString *);
static Set was;
static void set(id me, SEL s, const void *value, MTLDataType type, NSString *name) {
    static const bool yes = true;
    was(me, s, type == MTLDataTypeBool && [name isEqualToString:@"fc_framebuffer_fetch"] ? &yes : value, type, name);
}
__attribute__((constructor)) static void start(void) {
    Method m = class_getInstanceMethod(object_getClass([MTLFunctionConstantValues new]), @selector(setConstantValue:type:withName:));
    if (m) was = (Set)method_setImplementation(m, (IMP)set);
}
