#!/usr/bin/env python3
"""Get the root helpers of an adapted app ready for the kit.

  python3 helper.py Adapted.app folder [--add program ...]

Some apps install a small program that runs as root. macOS does this only if both have the signature of their maker,
which an adapted app has lost. This makes a folder with the helpers and install.sh. On the kit:

  sudo ./install.sh            install them
  sudo ./install.sh remove     take them away again

A helper usually asks who is calling. It gets the fingerprint of this one copy of the app as the only answer, so
other programs cannot use it. If you adapt the app again, install the helper again too.

--add puts a program in front of the system's program with the same name, for the helpers only.
"""
import argparse
import html
import pathlib
import plistlib
import re
import shutil
import subprocess
import sys

import adapt
import check

INSTALL = r'''#!/bin/sh
# "sudo ./install.sh" installs the helpers, and "sudo ./install.sh remove" takes them away again.
set -e
cd "$(dirname "$0")"
[ "$(id -u)" = 0 ] || { echo "Start it with sudo."; exit 1; }
tools=/Library/PrivilegedHelperTools
for job in *.plist; do
    name=${job%.plist}
    if [ -e "$tools/$name" ] && [ ! -d "$tools/$name.bin" ]; then
        echo "$name: another version is installed already. Remove it with the app that installed it."
        exit 1
    fi
done
for job in *.plist; do
    name=${job%.plist}
    launchctl bootout "system/$name" 2>/dev/null || true
    rm -rf "/Library/LaunchDaemons/$job" "$tools/$name" "$tools/$name.bin"
    [ "$1" != remove ] || { echo "Removed $name"; continue; }
    mkdir -p "$tools"
    cp -R bin "$tools/$name.bin"
    cp "$name" "$tools/$name"
    cp "$job" "/Library/LaunchDaemons/$job"
    chown -R root:wheel "$tools/$name" "$tools/$name.bin" "/Library/LaunchDaemons/$job"
    chmod -R 755 "$tools/$name" "$tools/$name.bin"
    chmod 644 "/Library/LaunchDaemons/$job"
    launchctl bootstrap system "/Library/LaunchDaemons/$job"
    echo "Installed $name"
done
'''


def is_requirement(text):
    return subprocess.run(["csreq", "-r=" + text, "-t"], capture_output=True).returncode == 0


def ask_for(data, app, wanted):
    """Let each question about the maker's signature ask for `wanted`. Returns (data, questions, others)"""
    changed, others = 0, []

    def new(m):
        nonlocal changed
        text = html.unescape(m[0].decode())
        if not is_requirement(text):
            if "anchor " in text or "leaf[" in text:            # a part of a question. The rest are other texts
                others.append(text)
            return m[0]
        named = re.search(r'identifier "?([\w.-]+)', text)
        if (named and named[1] != app) or len(wanted) > len(m[0]):
            others.append(text)
            return m[0]
        changed += 1
        return wanted.ljust(len(m[0]))                          # as long as before, because a program can know the length
    # In the program's own text, and in the property list inside it
    data = re.sub(rb"(?<=[\0>])[\x20-\x3b\x3d\x3f-\x7e]*\bcertificate [\x20-\x3b\x3d-\x7e]*(?=[\0<])", new, data)
    return data, changed, others


def section(path, name):
    """A property list inside a program"""
    p = subprocess.run(["xcrun", "segedit", path, "-extract", "__TEXT", name, "/dev/stdout"], capture_output=True)
    return plistlib.loads(p.stdout.rstrip(b"\0")) if p.returncode == 0 and p.stdout else None


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("app", type=pathlib.Path)
    ap.add_argument("folder", type=pathlib.Path)
    ap.add_argument("--add", action="append", default=[], type=pathlib.Path, metavar="PROGRAM")
    args = ap.parse_args()
    contents = args.app / "Contents"
    libraries = [p for p in (contents / "Frameworks").glob("lib*.dylib")]
    if not (contents / "Frameworks" / adapt.SHIM).exists():
        raise SystemExit("this is not a copy that adapt.py made")
    info = plistlib.loads((contents / "Info.plist").read_bytes())
    details = subprocess.run(["codesign", "-dvvv", args.app], capture_output=True, text=True).stderr
    wanted = f'cdhash H"{re.search(r"^CDHash=(\w+)", details, re.M)[1]}"'.encode()
    found = [p for p in sorted((contents / "Library/LaunchServices").glob("*")) if p.name in info.get("SMPrivilegedExecutables", {})]
    if not found:
        raise SystemExit("the app has no helper of this kind")
    args.folder.mkdir()
    (args.folder / "bin").mkdir()
    for path in [*libraries, *args.add]:
        shutil.copy(path, args.folder / "bin")
    ready = 0
    for source in found:
        name = source.name
        if not re.fullmatch(r"[\w.-]+", name) or "arm64" not in check.tool("lipo", "-archs", source).split():
            print(f"left  {name}: no code for arm64")
            continue
        helper, tools = args.folder / name, f"/Library/PrivilegedHelperTools/{name}"
        job = section(source, "__launchd_plist")
        if job is None:
            print(f"left  {name}: it does not say how to start it")
            continue
        data, changed, others = ask_for(source.read_bytes(), info["CFBundleIdentifier"], wanted)
        helper.write_bytes(data)
        helper.chmod(0o755)
        adapt.run("codesign", "--remove-signature", helper)
        program = adapt.Program(helper.read_bytes())
        for command, library in list(program.libraries()):
            file = library.rsplit("/", 1)[1]
            if library.startswith("@") and (args.folder / "bin" / file).exists():
                program.set_library(command, f"@loader_path/{name}.bin/{file}")
        program.save(helper)
        adapt.run("codesign", "-f", "-s", "-", "-i", name, helper)
        job.pop("Program", None)
        job.update(Label=name, ProgramArguments=[tools, *job.get("ProgramArguments", [tools])[1:]])
        old = job.get("EnvironmentVariables", {})
        job["EnvironmentVariables"] = {**old, "PATH": f"{tools}.bin:" + old.get("PATH", "/usr/bin:/bin:/usr/sbin:/sbin")}
        (args.folder / f"{name}.plist").write_bytes(plistlib.dumps(job))
        ready += 1
        print(f"ready {name}: {changed} questions about the caller now ask for this copy")
        for text in others:
            print(f"look  {name}: it can still ask for its maker, and then it refuses this copy: {text[:90]}")
    if not ready:
        shutil.rmtree(args.folder)
        raise SystemExit("no helper is ready")
    script = args.folder / "install.sh"
    script.write_text(INSTALL)
    script.chmod(0o755)
    print(f"Copy {args.folder} and {args.app.name} to the kit. Run there: sudo ./install.sh")


if __name__ == "__main__":
    sys.exit(main())
