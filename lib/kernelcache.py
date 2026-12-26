"""Link our kernel with the drivers of the downloaded macOS, on this Mac."""
import pathlib
import plistlib
import shutil
import subprocess
import sys

import gpupatch

VERSION = "System/Library/CoreServices/SystemVersion.plist"
KEXTS = "System/Library/Extensions"
NEEDED = """AppleVirtualGraphics AppleParavirtGPUIOGPUFamily AppleParavirtIOSurface AppleVirtualPlatform
    AppleVirtIO AppleVirtIOStorage AppleVPBootPolicy AppleVPCredentialManager AppleVPKeyStore
    ApplePVPanic Sandbox apfs""".split()


def link(kernel, optional, root, work, out):
    """kernel: our kernel; optional: more bundle identifiers; root: the mounted system; work: an empty folder"""
    missing = [k for k in NEEDED if not (root / KEXTS / f"{k}.kext").is_dir()]
    if missing:
        sys.exit("this macOS has no drivers for a virtual Mac: " + ", ".join(missing))
    with open(root / VERSION, "rb") as f:
        v = plistlib.load(f)
    # kmutil only takes a kernel from a Kernel Debug Kit that matches the system, so make one.
    kdk = work / f"Library/Developer/KDKs/KDK_{v['ProductVersion']}_{v['ProductBuildVersion']}.kdk"
    kernels = kdk / "System/Library/Kernels"
    for d in (kernels, work / "out", work / "Library/KernelCollections",
              work / "System/Library/KernelCollections", work / "private/var/db"):
        d.mkdir(parents=True)
    for r in (work, kdk):
        (r / VERSION).parent.mkdir(parents=True)
        (r / VERSION).write_bytes((root / VERSION).read_bytes())
        (r / KEXTS).symlink_to(root / KEXTS)
    # kmutil crashes when the path of the kernel has characters that are not ASCII.
    kernel = pathlib.Path(shutil.copyfile(kernel, kernels / "kernel"))
    for n in ("kernel.release", "kernel.release.vmapple"):
        (kernels / n).symlink_to(kernel)
    cmd = ["kmutil", "create", "-V", "release", "--arch", "arm64e", "--new", "boot", "--kernel", kernel,
           "--volume-root", work, "--repository", root / KEXTS, "--boot-path", "/out/kernelcache",
           "--no-variant-extension", "--no-authorization", "--no-authentication", "--img4-encode",
           "--explicit-only"]
    for i in optional:
        cmd += ["--optional-identifier", i]
    for k in NEEDED:
        cmd += ["--bundle-path", root / KEXTS / f"{k}.kext"]
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if p.returncode:
        reason = (p.stdout + p.stderr).strip()[-3000:] or f"kmutil stopped with status {p.returncode}"
        sys.exit("cannot link the kernel:\n" + reason)
    gpupatch.apply(work / "out/kernelcache")
    shutil.copyfile(work / "out/kernelcache", out)
