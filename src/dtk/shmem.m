// For the builds from before macOS 11.0 beta 1. Their IOGPU does not tell the kernel what a piece of shared memory
// is for, and the kernel driver of 11.7.11 wants to know. A device makes three pools, always in the same order;
// beta 1 calls them type 1, 0 and 2. Later systems have no initWithDevice:shmemSize:, so nothing changes there.
// This file is compiled without ARC, because it fills in the objects of IOGPU by hand.
#import <Foundation/Foundation.h>
#import <IOKit/IOKitLib.h>
#import <dlfcn.h>
#import <objc/message.h>
#import <objc/runtime.h>

enum { TYPES = 3 };
static Class typed[TYPES];
static id (*pool)(id, SEL, id, Class, uint32_t, uint64_t);
static io_connect_t (*connection)(void *);

static id newPool(id me, SEL s, id device, Class c, uint32_t size, uint64_t options) {
    static char key;
    static const int types[TYPES] = { 1, 0, 2 };
    int n = [objc_getAssociatedObject(device, &key) intValue];
    objc_setAssociatedObject(device, &key, @(n + 1), OBJC_ASSOCIATION_RETAIN);
    return pool(me, s, device, n < TYPES && c == class_getSuperclass(typed[0]) ? typed[types[n]] : c, size, options);
}

static id newMemory(id me, SEL s, id device, uint32_t size) {
    struct objc_super up = { me, class_getSuperclass(class_getSuperclass(typed[0])) };
    me = ((id (*)(struct objc_super *, SEL))objc_msgSendSuper)(&up, @selector(init));
    if (!me) return nil;
    uint64_t in[2] = { size, 0 };       // size and type
    for (int i = 0; i < TYPES; i++) if (object_getClass(me) == typed[i]) in[1] = i;
    struct { uint64_t address; uint32_t size, number; } out = { 0 };
    size_t length = sizeof out;
    void *ref = ((void *(*)(id, SEL))objc_msgSend)(device, sel_registerName("deviceRef"));
    kern_return_t e = IOConnectCallMethod(connection(ref), 15, in, 2, NULL, 0, NULL, NULL, &out, &length);
    if (e) {
        NSLog(@"no shared memory for the graphics chip: size %u, type %llu, error %#x", size, in[1], e);
        abort();                        // IOGPU does not expect a nil here
    }
    char *p = (char *)me;
    *(id *)(p + 0x28) = device;
    *(uint32_t *)(p + 0x30) = out.number;
    *(uint32_t *)(p + 0x34) = out.size;
    *(uint64_t *)(p + 0x38) = out.address;
    return me;
}

__attribute__((constructor)) static void start(void) {
    Class memory = objc_getClass("IOGPUMetalDeviceShmem"), pools = objc_getClass("IOGPUMetalDeviceShmemPool");
    Method a = class_getInstanceMethod(memory, sel_registerName("initWithDevice:shmemSize:"));
    Method b = class_getInstanceMethod(pools, sel_registerName("initWithDevice:resourceClass:shmemSize:options:"));
    connection = dlsym(RTLD_DEFAULT, "IOGPUDeviceGetConnect");
    if (!a || !b || !connection) return;
    for (int i = 0; i < TYPES; i++) {
        char name[32];
        snprintf(name, sizeof name, "A12ZSharedMemory%d", i);
        typed[i] = objc_allocateClassPair(memory, name, 0);
        objc_registerClassPair(typed[i]);
    }
    pool = (void *)method_setImplementation(b, (IMP)newPool);
    method_setImplementation(a, (IMP)newMemory);
}
