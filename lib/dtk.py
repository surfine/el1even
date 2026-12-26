"""The Developer Transition Kit: early releases of macOS 11 on a virtual Mac that looks like an A12Z.

macOS 11.0 beta 1, 11.2.3 and the builds before them have no drivers for a virtual Mac. They get the ones of 11.7.11, a kernel
that also knows how to deal with an older system (patches/xnu-dtk.patch), and a hardware description
with the names of the DTK. QEMU hides the processor instructions that the A12Z does not have.
"""
import os
import pathlib
import plistlib
import re
import shutil
import struct
import subprocess
import sys
import tempfile

import apfssb
import devicetree
import dump
import gpudriver
import kernelcache
import mkdisk
import ota
import restore

DEVICE = "j273aap"
# The number is the value of the kernel's boot-arg old_system: 1 after beta 1, 2 around beta 1, 3 for the builds before.
SYSTEMS = {"20A5299w": ("macOS 11.0 beta 1", 2), "20D91": ("macOS 11.2.3", 1)}
# Apple never gave these to anybody, so there is no restore file. They come from a copy of a kit's disk, see dump.py.
# They look for servers inside Apple, so they get no network.
INTERNAL = {"20A2261g": ("macOS 10.16 (20A2261g)", 3), "20A2314a": ("macOS 10.16 (20A2314a)", 2)}
SYSTEMS |= INTERNAL
CORES = 8

# The parts of the update in the 11.7.11 installer that hold the drivers. They are sorted by the size
# of the files in them, so the other parts have none that we need.
PARTS = ["000", "017", "019", "020", "021", "022", "023", "024"]
SIZE = 512 << 20       # of the image with them; the file stays sparse
EXTENSIONS = kernelcache.KEXTS
METAL = f"{gpudriver.NAME}.bundle"
LIBRARY = "Contents/Resources/dtk.dylib"
COMPILER = "Contents/Resources/libAppleParavirtCompilerPluginIOGPUFamily.dylib"
BOOT_UTIL = "System/Library/Filesystems/apfs.fs/Contents/Resources/apfs_boot_util"
# Checks programs that are not Apple's, together with a driver. The one of 11.2.3 does not get along with the driver
# of 11.7.11: such programs never start.
POLICY = "usr/libexec/syspolicyd"
MANAGER = "usr/libexec/kernelmanagerd"
# Where volumes go that beta 1 does not know yet and that the drivers of 11.7.11 expect.
FOLDERS = [f"System/Volumes/{n}" for n in ("xarts", "FieldService", "FieldServiceDiagnostic", "FieldServiceRepair")]


def check(source, build):
    if build not in SYSTEMS:
        sys.exit(f"{source} holds build {build} of macOS. --dtk takes " + ", ".join(SYSTEMS) + ".")


def open_source(source):
    """What the option --dtk names: a restore file, or a copy of a disk or of its files."""
    if pathlib.Path(source).suffix.lower() == ".dmg" or os.path.isdir(source):
        copy = dump.Dump(source)
        check(source, copy.build)
        return copy
    return Restore(source)


class Restore:
    """A restore file (.ipsw) of one of the two systems, on this Mac or on a server."""

    def __init__(self, source):
        self.archive = restore.Archive(source)
        try:
            manifest = plistlib.loads(self.archive.zip.read("BuildManifest.plist"))
        except KeyError:
            sys.exit(f"{source} is not a restore file.")
        self.build = manifest["ProductBuildVersion"]
        check(source, self.build)
        files = next(b["Manifest"] for b in manifest["BuildIdentities"] if b["Info"]["DeviceClass"] == DEVICE)
        self.system = files["OS"]["Info"]["Path"]
        self.trust_cache = files["StaticTrustCache"]["Info"]["Path"]


def get_drivers(source, wanted, download, out, progress):
    """Make `out`, a small image with the drivers of macOS 11.7.11; source: its installer; wanted: their identifiers.

    kmutil leaves out drivers that do not belong to root. In an image, they can (see ota.py).
    """
    archive = restore.Archive(source)
    names = [f"{ota.PAYLOAD}payload.{n}" for n in PARTS]
    total, done = archive.size(names), 0
    for name in names:
        archive.fetch(name, download / name.rsplit("/", 1)[1])
        done += archive.size([name])
        progress(done, total)
    folder, part = download / "drivers", download / "drivers.dmg"
    shutil.rmtree(folder, ignore_errors=True)
    folder.mkdir()
    for n in PARTS:
        (ota.unpack_folders if n == "000" else ota.unpack_files)(
            download / f"payload.{n}", folder, "-include-path", EXTENSIONS, "-include-path", kernelcache.VERSION,
            "-include-path", POLICY)
    remove_others(folder / EXTENSIONS, wanted)
    ota.empty_image(part, SIZE)
    with mkdisk.Attached(part) as image, mkdisk.mounted(image.volumes[0]) as root:
        mkdisk.run("cp", "-RX", folder / "System", folder / "usr", root)
        owners = {i.st_ino: (0, 0, i.st_mode & 0o7777, i.st_flags)
                  for top in (root / "System", root / "usr") for i in (p.lstat() for p in (top, *top.rglob("*")))}
    ota.set_owners(part, mkdisk.MB, owners)
    part.rename(out)
    shutil.rmtree(folder)
    for n in PARTS:
        (download / f"payload.{n}").unlink()


