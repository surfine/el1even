// Runs on the kit: does this macOS have what a program wants from it?
//
//   xcrun clang -target arm64-apple-macos11 -mcpu=apple-a12 -o probe probe.c      on a modern Mac
//   ./probe imports.txt > missing.txt                                             on the kit
//
// For an app for iPhone or iPad, compile it with -target arm64-apple-ios14.0-macabi instead. It then sees what such an app sees.
//
// imports.txt comes from check.py --imports. In the result:
//   strong   stops the program at its start or at the first call
//   weak     is a null pointer that the program must test first
//   moved    this macOS has it, but in another library. adapt.py leads the program there
// The symbol "-" stands for the library itself.
#include <dlfcn.h>
#include <stdbool.h>
#include <stdio.h>
#include <string.h>

// Later systems moved these into the frameworks of the same names
static const char *const overlays[] = {
    "Foundation", "AppKit", "CoreGraphics", "CoreFoundation", "Dispatch", "Darwin", "ObjectiveC", "os", "Network",
    "Combine", "UIKit", "AVFoundation", "Accelerate", "CloudKit", "Compression", "Contacts", "CoreAudio", "CoreData", "CoreImage",
    "CoreLocation", "CoreML", "CoreMedia", "CoreMIDI", "CreateML", "CryptoTokenKit", "DataDetection", "GLKit",
    "GameplayKit", "IOKit", "Intents", "MLCompute", "MapKit", "Metal", "MetalKit", "ModelIO", "NaturalLanguage", "OSLog",
    "OpenCL", "PassKit", "Photos", "QuartzCore", "SafariServices", "SceneKit", "Speech", "SpriteKit", "System",
    "UniformTypeIdentifiers", "VideoToolbox", "Vision", "WebKit", "XPC", "simd", "Core",
};

static const char *moved(const char *symbol, char *path, size_t size) {
    for (unsigned i = 0; i < sizeof overlays / sizeof *overlays; i++) {
        snprintf(path, size, "/usr/lib/swift/libswift%s.dylib", overlays[i]);
        void *handle = dlopen(path, RTLD_LAZY | RTLD_FIRST);
        Dl_info info;
        void *p = handle ? dlsym(handle, symbol) : NULL;
        size_t all = p && dladdr(p, &info) ? strlen(info.dli_fname) : 0, end = strlen(path);
        if (all >= end && !strcmp(info.dli_fname + all - end, path)) return path;     // UIKit's is below /System/iOSSupport
    }
    return NULL;
}

// A library that is newer than this macOS can hold what was in another one before, as SwiftUICore does
static const char *elsewhere(const char *symbol, char *path, size_t size) {
    static bool loaded;
    if (!loaded) {
        loaded = true;
        dlopen("/System/Library/Frameworks/SwiftUI.framework/SwiftUI", RTLD_LAZY | RTLD_GLOBAL);
        dlopen("/System/Library/Frameworks/Quartz.framework/Quartz", RTLD_LAZY | RTLD_GLOBAL);
        dlopen("/System/Library/Frameworks/CoreServices.framework/CoreServices", RTLD_LAZY | RTLD_GLOBAL);
    }
    void *p = dlsym(RTLD_DEFAULT, symbol);
    Dl_info info;
    if (!p || !dladdr(p, &info)) return NULL;
    snprintf(path, size, "%s", info.dli_fname);
    return path;
}

int main(int argc, char **argv) {
    char line[8192], path[1024];
    int missing = 0, strong = 0;
    FILE *f = argc == 2 ? fopen(argv[1], "r") : NULL;
    if (!f) {
        fprintf(stderr, "usage: probe imports.txt\n");
        return 2;
    }
    while (fgets(line, sizeof line, f)) {
        char *library = strtok(line, "\t"), *symbol = strtok(NULL, "\t"), *kind = strtok(NULL, "\t\n");
        if (!kind) continue;
        void *handle = dlopen(library, RTLD_LAZY);
        const char *name = symbol + (*symbol == '_');
        if (!strcmp(symbol, "dyld_stub_binder") || !strcmp(symbol, "__objc_empty_vtable")) continue;     // there, but dlsym does not say so
        if (handle && (!strcmp(symbol, "-") || dlsym(handle, name))) continue;
        if ((!strncmp(symbol, "_$s", 3) && moved(name, path, sizeof path)) ||
            (!handle && strcmp(symbol, "-") && elsewhere(name, path, sizeof path))) {
            printf("moved  %s  %s  %s\n", symbol, library, path);
            continue;
        }
        missing++;
        strong += strcmp(kind, "strong") == 0;
        printf("%-6s %s  %s%s\n", kind, symbol, library, handle ? "" : "  (the library is not there)");
    }
    printf("%d missing, %d of them strong\n", missing, strong);
    return strong != 0;
}
