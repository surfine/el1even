"""Adapt Apple's Big Sur paravirtual GPU driver to a host other than Apple's.

1. AppleParavirtMapperMemory::wire() reserves a surface's size against the GPU's
   wired-memory limit, then adds the same size to the counter again; unwire()
   subtracts it once. Each reuse of a surface therefore loses its size for good,
   and once the limit (a third of RAM) is gone, larger Metal work fails with
   "Insufficient Memory". Drop the second addition.

2. The driver resets the GPU when a command takes 10 seconds. A busy host can
   take that long to get to it, and the display does not come back after the
   reset. The host's Metal already stops commands that hang, so wait an hour.

3. IOSurfaceParavirtMapperDevice::do_host_mapping_gated() sends requests to the
   host through a ring of 1024 slots, then waits until all earlier requests are
   done. It compares a running count with a slot number, and these differ once the
   ring wraps: after 1024 surfaces the display freezes until the next start.
   Compare with the running count. It also wakes the next waiter with the slot's
   address, but waiters sleep on the device, so wake those.

4. The same driver keeps the numbers of its surfaces in 64-bit words but shifts
   32-bit values, so it can only use half of them. When they run out (many new
   surfaces in a few seconds), createMapping() releases the new object while it
   holds the lock that the release needs, and the display freezes. Shift 64-bit
   values, and take the exit that unlocks first.

5. When nothing changes for a moment, WindowServer hands the display an "idle
   buffer", which a real panel controller fills and then repeats to save power
   (CoreAnimation: activate_replay). The virtual display has no such controller,
   but AppleParavirtDisplay::program_hardware_gated() shows the buffer like a
   normal frame, so an old picture replaces the new one. Complete it without
   showing it, as the driver does for a frame without a picture.

6. IOGPUEventMachine::waitForStamp() waits for the GPU and looks again after a second
   if no notice comes. A thread that frees a resource holds the lock that the notice
   needs, so each such wait takes the full second. Look again after 0.1 ms.

7. When a program ends, the driver takes its GPU task apart. The thread that collects
   unused GPU memory can still reach the task's resources at that moment, and
   AppleParavirtResource::synchronizeAndDiscard() then reads through the pointer to
   a heap that is gone, which stops the kernel. Leave the resource alone instead.
"""
import re
import struct
import sys

HANG_SECONDS = 3600


def words(*values):
    return struct.pack("<%dI" % len(values), *values)


def find(data, pattern, what):
    if data.count(pattern) != 1:
        sys.exit(f"{what}: expected one match, found {data.count(pattern)}")
    return data.index(pattern)


def accounting(data):
    code = [0x91048108,   # add   x8, x8, #0x120
            0xF8290108,   # ldadd x9, x8, [x8]
            0x14000003,   # b     out
            0x528057C0,   # mov   w0, #0x2be
            0x72BC0000,   # movk  w0, #0xe000, lsl #16
            0xA9417BFD]   # ldp   x29, x30, [sp, #0x10]
    nop = words(0xD503201F)
    if data.count(words(code[0]) + nop + words(*code[2:])) == 1:
        return []
    return [(find(data, words(*code), "AppleParavirtMapperMemory::wire") + 4, nop)]


def timeout(data):
    # stur d0, [x1, #0x54]; str xzr, [x1, #0x70]; mov w8, #0x20; str w8, [x1, #0x18]
    end = find(data, words(0xFC054020, 0xF900383F, 0x52800408, 0xB9001828),
               "AppleParavirtGPU::populateAccelConfig")
    adrp, ldr = struct.unpack_from("<II", data, end - 8)   # d0 = { 10 seconds, 1 }
    if adrp & 0x9F00001F != 0x90000008 or ldr & 0xFFC003FF != 0xFD400100:
        sys.exit("AppleParavirtGPU::populateAccelConfig: unexpected code")
    macho = data.index(b"\xcf\xfa\xed\xfe")
    segments, offset = [], macho + 32
    for _ in range(struct.unpack_from("<I", data, macho + 16)[0]):
        cmd, size = struct.unpack_from("<II", data, offset)
        if cmd == 0x19:
            segments.append(struct.unpack_from("<4Q", data, offset + 24))
        offset += size
    pc = next(va + end - 8 - macho - fo for va, _, fo, fs in segments if fo <= end - 8 - macho < fo + fs)
    pages = (adrp >> 5 & 0x7FFFF) << 2 | adrp >> 29 & 3
    pages -= (pages >> 20) << 21
    address = (pc & ~0xFFF) + (pages << 12) + (ldr >> 10 & 0xFFF) * 8
    where = next(macho + fo + address - va for va, _, fo, fs in segments if va <= address < va + fs)
    value = struct.unpack_from("<II", data, where)
    if value == (HANG_SECONDS, 1):
        return []
    if value != (10, 1):
        sys.exit(f"GPU timeout: expected 10 seconds, found {value}")
    return [(where, words(HANG_SECONDS))]


