"""Build a bootable virtual Mac disk from the system image in Apple's restore file.

It needs no root rights. The disk gets a small container for the boot policy and
one for macOS, with the volumes that the installer would make. The first start,
with the boot-arg -vmsetup, fills the data volume (see guest/setup.sh).
"""
import contextlib
import hashlib
import pathlib
import shutil
import struct
import subprocess
import sys
import tempfile
import time
import uuid
import zlib

import apfssb
import bootpolicy

ROOT = pathlib.Path(__file__).resolve().parent.parent
SECTOR = 512
MB = 1 << 20
POLICY = 3072 * MB      # APFS allows one volume per 512 MB; the file stays sparse
ISC = "69646961-6700-11AA-AA11-00306543ECAC"
APFS = "7C3457EF-0000-11AA-AA11-00306543ECAC"
VOLUMES = ["Macintosh HD", "Macintosh HD - Data", "Preboot", "Recovery", "VM", "Update"]
# Without the volume "Hardware" the start takes longer: macOS 11.0 looks for it five times, a second apart.
POLICY_VOLUMES = ["iSCPreboot", "xART", "Hardware"]
ROLES = {"Preboot": "preboot", "Recovery": "recovery", "VM": "vm", "Update": "update",
         "iSCPreboot": "preboot", "xART": "xart", "Hardware": "hardware"}
BOOT_FILES = {
    "kernelcache": "System/Library/Caches/com.apple.kernelcaches/kernelcache",
    "devicetree": "usr/standalone/firmware/devicetree.img4",
    "root-hash": "usr/standalone/firmware/root_hash.img4",
    "base-root-hash": "usr/standalone/firmware/base_system_root_hash.img4",
    "trustcache": "usr/standalone/firmware/FUD/StaticTrustCache.img4",
    "base-trustcache": "usr/standalone/firmware/FUD/BaseSystemTrustCache.img4",
}


