// Runs on a modern Mac for adapt.py: what is each of these symbols? Reads "library<tab>symbol" lines.
#import <Foundation/Foundation.h>
#include <dlfcn.h>
#include <mach/mach.h>
#include <objc/runtime.h>

static uintptr_t word(uintptr_t p) {
    uintptr_t v = 0;
    vm_size_t n = sizeof v;
    return vm_read_overwrite(mach_task_self(), p, n, (vm_address_t)&v, &n) == KERN_SUCCESS ? v : 0;
}

static bool executable(void *p) {
    mach_vm_address_t a = (mach_vm_address_t)p;
    mach_vm_size_t n = 0;
    natural_t depth = 9;
    vm_region_submap_info_data_64_t i;
    mach_msg_type_number_t c = VM_REGION_SUBMAP_INFO_COUNT_64;
    return vm_region_recurse_64(mach_task_self(), (vm_address_t *)&a, (vm_size_t *)&n, &depth, (void *)&i, &c) == KERN_SUCCESS &&
           (i.protection & VM_PROT_EXECUTE);
}

// What Swift says about types and protocols is in the same pages as code
static bool description(const char *symbol) {
    static const char *const ends[] = { "Tq", "Mn", "Mc", "MQ", "Mp", "Mo", "Mm", "WP", "Tu", "Tl", "TL", "MV", "WC", "Tn", "Tb", "MXE", "vd" };
    size_t n = strlen(symbol);
    if (strncmp(symbol, "_$s", 3)) return false;
    for (int i = 0; i < sizeof ends / sizeof *ends; i++) {
        if (n > strlen(ends[i]) && !strcmp(symbol + n - strlen(ends[i]), ends[i])) return true;
    }
    return false;
}

int main(void) {
    char line[8192];
    const uintptr_t mask = 0x7ffffffff8;
    uintptr_t string = (uintptr_t)object_getClass(@"x") & mask;
    @autoreleasepool {
        while (fgets(line, sizeof line, stdin)) {
            char *library = strtok(line, "\t"), *symbol = strtok(NULL, "\t\n");
            if (!symbol) continue;
            const char *name = symbol + (*symbol == '_');
            void *h = dlopen(library, RTLD_LAZY), *p = h ? dlsym(h, name) : NULL;
            const char *class = strncmp(symbol, "_OBJC_CLASS_$_", 14) == 0 ? symbol + 14 : NULL;
            if (class) {
                printf("class\t%s", symbol);
                for (Class c = objc_getClass(class); c; c = class_getSuperclass(c)) printf("\t%s", class_getName(c));
                puts("");
            } else if (!p) {
                printf("unknown\t%s\n", symbol);
            } else if (executable(p) && !description(symbol)) {
                printf("function\t%s\n", symbol);
            } else {
                uintptr_t v = word((uintptr_t)p), isa = v > 0x100000000 && !(v & 7) ? word(v) : 0;
                if (isa && (isa & mask) == string && strncmp(symbol, "_$s", 3)) {
                    NSData *d = [NSJSONSerialization dataWithJSONObject:@[ (__bridge NSString *)(void *)v ] options:0 error:nil];
                    printf("string\t%s\t%.*s\n", symbol, (int)d.length, (char *)d.bytes);
                } else {
                    printf("data\t%s\t%lx\n", symbol, v);
                }
            }
        }
    }
}