def remove_others(extensions, wanted):
    """Leave only the drivers that the kernel gets, and what they depend on."""
    bundles, needs = {}, {}
    for bundle in extensions.iterdir():
        for path in bundle.rglob("Info.plist"):
            info = plistlib.loads(path.read_bytes())
            name = info.get("CFBundleIdentifier")
            bundles[name] = bundle
            needs[name] = [i for k, v in info.items() if k.startswith("OSBundleLibraries") for i in v]
    first = {extensions / f"{k}.kext" for k in kernelcache.NEEDED}
    left = [*wanted, *(name for name, bundle in bundles.items() if bundle in first)]
    seen, keep = set(), {extensions / METAL}
    while left:
        name = left.pop()
        if name in bundles and name not in seen:
            seen.add(name)
            keep.add(bundles[name])
            left += needs[name]
    for bundle in extensions.iterdir():
        if bundle not in keep:
            shutil.rmtree(bundle)


def identity(image, cpus):
    """Return the device tree `image` (an IM4P file) with the names of the DTK."""
    kind, raw = devicetree.im4p_payload(image)
    root, _ = devicetree.Node.parse(raw)
    nodes = dict(root.walk())

    def put(node, values):
        new = {k: v.encode() + b"\0" if isinstance(v, str) else struct.pack("<I", v) for k, v in values.items()}
        node.props = [p for p in node.props if p[0] not in new] + [(k, len(v), v) for k, v in new.items()]

    old = root.get("compatible").rstrip(b"\0").decode()
    put(root, {"compatible": "J273aAP\0ADP3,2\0" + old, "target-type": "J273a", "model": "ADP3,2", "platform-name": "t8027"})
    put(nodes["/device-tree/product"], {
        "product-name": "Developer Transition Kit", "product-description": "Developer Transition Kit",
        "product-soc-name": "Apple A12Z Bionic", "graphics-featureset-class": "APPLE5",
        "graphics-featureset-fallbacks": "APPLE4:APPLE3:APPLE3v1:APPLE2:APPLE1:GLES2,0"})
    put(nodes["/device-tree/chosen"], {"chip-id": 0x8027})      # code signing has rules of its own for the DTK
    for i in range(cpus):
        fast = i >= cpus // 2       # QEMU gives the processors their numbers in the same way
        put(nodes[f"/device-tree/cpus/cpu{i}"], {
            "cluster-type": "P" if fast else "E", "cluster-id": int(fast), "l2-cache-id": int(fast),
            "l2-cache-size": 0x800000 if fast else 0x200000,
            "compatible": ("apple,vortex" if fast else "apple,tempest") + "\0ARM,v8"})
    return devicetree.der(0x30, devicetree.der(0x16, b"IM4P") + devicetree.der(0x16, kind) + devicetree.der(0x16, b"0")
                          + devicetree.der(0x04, root.pack()))


def boot_util(old, new):
    """Beta 1 stops the start when it cannot copy a key from an earlier installation. There is none, so go on."""
    mkdisk.run("lipo", old, "-thin", "arm64e", "-output", new)
    data = bytearray(new.read_bytes())
    # mov x28, x0; mov x0, x19; bl; cbnz w28; b
    after_copy = [m for m in re.finditer(rb"\xfc\x03\x00\xaa\xe0\x03\x13\xaa...[\x94-\x97](...\x35)...[\x14-\x17]", data, re.S)
                  if m[1][0] & 31 == 28]
    if len(after_copy) != 1:
        sys.exit("apfs_boot_util is not the one of macOS 11.0 beta 1.")
    at = after_copy[0].start(1)
    data[at:at + 4] = bytes.fromhex("1f2003d5")     # nop
    new.write_bytes(data)
    mkdisk.run("codesign", "--force", "--sign", "-", "--timestamp=none",
               "--preserve-metadata=entitlements,identifier,flags,runtime", new)


