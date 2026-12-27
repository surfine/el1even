# Licenses

English | [简体中文](README.zh-CN.md)

The scripts and programs in this repository are under the MIT license in [LICENSE](../LICENSE),
except these: the files in `patches/` are under the license of the program that they change, and
the headers in `support/kernel-sdk` are Apple's, under [Apache 2.0](libdispatch-Apache-2.0.txt).
A release also holds the programs below. Each keeps its own license.

| Part | Files | License | Source |
| --- | --- | --- | --- |
| QEMU, changed | `bin/qemu-system-aarch64` | [GPL 2.0](qemu-GPL-2.0.txt); some files are under the other licenses named in them | [steelbrain/qemu-reims-vgpu](https://github.com/steelbrain/qemu-reims-vgpu) with `patches/qemu.patch`. Each release has the complete source as `qemu-el1even-source.tar.xz` |
| unfs3, the server for the shared folder, changed | `bin/bigsur-share` | [BSD 3-Clause](unfs3-BSD-3-Clause.txt) | [unfs3/unfs3](https://github.com/unfs3/unfs3), tag `unfs3-0.9.23`, with `patches/unfs3.patch` |
| XNU, Apple's kernel, changed | `share/kernel` | [APSL 2.0](xnu-APSL-2.0.txt) | [apple-oss-distributions/xnu](https://github.com/apple-oss-distributions/xnu), tag `xnu-7195.141.2`, with `patches/xnu.patch` and `patches/xnu-dtk.patch` |
| libdispatch, part of the kernel | `share/kernel` | [Apache 2.0](libdispatch-Apache-2.0.txt) | [apple-oss-distributions/libdispatch](https://github.com/apple-oss-distributions/libdispatch), tag `libdispatch-1271.120.2` |
| Ambrosia, the firmware | `share/ambrosia.bin` | [GPL 2.0 or later](GPL-2.0-or-later.txt) or LGPL 3.0 or later, as [its notice](ambrosia.txt) says, with [these parts](ambrosia-third-party.md) | [steelbrain/ambrosia](https://github.com/steelbrain/ambrosia), release 0.1.4 |
| Ambrosia, part of the program for `--vz` | `bin/bigsur-vz-image` | the same | the same, tag `v0.1.5`, with `src/vz/image` |
| Rust standard library, part of the program for `--vz` | `bin/bigsur-vz-image` | [MIT](rust-MIT.txt), or Apache 2.0 | [rust-lang/rust](https://github.com/rust-lang/rust), release 1.99.1 |
| GLib | `dylib/libglib-2.0.0.dylib` | [LGPL 2.1 or later](LGPL-2.1-or-later.txt) | [gnome.org](https://download.gnome.org/sources/glib/) |
| gettext runtime | `dylib/libintl.8.dylib` | [LGPL 2.1 or later](LGPL-2.1-or-later.txt) | [gnu.org](https://ftp.gnu.org/gnu/gettext/) |
| Nettle | `dylib/libnettle.9.dylib`, `dylib/libhogweed.7.dylib` | [LGPL 3.0 or later](LGPL-3.0-or-later.txt), which adds to the [GPL 3.0](GPL-3.0-or-later.txt) | [gnu.org](https://ftp.gnu.org/gnu/nettle/) |
| GMP | `dylib/libgmp.10.dylib` | [LGPL 3.0 or later](LGPL-3.0-or-later.txt) | [gmplib.org](https://gmplib.org/) |
| pixman | `dylib/libpixman-1.0.dylib` | [MIT](pixman-MIT.txt) | [pixman.org](https://www.pixman.org/) |
| libslirp | `dylib/libslirp.0.dylib` | [BSD 3-Clause](libslirp-BSD-3-Clause.txt) | [freedesktop.org](https://gitlab.freedesktop.org/slirp/libslirp) |
| PCRE2 | `dylib/libpcre2-8.0.dylib` | [BSD 3-Clause](pcre2-BSD-3-Clause.md) | [PCRE2Project/pcre2](https://github.com/PCRE2Project/pcre2) |
| libfdt | `dylib/libfdt.1.dylib` | [GPL 2.0 or later](GPL-2.0-or-later.txt), or BSD 2-Clause | [kernel.org](https://git.kernel.org/pub/scm/utils/dtc/dtc.git) |

The libraries are Homebrew's builds without changes to their code. `build.sh` only changes the
paths by which they find each other. You can put your own build of a library in `dylib/`.

macOS itself is not part of this project or its releases. `bigsur create` gets it from Apple, or
from the restore file that you give it.
