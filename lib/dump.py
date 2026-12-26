"""Make a system image from a copy of a Mac's disk, for builds of macOS 11 that never had a restore file.

The copy is a disk image, or a folder with the files of the system. Only the system comes along: no
accounts, documents or settings of the Mac that it came from. What such a copy can lose on its way
(owners, protected files, links between the two volumes) is put back here.
"""
import concurrent.futures
import contextlib
import ctypes
import hashlib
import os
import pathlib
import plistlib
import stat
import struct
import subprocess
import sys

import bootpolicy
import mkdisk
import ota

VERSION = "System/Library/CoreServices/SystemVersion.plist"
SIZE = 60 * 1000 ** 3 // mkdisk.MB * mkdisk.MB      # of the image; the file stays sparse
WORKERS = 8
RESTRICTED, NO_UNLINK, FIRMLINK = 0x80000, 0x100000, 0x800000
TEMPLATE = "System/Library/Templates/Data/"
ACCOUNTS = TEMPLATE + "private/var/db/dslocal/nodes/Default"
FACTORY_ACCOUNTS = "System/Library/DirectoryServices/DefaultLocalDB/Default"
# Kernels, which come from this project, and caches that belong to other processors
SKIP = {"System/Library/Kernels", "System/Library/KernelCollections", "System/Library/PrelinkedKernels",
        "System/Library/dyld/aot_shared_cache", "System/Library/dyld/aot_shared_cache.t8027",
        "System/Library/dyld/dyld_shared_cache_x86_64h",
        "dev", "System/Volumes/Data", "FactoryLogs", ".Spotlight-V100", ".fseventsd",
        ".Trashes", ".TemporaryItems", ".DocumentRevisions-V100"}
MOUNT_POINTS = ["dev", *(f"System/Volumes/{n}" for n in (
    "Data", "Preboot", "Recovery", "VM", "Update", "iSCPreboot", "Hardware", "BaseSystem"))]

# For copies without owners: the files that do not belong to root:wheel, as in beta 1
OWNERS = {
    (0, 80): """.VolumeIcon.icns .file Applications Users System/Library/dyld/dyld_shared_cache_arm64e
        System/Library/dyld/dyld_shared_cache_x86_64 System/Library/xpc/extensions.plist
        System/Library/xpc/extensions.plist.sig System/Library/xpc/launchd.plist System/Library/xpc/launchd.plist.sig
        @Applications @Library/Application~Support @Library/Application~Support/CrashReporter
        @Library/Application~Support/ProApps @Library/Caches @Library/Fonts @Library/Image~Capture/Devices
        @Library/Logs/DiagnosticReports @Library/Preferences/SystemConfiguration
        @Library/Preferences/SystemConfiguration/com.apple.Boot.plist @Library/Printers @Library/Printers/Icons
        @Library/Printers/PPDs @Library/Printers/PPDs/Contents @Library/Printers/PPDs/Contents/Resources
        @Library/Receipts @Users @private/var/db/diagnostics @private/var/log/DiagnosticMessages""",
    (96, 80): "@Library/Receipts/db",
    (0, 202): "@Library/Preferences/Audio",
    (202, 202): "@Library/Preferences/Audio/Data",
    (0, 26): """@private/etc/cups @private/etc/cups/cups-files.conf @private/etc/cups/cups-files.conf.default
        @private/etc/cups/cupsd.conf @private/etc/cups/cupsd.conf.default @private/etc/cups/ppd
        @private/etc/cups/snmp.conf @private/etc/cups/snmp.conf.default @private/var/spool/cups""",
    (1, 0): "@private/var/at @private/var/at/jobs @private/var/at/spool @private/var/rwho",
    (0, 1): "@private/var/run", (0, 3): "@private/var/empty", (0, 6): "@private/var/mail",
    (65, 0): "@private/var/log/mDNSResponder", (0, 4): "usr/bin/write",
    (0, 28): "usr/sbin/postdrop usr/sbin/postqueue",
    (4, 0): """@private/var/log/uucp @private/var/spool/uucp usr/bin/cu usr/bin/uucp usr/bin/uuname usr/bin/uustat
        usr/bin/uux usr/sbin/uucico usr/sbin/uuxqt""",
    (26, 80): "@private/etc/cups/certs",
    (27, 0): """@private/var/lib/postfix @private/var/spool/postfix/active @private/var/spool/postfix/bounce
        @private/var/spool/postfix/corrupt @private/var/spool/postfix/defer @private/var/spool/postfix/deferred
        @private/var/spool/postfix/flush @private/var/spool/postfix/hold @private/var/spool/postfix/incoming
        @private/var/spool/postfix/private @private/var/spool/postfix/saved @private/var/spool/postfix/trace""",
    (27, 28): "@private/var/spool/postfix/maildrop @private/var/spool/postfix/public",
    (84, 84): "@private/var/jabberd", (242, 242): "@private/var/db/nsurlstoraged", (441, 441): "@private/var/db/oah",
}
# The same for folders that programs may fill but not remove
FIXED = """System/Library/Extensions System/Library/User~Template usr/share/man @ @Applications @Library
    @Library/Application~Support @Library/Filesystems @Library/Filesystems/NetFSPlugins @Library/Frameworks
    @Library/Preferences @Library/Preferences/Audio @Library/Preferences/SystemConfiguration @System/Library/Caches
    @System/Library/Speech @Users @private @private/var @private/var/db @private/var/db/ConfigurationProfiles
    @private/var/db/ExtensibleSSO @private/var/folders @usr/libexec/cups @usr/local @usr/share/snmp"""


