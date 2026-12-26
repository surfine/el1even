"""Make a system image from the full update inside Apple's macOS installer.

Apple's restore files hold a disk image of the system. The installers only hold an archive
of its files. macOS lets only root give files to root, and this runs as a normal user. So it
unpacks the files first, then writes the owners, modes and flags into the finished image.
"""
import concurrent.futures
import contextlib
import os
import re
import struct
import subprocess
import sys

import apfssb
import mkdisk

PAYLOAD = "AssetData/payloadv2/"
TRUST_CACHES = {"trustcache": "AssetData/boot/Firmware/096-82888-038.dmg.trustcache",
                "base-trustcache": "AssetData/boot/Firmware/022-15606-038.dmg.trustcache"}
SIZE = 40 * 1000 ** 3 // (1 << 20) * (1 << 20)      # the file stays sparse
UF_COMPRESSED = 0x20
LINK = "com.apple.fs.firmlink"         # the attribute that links a folder to the data volume
STAND_IN = "com.apple.fs-firmlink"     # only root may write the real one; same length and place in the order
WORKERS = 4             # each one compresses files again on one processor core
SMALL = 4               # the parts at the end that hold very many small files
INTS = {"1": "<B", "2": "<H", "4": "<I", "8": "<Q"}
BLOBS = {"A": "<H", "B": "<I", "C": "<Q"}
OTHER = {"*": 0, "F": 4, "G": 20, "H": 32, "I": 48, "J": 64, "S": 8, "T": 12}


def files(names):
    """The files of the update that build() needs."""
    return [n for n in names if re.fullmatch(PAYLOAD + r"(payload\.\d{3}|fixup\.manifest|firmlinks_payload)", n)]


def header(head):
    """Read the header of one entry: its fields, the offset of its mode, and [(name, size)] of its data."""
    entry, blobs, mode, p = {}, [], None, 6
    while p < len(head):
        key, kind = head[p:p + 3].decode(), chr(head[p + 3])
        p += 4
        if kind in INTS:
            if key == "MOD" and kind == "2":
                mode = p
            entry[key] = struct.unpack_from(INTS[kind], head, p)[0]
            p += int(kind)
        elif kind == "P":
            n = struct.unpack_from("<H", head, p)[0]
            entry[key] = head[p + 2:p + 2 + n]
            p += 2 + n
        elif kind in BLOBS:
            blobs.append((key, struct.unpack_from(BLOBS[kind], head, p)[0]))
            p += struct.calcsize(BLOBS[kind])
        else:
            p += OTHER[kind]
    return entry, mode, blobs


def header_size(start):
    if start[:4] not in (b"AA01", b"YAA1"):
        raise ValueError("not an Apple Archive")
    return struct.unpack_from("<H", start, 4)[0]


def entries(data):
    """Read an Apple Archive that is not compressed: one dictionary for each file."""
    at = 0
    while at < len(data):
        size = header_size(data[at:at + 6])
        entry, _, blobs = header(data[at:at + size])
        at += size
        for key, n in blobs:
            entry[key] = data[at:at + n]
            at += n
        yield entry


def open_folders(src, dst):
    """Copy an Apple Archive that is not compressed, and let the owner into every folder."""
    while start := src.read(6):
        head = bytearray(start + src.read(header_size(start) - 6))
        entry, mode, blobs = header(head)
        if entry["TYP"] == ord("D"):
            if mode is None:
                raise ValueError("a folder without a mode")
            struct.pack_into("<H", head, mode, entry["MOD"] | 0o700)
        dst.write(head)
        left = sum(n for _, n in blobs)
        while left:
            block = src.read(min(left, 4 << 20))
            if not block:
                raise ValueError("the archive ends early")
            dst.write(block)
            left -= len(block)


def xattrs(blob):
    at = 0
    while at < len(blob):
        size = struct.unpack_from("<I", blob, at)[0]
        name, value = blob[at + 4:at + size].split(b"\0", 1)
        yield name.decode(), value
        at += size


def raw(data):
    """Undo the compression of an Apple Archive."""
    if data[:4] in (b"AA01", b"YAA1"):
        return data
    return subprocess.run(["aa", "convert", "-a", "raw"], input=data, stdout=subprocess.PIPE, check=True).stdout


def unpack_folders(part, root, *options):
    """Unpack the first part, which holds every folder. Some have modes that would lock us out."""
    decode = subprocess.Popen(["aa", "convert", "-a", "raw", "-i", str(part)], stdout=subprocess.PIPE)
    extract = subprocess.Popen(["aa", "extract", "-d", str(root), *options], stdin=subprocess.PIPE)
    try:
        with contextlib.suppress(BrokenPipeError), extract.stdin as pipe:
            open_folders(decode.stdout, pipe)
    finally:
        decode.stdout.close()
        failed = decode.wait() | extract.wait()
    if failed:
        raise OSError(f"cannot unpack {part}")


def unpack_files(part, root, *options):
    mkdisk.run("aa", "extract", "-d", root, "-i", part, *options)


def unpack(update, volume, progress):
    """Unpack the update (a folder with the files of files()) into an empty volume.

    Returns {inode number: (owner, group, mode, flags)}.
    """
    parts = sorted(update.glob("payload.*"))
    total, done = sum(p.stat().st_size for p in parts), 0

    def count(part):
        nonlocal done
        done += part.stat().st_size
        progress(done, total)

    # The last parts hold most of the files. macOS remembers every file it has opened, up to a limit,
    # and stops with an error if too many come at once. Unmounting the volume makes it forget them.
    with mkdisk.mounted(volume) as root:
        unpack_folders(parts[0], root)
    count(parts[0])
    for group in [parts[1:-SMALL], *([part] for part in parts[-SMALL:])]:
        with mkdisk.mounted(volume) as root, concurrent.futures.ThreadPoolExecutor(WORKERS) as pool:
            jobs = {pool.submit(unpack_files, part, root): part for part in group}
            try:
                for job in concurrent.futures.as_completed(jobs):
                    job.result()
                    count(jobs[job])
            except BaseException:
                pool.shutdown(cancel_futures=True)
                raise
    with mkdisk.mounted(volume) as root:
        return attributes(update, root)


