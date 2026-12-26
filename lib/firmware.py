"""Make the two small files that the firmware reads: settings and an empty NVRAM."""
import struct
import zlib
from xml.sax.saxutils import escape


def config(boot_args):
    """Ambrosia's settings: a cpio archive with one property list."""
    plist = ('<?xml version="1.0" encoding="UTF-8"?>\n<plist version="1.0">\n<dict>\n'
             f"<key>BootArgs</key><string>{escape(boot_args)}</string>\n</dict>\n</plist>\n").encode()

    def entry(name, data, mode):
        name = name.encode() + b"\0"
        fields = [0, mode, 0, 0, 1, 0, len(data), 0, 0, 0, 0, len(name), 0]
        out = b"070701" + b"".join(b"%08x" % x for x in fields) + name
        out += b"\0" * (-len(out) % 4) + data
        return out + b"\0" * (-len(out) % 4)

    out = entry("config.plist", plist, 0o100644) + entry("TRAILER!!!", b"", 0)
    return out + b"\0" * (-len(out) % 512)


def write_nvram(path):
    size = 0x80000

    def bank(generation):
        b = bytearray(size)
        b[0:9] = b"\x5a\0\x02\0nvram"
        struct.pack_into("<I", b, 0x14, generation)
        at = 0x20
        for name, length in (b"common", 0x4000), (b"system", 0x3000):
            struct.pack_into("<BBH12s", b, at, 0x70, 0, length // 16, name)
            at += length
        struct.pack_into("<BBH12s", b, at, 0x7F, 0, (size - at) // 16, b"w" * 12)
        struct.pack_into("<I", b, 0x10, zlib.adler32(b[0x14:]))
        return b

    with open(path, "wb") as f:
        f.truncate(0x2100000)
        f.seek(0xA00000)
        f.write(bank(1) + bank(2))
