"""Change APFS volume superblocks inside a disk image that nothing has attached.

macOS only lets root create volume groups and some roles. The image is an
ordinary file, so they can be written straight into it instead.
"""
import os
import struct
import sys
import uuid

ISC = uuid.UUID("69646961-6700-11AA-AA11-00306543ECAC").bytes_le
APFS = uuid.UUID("7C3457EF-0000-11AA-AA11-00306543ECAC").bytes_le
ROLES = {0: "none", 1: "system", 2: "user", 4: "recovery", 8: "vm", 16: "preboot",
         32: "installer", 64: "data", 128: "baseband", 192: "update", 256: "xart",
         320: "hardware", 384: "backup"}
INO_SPACE = 0x10        # APFS_FEATURE_VOLGRP_SYSTEM_INO_SPACE
NEXT_INODE, ROLE, GROUP = 0xB0, 0x3C4, 0x3F0
# In a volume group, macOS tells from the number of a file which volume it is on: those of the
# system volume are at least SYSTEM_INODES. Apple's own system volumes begin at FIRST_INODE.
SYSTEM_INODES, FIRST_INODE = 1 << 59, 0x0FFFFFFF00000010


def checksum(block):
    a = b = 0
    for (w,) in struct.iter_unpack("<I", block[8:]):
        a = (a + w) % 0xFFFFFFFF
        b = (b + a) % 0xFFFFFFFF
    low = 0xFFFFFFFF - (a + b) % 0xFFFFFFFF
    return struct.pack("<II", low, 0xFFFFFFFF - (a + low) % 0xFFFFFFFF)


class Container:
    def __init__(self, f, start):
        self.f, self.start, self.size = f, start, 4096
        head = self.block(0)
        if head[32:36] != b"NXSB":
            raise ValueError("no APFS container")
        self.size = struct.unpack_from("<I", head, 36)[0]
        head = self.block(0)
        count, base = struct.unpack_from("<I", head, 0x68)[0], struct.unpack_from("<Q", head, 0x70)[0]
        best = head
        for i in range(count & 0x7FFFFFFF):
            b = self.block(base + i)
            if b[32:36] == b"NXSB" and b[:8] == checksum(b) and b[16:24][::-1] > best[16:24][::-1]:
                best = b
        self.sb = best
        self.xid = struct.unpack_from("<Q", best, 16)[0]
        omap = self.block(struct.unpack_from("<Q", best, 0xA0)[0])
        self.tree = struct.unpack_from("<Q", omap, 0x30)[0]

    def block(self, n):
        self.f.seek(self.start + n * self.size)
        return self.f.read(self.size)

    def lookup(self, oid):
        """physical block of the newest version of a virtual object"""
        node = self.block(self.tree)
        while True:
            flags, level, keys = struct.unpack_from("<HHI", node, 32)
            toc, toclen = struct.unpack_from("<HH", node, 40)
            key0 = 56 + toc + toclen
            end = self.size - (40 if flags & 1 else 0)
            hit = None
            for i in range(keys):
                k, v = struct.unpack_from("<HH", node, 56 + toc + 4 * i)
                o, x = struct.unpack_from("<QQ", node, key0 + k)
                if (o, x) <= (oid, self.xid):
                    hit = (o, end - v)
            if hit is None:
                raise ValueError(f"object {oid:#x} not found")
            if flags & 2:
                if hit[0] != oid:
                    raise ValueError(f"object {oid:#x} not found")
                return struct.unpack_from("<Q", node, hit[1] + 8)[0]
            node = self.block(struct.unpack_from("<Q", node, hit[1])[0])

    def volumes(self):
        for index, oid in enumerate(struct.unpack_from("<100Q", self.sb, 0xB8)):
            if oid:
                at = self.lookup(oid)
                b = self.block(at)
                if b[32:36] != b"APSB" or b[:8] != checksum(b):
                    raise ValueError(f"bad volume superblock at block {at}")
                yield index, at, bytearray(b)


def name(b):
    return b[0x2C0:0x3C0].split(b"\0")[0].decode()


def pick(vols, wanted):
    found = [v for v in vols if name(v[2]) == wanted]
    if len(found) != 1:
        sys.exit(f"{len(found)} volumes are named {wanted!r}, expected one")
    return found[0]


def edit(path, changes=()):
    """Apply the changes and return {volume name: (UUID, number of its device, e.g. 1 for s1)}.

    changes: ("role", volume, role)      for example ("role", "xART", "xart")
             ("group", system, data)     make a System/Data volume group
             ("rename", index, name)     name a volume of the macOS container
             ("system numbers", volume)  give new files the numbers of a system volume; it must be empty
    """
    with open(path, "r+b" if changes else "rb") as f:
        f.seek(1024)
        table = f.read(128 * 128)
        vols = []
        for i in range(0, len(table), 128):
            if table[i:i + 16] in (ISC, APFS):
                c = Container(f, struct.unpack_from("<Q", table, i + 32)[0] * 512)
                vols += [(c, at, b, table[i:i + 16] == APFS, n) for n, at, b in c.volumes()]
        changed = []
        for what, *args in changes:
            if what == "role":
                v = pick(vols, args[0])
                struct.pack_into("<H", v[2], ROLE, {n: r for r, n in ROLES.items()}[args[1]])
                changed.append(v)
            elif what == "group":
                system, data = pick(vols, args[0]), pick(vols, args[1])
                if struct.unpack_from("<Q", system[2], NEXT_INODE)[0] < SYSTEM_INODES:
                    raise ValueError(f"the files on {args[0]!r} are not numbered as on a system volume")
                for v, role in (system, 1), (data, 64):
                    b = v[2]
                    struct.pack_into("<H", b, ROLE, role)
                    b[GROUP:GROUP + 16] = data[2][0xF0:0x100]      # as macOS does it
                    struct.pack_into("<Q", b, 0x28, struct.unpack_from("<Q", b, 0x28)[0] | INO_SPACE)
                    changed.append(v)
            elif what == "system numbers":
                v = pick(vols, args[0])
                struct.pack_into("<Q", v[2], NEXT_INODE, FIRST_INODE)
                changed.append(v)
            elif what == "rename":
                v = [v for v in vols if v[3]][int(args[0])]
                v[2][0x2C0:0x3C0] = args[1].encode().ljust(256, b"\0")
                changed.append(v)
            else:
                raise ValueError(what)
        for c, at, b, *_ in changed:
            b[:8] = checksum(b)
            f.seek(c.start + at * c.size)
            f.write(b)
        f.flush()
        if changed:
            os.fsync(f.fileno())
    return {name(b): (str(uuid.UUID(bytes=bytes(b[0xF0:0x100]))).upper(), n + 1)
            for _, _, b, _, n in vols}
