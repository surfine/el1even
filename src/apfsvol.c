/*
 * apfsvol grow <container> <bytes>
 * apfsvol add <container> <name> <role> [index of the volume to group with]
 * apfsvol delete <volume>
 *
 * Do what "diskutil apfs resizeContainer" and "addVolume" do, without the disk
 * management daemon.
 */
#include <CoreFoundation/CoreFoundation.h>
#include <dlfcn.h>
#include <mach/mach_error.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static void put_num(CFMutableDictionaryRef d, CFStringRef k, int64_t v)
{
    CFNumberRef n = CFNumberCreate(NULL, kCFNumberSInt64Type, &v);
    CFDictionarySetValue(d, k, n);
    CFRelease(n);
}

int main(int argc, char **argv)
{
    void *lib = dlopen("/System/Library/PrivateFrameworks/APFS.framework/APFS", RTLD_NOW);
    int (*resize)(const char *, uint64_t) = dlsym(lib, "APFSContainerResize");
    int (*create)(const char *, CFMutableDictionaryRef) = dlsym(lib, "APFSVolumeCreate");
    int (*delete)(const char *) = dlsym(lib, "APFSVolumeDelete");
    int err;

    if (argc == 3 && !strcmp(argv[1], "delete")) {
        err = delete(argv[2]);
    } else if (argc == 4 && !strcmp(argv[1], "grow")) {
        err = resize(argv[2], strtoull(argv[3], NULL, 0));
    } else if (argc >= 5 && !strcmp(argv[1], "add")) {
        static const struct { const char *name; int role; } roles[] = {
            { "none", 0 }, { "system", 1 }, { "recovery", 4 }, { "vm", 8 },
            { "preboot", 16 }, { "data", 0x40 }, { "xart", 0x100 },
        };
        CFMutableDictionaryRef d = CFDictionaryCreateMutable(NULL, 0,
            &kCFTypeDictionaryKeyCallBacks, &kCFTypeDictionaryValueCallBacks);
        CFStringRef name = CFStringCreateWithCString(NULL, argv[3], kCFStringEncodingUTF8);
        int role = -1;
        for (size_t i = 0; i < sizeof(roles) / sizeof(roles[0]); i++) {
            if (!strcmp(argv[4], roles[i].name)) {
                role = roles[i].role;
            }
        }
        if (role < 0) {
            fprintf(stderr, "unknown role %s\n", argv[4]);
            return 2;
        }
        CFDictionarySetValue(d, CFSTR("com.apple.apfs.volume.name"), name);
        put_num(d, CFSTR("com.apple.apfs.volume.role"), role);
        CFDictionarySetValue(d, CFSTR("com.apple.apfs.volume.noautomount_at_create"), kCFBooleanTrue);
        if (argc > 5) {
            put_num(d, CFSTR("com.apple.apfs.volume.group_sibling_fsindex"), atoi(argv[5]));
        }
        err = create(argv[2], d);
        if (!err) {
            CFShow(d);
        }
    } else {
        fprintf(stderr, "usage: apfsvol grow <container> <bytes>\n"
                        "       apfsvol add <container> <name> <role> [group with index]\n"
                        "       apfsvol delete <volume>\n");
        return 2;
    }
    if (err) {
        fprintf(stderr, "apfsvol: %s (0x%x)\n", mach_error_string(err), err);
    }
    return err != 0;
}