def paths(text):
    return [p.replace("@", TEMPLATE).replace("~", " ").rstrip("/") for p in text.split()]


class Dump:
    """A copy of a system."""

    def __init__(self, source):
        self.source = pathlib.Path(source).expanduser().resolve()
        with self.opened() as root:
            self.build = plistlib.loads((root / VERSION).read_bytes())["ProductBuildVersion"]

    @contextlib.contextmanager
    def opened(self, option="noowners"):
        """The folder with the system. Nothing is written to the copy, and no other volume of it is opened."""
        if self.source.is_dir():
            yield find(self.source)
            return
        with mkdisk.Attached(self.source, "-readonly", "-noverify") as image:
            with mkdisk.mounted(system_volume(image), f"rdonly,{option}") as volume:
                yield find(volume)

    def copy(self, out, progress):
        """Make `out`, an image with one volume that holds the system. Returns the hashes of its programs."""
        owners = {}
        if not self.source.is_dir():
            with self.opened("owners") as root:
                if os.lstat(root / "System").st_uid == 0:
                    owners = {path: (info.st_uid, info.st_gid) for path, info in tree(root, [])}
        ota.empty_image(out, SIZE)
        with mkdisk.Attached(out) as image, mkdisk.mounted(image.volumes[0]) as new, self.opened() as old:
            wanted, hashes = fill(old, new, owners, progress)
        ota.set_owners(out, mkdisk.MB, wanted)
        with mkdisk.Attached(out) as image:
            mkdisk.run("fsck_apfs", "-n", image.partitions["Apple_APFS"])
        return hashes


def system_volume(image):
    """The volume with the role "System", or the only one of an image that somebody made from the files."""
    for container in image.containers:
        listed = subprocess.run(["diskutil", "apfs", "list", "-plist", container], capture_output=True, check=True)
        for volume in plistlib.loads(listed.stdout)["Containers"][0]["Volumes"]:
            if volume["Roles"] == ["System"]:
                return "/dev/" + volume["DeviceIdentifier"]
    if len(image.volumes) != 1:
        sys.exit("the disk image holds no system volume of macOS 11.")
    return image.volumes[0]


def find(folder):
    """The system can be some folders down, for example in Volumes/name/Backups."""
    level = [folder]
    for _ in range(5):
        for f in level:
            if (f / VERSION).is_file():
                return f
        below = []
        for f in level:
            with contextlib.suppress(OSError):
                below += [p for p in f.iterdir() if p.is_dir() and not p.is_symlink()]
        level = below[:200]
    sys.exit(f"{folder}: there is no macOS in it.")


