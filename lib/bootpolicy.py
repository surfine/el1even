"""Write the boot tickets that the Ambrosia firmware expects on a VirtualMac disk.

A real Mac gets these from Apple's signing server and its Secure Enclave. A
QEMU machine has neither; Ambrosia only reads the values. The policy allows a
system volume without a seal (sip1, what `csrutil authenticated-root disable`
sets) and leaves System Integrity Protection on.
"""
import hashlib

ECID = 0x1C1101234567


def der(tag, body):
    n = len(body)
    size = bytes([n]) if n < 128 else bytes([0x80 | (n.bit_length() + 7) // 8]) + \
        n.to_bytes((n.bit_length() + 7) // 8, "big")
    return tag + size + body


def ia5(s):
    return der(b"\x16", s.encode())


def integer(v):
    return der(b"\x02", v.to_bytes(v.bit_length() // 8 + 1, "big"))


def private(name, body):
    n, groups = int.from_bytes(name.encode(), "big"), []
    while n:
        groups.insert(0, n & 0x7F)
        n >>= 7
    tag = b"\xff" + bytes(g | 0x80 for g in groups[:-1]) + bytes([groups[-1]])
    return der(tag, body)


def prop(name, value):
    if value is True:
        value = der(b"\x01", b"\xff")
    elif isinstance(value, int):
        value = integer(value)
    return private(name, der(b"\x30", ia5(name) + value))


def dictionary(name, items):
    return prop(name, der(b"\x31", b"".join(items)))


def manifest(obj, data, extra=()):
    machine = [prop("BORD", 0x20), prop("CHIP", 0xFE00), prop("CPRO", True), prop("CSEC", True),
               prop("ECID", ECID), prop("SDOM", 1)] + [prop(e, True) for e in extra]
    digest = prop("DGST", der(b"\x04", hashlib.sha384(data).digest()))
    body = dictionary("MANB", [dictionary("MANP", machine), dictionary(obj, [digest])])
    return der(b"\x30", ia5("IM4M") + integer(0) + der(b"\x31", body) + der(b"\x04", b"\0" * 4))


def policy():
    payload = der(b"\x30", ia5("IM4P") + ia5("lpol") + ia5("0") + der(b"\x04", b""))
    signed = manifest("lpol", payload, ("sip1", "smb0", "smb1", "smb2"))
    return der(b"\x30", ia5("IMG4") + payload + der(b"\xa0", signed))



def no_root_hash():
    """The system volume has no seal, so there is no hash to check; Ambrosia wants the field."""
    return der(b"\x30", ia5("IM4P") + ia5("isys") + ia5("0") + der(b"\x04", b"\0" * 208))
