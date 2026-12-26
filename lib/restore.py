"""Fetch single files out of Apple's installers and restore files without downloading all of them."""
import io
import os
import plistlib
import re
import struct
import subprocess
import time
import urllib.request
import xml.etree.ElementTree
import zipfile
import zlib

# From Apple's own servers. The first is the installer of macOS 11.7.11, the last Big Sur. The
# second describes a virtual Mac, which Apple's restore files do before macOS 12.
MACOS = ("https://swcdn.apple.com/content/downloads/10/18/047-32248-A_Y7S9K47C9M/"
         "rqg3zuwb6dkofsdilmz22awvxtq2sxwr15/InstallAssistant.pkg")
BUILD = "20G1443"
MACHINE = ("https://updates.cdn-apple.com/2022SpringFCS/fullrestores/012-06874/"
           "9CECE956-D945-45E2-93E9-4FFDC81BB49A/UniversalMac_12.4_21F79_Restore.ipsw")
# Where the update is on the disk image inside that installer. Every installer has its own place.
UPDATE = 1515327488, 11492857293
DEVICE_TREE = "Firmware/all_flash/DeviceTree.vma2macosap.im4p"
AGENT = {"User-Agent": "curl/8"}


class Remote(io.RawIOBase):
    """A read-only file on a web server that answers range requests."""

    def __init__(self, url):
        self.url, self.at = url, 0
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD", headers=AGENT), timeout=60) as r:
            self.size = int(r.headers["Content-Length"])

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, offset, whence=0):
        self.at = offset + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, buffer):
        n = min(len(buffer), self.size - self.at)
        if n <= 0:
            return 0
        span = f"bytes={self.at}-{self.at + n - 1}"
        with urllib.request.urlopen(urllib.request.Request(self.url, headers={**AGENT, "Range": span}), timeout=60) as r:
            if r.status != 206:
                raise OSError("the server does not support partial downloads")
            data = r.read()
        buffer[:len(data)] = data
        self.at += len(data)
        return len(data)


class Pieces(io.RawIOBase):
    """A file that lies in pieces inside another one: [(start here, length, start there)]."""

    def __init__(self, file, pieces, start, size):
        self.file, self.start, self.size, self.at = file, start, size, 0
        self.pieces = sorted(pieces)

    def spans(self, offset, size):
        """The places in the other file that hold these bytes, in order."""
        at, end, out = self.start + offset, self.start + offset + size, []
        for here, length, there in self.pieces:
            if here <= at < here + length and at < end:
                n = min(here + length, end) - at
                out.append((there + at - here, n))
                at += n
        if at < end:
            raise OSError("the installer has an unknown layout")
        return out

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.at

    def seek(self, offset, whence=0):
        self.at = offset + (0, self.at, self.size)[whence]
        return self.at

    def readinto(self, buffer):
        n = min(len(buffer), self.size - self.at)
        if n <= 0:
            return 0
        there, n = self.spans(self.at, n)[0]
        self.file.seek(there)
        data = self.file.read(n)
        buffer[:len(data)] = data
        self.at += len(data)
        return len(data)


def disk_image(file):
    """Where the installer package (a xar archive) keeps its disk image."""
    file.seek(0)
    magic, header, _, packed = struct.unpack(">4sHHQ", file.read(16))
    if magic != b"xar!":
        raise OSError("this is not an installer package")
    file.seek(header)
    toc = xml.etree.ElementTree.fromstring(zlib.decompress(file.read(packed)))
    for entry in toc.iter("file"):
        if entry.findtext("name") == "SharedSupport.dmg":
            return header + packed + int(entry.findtext("data/offset")), int(entry.findtext("data/length"))
    raise OSError("the installer package has no disk image")


def pieces(file, start, size):
    """The parts of the disk image that are stored as they are."""
    file.seek(start + size - 512)
    end = file.read(512)
    if end[:4] != b"koly":
        raise OSError("the disk image of the installer is damaged")
    data, = struct.unpack_from(">Q", end, 24)
    at, length = struct.unpack_from(">QQ", end, 216)
    file.seek(start + at)
    out = []
    for table in plistlib.loads(file.read(length))["resource-fork"]["blkx"]:
        t = table["Data"]
        first, = struct.unpack_from(">Q", t, 8)
        base, = struct.unpack_from(">Q", t, 24)
        for i in range(struct.unpack_from(">I", t, 200)[0]):
            kind, _, sector, count, offset, _ = struct.unpack_from(">IIQQQQ", t, 204 + 40 * i)
            if kind == 1:
                out.append(((first + sector) * 512, count * 512, start + data + base + offset))
    return out


class Archive:
    """A zip archive from Apple, on this Mac or on a server: a restore file, or the update in an installer."""

    def __init__(self, source):
        self.source, self.remote = source, bool(re.match("https?://", source))
        self.file = io.BufferedReader(Remote(source), 1 << 20) if self.remote else open(source, "rb")
        start = self.file.read(4)
        self.file.seek(0, 2)
        self.data = Pieces(self.file, [(0, self.file.tell(), 0)], 0, self.file.tell())
        if start == b"xar!":
            self.data = Pieces(self.file, pieces(self.file, *disk_image(self.file)), *UPDATE)
        try:
            self.reader = io.BufferedReader(self.data, 1 << 20)
            self.zip = zipfile.ZipFile(self.reader)
        except zipfile.BadZipFile:
            raise OSError(f"{source} is neither a restore file nor the installer of macOS 11.7.11") from None

    def size(self, names):
        return sum(self.zip.getinfo(n).file_size for n in names)

    def fetch(self, name, out, progress=lambda done, total: None):
        """Write one file to `out`; a large download that stopped goes on where it was."""
        if out.exists():
            return
        info, part = self.zip.getinfo(name), out.with_name(out.name + ".part")
        if not self.remote or info.compress_type != zipfile.ZIP_STORED or info.file_size < 10 << 20:
            with self.zip.open(info) as src, open(part, "wb") as dst:      # checks the CRC itself
                while block := src.read(8 << 20):
                    dst.write(block)
                    progress(dst.tell(), info.file_size)
        else:
            self.reader.seek(info.header_offset)
            head = self.reader.read(30)
            begin = info.header_offset + 30 + sum(struct.unpack_from("<HH", head, 26))
            have = part.stat().st_size if part.exists() else 0
            for attempt in range(20):
                if have >= info.file_size:
                    break
                time.sleep(min(attempt * 2, 15))
                for there, n in self.data.spans(begin + have, info.file_size - have):
                    with open(part, "ab") as dst:
                        curl = subprocess.Popen(["curl", "-fsSL", "--connect-timeout", "30",
                                                 "--speed-limit", "1000", "--speed-time", "60",
                                                 "-r", f"{there}-{there + n - 1}", self.source], stdout=dst)
                        while curl.poll() is None:
                            time.sleep(0.2)
                            progress(min(part.stat().st_size, info.file_size - 1), info.file_size)
                    if curl.returncode:
                        break
                have = part.stat().st_size
            if have > info.file_size:
                part.unlink()
            if have != info.file_size:
                raise OSError("the download stopped; run the same command again to go on")
            progress(have, info.file_size)
            crc = 0
            with open(part, "rb") as f:
                while block := f.read(8 << 20):
                    crc = zlib.crc32(block, crc)
            if crc != info.CRC:
                part.unlink()
                raise OSError("the download is damaged; run the same command again")
        os.replace(part, out)
