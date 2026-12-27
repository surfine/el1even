"""Collects what somebody needs to find a fault, without the names on this Mac (see "bigsur report")."""
import getpass
import itertools
import json
import pathlib
import platform
import re
import shutil
import subprocess
import time

import apfssb
import mkdisk

GB = 1000 ** 3
LINES = 150
CRASHES = 5
HOST_REPORTS = pathlib.Path.home() / "Library/Logs/DiagnosticReports"
# Account names that are also ordinary words in a log. "/Users/name" is still covered.
WORDS = {"admin", "apple", "guest", "home", "local", "localhost", "mac", "macbook", "macos", "root", "system", "test", "user"}


def ask(*command):
    try:
        done = subprocess.run(command, capture_output=True, text=True, timeout=20)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip()


class Mask:
    """Replaces what identifies a person or a Mac."""

    def __init__(self, vm, account=None):
        self.plain = {str(vm): "<folder of the virtual Mac>", str(pathlib.Path.home()): "~"}
        serial = re.search(r'"IOPlatformSerialNumber" = "(\w+)"', ask("ioreg", "-rd1", "-c", "IOPlatformExpertDevice"))
        if serial:
            self.plain[serial[1]] = "<serial>"
        names = {getpass.getuser(): "<user>", ask("id", "-F"): "<name>", account or "": "<account>"}
        for key in ("ComputerName", "LocalHostName", "HostName"):
            names[ask("scutil", "--get", key)] = "<computer>"
        names[platform.node().split(".")[0]] = "<computer>"
        self.names = {k: v for k, v in names.items() if len(k) > 1 and k.lower() not in WORDS}

    def __call__(self, text):
        for old in sorted(self.plain, key=len, reverse=True):
            text = text.replace(old, self.plain[old])
        text = re.sub(r"/Users/(?!Shared\b)[^/\s\"']+", "/Users/<user>", text)
        text = re.sub(r"/Volumes/[^/\n\"']+", "/Volumes/<disk>", text)
        for old in sorted(self.names, key=len, reverse=True):
            text = re.sub(rf"(?<![A-Za-z0-9]){re.escape(old)}(?![A-Za-z0-9])", self.names[old], text)
        text = re.sub(r"[\w.+-]+@[\w-]+(\.[\w-]+)+", "<mail>", text)
        text = re.sub(r"\b[0-9A-Fa-f]{8}(-[0-9A-Fa-f]{4}){3}-[0-9A-Fa-f]{12}\b", "<uuid>", text)
        return re.sub(r"\b([0-9A-Fa-f]{2}:){5}[0-9A-Fa-f]{2}\b", "<network address>", text)


def read(path):
    return path.read_bytes().replace(b"\0", b"").decode(errors="replace") if path.exists() else ""


def size(n):
    return f"{n / GB:.1f} GB" if n >= GB else f"{n / 1000 ** 2:.1f} MB" if n >= 10 ** 5 else f"{n} bytes"


def shorten(lines):
    """Lines that repeat, one after the other, become one."""
    out = []
    for line, same in itertools.groupby(lines):
        n = len(list(same))
        out.append(f"{line}   [{n} times]" if n > 1 else line)
    return out


def age(path):
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(path.stat().st_mtime))


def newest(paths):
    return sorted(paths, key=lambda p: p.stat().st_mtime, reverse=True)[:CRASHES]


def host_crash(path):
    """The part of a crash report of this Mac (.ips) that says what happened."""
    try:
        body = json.loads(path.read_text(errors="replace").split("\n", 1)[1])
        images = body.get("usedImages", [])
        thread = next((t for t in body.get("threads", []) if t.get("triggered")), {"frames": []})
        exception, end = body.get("exception", {}), body.get("termination", {})
        lines = [f"{body.get('procName')}: {exception.get('type')} {exception.get('signal', '')} {end.get('indicator', '')}"]
        for f in thread["frames"][:20]:
            image = images[f["imageIndex"]].get("name", "?")
            lines.append(f"  {image}  {f.get('symbol', hex(f.get('imageOffset', 0)))} + {f.get('symbolLocation', 0)}")
        return "\n".join(lines)
    except (ValueError, IndexError, KeyError, TypeError, AttributeError):
        return "this report has an unknown form"


def guest_crash(text):
    """The same for macOS 11, whose reports are plain text: the head and the thread that crashed."""
    head = text.split("\n\nThread 0", 1)[0].splitlines()
    head = [s for s in head if s.strip() and not s.startswith(("Anonymous UUID", "User ID", "Sleep/Wake UUID", "Bridge OS"))]
    thread = re.search(r"^Thread \d+ Crashed.*?(?=\n\n|\Z)", text, re.M | re.S)
    return "\n".join(head[:45] + (["", *thread[0].splitlines()[:30]] if thread else []))