def attributes(update, root):
    """Add the links between the two volumes, and list the owner, group, mode and flags of every inode."""
    wanted, missing = {}, []
    listed = list(entries(raw((update / "fixup.manifest").read_bytes())))
    links = list(entries(raw((update / "firmlinks_payload").read_bytes())))
    for e in links:             # the payloads do not have these folders
        os.makedirs(os.path.join(os.fsencode(root), e["PAT"]), exist_ok=True)
    for e in listed + links:
        path = os.path.join(os.fsencode(root), e["PAT"]) if e["PAT"] else os.fsencode(root)
        try:
            info = os.lstat(path)
        except FileNotFoundError:
            missing.append(e["PAT"].decode())
            continue
        flags = e.get("FLG", 0) & ~UF_COMPRESSED | info.st_flags & UF_COMPRESSED
        wanted[info.st_ino] = e.get("UID", 0), e.get("GID", 0), e["MOD"], flags
    for e in links:
        path = os.path.join(os.fsencode(root), e["PAT"])
        for name, value in xattrs(e.get("XAT", b"")):
            if name == LINK:
                name = STAND_IN
            subprocess.run(["xattr", "-wx", name, value.hex(), path], check=True)
    if missing:
        sys.exit(f"{len(missing)} files of the update are missing, for example {missing[0]}")
    return wanted


def leaves(container, tree):
    """Physical blocks of the leaves of an object map."""
    node = container.block(tree)
    flags, level, keys = struct.unpack_from("<HHI", node, 32)
    toc, toclen = struct.unpack_from("<HH", node, 40)
    end = container.size - (40 if flags & 1 else 0)
    for i in range(keys):
        k, v = struct.unpack_from("<HH", node, 56 + toc + 4 * i)
        if flags & 2:
            yield struct.unpack_from("<Q", node, end - v + 8)[0]
        else:
            yield from leaves(container, struct.unpack_from("<Q", node, end - v)[0])


def set_owners(image, start, wanted):
    """Write owners, modes and flags into the inodes of the system volume of a detached image,
    and give the links between the volumes their real names."""
    left = dict(wanted)
    name = struct.pack("<H", len(STAND_IN) + 1) + STAND_IN.encode() + b"\0"
    with open(image, "r+b") as f:
        c = apfssb.Container(f, start)
        sb, = [b for _, _, b in c.volumes() if apfssb.name(b) == mkdisk.VOLUMES[0]]
        omap = c.block(struct.unpack_from("<Q", sb, 0x80)[0])
        for at in leaves(c, struct.unpack_from("<Q", omap, 0x30)[0]):
            node = bytearray(c.block(at))
            kind, subtype = struct.unpack_from("<II", node, 24)
            flags, level, keys = struct.unpack_from("<HHI", node, 32)
            if subtype != 14 or kind & 0xFFFF not in (2, 3):        # nodes of the file tree
                continue
            toc, toclen = struct.unpack_from("<HH", node, 40)
            end, changed = c.size - (40 if flags & 1 else 0), False
            for i in range(keys):       # the names are in the index nodes too, the inodes only in the leaves
                k, _, v, _ = struct.unpack_from("<4H", node, 56 + toc + 8 * i)
                key = struct.unpack_from("<Q", node, 56 + toc + toclen + k)[0]
                at_name = 56 + toc + toclen + k + 8
                if key >> 60 == 4 and node[at_name:at_name + len(name)] == name:
                    node[at_name + 2:at_name + len(name) - 1] = LINK.encode()
                    changed = True
                want = left.pop(key & (1 << 60) - 1, None) if flags & 2 and key >> 60 == 3 else None
                if want:
                    uid, gid, mode, bsd = want
                    val = end - v
                    old = struct.unpack_from("<H", node, val + 80)[0]
                    struct.pack_into("<IIIH", node, val + 68, bsd, uid, gid, old & 0o170000 | mode)
                    changed = True
            if changed:
                node[:8] = apfssb.checksum(node)
                f.seek(c.start + at * c.size)
                f.write(node)
        f.flush()
        os.fsync(f.fileno())
    if left:
        sys.exit(f"{len(left)} files have no inode in the new image")


def empty_image(out, size):
    """Make `out`, an image with one empty APFS volume for the files of a system."""
    with open(out, "xb") as f:
        f.truncate(size)
        mkdisk.write_gpt(f, size, [(mkdisk.APFS, mkdisk.MB, size - 2 * mkdisk.MB)])
    with mkdisk.Attached(out) as image:
        mkdisk.run("newfs_apfs", "-v", "Macintosh HD", image.partitions["Apple_APFS"])
    apfssb.edit(out, [("system numbers", "Macintosh HD")])


def build(update, out, progress):
    """Make `out`, an image with one APFS volume that holds the system of the update."""
    empty_image(out, SIZE)
    with mkdisk.Attached(out) as image:
        wanted = unpack(update, image.volumes[0], progress)
    set_owners(out, mkdisk.MB, wanted)
    with mkdisk.Attached(out) as image:
        mkdisk.run("fsck_apfs", "-n", image.partitions["Apple_APFS"])
