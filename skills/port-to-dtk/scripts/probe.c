// Runs on the kit: does this macOS have what a program wants from it?
//
//   xcrun clang -target arm64-apple-macos11 -mcpu=apple-a12 -o probe probe.c      on a modern Mac
//   ./probe imports.txt                                                           on the kit
//
// imports.txt comes from check.py --imports. "strong" stops the program at its start or at the first call;
// "weak" is a null pointer that the program must test first.
#include <dlfcn.h>
#include <stdio.h>
#include <string.h>

int main(int argc, char **argv) {
    char line[8192];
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
        if (handle && dlsym(handle, symbol + (*symbol == '_'))) continue;
        missing++;
        strong += strcmp(kind, "strong") == 0;
        printf("%-6s %s  %s%s\n", kind, symbol, library, handle ? "" : "  (the library is not there)");
    }
    printf("%d missing, %d of them strong\n", missing, strong);
    return strong != 0;
}