def write_gpt(f, size, parts):
    """parts: list of (type, first byte, byte length)."""
    last = size // SECTOR - 1
    entries = b"".join(
        uuid.UUID(t).bytes_le + uuid.uuid4().bytes_le +
        struct.pack("<QQQ", a // SECTOR, (a + n) // SECTOR - 1, 0) + b"\0" * 72
        for t, a, n in parts).ljust(128 * 128, b"\0")
    disk = uuid.uuid4().bytes_le

    def header(here, other, table):
        h = struct.pack("<8sIIIIQQQQ16sQIII", b"EFI PART", 0x10000, 92, 0, 0,
                        here, other, 34, last - 33, disk, table, 128, 128,
                        zlib.crc32(entries))
        h = h[:16] + struct.pack("<I", zlib.crc32(h)) + h[20:]
        return h.ljust(SECTOR, b"\0")

    mbr = b"\0" * 446 + struct.pack("<B3sB3sII", 0, b"\0\2\0", 0xEE, b"\xff" * 3,
                                    1, min(last, 0xFFFFFFFF)) + b"\0" * 48 + b"\x55\xaa"
    f.seek(0)
    f.write(mbr + header(1, last, 2) + entries)
    f.seek((last - 32) * SECTOR)
    f.write(entries + header(last, 1, last - 32))


def container_size(dev):
    with open(dev, "rb", buffering=0) as f:
        head = f.read(4096)
    if head[32:36] != b"NXSB":
        sys.exit(f"{dev} holds no APFS container")
    block, count = struct.unpack_from("<IQ", head, 36)
    return block * count


def copy_container(src, out, gb):
    """Make the image `out` and copy the APFS container on the device `src` into it."""
    size = gb * 1000 ** 3 // MB * MB
    start = MB + POLICY
    room = size - start - MB
    have = container_size(src)
    if have > room:
        sys.exit(f"the disk must be at least {(have + start + MB) // 1000 ** 3 + 1} GB")
    with open(out, "xb") as f, open(src, "rb", buffering=0) as s:
        f.truncate(size)
        write_gpt(f, size, [(ISC, MB, POLICY), (APFS, start, room)])
        done = 0
        while done < have:
            b = s.read(min(8 * MB, have - done))
            if not b:
                sys.exit("the source ended early")
            for i in range(0, len(b), MB):         # keep the image sparse
                part = b[i:i + MB]
                if part.count(0) != len(part):
                    f.seek(start + done + i)
                    f.write(part)
            done += len(b)
            print(f"\r  {done * 100 // have}%", end="", file=sys.stderr, flush=True)
    print(file=sys.stderr)
    return room


class Attached:
    """An image attached without mounting it: whole-disk device, partitions, APFS containers and volumes."""

    def __init__(self, path, *options):
        out = run("hdiutil", "attach", "-nomount", *options, path)
        rows = [r.split() for r in out.splitlines() if r.startswith("/dev/")]
        self.disk = rows[0][0]
        self.containers = [r[0] for r in rows if len(r) > 1 and r[1].startswith("EF57347C")]
        self.volumes = [r[0] for r in rows if len(r) > 1 and r[1].startswith("41504653")]
        self.partitions = {r[1]: r[0] for r in rows if len(r) > 1}

    def __enter__(self):
        return self

    def __exit__(self, *_):
        for _ in range(20):
            if subprocess.run(["hdiutil", "detach", self.disk], capture_output=True).returncode == 0:
                return
            time.sleep(0.5)
        sys.exit(f"cannot detach {self.disk}")


@contextlib.contextmanager
def mounted(volume, option="noowners"):
    with tempfile.TemporaryDirectory() as d:
        run("mount_apfs", "-o", f"nobrowse,{option}", volume, d)
        try:
            yield pathlib.Path(d)
        finally:
            for _ in range(20):  # another program may be looking at the new volume
                if subprocess.run(["umount", d], capture_output=True).returncode == 0:
                    break
                time.sleep(0.5)
            else:
                run("umount", d)


def run(*args):
    p = subprocess.run([str(a) for a in args], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"{' '.join(map(str, args))}\n{p.stderr.strip() or p.stdout.strip()}")
    return p.stdout


def build(system, boot, out, size, data, protect=True):
    """Build the disk image `out` of `size` GB.

    system  the system image from Apple's restore file (.dmg)
    boot    folder with the files named in BOOT_FILES
    data    folder with files for the data volume (see account.py)
    protect let macOS label the protected files of the data volume at its next start (see setup.sh);
            macOS 11.0 beta 1 and 11.2.3 do not start then, because they look for keys of an earlier installation
    """
    apfsvol = ROOT / "bin/apfsvol"
    with Attached(system, "-readonly") as src:
        part = next((d for t, d in src.partitions.items() if t in ("Apple_APFS", APFS)), src.disk)
        room = copy_container(part.replace("/dev/", "/dev/r"), out, size)
    with Attached(out) as d:
        run("newfs_apfs", "-C", d.partitions["Apple_APFS_ISC"])
    if len(apfssb.edit(out, [("rename", 0, VOLUMES[0])])) != 1:
        sys.exit("the system image must hold exactly one volume")

    with Attached(out) as d:
        policy, main_ = d.containers
        run(apfsvol, "grow", main_, room)
        for name in VOLUMES[1:]:
            run(apfsvol, "add", main_, name, "none")
        for name in POLICY_VOLUMES:
            run(apfsvol, "add", policy, name, "none")

    volumes = apfssb.edit(out, [("group", VOLUMES[0], VOLUMES[1])] +
                          [("role", n, r) for n, r in ROLES.items()])
    group = volumes[VOLUMES[1]][0]

    ticket = bootpolicy.manifest("krnl", (boot / "kernelcache").read_bytes())
    number = hashlib.sha384(ticket).hexdigest().upper()
    with Attached(out) as d:
        policy, main_ = d.containers
        with mounted(f"{main_}s{volumes['Preboot'][1]}") as m:
            target = m / group / "boot" / number
            for name, where in BOOT_FILES.items():
                (target / where).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(boot / name, target / where)
            (target / "System/Library/Caches/apticket.der").write_bytes(ticket)
            (m / group / "boot/active").write_text(number)
            (m / group / "var/db").mkdir(parents=True)
            if protect:
                (m / group / "var/db/.com.apple.templatemigration").touch()
            here = m / "VMSetup"
            here.mkdir()
            shutil.copy(ROOT / "guest/setup.sh", here)
            run("cp", "-R", data, here / "data")
        with mounted(f"{policy}s{volumes['iSCPreboot'][1]}") as m:
            (m / "SFR/current").mkdir(parents=True)
            (m / "SFR/current/apticket.der").write_bytes(ticket)
            (m / group / "LocalPolicy").mkdir(parents=True)
            (m / group / "LocalPolicy" / ("A" * 96 + ".img4")).write_bytes(bootpolicy.policy())


def add_hardware_volume(disk):
    """Give a virtual Mac from an earlier version the volume "Hardware"."""
    if "Hardware" not in apfssb.edit(disk):
        with Attached(disk) as d:
            run(ROOT / "bin/apfsvol", "add", d.containers[0], "Hardware", "none")
    apfssb.edit(disk, [("role", "Hardware", ROLES["Hardware"])])


def add_script(disk, name, files=()):
    """Let the next start with the boot-arg -vmsetup run guest/`name`. files: more names and contents for its folder."""
    volumes = apfssb.edit(disk)
    with Attached(disk) as d, mounted(f"{d.containers[1]}s{volumes['Preboot'][1]}") as m:
        (m / "VMSetup").mkdir(exist_ok=True)
        shutil.copyfile(ROOT / "guest" / name, m / "VMSetup/setup.sh")
        for file, content in dict(files).items():
            (m / "VMSetup" / file).write_bytes(content)


def replace_kernel(disk, make):
    """Give an existing virtual Mac a new kernel: make(system folder, new file) writes it."""
    volumes = apfssb.edit(disk)
    with Attached(disk) as d:
        main_ = d.containers[1]
        with mounted(f"{main_}s{volumes['Preboot'][1]}") as m, \
                mounted(f"{main_}s{volumes[VOLUMES[0]][1]}", "rdonly") as system:
            boot = m / volumes[VOLUMES[1]][0] / "boot"
            old = boot / (boot / "active").read_text().strip() / BOOT_FILES["kernelcache"]
            new = old.with_name("kernelcache.new")
            make(system, new)
            new.replace(old)