def edit(data, what, code):
    """code: (old, new) words; new None keeps the word, old None matches any word"""
    def pattern(both):
        return re.compile(b"".join(
            b"." * 4 if old is None else re.escape(words(new if both and new is not None else old))
            for old, new in code), re.DOTALL)

    if len(pattern(True).findall(data)) == 1:
        return []
    found = [m.start() for m in pattern(False).finditer(data)]
    if len(found) != 1:
        sys.exit(f"{what}: expected one match, found {len(found)}")
    return [(found[0] + 4 * i, words(new)) for i, (_, new) in enumerate(code) if new is not None]


def surface_ring(data):
    # x21 = this request's count + 1; x19 = the device; x20 = the slot
    code = [(0xF9009A75, None),             # str  x21, [x19, #0x130]
            (0xF9404E68, None),             # ldr  x8, [x19, #0x98]
            (0xF9080D15, None)]             # str  x21, [x8, #0x1018]
    code += [(None, None)] * 67
    code[3] = 0xB201F3E8, 0xD10006B6        # mov  x8, #0xaaaa...     ->  sub x22, x21, #1
    code[14] = 0xEB14013F, 0xEB16013F       # cmp  x9, x20            ->  cmp x9, x22
    code[56] = 0x8B081121, 0xAA1303E1       # add  x1, x9, x8, lsl 4  ->  mov x1, x19
    code[69] = 0x52800022, 0x52800002       # mov  w2, #1             ->  mov w2, #0
    return edit(data, "IOSurfaceParavirtMapperDevice::do_host_mapping_gated", code)


def surface_numbers(data):
    return edit(data, "IOSurfaceParavirtMapperDevice::add_mapping", [
        (0x4B170309, None),                 # sub  w9, w24, w23
        (0x5280002A, None),                 # mov  w10, #1
        (0x1AC92149, 0x9AC92149),           # lsl  w9, w10, w9        ->  lsl x9, x10, x9
        (0x93407D29, 0xD503201F),           # sxtw x9, w9             ->  nop
        (0xF940726A, None),                 # ldr  x10, [x19, #0xe0]
    ]) + edit(data, "IOSurfaceParavirtMapperDevice::remove_mapping", [
        (0x5280002A, None),                 # mov  w10, #1
        (0x1AC82148, 0x9AC82148),           # lsl  w8, w10, w8        ->  lsl x8, x10, x8
        (0x2A2803E8, 0xAA2803E8),           # mvn  w8, w8             ->  mvn x8, x8
        (0x93407D08, 0xD503201F),           # sxtw x8, w8             ->  nop
        (0xF940726A, None),                 # ldr  x10, [x19, #0xe0]
    ]) + edit(data, "IOSurfaceParavirtMapperDevice::createMapping", [
        (0xAA1303E0, None),                 # mov  x0, x19
        (0xAA1603E1, None),                 # mov  x1, x22
        (None, None),                       # bl   add_mapping
        (0x340006E0, None),                 # cbz  w0, added
        (0xAA0003F7, 0x1400001B),           # mov  x23, x0            ->  b    failed
    ])