def old_arm64e(program):
    """Before beta 1, the system only loaded arm64e code without a version. Mark a program in that way."""
    data = bytearray(program.read_bytes())
    starts = [0]
    if data[:4] == b"\xca\xfe\xba\xbe":
        starts = []
        for at in range(8, 8 + 20 * struct.unpack_from(">I", data, 4)[0], 20):
            kind, subtype, start = struct.unpack_from(">III", data, at)
            starts.append(start)
            if kind == gpudriver.ARM64 and subtype & 0xFF == 2:
                struct.pack_into(">I", data, at + 4, 2)
    for at in starts:
        kind, subtype = struct.unpack_from("<II", data, at + 4)
        if kind == gpudriver.ARM64 and subtype & 0xFF == 2:
            struct.pack_into("<I", data, at + 8, 2)
    program.write_bytes(data)


def kernel_manager(old, new):
    """Before beta 1, kernelmanagerd logs two values and gives only one, and crashes over the other."""
    wrong, right = b"Received kext load request: %s, %s\0", b"Received kext load request: %s    \0"
    new.write_bytes(old.read_bytes().replace(wrong, right))
    new.chmod(0o755)
    mkdisk.run("codesign", "--force", "--sign", "-", "--timestamp=none",
               "--preserve-metadata=identifier,entitlements,flags", new)


def replace(old, new):
    old.unlink()
    shutil.copyfile(new, old)
    old.chmod(0o755)


def install(disk, drivers, build):
    """Add what the older system lacks to its disk, which is not in use. Doing it again is harmless.

    drivers: the image that get_drivers() made
    """
    volumes, age = apfssb.edit(disk), SYSTEMS[build][1]
    with tempfile.TemporaryDirectory() as work, mkdisk.Attached(disk) as d:
        work, main, wanted = pathlib.Path(work), d.containers[1], {}
        bundle = work / METAL
        with mkdisk.Attached(drivers, "-readonly") as image, mkdisk.mounted(image.volumes[0], "rdonly") as root:
            gpudriver.copy(root / EXTENSIONS / METAL, bundle)
            shutil.copyfile(root / POLICY, work / "syspolicyd")
        program = bundle / "Contents/MacOS" / gpudriver.NAME
        for cpu in (gpudriver.ARM64, gpudriver.X86_64):
            gpudriver.add_library(program, f"/{EXTENSIONS}/{METAL}/{LIBRARY}", cpu)
        (bundle / LIBRARY).parent.mkdir(exist_ok=True)
        for name in (LIBRARY, COMPILER):
            shutil.copyfile(mkdisk.ROOT / "share" / pathlib.Path(name).name, bundle / name)
            (bundle / name).chmod(0o755)
        if age == 3:
            for p in (bundle / LIBRARY, bundle / COMPILER, program):
                old_arm64e(p)
        for p in (bundle / LIBRARY, bundle / COMPILER, bundle):
            mkdisk.run("codesign", "--force", "--sign", "-", "--timestamp=none", p)
        signed = [program, bundle / LIBRARY, bundle / COMPILER]
        with mkdisk.mounted(f"{main}s{volumes[mkdisk.VOLUMES[0]][1]}") as system:
            place = system / EXTENSIONS / METAL
            if place.exists():
                shutil.rmtree(place)
            gpudriver.copy(bundle, place)
            wanted.update(gpudriver.attributes(place))
            if age == 1:
                replace(system / POLICY, work / "syspolicyd")
                signed.append(work / "syspolicyd")
                wanted.update(gpudriver.attributes(system / POLICY))
            else:
                if age == 2:
                    util, new = system / BOOT_UTIL, work / "apfs_boot_util"
                    if len(mkdisk.run("lipo", "-archs", util).split()) > 1:         # not changed yet
                        boot_util(util, new)
                        replace(util, new)
                        signed.append(new)
                    wanted.update(gpudriver.attributes(util))
                else:
                    kernel_manager(system / MANAGER, work / "kernelmanagerd")
                    replace(system / MANAGER, work / "kernelmanagerd")
                    signed.append(work / "kernelmanagerd")
                    wanted.update(gpudriver.attributes(system / MANAGER))
                for name in FOLDERS:
                    (system / name).mkdir(exist_ok=True)
                    subprocess.run(["xattr", "-wx", "com.apple.rootless", "", system / name], check=True)
                    wanted.update(gpudriver.attributes(system / name))
        with mkdisk.mounted(f"{main}s{volumes['Preboot'][1]}") as m:
            boot = m / volumes[mkdisk.VOLUMES[1]][0] / "boot"
            cache = boot / (boot / "active").read_text().strip() / mkdisk.BOOT_FILES["trustcache"]
            changed = cache.with_name("trustcache.new")
            changed.write_bytes(gpudriver.trust(cache.read_bytes(), [h for p in signed for h in gpudriver.hashes(p)]))
            os.replace(changed, cache)
    ota.set_owners(disk, mkdisk.MB + mkdisk.POLICY, wanted)
