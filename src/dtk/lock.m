// Programs that make pipelines on several threads, like Photos when it enhances many pictures: the display driver of
// macOS 11 goes through its list of descriptor heaps, and adds a heap when all are full, without a lock.  One thread
// changes the list while another one reads it, and the program ends with "Collection was mutated while being enumerated".
#import <Foundation/Foundation.h>
#import <objc/runtime.h>
#import <os/lock.h>
typedef id (*New)(id, SEL, NSUInteger) NS_RETURNS_RETAINED;
static New was;
static os_unfair_lock lock = OS_UNFAIR_LOCK_INIT;
static id buffer(id me, SEL s, NSUInteger length) NS_RETURNS_RETAINED {
    os_unfair_lock_lock(&lock); id b = was(me, s, length); os_unfair_lock_unlock(&lock);
    return b;
}
__attribute__((constructor)) static void start(void) {
    Class c = objc_getClass("AppleParavirtDevice"); Method m = c ? class_getInstanceMethod(c, sel_registerName("newDescriptorBuffer:")) : NULL;
    if (m) was = (New)method_setImplementation(m, (IMP)buffer);
}