def idle_buffer(data):
    # x8 = the frame; +0x244 is 0 for a normal frame, 8 for an idle buffer. The new code
    # takes the place of a check of the return address that autibsp makes useless here.
    return edit(data, "AppleParavirtDisplay::program_hardware_gated", [
        (0xF945DE68, None),                 # ldr  x8, [x19, #0xbb8]
        (0xB9423109, None),                 # ldr  w9, [x8, #0x230]
        (0x36000189, None),                 # tbz  w9, #0, complete
        (0xF942D501, 0xB9424509),           # ldr  w9, [x8, #0x244]
        (0xB4000141, 0x35000149),           # cbnz w9, complete
        (0xF942ED02, 0xF942D501),           # ldr  x1, [x8, #0x5a8]
        (0xAA1303E0, 0xB4000101),           # cbz  x1, complete
        (0xA9417BFD, 0xF942ED02),           # ldr  x2, [x8, #0x5d8]
        (0xA8C24FF4, 0xAA1303E0),           # mov  x0, x19
        (0xD50323FF, 0xA9417BFD),           # ldp  x29, x30, [sp, #0x10]
        (0xCA1E07C9, 0xA8C24FF4),           # ldp  x20, x19, [sp], #0x20
        (0xB6F00049, 0xD50323FF),           # autibsp
        (0xD4388E20, 0xD503201F),           # nop
    ])


def gpu_wait(data):
    def code(following):
        return [(0xF90007FF, None),         # str  xzr, [sp, #8]
                (0x910023E2, None),         # add  x2, sp, #8
                (0x52800020, None),         # mov  w0, #1
                (0x52994001, 0x5290D401),   # mov  w1, #0xca00          ->  mov  w1, #0x86a0
                (0x72A77341, 0x72A00021),   # movk w1, #0x3b9a, lsl 16  ->  movk w1, #1, lsl 16
                (None, None),               # bl   clock_interval_to_deadline
                (0xF94007E2, None),         # ldr  x2, [sp, #8]
                (0xAA1403E0, None),         # mov  x0, x20
                (0x52800001, None),         # mov  w1, #0
                (None, None),               # bl   assert_wait_deadline
                (following, None)]
    return (edit(data, "IOGPUEventMachine::waitForStamp", code(0xB9400288)) +
            edit(data, "IOGPUEventMachine::waitForAnyStamp", code(0x3100041F)))


def lost_heap(data):
    # x2 = the task, which has its heap at +0x218. The checks of C++ method tables that this
    # replaces guard against a changed pointer; the authenticated load before them stays.
    changes = edit(data, "AppleParavirtResource::synchronizeAndDiscard", [
        (0xF9408662, None),                 # ldr   x2, [x19, #0x108]
        (0xF9400010, None),                 # ldr   x16, [x0]
        (0xAA0003F1, None),                 # mov   x17, x0
        (0xF2F9B431, None),                 # movk  x17, #0xcda1, lsl #48
        (0xDAC11A30, None),                 # autda x16, x17
        (0xAA1003F1, 0xF9410C51),           # mov   x17, x16         ->  ldr  x17, [x2, #0x218]
        (0xDAC147F1, 0xB4FFFE51),           # xpacd x17              ->  cbz  x17, done
        (0xEB11021F, 0xD503201F),           # cmp   x16, x17         ->  nop
        (0x54000040, 0xD503201F),           # b.eq  next             ->  nop
        (0xD4388E40, 0xD503201F),           # brk   #0xc472          ->  nop
    ])
    if not changes:
        return []
    # The heap can also go away after that check. Send the call that uses it through a second
    # check, in the place of another such check near the end of the function.
    start, call, spare = changes[0][0] - 5 * 4, 35, 69      # in words from the code above
    word = lambda n: struct.unpack_from("<I", data, start + 4 * n)[0]
    if word(call) >> 26 != 0x25 or [word(spare + i) for i in range(5)] != [
            0xAA1003F1, 0xDAC147F1, 0xEB11021F, 0x54000040, 0xD4388E40]:
        sys.exit("AppleParavirtResource::synchronizeAndDiscard: unexpected code")
    distance = word(call) + call - (spare + 2) & 0x3FFFFFF
    return changes + [(start + 4 * call, words(0x94000000 | spare + 1 - call)),     # bl   check
                      (start + 4 * spare, words(0x14000005,                         # b    after
                                                0xB4000041,                         # check: cbz x1, none
                                                0x14000000 | distance,              # b    retainResourceHeap
                                                0x52800000,                         # none: mov w0, #0
                                                0xD65F03C0))]                       # ret


def apply(path):
    """Patch the kernelcache file in place; running it again changes nothing."""
    with open(path, "r+b") as f:
        data = f.read()
        for offset, new in (accounting(data) + timeout(data) + surface_ring(data) + surface_numbers(data)
                            + idle_buffer(data) + gpu_wait(data) + lost_heap(data)):
            f.seek(offset)
            f.write(new)
