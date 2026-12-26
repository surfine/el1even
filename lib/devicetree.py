"""Keep the paravirtualized GPU in Apple's VirtualMac device tree.

Ambrosia removes the nodes named "gfx" and "iosurface-mapper", because it
supports no paravirtual display. macOS matches its drivers on the nodes'
`compatible` property, not on their names, so renaming them is enough to keep
them. Their addresses and interrupts are already those of QEMU's `vmapple`.

The density of the display is set here too. The guest's display driver reads it from
the GPU node; macOS uses Retina scaling from about 200 pixels per inch.
"""
import ctypes
import struct

LZFSE = 0x801


def lzfse_decode(data, size):
    lib = ctypes.CDLL("/usr/lib/libcompression.dylib")
    lib.compression_decode_buffer.restype = ctypes.c_size_t
    lib.compression_decode_buffer.argtypes = [
        ctypes.c_char_p, ctypes.c_size_t, ctypes.c_char_p, ctypes.c_size_t,
        ctypes.c_void_p, ctypes.c_int]
    out = ctypes.create_string_buffer(size + 1)
    n = lib.compression_decode_buffer(out, size + 1, data, len(data), None, LZFSE)
    if n != size:
        raise ValueError(f"device tree: expected {size} bytes, decoded {n}")
    return out.raw[:n]


def der_read(b, o=0):
    """Return (tag, value, offset after the element)."""
    tag, n, o = b[o], b[o + 1], o + 2
    if n & 0x80:
        k = n & 0x7F
        n, o = int.from_bytes(b[o:o + k], "big"), o + k
    return tag, b[o:o + n], o + n


def der(tag, body):
    n = len(body)
    size = bytes([n]) if n < 128 else bytes([0x80 | (n.bit_length() + 7) // 8]) + \
        n.to_bytes((n.bit_length() + 7) // 8, "big")
    return bytes([tag]) + size + body


def im4p_payload(data):
    _, seq, _ = der_read(data)
    items, o = [], 0
    while o < len(seq):
        tag, val, o = der_read(seq, o)
        items.append((tag, val))
    if items[0][1] != b"IM4P":
        raise ValueError("not an IM4P file")
    payload = items[3][1]
    if len(items) > 4 and items[4][0] == 0x30:
        _, alg, o = der_read(items[4][1])
        _, size, _ = der_read(items[4][1], o)
        if int.from_bytes(alg, "big") != 1:
            raise ValueError("unknown IM4P compression")
        payload = lzfse_decode(payload, int.from_bytes(size, "big"))
    return items[1][1], payload


class Node:
    def __init__(self, props, children=()):
        self.props, self.children = props, list(children)

    @classmethod
    def parse(cls, b, o=0):
        nprops, nchildren = struct.unpack_from("<II", b, o)
        o += 8
        props = []
        for _ in range(nprops):
            name = b[o:o + 32].split(b"\0")[0].decode()
            size, = struct.unpack_from("<I", b, o + 32)
            n = size & 0x7FFFFFFF          # the top bit marks a value iBoot fills in
            props.append((name, size, b[o + 36:o + 36 + n]))
            o += 36 + ((n + 3) & ~3)
        node = cls(props)
        for _ in range(nchildren):
            child, o = cls.parse(b, o)
            node.children.append(child)
        return node, o

    def pack(self):
        out = [struct.pack("<II", len(self.props), len(self.children))]
        for name, size, val in self.props:
            out += [name.encode().ljust(32, b"\0"), struct.pack("<I", size),
                    val, b"\0" * (-len(val) % 4)]
        return b"".join(out + [c.pack() for c in self.children])

    def get(self, name):
        return next((v for n, _, v in self.props if n == name), None)

    @property
    def name(self):
        return (self.get("name") or b"").rstrip(b"\0").decode()

    def walk(self, path=""):
        path = f"{path}/{self.name}"
        yield path, self
        for c in self.children:
            yield from c.walk(path)


RENAME = {"gfx": "pvg-gfx", "iosurface-mapper": "pvg-iosurface-mapper"}


def keep_gpu(root, ppi=None):
    io = next(n for p, n in root.walk() if p.endswith("/arm-io"))
    found = [c for c in io.children if c.name in RENAME]
    if len(found) != len(RENAME):
        raise ValueError("device tree has no paravirtualized GPU")
    for node in found:
        name = RENAME[node.name].encode() + b"\0"
        node.props = [(n, len(name), name) if n == "name" else (n, z, v)
                      for n, z, v in node.props]
        if ppi and name.startswith(b"pvg-gfx"):
            node.props.append(("dot-pitch", 4, struct.pack("<I", ppi)))


def adapt(data, ppi):
    """Return the IM4P file `data` with the GPU kept and the display's density set."""
    kind, raw = im4p_payload(data)
    root, end = Node.parse(raw)
    if end > len(raw) or root.pack() != raw[:end]:
        raise ValueError("device tree does not survive a round trip")
    keep_gpu(root, ppi)
    return der(0x30, der(0x16, b"IM4P") + der(0x16, kind) + der(0x16, b"0") + der(0x04, root.pack()))
