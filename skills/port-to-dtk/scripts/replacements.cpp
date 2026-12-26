// What the C, C++ and Objective-C libraries of macOS 11 lack. adapt.py compiles it and uses the functions by their names.
#include <charconv>
#include <cstdio>
#include <cstdlib>
#include <fstream>
#include <functional>
#include <malloc/malloc.h>
#include <new>
#include <sstream>

extern "C" {
// The number at the end only helps newer systems to keep kinds of data apart
void *malloc_type_malloc(size_t n, unsigned long long) { return malloc(n); }
void *malloc_type_calloc(size_t c, size_t n, unsigned long long) { return calloc(c, n); }
void *malloc_type_realloc(void *p, size_t n, unsigned long long) { return realloc(p, n); }
void malloc_type_free(void *p, unsigned long long) { free(p); }
void *malloc_type_valloc(size_t n, unsigned long long) { return valloc(n); }
void *malloc_type_aligned_alloc(size_t a, size_t n, unsigned long long) { return aligned_alloc(a, n); }
int malloc_type_posix_memalign(void **p, size_t a, size_t n, unsigned long long) { return posix_memalign(p, a, n); }
void *malloc_type_zone_malloc(malloc_zone_t *z, size_t n, unsigned long long) { return malloc_zone_malloc(z, n); }
void *malloc_type_zone_calloc(malloc_zone_t *z, size_t c, size_t n, unsigned long long) { return malloc_zone_calloc(z, c, n); }
void *malloc_type_zone_realloc(malloc_zone_t *z, void *p, size_t n, unsigned long long) { return malloc_zone_realloc(z, p, n); }

void *typed_new(size_t n, unsigned long long) __asm__("__ZnwmSt19__type_descriptor_t");
void *typed_new(size_t n, unsigned long long) { return ::operator new(n); }
void *typed_new_array(size_t n, unsigned long long) __asm__("__ZnamSt19__type_descriptor_t");
void *typed_new_array(size_t n, unsigned long long) { return ::operator new[](n); }
void typed_delete(void *p, unsigned long long) __asm__("__ZdlPvSt19__type_descriptor_t");
void typed_delete(void *p, unsigned long long) { ::operator delete(p); }
void typed_delete_array(void *p, unsigned long long) __asm__("__ZdaPvSt19__type_descriptor_t");
void typed_delete_array(void *p, unsigned long long) { ::operator delete[](p); }
}

