#!/usr/bin/env python3
"""Make a program without source code start on a Developer Transition Kit (A12Z, macOS 11).

  1. python3 check.py Some.app --imports imports.txt
  2. ./probe imports.txt > missing.txt                      on the kit
  3. python3 adapt.py Some.app missing.txt Adapted.app

It works on a copy, and does this to every program inside:
  - says that it runs on macOS 11, and drops the code for other processors
  - replaces instructions that the A12Z does not have with code that gives the same result
  - leads the program to functions that macOS 11 has in another library
  - gives it stand-ins for the functions and classes that macOS 11 does not have. They do nothing and say so in the log
  - signs the copy for this use only

The program starts, but a feature that needs a stand-in does not work. Adapt only programs that you may change,
and do not give the copy to others.
"""
import argparse
import bisect
import collections
import hashlib
import json
import os
import pathlib
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import check

HERE = pathlib.Path(__file__).resolve().parent
TARGET = ["-target", "arm64-apple-macos11.0", "-mcpu=apple-a12"]
PHONE = False                                                   # an app for iPhone or iPad. It runs on macOS as Mac Catalyst does
SHIM = "libmacos11.dylib"
CONCURRENCY = "/usr/lib/swift/libswift_Concurrency.dylib"
PAGE = 0x4000
LC_SYMTAB, LC_DYSYMTAB, LC_LOAD_DYLIB, LC_SEGMENT_64 = 0x2, 0xB, 0xC, 0x19
LC_WEAK_DYLIB, LC_REEXPORT, LC_LAZY = 0x80000018, 0x8000001F, 0x20
LC_BUILD_VERSION, LC_VERSION_MIN, LC_VERSION_MIN_PHONE, LC_CHAINED = 0x32, 0x24, 0x25, 0x80000034
CATALYST = 6
LINKEDIT_DATA = {0x1D, 0x1E, 0x26, 0x29, 0x2B, 0x2E, 0x80000033, LC_CHAINED}
# Only tools read these. They make room when the header is full.
DISPENSABLE = [0x2A, 0x29, 0x26, 0x1B, "__literals", "__const", "__cstring"]


def run(*args, **kw):
    p = subprocess.run([str(a) for a in args], capture_output=True, text=True, errors="replace", **kw)
    if p.returncode:
        raise SystemExit(f"{' '.join(map(str, args[:4]))} ...\n{p.stderr.strip()[:2000]}")
    return p.stdout


# ---- Instructions ------------------------------------------------------------------------------------------------------

def x(r):
    return "xzr" if r == 31 else f"x{r}"


def w(r):
    return "wzr" if r == 31 else f"w{r}"