def links(root):
    """The folders that stand for one on the data volume."""
    return [line.split("\t")[1] for line in (root / "usr/share/firmlinks").read_text().splitlines() if "\t" in line]


def tree(root, unreadable):
    """The path and the attributes of every file of the system, folders first. Not what is on the data volume."""
    leave = SKIP | set(links(root))
    top = os.fspath(root)
    yield "", os.lstat(top)
    left = [""]
    while left:
        folder = left.pop()
        try:
            entries = [(e.name, e.stat(follow_symlinks=False)) for e in os.scandir(os.path.join(top, folder))]
        except PermissionError:
            unreadable.append(folder)
            continue
        for name, info in entries:
            path = f"{folder}/{name}" if folder else name
            # Finder and the programs that pack files leave "._" files and .DS_Store in every folder.
            if path in SKIP or name == ".DS_Store" or name.startswith("._") or not folder and name.startswith("kernel."):
                continue
            yield path, info
            if stat.S_ISDIR(info.st_mode) and path not in leave:
                left.append(path)


libc = ctypes.CDLL(None, use_errno=True)
size_t = ctypes.c_size_t
NOFOLLOW = 1


def attributes(path):
    """The extended attributes of a file."""
    names = ctypes.create_string_buffer(4096)
    n = libc.listxattr(path, names, size_t(4096), NOFOLLOW)
    for name in names.raw[:max(n, 0)].split(b"\0")[:-1]:
        # The file is not compressed any more, and this Mac adds the other one by itself.
        if name in (b"com.apple.decmpfs", b"com.apple.provenance", b"com.apple.quarantine"):
            continue
        size = max(libc.getxattr(path, name, None, size_t(0), 0, NOFOLLOW), 0)
        value = ctypes.create_string_buffer(size + 1)
        libc.getxattr(path, name, value, size_t(size), 0, NOFOLLOW)
        yield name, value.raw[:size]


def set_attribute(path, name, value):
    if name == ota.LINK.encode():
        name = ota.STAND_IN.encode()
    if libc.setxattr(path, name, value, size_t(len(value)), 0, NOFOLLOW):
        raise OSError(ctypes.get_errno(), f"cannot write the attribute {name.decode()}", os.fsdecode(path))