#define FOR(r)                                                                                      \
    __asm__(".text\n.globl _objc_retain_x" #r "\n.p2align 2\n_objc_retain_x" #r ": mov x0, x" #r "\n b _objc_retain\n" \
            ".globl _objc_release_x" #r "\n_objc_release_x" #r ": mov x0, x" #r "\n b _objc_release\n");
FOR(1) FOR(2) FOR(3) FOR(4) FOR(5) FOR(6) FOR(7) FOR(8) FOR(9) FOR(10) FOR(11) FOR(12) FOR(13) FOR(14) FOR(15)
FOR(19) FOR(20) FOR(21) FOR(22) FOR(23) FOR(24) FOR(25) FOR(26) FOR(27) FOR(28)

// The shortest text that gives the same number back
template <class T> static std::to_chars_result shortest(char *first, char *last, T v, const char *kind, int digits) {
    char text[512], format[16];
    int n = 0;
    snprintf(format, sizeof format, "%%.*%s", kind);
    if (digits >= 0) {
        n = snprintf(text, sizeof text, format, digits, (double)v);
    } else {
        for (int p = 0; p <= (*kind == 'f' ? 340 : 17); p++) {
            n = snprintf(text, sizeof text, format, p, (double)v);
            if (v != v || (T)strtod(text, nullptr) == v) break;
        }
    }
    if (n > last - first) return {last, std::errc::value_too_large};
    memcpy(first, text, n);
    return {first + n, std::errc()};
}
static const char *letter(std::chars_format f) {
    return f == std::chars_format::fixed ? "f" : f == std::chars_format::scientific ? "e" : f == std::chars_format::hex ? "a" : "g";
}
#define WRITE(T, c)                                                                                                       \
    std::to_chars_result a_##T(char *f, char *l, T v) __asm__("__ZNSt3__18to_charsEPcS0_" c);                             \
    std::to_chars_result a_##T(char *f, char *l, T v) { return shortest(f, l, v, "g", -1); }                              \
    std::to_chars_result b_##T(char *f, char *l, T v, std::chars_format k) __asm__("__ZNSt3__18to_charsEPcS0_" c "NS_12chars_formatE"); \
    std::to_chars_result b_##T(char *f, char *l, T v, std::chars_format k) { return shortest(f, l, v, letter(k), -1); }   \
    std::to_chars_result c_##T(char *f, char *l, T v, std::chars_format k, int p)                                         \
        __asm__("__ZNSt3__18to_charsEPcS0_" c "NS_12chars_formatEi");                                                     \
    std::to_chars_result c_##T(char *f, char *l, T v, std::chars_format k, int p) { return shortest(f, l, v, letter(k), p); }
typedef long double wide;       // the same as double here
WRITE(double, "d") WRITE(float, "f") WRITE(wide, "e")

// Later versions have these ready-made
template class std::basic_filebuf<char>;
template class std::basic_ifstream<char>;
template class std::basic_ofstream<char>;
template class std::basic_fstream<char>;
template class std::basic_stringbuf<char>;
template class std::basic_stringstream<char>;
template class std::basic_istringstream<char>;
template class std::basic_ostringstream<char>;

// Swift 5.3 cannot read the short names of Task, MainActor and so on, nor @Sendable, async and @MainActor in the type of a
// function. A program gets a null pointer for such a type and stops. Lead the names to the library that has these types.
#include <ctype.h>
#include <dlfcn.h>
#include <mach-o/dyld.h>
#include <os/lock.h>
#include <string>
#include <map>

static std::string number(const char *&p) {
    std::string n;
    while (*p >= '0' && *p <= '9') n += *p++;
    return n;
}
// Later versions answer with a null pointer if a part of the name leads to a type that is not there. A program that asks first
// needs this answer. Swift 5.3 stops
static bool complete(const char *p, const char *end) {
    for (; p < end; p += (unsigned char)*p < 0x18 ? 5 : (unsigned char)*p < 0x20 ? 9 : 1) {
        int32_t offset;
        if (*p != 2 || p + 5 > end) continue;
        memcpy(&offset, p + 1, 4);
        if (!*(const void *const *)(p + 1 + offset)) return false;
    }
    return true;
}
// The new name goes to this place, because references in it are relative to the place
static char room[1 << 20] __attribute__((aligned(16)));

static const char *older(const char *name, size_t &length) {
    const char *end = name + length;
    bool any = false;
    for (const char *p = name; p + 1 < end; p += (unsigned char)*p < 0x18 ? 5 : (unsigned char)*p < 0x20 ? 9 : 1)
        any |= (*p == 'S' && p[1] == 'c') || *p == 'Y';
    if (!any) return name;

    static os_unfair_lock lock = OS_UNFAIR_LOCK_INIT;
    static std::map<const char *, std::pair<const char *, size_t>> done;
    static size_t used;
    os_unfair_lock_lock(&lock);
    auto found = done.find(name);
    if (found == done.end()) {
        std::string out;
        std::map<size_t, const char *> references;     // where in the new name, what they lead to
        int added = 0;
        bool fits = true;
        for (const char *p = name; p < end && fits;) {
            unsigned char c = *p;
            if (c < 0x18) {
                references[out.size()] = p + 1 + *(const int32_t __attribute__((aligned(1))) *)(p + 1);
                out.append(p, 5), p += 5;
            } else if (c < 0x20) {
                out.append(p, 9), p += 9;
            } else if (c >= '0' && c <= '9') {                   // a name with its length, or with words from before
                bool words = c == '0';
                if (words) out += *p++;
                do {
                    while (words && p < end && isalpha(*p)) words = islower(*p), out += *p++;
                    if (p < end && *p == '0') { out += *p++; break; }
                    std::string n = number(p);
                    size_t count = std::min<size_t>(atoi(n.c_str()), end - p);
                    out += n, out.append(p, count), p += count;
                    if (n.empty()) break;
                } while (words);
            } else if (c == 'A') {                               // types from before, by their number: letters, or a number and _
                const char *from = p++;
                std::string changed;
                for (bool more = true; more && p < end;) {
                    std::string n = number(p);
                    char k = p < end ? *p++ : '_';
                    int index = k == '_' ? (n.empty() ? 26 : atoi(n.c_str()) + 27) : tolower(k) - 'a', times = k == '_' || n.empty() ? 1 : atoi(n.c_str());
                    more = islower(k);
                    index += added;
                    while (times-- > 0)
                        changed += index < 26 ? std::string("A") + char('A' + index) : "A" + (index > 26 ? std::to_string(index - 27) : "") + "_";
                }
                if (added) out += changed; else out.append(from, p - from);
            } else if (c == 'S' && p + 1 < end && p[1] != 'c') { // a type of the standard library, perhaps many times
                out += *p++;
                out += number(p);
                if (p < end) out += *p++;
            } else if (c == 'S' && p + 2 < end && p[1] == 'c') {
                char symbol[] = {'$', 's', 'S', 'c', p[2], 'M', 'n', 0};
                const char *type = (const char *)dlsym(RTLD_DEFAULT, symbol);
                symbol[6] = 'p';
                if (!type) type = (const char *)dlsym(RTLD_DEFAULT, symbol);
                if (p[2] == 'M' && p + 4 < end && p[3] == 'Y' && p[4] == 'c') { p += 5; continue; }
                if (!type || (added == 0 && !out.empty() && memchr(p, 'A', end - p))) { fits = false; break; }
                references[out.size()] = type;
                out.append("\1....", 5), added++, p += 3;
            } else if (c == 'Y' && p + 1 < end && strchr("abACTuit", p[1])) {
                p += 2;
            } else {
                out += c, p++;
            }
        }
        std::pair<const char *, size_t> result = {name, length};
        size_t at = (used + 3) & ~3;
        if (fits && at + out.size() + 1 <= sizeof room) {
            memcpy(room + at, out.data(), out.size() + 1);
            for (auto &r : references) {
                char *place = room + at + r.first + 1;
                ptrdiff_t far = r.second - place;
                int32_t offset = (int32_t)far;
                fits &= offset == far;
                memcpy(place, &offset, 4);
            }
            if (fits) result = {room + at, out.size()}, used = at + out.size() + 1;
        }
        found = done.emplace(name, result).first;
    }
    auto result = found->second;
    os_unfair_lock_unlock(&lock);
    length = result.second;
    return result.first;
}
static void *original(const char *name) {
    static void *library = dlopen("/usr/lib/swift/libswiftCore.dylib", RTLD_LAZY);
    return dlsym(library, name);
}
struct Answer { const void *type; size_t state; };
extern "C" {
const void *swift_getTypeByMangledNameInContext(const char *name, size_t length, const void *context, const void *const *arguments) {
    static auto f = (decltype(&swift_getTypeByMangledNameInContext))original("swift_getTypeByMangledNameInContext");
    if (!complete(name, name + length)) return nullptr;
    const char *n = older(name, length);
    return f(n, length, context, arguments);
}
Answer swift_getTypeByMangledNameInContextInMetadataState(size_t state, const char *name, size_t length, const void *context, const void *const *arguments) {
    static auto f = (decltype(&swift_getTypeByMangledNameInContextInMetadataState))original("swift_getTypeByMangledNameInContextInMetadataState");
    if (!complete(name, name + length)) return {nullptr, 0};
    const char *n = older(name, length);
    return f(state, n, length, context, arguments);
}
const void *swift_getTypeByMangledNameInContext2(const char *n, size_t l, const void *c, const void *const *a) { return swift_getTypeByMangledNameInContext(n, l, c, a); }
Answer swift_getTypeByMangledNameInContextInMetadataState2(size_t s, const char *n, size_t l, const void *c, const void *const *a) {
    return swift_getTypeByMangledNameInContextInMetadataState(s, n, l, c, a);
}
}

// macOS 11 does not say how many cores of each kind there are. Every Apple chip that it runs on has as many fast cores as efficient ones
#include <errno.h>
#include <sys/sysctl.h>
extern "C" int sysctlbyname(const char *name, void *old, size_t *size, void *value, size_t length) {
    static auto f = (decltype(&sysctlbyname))dlsym(RTLD_NEXT, "sysctlbyname");
    int result = f(name, old, size, value, length), error = errno;
    if (result == 0 || error != ENOENT || strncmp(name, "hw.", 3)) return errno = error, result;
    const char *which = name + 3, *ask = nullptr;
    int32_t number = 0;
    if (!strcmp(which, "nperflevels")) number = 2;
    else if (!strncmp(which, "perflevel", 9) && (which[9] == '0' || which[9] == '1') && which[10] == '.') {
        which += 11;
        if (!strcmp(which, "logicalcpu") || !strcmp(which, "logicalcpu_max")) ask = "hw.logicalcpu_max";
        else if (!strcmp(which, "physicalcpu") || !strcmp(which, "physicalcpu_max")) ask = "hw.physicalcpu_max";
    }
    if (ask) {
        int32_t all = 0;
        size_t n = sizeof all;
        if (f(ask, &all, &n, nullptr, 0) == 0) number = name[12] == '0' ? (all + 1) / 2 : all / 2;
    }
    if (!number || !size) return errno = error, result;
    if (old) {
        if (*size < sizeof number) return errno = ENOMEM, -1;
        memcpy(old, &number, sizeof number);
    }
    *size = sizeof number;
    return 0;
}