def translate(i):
    """Assembly for the A12 that does what instruction i does, or None"""
    rd, rn, rm, ra = i & 31, i >> 5 & 31, i >> 16 & 31, i >> 10 & 31
    base, off = "sp" if rn == 31 else f"x{rn}", (i >> 12 & 511) - (512 if i >> 20 & 1 else 0)

    def free(n, *used):
        return [r for r in range(31, -1, -1) if r not in used][:n]

    def keep(regs, body):
        """Save vector registers below the 128 bytes that a function may use under its stack pointer"""
        size = 128 + 32 * ((len(regs) + 1) // 2)
        pairs = [regs[k:k + 2] for k in range(0, len(regs), 2)]
        def move(op, one):
            return [f"{op} q{p[0]}, q{p[1]}, [sp, #{32 * k}]" if len(p) == 2 else f"{one} q{p[0]}, [sp, #{32 * k}]"
                    for k, p in enumerate(pairs)]
        return [f"sub sp, sp, #{size}", *move("stp", "str"), *body, *move("ldp", "ldr"), f"add sp, sp, #{size}"]

    if i & 0x3F200C00 == 0x19000000:                            # LDAPUR, STLUR
        size, op = i >> 30, i >> 22 & 3
        if op == 0:
            return ["dmb ish", f"stur{('b', 'h', '', '')[size]} {x(rd) if size == 3 else w(rd)}, [{base}, #{off}]"]
        name = {(0, 1): "ldurb", (1, 1): "ldurh", (2, 1): "ldur", (3, 1): "ldur", (0, 2): "ldursb", (0, 3): "ldursb",
                (1, 2): "ldursh", (1, 3): "ldursh", (2, 2): "ldursw"}.get((size, op))
        wide = (size, op) in {(3, 1), (0, 2), (1, 2), (2, 2)}
        return name and [f"{name} {x(rd) if wide else w(rd)}, [{base}, #{off}]", "dmb ishld"]
    if i & 0x9FE0FC00 == 0x0E809400 or i & 0x9FC0F400 == 0x0F80E000:            # SDOT, UDOT
        full, sign, lane = i >> 30 & 1, "u" if i >> 29 & 1 else "s", i & 0x9FC0F400 == 0x0F80E000
        a, b, c = free(3, rd, rn, rm)
        body = []
        if lane:
            index = (i >> 11 & 1) * 2 + (i >> 21 & 1)
            body, rm = [f"dup v{c}.4s, v{rm}.s[{index}]"], c
        body.append(f"{sign}mull v{a}.8h, v{rn}.8b, v{rm}.8b")
        body.append(f"{sign}addlp v{a}.4s, v{a}.8h")
        if full:
            body += [f"{sign}mull2 v{b}.8h, v{rn}.16b, v{rm}.16b", f"{sign}addlp v{b}.4s, v{b}.8h",
                     f"addp v{a}.4s, v{a}.4s, v{b}.4s", f"add v{rd}.4s, v{rd}.4s, v{a}.4s"]
        else:
            body += [f"addp v{a}.4s, v{a}.4s, v{a}.4s", f"add v{rd}.2s, v{rd}.2s, v{a}.2s"]
        return keep([a, b, c], body)
    if i & 0xFFE08000 == 0xCE000000:                            # EOR3
        a, = free(1, rd, rn, rm, ra)
        return keep([a], [f"eor v{a}.16b, v{rm}.16b, v{ra}.16b", f"eor v{rd}.16b, v{rn}.16b, v{a}.16b"])
    if i & 0xFFE08000 == 0xCE200000:                            # BCAX
        a, = free(1, rd, rn, rm, ra)
        return keep([a], [f"bic v{a}.16b, v{rm}.16b, v{ra}.16b", f"eor v{rd}.16b, v{rn}.16b, v{a}.16b"])
    if i & 0xFFE0FC00 == 0xCE608C00:                            # RAX1
        a, = free(1, rd, rn, rm)
        return keep([a], [f"add v{a}.2d, v{rm}.2d, v{rm}.2d", f"sri v{a}.2d, v{rm}.2d, #63",
                          f"eor v{rd}.16b, v{rn}.16b, v{a}.16b"])
    if i & 0xFFE00000 == 0xCE800000:                            # XAR
        a, b = free(2, rd, rn, rm)
        n = i >> 10 & 63
        turn = [f"ushr v{b}.2d, v{a}.2d, #{n}", f"sli v{b}.2d, v{a}.2d, #{64 - n}"] if n else [f"mov v{b}.16b, v{a}.16b"]
        return keep([a, b], [f"eor v{a}.16b, v{rn}.16b, v{rm}.16b", *turn, f"mov v{rd}.16b, v{b}.16b"])
    if i & 0xFFE0FC00 in (0xCE608000, 0xCE608400, 0xCE608800) or i & 0xFFFFFC00 == 0xCEC08000:     # SHA512
        def mix(out, value, a, b, c, shift=False):
            return [f"ror {out}, {value}, #{a}", f"eor {out}, {out}, {value}, ror #{b}",
                    f"eor {out}, {out}, {value}, {'lsr' if shift else 'ror'} #{c}"]
        body = [f"mov x0, v{rd}.d[0]", f"mov x1, v{rd}.d[1]", f"mov x2, v{rn}.d[0]", f"mov x3, v{rn}.d[1]"]
        if i & 0xFFFFFC00 != 0xCEC08000:
            body += [f"mov x4, v{rm}.d[0]", f"mov x5, v{rm}.d[1]"]
        if i & 0xFFFFFC00 == 0xCEC08000:                        # SHA512SU0
            body += [*mix("x6", "x1", 1, 8, 7, True), "add x0, x0, x6", *mix("x6", "x2", 1, 8, 7, True), "add x1, x1, x6"]
        elif i >> 10 & 3 == 2:                                  # SHA512SU1
            body += [*mix("x6", "x2", 19, 61, 6, True), "add x0, x0, x6", "add x0, x0, x4",
                     *mix("x6", "x3", 19, 61, 6, True), "add x1, x1, x6", "add x1, x1, x5"]
        elif i >> 10 & 3 == 0:                                  # SHA512H
            body += ["and x6, x5, x2", "bic x7, x3, x5", "eor x6, x6, x7", "add x1, x1, x6", *mix("x7", "x5", 14, 18, 41),
                     "add x1, x1, x7", "add x4, x1, x4", "and x6, x4, x5", "bic x7, x2, x4", "eor x6, x6, x7",
                     "add x0, x0, x6", *mix("x7", "x4", 14, 18, 41), "add x0, x0, x7"]
        else:                                                   # SHA512H2
            body += ["eor x6, x5, x4", "and x6, x6, x2", "and x7, x5, x4", "eor x6, x6, x7", "add x1, x1, x6",
                     *mix("x6", "x4", 28, 34, 39), "add x1, x1, x6", "eor x6, x5, x4", "and x6, x6, x1", "eor x6, x6, x7",
                     "add x0, x0, x6", *mix("x6", "x1", 28, 34, 39), "add x0, x0, x6"]
        regs = [f"x{k}, x{k + 1}, [sp, #{8 * k}]" for k in range(0, 8, 2)]
        return ["sub sp, sp, #192", *(f"stp {p}" for p in regs), *body, f"mov v{rd}.d[0], x0", f"mov v{rd}.d[1], x1",
                *(f"ldp {p}" for p in regs), "add sp, sp, #192"]
    if i & 0xBF60FC00 in (0x0E20EC00, 0x2E20CC00):              # FMLAL, FMLSL and the second halves
        high, op, full = i >> 29 & 1, "fmls" if i >> 23 & 1 else "fmla", i >> 30 & 1
        a, b = free(2, rd, rn, rm)
        if full:
            take = [f"fcvtl{'2' if high else ''} v{t}.4s, v{s}.{'8h' if high else '4h'}" for t, s in ((a, rn), (b, rm))]
        else:
            take = [f"{'ext v%d.8b, v%d.8b, v%d.8b, #4' % (t, s, s) if high else 'mov v%d.8b, v%d.8b' % (t, s)}\n"
                    f"fcvtl v{t}.4s, v{t}.4h" for t, s in ((a, rn), (b, rm))]
        shape = "4s" if full else "2s"
        return keep([a, b], [*take, f"{op} v{rd}.{shape}, v{a}.{shape}, v{b}.{shape}"])
    if i & 0xFFFFF0FF == 0xD503403F or i & 0xFFFFF0FF in (0xD503405F, 0xD503407F, 0xD503409F):  # MSR DIT, SSBS, ...
        return ["nop"]
    if i & 0xFFFFF0FF == 0xD50330FF:                            # SB
        return ["dsb nsh", "isb"]
    if i & 0xFFFFF0FF == 0xD500401F:                            # CFINV
        return ["sub sp, sp, #144", "str x0, [sp]", "mrs x0, nzcv", "eor x0, x0, #0x20000000", "msr nzcv, x0",
                "ldr x0, [sp]", "add sp, sp, #144"]
    return None


def assemble(blocks):
    """The machine code of each block of lines"""
    with tempfile.TemporaryDirectory() as t:
        s, o = pathlib.Path(t, "a.s"), pathlib.Path(t, "a.o")
        s.write_text("".join(f"L_{n}:\n" + "\n".join(b) + "\n .inst 0xffffffff\n" for n, b in enumerate(blocks)))
        run("xcrun", "clang", *TARGET, "-c", s, "-o", o)
        m = Program(o.read_bytes())
        _, _, size, offset = next(sec for sec in m.sections() if sec[0] == "__text")
        return m.data[offset:offset + size].split(b"\xff\xff\xff\xff")[:-1]


# ---- Programs ----------------------------------------------------------------------------------------------------------

class Program:
    """An arm64 Mach-O file without a signature"""

    def __init__(self, data):
        self.data = bytearray(data)
        count = struct.unpack_from("<I", data, 16)[0]
        self.commands, o = [], 32
        for _ in range(count):
            size = struct.unpack_from("<I", data, o + 4)[0]
            self.commands.append(bytearray(data[o:o + size]))
            o += size
        self.changed = collections.Counter()

    def kinds(self, *kinds):
        return [c for c in self.commands if struct.unpack_from("<I", c)[0] in kinds]

    def segments(self):
        return [(c, c[8:24].rstrip(b"\0").decode(), *struct.unpack_from("<4Q", c, 24)) for c in self.kinds(LC_SEGMENT_64)]

    def sections(self):
        for c in self.kinds(LC_SEGMENT_64):
            for n in range(struct.unpack_from("<I", c, 64)[0]):
                s = 72 + 80 * n
                yield (c[s:s + 16].rstrip(b"\0").decode(), *struct.unpack_from("<QQI", c, s + 32))

    def libraries(self):
        """(command, path) in the order of the numbers that imports use"""
        for c in self.kinds(LC_LOAD_DYLIB, LC_WEAK_DYLIB, LC_REEXPORT, LC_LAZY, 0x80000023):
            yield c, c[struct.unpack_from("<I", c, 8)[0]:].split(b"\0")[0].decode()

    def set_library(self, old, path=None, weak=False):
        kind, _, _, *rest = struct.unpack_from("<6I", old)
        path = path or next(p for c, p in self.libraries() if c is old)
        if weak and kind == LC_LOAD_DYLIB:
            kind = LC_WEAK_DYLIB
        name = path.encode() + b"\0"
        name += b"\0" * (-(24 + len(name)) % 8)
        rest[1] = rest[2] = 0x10000 if path.startswith("@") else rest[2]
        old[:] = struct.pack("<6I", kind, 24 + len(name), 24, *rest) + name

    def add_library(self, path):
        c = bytearray(struct.pack("<6I", LC_LOAD_DYLIB, 24, 24, 2, 0x10000, 0x10000) + b"\0")
        last = max(n for n, k in enumerate(self.commands) if k in [c for c, _ in self.libraries()])
        self.commands.insert(last + 1, c)
        self.set_library(c, path)

    def save(self, path):
        first = min(s[3] for s in self.sections() if s[3])
        for kind in [None, *DISPENSABLE]:
            if isinstance(kind, str):
                self.forget_section(kind)
            elif kind:
                self.commands = [c for c in self.commands if struct.unpack_from("<I", c)[0] != kind]
            head = b"".join(self.commands)
            if 32 + len(head) + 16 <= first:                    # codesign adds 16
                break
        else:
            raise SystemExit(f"{path}: no room in the header")
        struct.pack_into("<II", self.data, 16, len(self.commands), len(head))
        self.data[32:first] = head + b"\0" * (first - 32 - len(head))
        path.write_bytes(self.data)

    def forget_section(self, name):
        """The code stays. Only its entry in the header goes."""
        for c in self.kinds(LC_SEGMENT_64):
            count = struct.unpack_from("<I", c, 64)[0]
            for n in range(count):
                if c[8:24].rstrip(b"\0") == b"__TEXT" and c[72 + 80 * n:88 + 80 * n].rstrip(b"\0").decode() == name:
                    del c[72 + 80 * n:152 + 80 * n]
                    struct.pack_into("<I", c, 4, len(c))
                    struct.pack_into("<I", c, 64, count - 1)
                    return

    def writable(self):
        """Newer linkers put more in the part that becomes read-only. Objective-C in macOS 11 writes there."""
        for c in self.kinds(LC_SEGMENT_64):
            struct.pack_into("<I", c, 68, struct.unpack_from("<I", c, 68)[0] & ~0x10)

    def oldest_system(self):
        if PHONE:
            for c in self.kinds(LC_BUILD_VERSION, LC_VERSION_MIN_PHONE):
                c[:] = struct.pack("<6I", LC_BUILD_VERSION, 24, CATALYST, 0xE0000, 0xE0000, 0)
            return
        for c in self.kinds(LC_BUILD_VERSION):
            struct.pack_into("<I", c, 12, min(struct.unpack_from("<I", c, 12)[0], 0xB0000))
        for c in self.kinds(LC_VERSION_MIN):
            struct.pack_into("<I", c, 8, min(struct.unpack_from("<I", c, 8)[0], 0xB0000))

    def add_code(self, code):
        """Put code in a new segment before __LINKEDIT. Returns its address."""
        c, _, va, vsize, offset, size = next(s for s in self.segments() if s[1] == "__LINKEDIT")
        room = (len(code) + PAGE - 1) & -PAGE
        tail = self.data[offset:offset + size]
        self.data[offset:] = code + b"\0" * (room - len(code)) + tail
        new = bytearray(struct.pack("<II16s4Q4I", LC_SEGMENT_64, 72, b"__A12", va, room, offset, room, 5, 5, 0, 0))
        struct.pack_into("<4Q", c, 24, va + room, vsize, offset + room, size)
        self.commands.insert(self.commands.index(c), new)

        def move(command, *fields):
            for f in fields:
                v = struct.unpack_from("<I", command, f)[0]
                if v >= offset:
                    struct.pack_into("<I", command, f, v + room)
        for k in self.commands:
            kind = struct.unpack_from("<I", k)[0]
            if kind == LC_SYMTAB:
                move(k, 8, 16)
            elif kind == LC_DYSYMTAB:
                move(k, 32, 40, 48, 56, 64, 72)
            elif kind & 0x7FFFFFFF == 0x22:
                move(k, 8, 16, 24, 32, 40)
            elif kind in LINKEDIT_DATA:
                move(k, 8)
        return va

    def data_in_code(self):
        found = []
        for c in self.kinds(0x29):
            o, n = struct.unpack_from("<II", c, 8)
            found += [struct.unpack_from("<IHH", self.data, o + k) for k in range(0, n, 8)]
        return [(o, o + n) for o, n, _ in found]

    def free_places(self, tables, base):
        """Places in the code that never run: Chromium puts HLT after each BRK, in case that a BRK would return"""
        _, va, size, offset = next(s for s in self.sections() if s[0] == "__text")
        low = b"[" + b"".join(b"\\x%02x" % n for n in range(0, 256, 32)) + b"]"
        pattern = low + rb"[\s\S][\x20-\x3f]\xd4" + low + rb"[\s\S][\x40-\x5f]\xd4"
        found = [va + m.start() + 4 for m in re.finditer(pattern, memoryview(self.data)[offset:offset + size]) if m.start() % 4 == 0]
        return [a for a in found if not any(s <= a - base < e for s, e in tables)]

    def replace_instructions(self, path):
        """Returns {instruction: number} that it cannot replace"""
        words, near = {}, {}
        p = subprocess.Popen(["xcrun", "objdump", "-d", "--mcpu=apple-a12", str(path)], stdout=subprocess.PIPE,
                             stderr=subprocess.DEVNULL, text=True, errors="replace")
        g = subprocess.Popen(["grep", "-a", "<unknown>"], stdin=p.stdout, stdout=subprocess.PIPE, text=True)
        p.stdout.close()
        for line in g.stdout:
            if m := re.match(r"\s*([0-9a-f]+):\s+([0-9a-f]{8})\s", line):
                words[int(m[1], 16)] = int(m[2], 16)
        g.wait(), p.wait()
        real = check.names(sorted({f"{v:08x}" for v in words.values()}))
        base = next(s[2] for s in self.segments() if s[1] == "__TEXT")
        tables = self.data_in_code()
        for a, v in words.items():
            near[a] = f"{v:08x}" in real
        # A word between words that are no instructions at all is data
        sites = {a: v for a, v in words.items() if near[a] and near.get(a - 4, True) and near.get(a + 4, True)
                 and not any(s <= a - base < e for s, e in tables)}
        code = {v: t for v in set(sites.values()) if (t := translate(v))}
        left = collections.Counter(real[f"{v:08x}"].split(".")[0] for v in sites.values() if v not in code)
        order = [(a, v) for a, v in sorted(sites.items()) if v in code]
        if not order:
            return left
        machine = dict(zip(code, assemble(code.values())))
        blob, jumps = bytearray(), []
        for a, v in order:
            jumps.append((a, len(blob)))
            blob += machine[v] + b"\0\0\0\0"
        start = self.add_code(bytes(blob))
        segments = self.segments()

        def offset_of(va):
            return next(va - s[2] + s[4] for s in segments if s[2] <= va < s[2] + s[5])

        far, steps = 0x7FFFFFC, None                            # how far a branch reaches

        def branch(a, b):
            nonlocal steps
            if abs(b - a) > far:                                # a large program: go through a free place in between
                if steps is None:
                    steps = self.free_places(tables, base)
                n = bisect.bisect_left(steps, max(a, b) - far)
                if n == len(steps) or steps[n] > min(a, b) + far:
                    raise SystemExit(f"{path.name} is too large: the new code is out of reach")
                step = steps.pop(n)
                branch(step, b)
                b = step
            struct.pack_into("<I", self.data, offset_of(a), 0x14000000 | (b - a >> 2 & 0x3FFFFFF))
        for (a, at), (_, end) in zip(jumps, jumps[1:] + [(0, len(blob))]):
            branch(a, start + at)
            branch(start + end - 4, a + 4)
        self.changed.update(real[f"{v:08x}"].split(".")[0] for _, v in order)
        return left

    def make_weak(self, wanted):
        """Imports with these names become null when the system does not have them, instead of stopping the program"""
        done = 0
        for c in self.kinds(LC_CHAINED):
            o = struct.unpack_from("<I", c, 8)[0]
            _, _, imports, names, count, form, packed = struct.unpack_from("<7I", self.data, o)
            assert packed == 0, "compressed names"
            for n in range(count):
                at = o + imports + n * {1: 4, 2: 8, 3: 16}[form]
                v = struct.unpack_from("<I" if form < 3 else "<Q", self.data, at)[0]
                name = o + names + (v >> 9 if form < 3 else v >> 32)
                old = self.data[name:self.data.index(0, name)].decode(errors="replace")
                if old in RENAMED:
                    new = RENAMED[old].encode()
                    self.data[name:name + len(old)] = new + b"\0" * (len(old) - len(new))
                if old in wanted:
                    struct.pack_into("<I" if form < 3 else "<Q", self.data, at, v | (1 << 8 if form < 3 else 1 << 16))
                    done += 1
        for c in [k for k in self.commands if struct.unpack_from("<I", k)[0] & 0x7FFFFFFF == 0x22]:
            for f in (16, 32):                                  # bind, lazy bind
                o, n = struct.unpack_from("<II", self.data[:0] + c, f)
                end = o + n
                while o < end:
                    op, o = self.data[o], o + 1
                    if op & 0xF0 == 0x40:
                        stop = self.data.index(0, o)
                        if self.data[o:stop].decode(errors="replace") in wanted:
                            self.data[o - 1] |= 1
                            done += 1
                        o = stop + 1
                    elif op & 0xF0 in (0x20, 0x60, 0x70, 0x80, 0xA0, 0xC0):
                        for _ in range(2 if op & 0xF0 == 0xC0 else 1):
                            while self.data[o] & 0x80:
                                o += 1
                            o += 1
        self.changed["weak"] += done


# ---- Stand-ins ---------------------------------------------------------------------------------------------------------

def plain(symbols):
    """{symbol: what it is, without modules}. The replacements are in another module than the originals."""
    symbols = list(symbols)
    text = run("xcrun", "swift-demangle", "-compact", input="\n".join(symbols) + "\n").splitlines()
    clean = [re.sub(r"(Protocol)?On11\b|\(extension in \w+\):| in (MacOS11|SwiftUI|Foundation|AppKit|QuartzCore)$|"
                    r"\b(MacOS11|SwiftUI|Foundation|AppKit|CoreGraphics|QuartzCore|__C)\.", "", t) for t in text]
    # With one extension for all, a type parameter has another number, and the constraint can stand elsewhere
    return {s: re.sub(r"\s+", " ", t) for s, t in zip(symbols, clean)}


def support():
    """Where the SDK keeps the frameworks of Mac Catalyst"""
    return run("xcrun", "--sdk", "macosx", "--show-sdk-path").strip() + "/System/iOSSupport"


def swift_target():
    more = ["-Fsystem", support() + "/System/Library/Frameworks", "-I", support() + "/usr/lib/swift"] if PHONE else []
    return ["-sdk", run("xcrun", "--sdk", "macosx", "--show-sdk-path").strip(), *TARGET[:2], *more]


def replacements(folder):
    """Compile the replacements once for each version of them. Returns the object files and {what: symbol}"""
    build = {
        "swift": ["xcrun", "swiftc", *swift_target(), "-swift-version", "5", "-Osize", "-parse-as-library", "-wmo",
                  "-enable-library-evolution", "-module-name", "MacOS11", "-suppress-warnings", "-emit-object"],
        "cpp": ["xcrun", "clang++", *TARGET, "-std=c++20", "-O2", "-w", "-D_LIBCPP_DISABLE_AVAILABILITY", "-c"],
    }
    compiler, objects, names = run("xcrun", "swiftc", "--version").encode(), [], []
    for kind, command in build.items():
        source = HERE / f"replacements.{kind}"
        key = hashlib.sha256(source.read_bytes() + compiler + TARGET[1].encode()).hexdigest()[:16]
        out = pathlib.Path(tempfile.gettempdir(), f"port-to-dtk-{key}.o")
        if not out.exists():
            new = folder / f"{kind}.o"
            run(*command, source, "-o", new)
            shutil.copy(new, out)
        objects.append(out)
        names += [l.split()[-1] for l in run("xcrun", "nm", "-gU", out).splitlines() if len(l.split()) == 3]
    return objects, {t: s for s, t in plain(names).items()}


BASES = ["UIButton", "UIControl", "UIScrollView", "UIView", "UIViewController", "UIGestureRecognizer", "NSButton", "NSTextField", "NSControl", "NSVisualEffectView", "NSStackView", "NSScrollView", "NSView", "NSPanel",
         "NSWindow", "NSViewController", "NSWindowController", "NSGestureRecognizer", "NSMenuItem", "NSMenu", "NSToolbarItem",
         "NSOperation", "NSFormatter", "NSObject"]
# macOS 11 has the same function under an older name
OLDER = {
    "_IOMainPort": "IOMasterPort",
    "_swift_getOpaqueTypeConformance2": "swift_getOpaqueTypeConformance",
    "_swift_conformsToProtocol2": "swift_conformsToProtocol",
    "_swift_isUniquelyReferenced_nonNull": "swift_isUniquelyReferencedNonObjC_nonNull",
    "_swift_isUniquelyReferenced_nonNull_bridgeObject": "swift_isUniquelyReferencedNonObjC_nonNull_bridgeObject",
    "_objc_claimAutoreleasedReturnValue": "objc_retainAutoreleasedReturnValue",
    "_swift_getOpaqueTypeMetadata2": "swift_getOpaqueTypeMetadata",
    "_swift_getAssociatedConformanceWitness2": "swift_getAssociatedConformanceWitness",
}
ZERO = {"_kIOMainPortDefault"}
# macOS 11 has them, but they do not know what later programs ask for
BETTER = {f"_swift_getTypeByMangledNameInContext{a}{b}" for a in ("", "InMetadataState") for b in ("", "2")} | {"_sysctlbyname"}
# The program only compares these, or uses them as a header. The older name must not be longer.
RENAMED = {"_$ss20__StaticArrayStorageCN": "_$ss19__EmptyArrayStorageCN"}


def stand_ins(kinds, folder, libraries, moved, real):
    """Compile the library with everything that macOS 11 lacks"""
    m = ["#import <UIKit/UIKit.h>" if PHONE else "#import <AppKit/AppKit.h>", "#include <os/log.h>", "#include <objc/runtime.h>", '''
static os_log_t log_(void) { static os_log_t l; return l ?: (l = os_log_create("macos11", "stand-in")); }
__attribute__((visibility("hidden"))) long kit_missing(const char *name) {
    static _Atomic int said;
    if (said++ < 500) { os_log(log_(), "%{public}s is not in macOS 11", name); fprintf(stderr, "macos11: %s\\n", name); }
    return 0;
}
static NSMethodSignature *nothing(id self, SEL _cmd, SEL s) {
    NSUInteger n = 0;
    for (const char *c = sel_getName(s); *c; c++) n += *c == ':';
    char types[64] = "@@:";
    for (NSUInteger i = 0; i < n && i < 60; i++) strcat(types, "@");
    return [NSMethodSignature signatureWithObjCTypes:types];
}
static void ignore(id self, SEL _cmd, NSInvocation *i) {
    char name[512];
    snprintf(name, sizeof name, "%c[%s %s]", object_isClass(self) ? '+' : '-', object_getClassName(self), sel_getName(i.selector));
    kit_missing(name);
#if !TARGET_OS_MACCATALYST
    if (!object_isClass(self) && i.selector == @selector(setContentView:) && [self isKindOfClass:NSView.class]) {
        __unsafe_unretained NSView *v;
        [i getArgument:&v atIndex:2];
        if (v) { v.frame = [self bounds]; v.autoresizingMask = NSViewWidthSizable | NSViewHeightSizable; [self addSubview:v]; }
    }
#endif
    id none = nil;
    if (i.methodSignature.methodReturnLength == sizeof none) [i setReturnValue:&none];
}
// Every object: a method that macOS 11 does not have does nothing. Without this, the program stops there.
static NSMethodSignature *(*old_signature[2])(id, SEL, SEL);
static NSMethodSignature *signature0(id s, SEL c, SEL m) { return old_signature[0](s, c, m) ?: nothing(s, c, m); }
static NSMethodSignature *signature1(id s, SEL c, SEL m) { return old_signature[1](s, c, m) ?: nothing(s, c, m); }
__attribute__((constructor)) static void start(void) {
    if (getenv("MACOS11_STRICT")) return;
    Class c = objc_getClass("NSObject"), meta = object_getClass(c);
    Method m = class_getInstanceMethod(c, @selector(methodSignatureForSelector:));
    old_signature[0] = (void *)method_setImplementation(m, (IMP)signature0);
    method_setImplementation(class_getInstanceMethod(c, @selector(forwardInvocation:)), (IMP)ignore);
    m = class_getClassMethod(c, @selector(methodSignatureForSelector:));
    old_signature[1] = (void *)method_setImplementation(m, (IMP)signature1);
    method_setImplementation(class_getClassMethod(c, @selector(forwardInvocation:)), (IMP)ignore);
}
''']
    asm = []
    for n, (symbol, (kind, *more)) in enumerate(sorted(kinds.items())):
        if symbol in OLDER:
            old = OLDER[symbol]
            asm.append(f'.globl {symbol}\n.p2align 2\n{symbol}: b _{old}')
        elif symbol == "__swiftImmortalRefCount":               # a number, not a place
            asm.append(f".globl {symbol}\n.set {symbol}, 0x80000004ffffffff")
        elif symbol in ZERO:
            asm.append(f'.data\n.globl {symbol}\n.p2align 3\n{symbol}: .quad 0\n.text')
        elif kind == "function":
            asm.append(f'.globl {json.dumps(symbol)}\n.p2align 2\n{json.dumps(symbol)}:\n stp x29, x30, [sp, #-16]!\n mov x29, sp\n'
                       f' adrp x0, Lname{n}@PAGE\n add x0, x0, Lname{n}@PAGEOFF\n bl _kit_missing\n mov x0, #0\n mov x1, #0\n'
                       f' movi v0.2d, #0\n movi v1.2d, #0\n ldp x29, x30, [sp], #16\n ret\n'
                       f'.cstring\nLname{n}: .asciz {json.dumps(symbol)}\n.text')
        elif kind == "class":
            parent = next(b for b in BASES if b in more[1:] or b == "NSObject")
            name = symbol.split("$_", 1)[1]
            m.append(f'__attribute__((visibility("default"), objc_runtime_name("{name}"))) @interface K{n} : {parent} @end\n'
                     f'@implementation K{n} @end')
        elif kind == "string":
            value = json.loads(more[0])[0]
            m.append(f'__attribute__((visibility("default"))) NSString *const K{n} __asm__({json.dumps(symbol)}) = @{json.dumps(value, ensure_ascii=False)};')
    source, lines, out = folder / "shim.m", folder / "shim.s", folder / SHIM
    source.write_text("\n".join(m) + "\n")
    lines.write_text(".text\n" + "\n".join(asm) + "\n")
    link, kind = ["-iframework", support() + "/System/Library/Frameworks"] if PHONE else [], "arm64-maccatalyst" if PHONE else "arm64-macos"
    # The linker only needs to know the paths of the libraries that the stand-ins pass on
    for n, path in enumerate(sorted(libraries | moved)):
        if path == "/usr/lib/libSystem.B.dylib":
            link.append("-Wl,-reexport-lSystem")
            continue
        stub = folder / f"r{n}.tbd"
        stub.write_text(f"--- !tapi-tbd\ntbd-version: 4\ntargets: [ {kind} ]\ninstall-name: '{path}'\ncurrent-version: 1\n"
                        f"compatibility-version: 1\nexports:\n  - targets: [ {kind} ]\n    symbols: [ ]\n...\n")
        link.append(f"-Wl,-reexport_library,{stub}")
    if real:
        code, pairs = real
        names = folder / "names.txt"
        names.write_text("".join(f"{mine} {wanted}\n" for wanted, mine in pairs.items() if mine != wanted))
        toolchain = pathlib.Path(run("xcode-select", "-p").strip(), "Toolchains/XcodeDefault.xctoolchain/usr/lib")
        link += [*code, f"-Wl,-alias_list,{names}", *([f"-L{toolchain}/swift/maccatalyst", f"-L{support()}/usr/lib/swift"] if PHONE else []),
                 f"-L{toolchain}/swift/macosx", "-L/usr/lib/swift", f"-L{toolchain}/swift-5.5/macosx",
                 "-lc++", "-Wl,-dead_strip"]
    run("xcrun", "clang", *TARGET, "-dynamiclib", "-fno-objc-arc", "-w", "-Wl,-undefined,dynamic_lookup", "-Wl,-no_fixup_chains",
        "-install_name", f"@rpath/{SHIM}", source, lines, *link, "-o", out)
    passed = re.findall(r"cmd LC_REEXPORT_DYLIB\n.*\n\s+name (.+) \(offset", run("xcrun", "otool", "-l", out))
    assert set(passed) == libraries | moved, "the linker left out a library"
    name, core = CONCURRENCY.rsplit("/", 1)[1], "/System/Library/Frameworks/SwiftUICore.framework/Versions/A/SwiftUICore"
    run("xcrun", "install_name_tool", "-change", f"@rpath/{name}", f"@loader_path/{name}",
        "-change", core, core.replace("SwiftUICore", "SwiftUI"), out)       # one library until macOS 15
    return out


def kinds_of(symbols, folder):
    """What the system of this Mac says about {(library, symbol)}"""
    tool = folder / "kind"
    # Without a version of its own, it can see what is new in the system of this Mac
    run("xcrun", "clang", *(["-target", "arm64-apple-ios14.0-macabi"] if PHONE else []), "-fobjc-arc", "-w", "-framework", "Foundation", HERE / "kind.m", "-o", tool)
    text = run(tool, input="".join(f"{a}\t{b}\n" for a, b in sorted(symbols)))
    return {f[1]: (f[0], *f[2:]) for line in text.splitlines() if len(f := line.split("\t")) > 1}


# ---- The app -----------------------------------------------------------------------------------------------------------

def read_missing(path):
    missing, moved, absent = {}, {}, set()
    for line in path.read_text(errors="replace").splitlines():
        if re.search(r" (dyld_stub_binder|__objc_empty_vtable) ", line):
            continue                                            # they are there, but nobody can look them up
        if m := re.match(r"(strong|weak|moved) +(\S+)  (/.*?)(?:  \((the library is not there)\)|  (/\S+))?$", line):
            if m[1] == "moved":
                moved[m[3], m[2]] = m[5]
            elif m[2] == "-":
                absent.add(m[3])
            else:
                missing[m[3], m[2]] = m[1]
                if m[4]:
                    absent.add(m[3])
    return missing, moved, absent


KEEP = ("com.apple.security.",)
DROP = ("com.apple.security.application-groups", "com.apple.security.app-protection")


def sign(path, entitlements):
    p = subprocess.run(["codesign", "-d", "--entitlements", "-", "--xml", str(path)], capture_output=True)
    allowed = plistlib.loads(p.stdout) if p.stdout.startswith(b"<?xml") else {}
    allowed = {k: v for k, v in allowed.items() if k.startswith(KEEP) and not k.startswith(DROP)}
    entitlements[path] = {**allowed, "com.apple.security.cs.disable-library-validation": True}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("source", type=pathlib.Path)
    ap.add_argument("missing", type=pathlib.Path, help="what probe printed on the kit")
    ap.add_argument("result", type=pathlib.Path)
    ap.add_argument("--leave-out", action="append", default=[], metavar="PATH",
                    help="a part of the app that the copy does not get, such as Contents/PlugIns/Widgets.appex")
    args = ap.parse_args()
    if args.result.exists():
        raise SystemExit(f"{args.result} exists already")
    with tempfile.TemporaryDirectory() as folder:
        if args.source.suffix == ".ipa":
            run("ditto", "-xk", args.source, folder)
            args.source = next(iter(pathlib.Path(folder, "Payload").glob("*.app")), None)
            if not args.source:
                raise SystemExit("there is no app in this .ipa file")
        adapt(args)


def flat(bundle):
    """Apps for iPhone and iPad have no folder "Contents". """
    return bundle.suffix in (".app", ".framework", ".bundle") and (bundle / "Info.plist").is_file()


def adapt(args):
    global PHONE
    PHONE = flat(args.source) and args.source.suffix == ".app"
    if PHONE:
        TARGET[1] = "arm64-apple-ios14.0-macabi"
    for path in check.programs(args.source):
        if check.encrypted(path):
            raise SystemExit(f"{path.name} is encrypted by the App Store. Ask its maker for a version for macOS 11.")
    missing, moved, absent = read_missing(args.missing)
    run("cp", "-Rc", args.source, args.result)
    subprocess.run(["xattr", "-cr", str(args.result)])
    for part in args.leave_out:
        path = args.result / part
        if ".." in pathlib.PurePath(part).parts or path == args.result or not path.is_dir() or path.is_symlink():
            raise SystemExit(f"{part} is not a folder in {args.source.name}")
        shutil.rmtree(path)
    app = PHONE or (args.result / "Contents").is_dir()
    contents = args.result if PHONE else args.result / "Contents"
    home = contents / "Frameworks" if app else args.result.parent
    if PHONE:
        for name in ("PlugIns", "Extensions", "Watch", "AppClips", "SC_Info"):
            if (args.result / name).is_dir():
                shutil.rmtree(args.result / name)
                print(f"left out {name}: macOS 11 cannot use it")
    files, need, optional, need_moved, plans, entitlements = [], set(), set(), set(), {}, {}
    for path in check.programs(args.result):
        if "arm64" not in check.tool("lipo", "-archs", path).split():
            print(f"left  {path.relative_to(args.result.parent)}: no code for arm64")
        else:
            files.append(path)

    provided = set()
    toolchain = pathlib.Path(run("xcode-select", "-p").strip(), "Toolchains/XcodeDefault.xctoolchain/usr/lib")
    concurrency = toolchain / "swift-5.5/macosx/libswift_Concurrency.dylib"
    if CONCURRENCY in absent:
        provided = {l.split()[-1] for l in run("xcrun", "nm", "-gU", "-arch", "arm64", concurrency).splitlines() if " " in l}
    for path in files:
        by = collections.defaultdict(list)
        load = check.tool("otool", "-arch", "arm64", "-l", path)
        full = {check.short(n): n for n in re.findall(r"\n\s+name (/.+|@.+) \(offset", load)}
        for library, symbol, weak in check.imports(path):
            by[full.get(library, library)].append((symbol, weak))
        plans[path] = by
        for library, symbols in by.items():
            for symbol, weak in symbols:
                if (library, symbol) in moved:
                    need_moved.add((library, symbol))
                elif symbol in BETTER:
                    need.add((library, symbol))
                elif (library, symbol) in missing and symbol not in RENAMED and not (library == CONCURRENCY and symbol in provided):
                    (optional if weak else need).add((library, symbol))
    with tempfile.TemporaryDirectory() as t:
        folder = pathlib.Path(t)
        kinds = kinds_of(need, folder) if need else {}
        symbols, real = {s for _, s in need | optional}, None
        if symbols:
            code, mine = replacements(folder)
            pairs = {s: mine[t] for s, t in plain(symbols - OLDER.keys()).items() if t in mine}
            if pairs:
                real = code, pairs
                kinds.update((s, ("real",)) for s in pairs)
        for symbol in {s for _, s in need} & (OLDER.keys() | ZERO | {"__swiftImmortalRefCount"}):
            kinds[symbol] = ("function",)
        need |= {(l, s) for l, s in optional if s in kinds}
        known = {s: k for s, k in kinds.items() if k[0] in ("function", "class", "string", "real")}
        # Two libraries can miss the same symbol, and a metaclass comes with its class
        shimmed = {l for l, s in need if s in known or s.replace("METACLASS", "CLASS") in known} | {l for l, _ in need_moved}
        passed = {l for l in shimmed if l not in absent}
        if CONCURRENCY in absent and (real or any(CONCURRENCY in p for p in plans.values())):
            home.mkdir(exist_ok=True)
            run("xcrun", "lipo", concurrency, "-thin", "arm64", "-output", home / concurrency.name)
            passed.add(f"@loader_path/{concurrency.name}")
            shimmed.add(CONCURRENCY)
        home.mkdir(exist_ok=True)
        shim = home / SHIM
        shutil.copy(stand_ins(known, folder, passed, {moved[k] for k in need_moved}, real), shim)
    null = {s for _, s in need if s not in known and s.replace("METACLASS", "CLASS") not in known}
    counts, left = collections.Counter(k[0] for k in known.values()), collections.Counter()
    main_program = None
    if app:
        info = plistlib.loads((contents / "Info.plist").read_bytes())
        main_program = (contents if PHONE else contents / "MacOS") / info["CFBundleExecutable"]
        # Newer systems know that the app also speaks the language of its developers. macOS 11 wants a folder for it.
        resources, language = contents if PHONE else contents / "Resources", info.get("CFBundleDevelopmentRegion", "en")
        if list(resources.glob("*.lproj")) and not any((resources / f"{n}.lproj").exists() for n in (language, "Base", "English")):
            (resources / f"{language}.lproj").mkdir()
            (resources / f"{language}.lproj/Localizable.strings").write_text("")
    done = collections.Counter()
    for path in files:
        sign(path, entitlements)
        subprocess.run(["codesign", "--remove-signature", str(path)], capture_output=True)
        if path.read_bytes()[:4] != b"\xcf\xfa\xed\xfe":
            run("xcrun", "lipo", path, "-thin", "arm64", "-output", path)
        mode = path.stat().st_mode
        p = Program(path.read_bytes())
        p.oldest_system()
        p.writable()
        left += p.replace_instructions(path)
        p.make_weak(null)
        here = "@loader_path/" + os.path.relpath(shim, path.parent)
        used = False
        for command, library in list(p.libraries()):
            if library in shimmed and any((library, s) in need or (library, s) in need_moved or library == CONCURRENCY
                                          for s, _ in plans[path].get(library, [])):
                p.set_library(command, here)
                used = True
            elif library in absent:
                p.set_library(command, weak=True)
        if path == main_program and not used:
            p.add_library(here)
        p.save(path)
        path.chmod(mode)
        done += p.changed
    for plist in args.result.rglob("Info.plist"):
        try:
            info = plistlib.loads(plist.read_bytes())
        except Exception:
            continue
        if check.version(re.sub(r"[^0-9.]", "", str(info.get("LSMinimumSystemVersion", "0"))) or "0") > (11, 0):
            info["LSMinimumSystemVersion"] = "11.0"
            plist.write_bytes(plistlib.dumps(info))
        if PHONE:
            for key in ("MinimumOSVersion", "LSRequiresIPhoneOS", "UIRequiredDeviceCapabilities"):
                info.pop(key, None)
            info.update(LSMinimumSystemVersion="11.0", CFBundleSupportedPlatforms=["MacOSX"], DTPlatformName="macosx")
            if plist.parent == args.result:
                info["UIDeviceFamily"] = [1, 2]
            plist.write_bytes(plistlib.dumps(info))
    # Inner bundles first: a signature covers what is inside
    with tempfile.TemporaryDirectory() as t:
        def seal(path, *options):
            e = pathlib.Path(t, "e.plist")
            e.write_bytes(plistlib.dumps(entitlements.get(path, {})))
            p = subprocess.run(["codesign", "-f", "-s", "-", *options, "--entitlements", str(e), str(path)],
                               capture_output=True, text=True)
            return p.stderr.strip() if p.returncode else ""

        bundles = [b for b in [args.result, *args.result.rglob("*")] if b.is_dir() and not b.is_symlink() and
                   (b.suffix in (".app", ".xpc", ".appex", ".bundle", ".plugin") or flat(b) or b.parent.name == "Versions")] if app else []
        mains = {}
        for b in bundles:
            try:
                name = plistlib.loads(next(b / i for i in ("Contents/Info.plist", "Resources/Info.plist", "Info.plist")
                                           if (b / i).exists()).read_bytes())["CFBundleExecutable"]
            except (StopIteration, KeyError, plistlib.InvalidFileException):
                continue
            main_file = b / name if b.parent.name == "Versions" or flat(b) else b / "Contents/MacOS" / name
            if main_file in entitlements:
                mains[b] = main_file
        # In a folder for programs, codesign also wants a signature on scripts and data
        others = [p for b in bundles for p in (b / "Contents/MacOS").rglob("*") if p.is_file() and not p.is_symlink()] if app else []
        for path in [p for p in [*[o for o in others if o not in entitlements], *files, shim, home / concurrency.name] if p.exists() and p not in mains.values()]:
            if why := seal(path):
                print(f"look  {path.name}: {why}")
        for b in sorted(mains, key=lambda p: -len(p.parts)):
            entitlements[b] = entitlements[mains[b]]
            if why := seal(b):
                print(f"look  {b.name}: {why}")
    done.pop("weak", None)
    print(f"{len(files)} programs. Replaced instructions: {', '.join(f'{k} {n}' for k, n in done.most_common()) or 'none'}")
    if left:
        print(f"Cannot replace: {', '.join(f'{k} {n}' for k, n in left.most_common())}. If the program asks first, it does not use them.")
    print(f"{len(need_moved)} symbols found in another library. Replacements: {counts['real']}. Stand-ins: {counts['function']} functions, {counts['class']} classes, "
          f"{counts['string']} constants. {len(null)} others are null.")
    if max(counts["function"] + counts["class"], len(null)) > 50:
        print("Much is missing. Apps like this crashed at the start in our tests. Look for an older release first.")


if __name__ == "__main__":
    main()
