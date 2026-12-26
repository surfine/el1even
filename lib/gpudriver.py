"""Add src/readback.m to Big Sur's Metal driver for the virtual graphics chip.

The driver gives programs wrong data when they read a texture; readback.m explains the errors.
The driver's own code stays as it is. It only gets one more library to load. That changes its
signature, so the driver is signed again on this Mac, and the list of programs that the kernel
trusts from the start (the trust cache) gets the new hashes.
"""
import os
import pathlib
import re
import shutil
import stat
import struct
import subprocess
import sys
import tempfile

import apfssb
import bootpolicy
import mkdisk
import ota

NAME = "AppleParavirtGPUMetalIOGPUFamily"
BUNDLE = f"System/Library/Extensions/{NAME}.bundle"
LIBRARY = "Contents/Resources/readback.dylib"
SYSTEM, DATA = mkdisk.VOLUMES[:2]
ARM64 = 0x0100000C
X86_64 = 0x01000007
LOAD_DYLIB = 0xC
RESTRICTED = 0x80000        # protected by System Integrity Protection
SHA256 = 2


def add_library(program, path, cpu):
    """Let one part of a program for two processors load the library at `path`."""
    data = bytearray(program.read_bytes())
    magic, count = struct.unpack_from(">II", data)
    if magic != 0xCAFEBABE:
        sys.exit(f"{program.name}: unexpected kind of program")
    start, = [offset for kind, _, offset, _, _ in struct.iter_unpack(">5I", data[8:8 + 20 * count]) if kind == cpu]
    commands, size = struct.unpack_from("<II", data, start + 16)
    end = start + 32 + size
    name = path.encode() + b"\0"
    if name in data[start:end]:
        return
    name += bytes(-len(name) % 8)
    new = struct.pack("<6I", LOAD_DYLIB, 24 + len(name), 24, 0, 0x10000, 0x10000) + name
    if any(data[end:end + len(new)]):
        sys.exit(f"{program.name}: no room for another library")
    data[end:end + len(new)] = new
    struct.pack_into("<II", data, start + 16, commands + 1, size + len(new))
    program.write_bytes(data)


def hashes(program):
    """The hashes by which the kernel knows a signed program, one for each processor."""
    for arch in mkdisk.run("lipo", "-archs", program).split():
        p = subprocess.run(["codesign", "-dvvv", "-a", arch, program], capture_output=True, text=True, check=True)
        yield bytes.fromhex(re.search(r"^CDHash=([0-9a-f]{40})$", p.stderr, re.M)[1])


def trust(image, new):
    """A copy of a trust cache (an IM4P file) that also has the hashes in `new`."""
    kind = image[image.index(b"IM4P") + 6:][:4]
    for at in (m.start() for m in re.finditer(re.escape(struct.pack("<I", 1)), image)):
        if at + 24 <= len(image) and at + 24 + 22 * struct.unpack_from("<I", image, at + 20)[0] == len(image):
            break
    else:
        sys.exit("the trust cache has an unexpected form")
    entries = {image[i:i + 22] for i in range(at + 24, len(image), 22)} | {h + bytes([SHA256, 0]) for h in new}
    table = image[at:at + 20] + struct.pack("<I", len(entries)) + b"".join(sorted(entries))
    return bootpolicy.der(b"\x30", bootpolicy.ia5("IM4P") + bootpolicy.ia5(kind.decode()) + bootpolicy.ia5("1") +
                          bootpolicy.der(b"\x04", table))


def copy(old, new):
    """Copy a folder without its flags, which would protect the copy from us."""
    new.mkdir()
    for p in sorted(old.rglob("*")):
        to = new / p.relative_to(old)
        if p.is_dir():
            to.mkdir()
        else:
            shutil.copyfile(p, to)
            to.chmod(0o755 if p.stat().st_mode & 0o111 else 0o644)


def attributes(folder):
    """Owner, group, mode and flags of the files in a bundle, as Apple has them."""
    for p in [folder, *folder.rglob("*")]:
        info = os.lstat(p)
        mode = 0o755 if stat.S_ISDIR(info.st_mode) or info.st_mode & 0o111 else 0o644
        yield info.st_ino, (0, 0, mode, RESTRICTED | info.st_flags & ota.UF_COMPRESSED)


def install(disk):
    """Change the driver in a virtual Mac's disk that is not in use. Doing it again is harmless."""
    volumes = apfssb.edit(disk)
    with tempfile.TemporaryDirectory() as work, mkdisk.Attached(disk) as d:
        new = pathlib.Path(work) / f"{NAME}.bundle"
        main = d.containers[1]
        with mkdisk.mounted(f"{main}s{volumes[SYSTEM][1]}") as system:
            old = system / BUNDLE
            copy(old, new)
            program, library = new / "Contents/MacOS" / NAME, new / LIBRARY
            library.parent.mkdir(exist_ok=True)
            shutil.copyfile(mkdisk.ROOT / "share/readback.dylib", library)
            for cpu in (ARM64, X86_64):
                add_library(program, f"/{BUNDLE}/{LIBRARY}", cpu)
            library.chmod(0o755)
            for p in (library, new):
                mkdisk.run("codesign", "--force", "--sign", "-", "--timestamp=none", p)
            known = [h for p in (program, library) for h in hashes(p)]

            # First the hashes: the old driver works with them too.
            with mkdisk.mounted(f"{main}s{volumes['Preboot'][1]}") as m:
                boot = m / volumes[DATA][0] / "boot"
                cache = boot / (boot / "active").read_text().strip() / mkdisk.BOOT_FILES["trustcache"]
                changed = cache.with_name("trustcache.new")
                changed.write_bytes(trust(cache.read_bytes(), known))
                changed.replace(cache)

            ready, away = old.with_name(f"{NAME}.new"), old.with_name(f"{NAME}.old")
            for p in (ready, away):
                if p.exists():
                    shutil.rmtree(p)
            copy(new, ready)
            old.rename(away)
            ready.rename(old)
            shutil.rmtree(away)
            wanted = dict(attributes(old))
    ota.set_owners(disk, mkdisk.MB + mkdisk.POLICY, wanted)
