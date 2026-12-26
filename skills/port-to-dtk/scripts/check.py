#!/usr/bin/env python3
"""Check whether a program can run on a Developer Transition Kit (A12Z, macOS 11), without running it.

  check.py <app, .ipa file, program or folder> [--system 11.2] [--imports imports.txt]

It looks at every Mach-O file inside and reports:
  - files without code for arm64, and files that ask for a newer macOS
  - instructions that an A12Z does not have, with the functions that hold them
  - libraries outside the app and outside macOS
  - functions that the program only takes if macOS has them

--imports writes a list of everything that the program takes from macOS. Give it to probe.c on the kit.
Exit status: 0 nothing found that stops the program, 1 something found, 2 cannot check.
"""
import argparse
import collections
import concurrent.futures
import os
import pathlib
import plistlib
import re
import subprocess
import sys
import tempfile

MAGIC = {b"\xcf\xfa\xed\xfe", b"\xca\xfe\xba\xbe", b"\xca\xfe\xba\xbf"}
WORD = re.compile(r"^\s*[0-9a-f]+:\s+([0-9a-f]{8})\s+<unknown>")
FUNCTION = re.compile(r"^[0-9a-f]+ <(.*)>:$")


def tool(*args):
    p = subprocess.run(["xcrun", *map(str, args)], capture_output=True, text=True, errors="replace")
    return p.stdout


def programs(path):
    files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file() and not p.is_symlink())
    for p in files:
        with open(p, "rb") as f:
            head = f.read(8)
        # Java's files begin like a universal program; those have a small number next.
        if head[:4] in MAGIC and (head[0] == 0xCF or int.from_bytes(head[4:], "big") < 20):
            yield p


def unpack(ipa, folder):
    """The app inside an .ipa file, which is a ZIP archive"""
    subprocess.run(["ditto", "-x", "-k", ipa, folder], check=True)
    return next(pathlib.Path(folder, "Payload").glob("*.app"))


def version(text):
    return tuple(int(n) for n in text.split("."))


def encrypted(path):
    """Apps for iPhone and iPad from the App Store: what the disassembler shows is noise"""
    return bool(re.search(r"cryptid [1-9]", tool("otool", "-arch", "arm64", "-l", path)))