def code_hashes(path):
    """The hashes by which the kernel knows a program, or a cache of system libraries."""
    with open(path, "rb") as f:
        head = f.read(4096)
        starts = []
        if head[:4] in (b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"):
            wide, count = head[3] == 0xBF, struct.unpack_from(">I", head, 4)[0]
            if count <= 20:         # Java's files begin in the same way
                starts = [struct.unpack_from(">Q" if wide else ">I", head, 16 + i * (32 if wide else 20))[0]
                          for i in range(count)]
        elif head[:4] == b"\xcf\xfa\xed\xfe":
            starts = [0]
        elif head[:7] == b"dyld_v1":
            yield from directory_hashes(f, struct.unpack_from("<Q", head, 40)[0])
        for start in starts:
            f.seek(start)
            header = f.read(32)
            if header[:4] != b"\xcf\xfa\xed\xfe":
                continue
            count, size = struct.unpack_from("<II", header, 16)
            commands, at = f.read(size), 0
            for _ in range(count):
                kind, length = struct.unpack_from("<II", commands, at)
                if kind == 0x1D:        # LC_CODE_SIGNATURE
                    yield from directory_hashes(f, start + struct.unpack_from("<I", commands, at + 8)[0])
                at += length


def directory_hashes(f, at):
    f.seek(at)
    magic, _, count = struct.unpack(">4sII", f.read(12))
    if magic != b"\xfa\xde\x0c\xc0":
        return
    for kind, offset in list(struct.iter_unpack(">II", f.read(8 * count))):
        if kind == 0 or 0x1000 <= kind < 0x1005:
            f.seek(at + offset)
            head = f.read(40)
            f.seek(at + offset)
            directory = f.read(struct.unpack_from(">I", head, 4)[0])
            make = {1: hashlib.sha1, 2: hashlib.sha256, 3: hashlib.sha256, 4: hashlib.sha384}[head[37]]
            yield make(directory).digest()[:20]


def fill(old, new, owners, progress):
    """Copy the system from one folder to the other.

    Returns {inode number: (owner, group, mode, flags)} and the hashes of all programs.
    """
    unreadable, known, wanted, hashes = [], {}, {}, set()
    entries = list(tree(old, unreadable))
    total, done = sum(i.st_size for _, i in entries) or 1, 0
    a, b = os.fsencode(old), os.fsencode(new)

    def note(path, info):
        made = os.lstat(os.path.join(new, path))
        known[path] = made.st_ino
        wanted[made.st_ino] = [*owners.get(path, (0, 0)), stat.S_IMODE(info.st_mode), info.st_flags & ~ota.UF_COMPRESSED]

    def copy(path, info):
        raw = os.fsencode(path)
        source, target = os.path.join(a, raw), os.path.join(b, raw)
        if stat.S_ISREG(info.st_mode):
            try:
                copy_data(source, target)
            except PermissionError:
                if info.st_size:
                    unreadable.append(path)
                    return info.st_size, ()
                open(target, "wb").close()
        for name, value in attributes(source):
            set_attribute(target, name, value)
        os.utime(target, ns=(info.st_atime_ns, info.st_mtime_ns), follow_symlinks=False)
        note(path, info)
        return info.st_size, set(code_hashes(target)) if stat.S_ISREG(info.st_mode) and info.st_size > 4096 else ()

    first, again, jobs = {}, [], []
    for path, info in entries:
        target = os.path.join(new, path)
        if stat.S_ISDIR(info.st_mode):
            os.makedirs(target, exist_ok=True)
        elif stat.S_ISLNK(info.st_mode):
            os.symlink(os.readlink(os.path.join(old, path)), target)
        elif not stat.S_ISREG(info.st_mode):
            continue
        elif info.st_nlink > 1 and first.setdefault(info.st_ino, path) != path:
            again.append((path, first[info.st_ino]))
            continue
        jobs.append((path, info))
    jobs.sort(key=lambda j: stat.S_ISDIR(j[1].st_mode))     # the times of the folders last
    with concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
        for i, (size, found) in enumerate(pool.map(lambda j: copy(*j), jobs)):
            hashes.update(found)
            done += size
            if i % 1000 == 0:
                progress(min(done, total - 1), total)
    progress(total, total)
    for path, same in again:
        if same in known:
            os.link(os.path.join(new, same), os.path.join(new, path))

    restore_accounts(old, new, unreadable, wanted, known)
    for path in MOUNT_POINTS:
        if path not in known:
            os.makedirs(os.path.join(new, path), exist_ok=True)
            wanted[os.lstat(os.path.join(new, path)).st_ino] = [0, 0, 0o755, RESTRICTED if "/" in path else 0]
            if "/" in path:         # without this, the system may not mount the data volume here
                set_attribute(os.fsencode(os.path.join(new, path)), b"com.apple.rootless", b"apfs_boot_mount")
    for path in links(pathlib.Path(new)):       # a copy may lack /Volumes, and without it no disk is ever ready
        if path not in known:
            os.makedirs(os.path.join(new, path))
            known[path] = os.lstat(os.path.join(new, path)).st_ino
            wanted[known[path]] = [0, 0, 0o755, 0]
    if not owners:
        restore_owners(new, wanted, known)
    if not wanted[known["usr"]][3] & RESTRICTED:
        restore_protection(old, new, wanted, known)
    lost = [p for p in unreadable if p and p in known or p.startswith(("usr", "bin", "sbin"))]
    if lost:
        print(f"    left out, because this account cannot read them: {', '.join(sorted(lost)[:5])}"
              + (f" and {len(lost) - 5} more" if len(lost) > 5 else ""), file=sys.stderr)
    return {inode: tuple(v) for inode, v in wanted.items()}, hashes


def copy_data(source, target):
    """Copy the contents only; macOS does it without a detour through this program."""
    fd_in = os.open(source, os.O_RDONLY)
    try:
        fd_out = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
        try:
            if libc.fcopyfile(fd_in, fd_out, None, 8):      # COPYFILE_DATA
                raise OSError(ctypes.get_errno(), "cannot copy", os.fsdecode(source))
        finally:
            os.close(fd_out)
    finally:
        os.close(fd_in)


def restore_accounts(old, new, unreadable, wanted, known):
    """Only root can read the list of system accounts for a new Mac. The system has a second one."""
    if ACCOUNTS not in unreadable:
        return
    source, target = os.path.join(old, FACTORY_ACCOUNTS), os.path.join(new, ACCOUNTS)
    for folder, _, files in os.walk(source):
        to = os.path.join(target, os.path.relpath(folder, source))
        os.makedirs(to, exist_ok=True)
        wanted[os.lstat(to).st_ino] = [0, 0, 0o700, 0]
        for f in files:
            copy_data(os.path.join(folder, f), os.path.join(to, f))
            wanted[os.lstat(os.path.join(to, f)).st_ino] = [0, 0, 0o600, 0]
    unreadable.remove(ACCOUNTS)


def restore_owners(new, wanted, known):
    # Services run as users of their own, and their folders belong to them.
    for line in open(os.path.join(new, TEMPLATE, "private/etc/master.passwd")):
        fields = line.rstrip("\n").split(":")
        if len(fields) != 10 or not (fields[8].startswith("/var/db/") or fields[8] in ("/var/ma", "/var/networkd")):
            continue
        home, owner = TEMPLATE + "private" + fields[8], [int(fields[2]), int(fields[3])]
        if home not in known:
            os.makedirs(os.path.join(new, home), exist_ok=True)
            known[home] = os.lstat(os.path.join(new, home)).st_ino
            wanted[known[home]] = [*owner, 0o750, 0]
        for path, inode in known.items():
            if path == home or path.startswith(home + "/"):
                wanted[inode][:2] = owner
    for owner, text in OWNERS.items():
        for path in paths(text):
            if path in known:
                wanted[known[path]][:2] = owner


def restore_protection(old, new, wanted, known):
    """Protect the files that the system's own list for System Integrity Protection names, and link the volumes."""
    rules = {}
    for line in (pathlib.Path(old) / "System/Library/Sandbox/rootless.conf").read_text().splitlines():
        kind, _, path = line.partition("\t")
        if not line.startswith("#") and path:
            rules[path.strip()[1:]] = kind.strip()
    rules.setdefault("xarts", "apfs_boot_mount")
    cache = {"": "*"}

    def rule(path):
        if path not in cache:
            above = path.rpartition("/")[0]
            cache[path] = rules[path] if path in rules else rules[above + "/*"] if above + "/*" in rules else rule(above)
        return cache[path]

    fixed, linked = set(paths(FIXED)), set(links(pathlib.Path(old)))
    for path, inode in known.items():
        open_to_all = rule(path) == "*"
        if not open_to_all:
            wanted[inode][3] |= RESTRICTED
        if path in fixed or path == "" or path in linked and open_to_all:
            wanted[inode][3] |= NO_UNLINK
        if path in linked:
            wanted[inode][3] |= FIRMLINK
            set_attribute(os.fsencode(os.path.join(new, path)), ota.LINK.encode(), path.encode() + b"\0")
    for path, kind in rules.items():
        if kind != "*" and path in known:
            set_attribute(os.fsencode(os.path.join(new, path)), b"com.apple.rootless", kind.encode())


def trust_cache():
    """An empty list of trusted programs, for gpudriver.trust()."""
    table = struct.pack("<I16sI", 1, b"\0" * 16, 0)
    return bootpolicy.der(b"\x30", bootpolicy.ia5("IM4P") + bootpolicy.ia5("trst") + bootpolicy.ia5("1") +
                          bootpolicy.der(b"\x04", table))