def guest_crashes(disk):
    """The newest crash reports inside the virtual Mac, read without changing its disk."""
    slots = apfssb.edit(disk)
    data = [slot for name, (_, slot, *_) in slots.items() if "Data" in name]
    if not data:
        return []
    with mkdisk.Attached(disk, "-readonly") as a:
        volume = next((v for v in a.volumes if v.endswith(f"s{data[0]}") and v.startswith(a.containers[-1])), None)
        if not volume:
            return []
        with mkdisk.mounted(volume, "noowners,rdonly") as root:
            places = [root / "Library", *root.glob("Users/*/Library")]
            files = [f for p in places for end in ("crash", "panic", "ips") for f in p.glob(f"Logs/DiagnosticReports/*.{end}")]
            # One service that crashes again and again must not hide the others.
            programs = {}
            for f in sorted(files, key=lambda f: f.stat().st_mtime, reverse=True):
                programs.setdefault(re.split(r"[_-]\d{4}-\d\d-\d\d", f.name)[0], []).append(f)
            return [(f"{program}, {len(found)} times" if len(found) > 1 else program, age(found[0]), guest_crash(read(found[0])))
                    for program, found in list(programs.items())[:CRASHES]]


def findings(vm, settings, running, console, crashes):
    """What stands out. These are hints, so each names the place to look."""
    found = []
    if not settings:
        found.append("The setup is not complete." if (vm / "disk.img").exists() or (vm / "download").exists() or console
                     else "There is no virtual Mac in this folder.")
    if "settings.json" in settings:
        found.append("settings.json is damaged, so the virtual Mac cannot start.")
    setup = [s for s in console.splitlines() if s.startswith("vmsetup: ") and s != "vmsetup: done"]
    found += [f"The script inside macOS says: {setup[-1]}"] if setup else []
    panic = re.search(r"^.*panic\(.*$", console, re.M)
    found += [f"macOS 11 stopped with a kernel panic: {panic[0].strip()[:300]}"] if panic else []
    if platform.mac_ver()[0].split(".")[0].isdigit() and int(platform.mac_ver()[0].split(".")[0]) < 27:
        found.append("This Mac needs macOS 27 or later.")
    if vm.exists() and shutil.disk_usage(vm).free < 10 * GB:
        found.append("Less than 10 GB are free on the disk with the virtual Mac.")
    if crashes:
        found.append(f"{len(crashes)} recent crash reports on this Mac are about the virtual Mac. See below.")
    if running:
        found.append("The virtual Mac is on, so crash reports inside it are not in this report. Shut it down first to get them.")
    return found or ["Nothing stands out."]


def make(vm, running, version):
    try:
        settings = json.loads(read(vm / "settings.json") or "{}")
    except ValueError:
        settings = {"settings.json": "damaged"}
    logs = {name: read(vm / name) for name in ("console.log", "qemu.log", "vz.log")}
    crashes = newest(f for name in ("qemu-system-aarch64", "bigsur-vz") for f in HOST_REPORTS.glob(f"{name}*.ips")
                     if time.time() - f.stat().st_mtime < 7 * 86400)
    system = platform.mac_ver()[0]
    out = [f"EL1EVEN report, {time.strftime('%Y-%m-%d %H:%M')}", "", "== What stands out"]
    out += [f"- {s}" for s in findings(vm, settings, running, logs["console.log"], crashes)]
    out += ["", "== This Mac",
            f"bigsur {version}, macOS {system} ({ask('sw_vers', '-buildVersion')})",
            f"{ask('sysctl', '-n', 'hw.model')}, {ask('sysctl', '-n', 'machdep.cpu.brand_string')}, "
            f"{int(ask('sysctl', '-n', 'hw.memsize') or 0) >> 30} GB of memory",
            f"virtual machines allowed: {'yes' if ask('sysctl', '-n', 'kern.hv_support') == '1' else 'no'}"]
    if vm.exists():
        out.append(f"free disk space: {shutil.disk_usage(vm).free // GB} GB")
    shared = {"share": "a folder"} if "share" in settings else {}
    out += ["", "== The virtual Mac", f"running: {'yes' if running else 'no'}", f"settings: {json.dumps(settings | shared)}"]
    for f in sorted(vm.iterdir()) if vm.exists() else []:
        if f.is_file() and f.name not in ("bigsur-report.txt", "pid", "port", "ssh-key", "ssh-key.pub", "known_hosts"):
            s = f.stat()
            out.append(f"{f.name}: {size(s.st_size)}, {size(s.st_blocks * 512)} on disk, {age(f)}")
    for f in crashes:
        out += ["", f"== Crash on this Mac, {age(f)}", host_crash(f)]
    if settings and not running and (vm / "disk.img").exists():
        try:
            inside = guest_crashes(vm / "disk.img")
            out += ["", f"== Crash reports inside the virtual Mac{', the newest of each program' if inside else ': none'}"]
            for name, when, text in inside:
                out += ["", f"-- {name}, last on {when}", text]
        except (SystemExit, OSError, ValueError) as e:
            out += ["", f"== Crash reports inside the virtual Mac: could not read them ({e})"]
    for name, text in logs.items():
        lines = shorten(text.splitlines())
        if lines:
            out += ["", f"== {name}, {age(vm / name)}, last {min(len(lines), LINES)} of {len(lines)} lines", *lines[-LINES:]]
    return Mask(vm, settings.get("ssh"))("\n".join(out)) + "\n"