def newer_instructions(path):
    """{function: {instruction}}: what the A12 cannot decode, but a newer Apple processor can. The rest is data."""
    text = subprocess.Popen(["xcrun", "objdump", "-d", "--arch=arm64", "--mcpu=apple-a12", str(path)],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    lines = subprocess.Popen(["grep", "-a", "-E", "^[0-9a-f]+ <|<unknown>"], stdin=text.stdout, stdout=subprocess.PIPE,
                             text=True, errors="replace")
    text.stdout.close()
    unknown, function = {}, "?"
    for line in lines.stdout:
        if m := FUNCTION.match(line.rstrip()):
            function = m[1]
        elif m := WORD.match(line):
            unknown.setdefault(m[1], set()).add(function)
    lines.wait()
    text.wait()
    found = collections.defaultdict(set)
    for word, name in names(sorted(unknown)).items():
        for function in unknown[word]:
            found[function].add(name)
    return found


def names(words):
    """{word: instruction} for the words that a newer Apple processor knows"""
    if not words:
        return {}
    with tempfile.TemporaryDirectory() as folder:
        source, result = pathlib.Path(folder, "a.s"), pathlib.Path(folder, "a.o")
        source.write_text("".join(f".inst 0x{w}\n" for w in words))
        subprocess.run(["xcrun", "clang", "-target", "arm64-apple-macos11.0", "-c", source, "-o", result], check=True)
        lines = [line.split("\t") for line in tool("objdump", "-d", "--mcpu=apple-m3", result).splitlines()
                 if re.match(r"\s*[0-9a-f]+: [0-9a-f]{8}", line)]
    return {w: line[1].strip() for w, line in zip(words, lines, strict=True) if "<unknown>" not in line[1]}


def short(library):
    """The name that nm and dyld_info use: libobjc for /usr/lib/libobjc.A.dylib"""
    return re.sub(r"(\.[0-9A-Z.]+)?\.dylib$", "", library.rsplit("/", 1)[1])


def imports(path):
    """(library, symbol, weak) for everything that the program takes from another library"""
    found = {}
    # Neither shows all: a program can lack names in its symbol table, and dyld_info leaves out some that only nm has
    for line in tool("nm", "-arch", "arm64", "-m", "-u", path).splitlines():
        if m := re.search(r"\(undefined\)( weak)? external (\S+) \(from (.+)\)", line):
            found[m[3], m[2]] = bool(m[1])
    for line in tool("dyld_info", "-arch", "arm64", "-imports", path).splitlines():
        if m := re.match(r"\s+0x\w+\s+(\S+) (\[weak-import\])? ?\(from (.+)\)", line):
            found[m[3], m[1]] = bool(m[2])
    for (library, symbol), weak in found.items():
        yield library, symbol, weak


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("path", type=pathlib.Path)
    ap.add_argument("--system", default="11.0", help="the oldest macOS that the program must run on (default: 11.0)")
    ap.add_argument("--imports", type=pathlib.Path, help="write the list for probe.c to this file")
    args = ap.parse_args()
    if not args.path.exists():
        print(f"{args.path} does not exist", file=sys.stderr)
        return 2
    if args.path.suffix == ".ipa":
        folder = tempfile.TemporaryDirectory()
        args.path = unpack(args.path, folder.name)
    found, wanted, bad = list(programs(args.path)), set(), False

    def report(path, text, stops=True):
        nonlocal bad
        bad |= stops
        print(f"{'STOP' if stops else 'look'}  {os.path.relpath(path, args.path.parent)}: {text}")

    if not found:
        print("there is no program in it", file=sys.stderr)
        return 2
    for info in [args.path / "Contents/Info.plist"] if (args.path / "Contents/Info.plist").exists() else []:
        least = plistlib.loads(info.read_bytes()).get("LSMinimumSystemVersion", "0")
        if version(least) > version(args.system):
            report(info, f"LSMinimumSystemVersion is {least}")
    with concurrent.futures.ThreadPoolExecutor(min(4, os.cpu_count())) as pool:
        newer = dict(zip(found, pool.map(newer_instructions, found)))
    phone = None
    system = version(args.system)
    like_ios = (system[0] + 3, system[1] + 2 if len(system) > 1 else 2)     # macOS 11.2 has the functions of iOS 14.4
    for path in found:
        if "arm64" not in tool("lipo", "-archs", path).split():
            report(path, "no code for arm64")
            continue
        if encrypted(path):
            report(path, "encrypted by the App Store, so nobody can check or change it")
            continue
        load = tool("otool", "-arch", "arm64", "-l", path)
        m = re.search(r"minos (\S+)", load) or re.search(r"cmd LC_VERSION_MIN_IPHONEOS\n.*\n\s+version (\S+)", load)
        if re.search(r"LC_VERSION_MIN_IPHONEOS|\n\s+platform (2|IOS)\n", load):
            phone = max(phone or (0,), version(m[1]))
        elif re.search(r"\n\s+platform (6|MACCATALYST)\n", load):
            if version(m[1]) > like_ios:
                report(path, f"built for iOS {m[1]} or later; macOS {args.system} has the functions of iOS "
                       + ".".join(map(str, like_ios)))
        elif m:
            if version(m[1]) > version(args.system):
                report(path, f"built for macOS {m[1]} or later; build it for 11.0")
        paths = {}
        for kind, name in re.findall(r"cmd (LC_\w*DYLIB)\n.*\n\s+name (.+) \(offset", load):
            if kind == "LC_ID_DYLIB":
                continue
            paths[short(name)] = name
            if name.startswith("@rpath/libswift_") and not any(p.name == name.rsplit("/", 1)[1] for p in found):
                report(path, f"needs {name}, which macOS 11 does not have; put it in the app")
            elif not name.startswith(("@", "/usr/lib/", "/System/")):
                report(path, f"needs {name}, which is outside the app")
        weak = []
        wanted.update((name, "-", kind != "LC_LOAD_DYLIB") for kind, name in
                      re.findall(r"cmd (LC_LOAD_(?:WEAK_)?DYLIB)\n.*\n\s+name (.+) \(offset", load)
                      if name.startswith(("/usr/lib/", "/System/")))
        for library, symbol, is_weak in imports(path):
            where = paths.get(library, "")
            if where.startswith(("/usr/lib/", "/System/")):
                wanted.add((where, symbol, is_weak))
                if is_weak and "FORCE_LOAD" not in symbol:      # those only make the linker load a library
                    weak.append(symbol)
        if weak:
            report(path, f"{len(weak)} functions that it must not call before it looks whether they are there: "
                   + ", ".join(sorted(weak)[:8]) + (" ..." if len(weak) > 8 else ""), stops=False)
        for function, names in sorted(newer[path].items()):
            report(path, f"{', '.join(sorted(names))} in {function}")
    if phone:
        least = ".".join(map(str, phone))
        print("STOP  this is an app for iPhone or iPad. adapt.py can make a copy that starts on the kit")
        bad = True
        if phone > like_ios:
            print(f"STOP  it needs iOS {least}, and macOS {args.system} has the functions of iOS "
                  f"{'.'.join(map(str, like_ios))}. Look for an older release")
    if args.imports:
        args.imports.write_text("".join(f"{w}\t{s}\t{'weak' if k else 'strong'}\n" for w, s, k in sorted(wanted)))
        print(f"{len(wanted)} imports are in {args.imports}")
    if not bad:
        print("nothing found that stops it")
    return int(bad)


if __name__ == "__main__":
    sys.exit(main())
