# 许可

[English](README.md) | 简体中文

这是方便阅读的译文。以英文版和各许可的原文为准。

这个仓库里的脚本和程序使用 [LICENSE](../LICENSE) 里的 MIT 许可，下面这些除外：`patches/` 里的文件使用它们所修改的程序的许可，`support/kernel-sdk` 里的头文件是 Apple 的，使用 [Apache 2.0](libdispatch-Apache-2.0.txt)。发行版里还包含下面的程序。每个程序保留自己的许可。

| 部分 | 文件 | 许可 | 来源 |
| --- | --- | --- | --- |
| QEMU，有改动 | `bin/qemu-system-aarch64` | [GPL 2.0](qemu-GPL-2.0.txt)；部分文件使用其中写明的其他许可 | [steelbrain/qemu-reims-vgpu](https://github.com/steelbrain/qemu-reims-vgpu)，加上 `patches/qemu.patch`。每个发行版都以 `qemu-el1even-source.tar.xz` 提供完整源代码 |
| unfs3，共享文件夹的服务程序，有改动 | `bin/bigsur-share` | [BSD 3-Clause](unfs3-BSD-3-Clause.txt) | [unfs3/unfs3](https://github.com/unfs3/unfs3)，标签 `unfs3-0.9.23`，加上 `patches/unfs3.patch` |
| XNU，Apple 的内核，有改动 | `share/kernel` | [APSL 2.0](xnu-APSL-2.0.txt) | [apple-oss-distributions/xnu](https://github.com/apple-oss-distributions/xnu)，标签 `xnu-7195.141.2`，加上 `patches/xnu.patch` 和 `patches/xnu-dtk.patch` |
| libdispatch，内核的一部分 | `share/kernel` | [Apache 2.0](libdispatch-Apache-2.0.txt) | [apple-oss-distributions/libdispatch](https://github.com/apple-oss-distributions/libdispatch)，标签 `libdispatch-1271.120.2` |
| Ambrosia，固件 | `share/ambrosia.bin` | [GPL 2.0 或更高版本](GPL-2.0-or-later.txt) 或 LGPL 3.0 或更高版本，以[它的声明](ambrosia.txt)为准，另有[这些部分](ambrosia-third-party.md) | [steelbrain/ambrosia](https://github.com/steelbrain/ambrosia)，0.1.4 版 |
| Ambrosia，`--vz` 程序的一部分 | `bin/bigsur-vz-image` | 同上 | 同上，标签 `v0.1.5`，加上 `src/vz/image` |
| Rust 标准库，`--vz` 程序的一部分 | `bin/bigsur-vz-image` | [MIT](rust-MIT.txt)，或 Apache 2.0 | [rust-lang/rust](https://github.com/rust-lang/rust)，1.99.1 版 |
| GLib | `dylib/libglib-2.0.0.dylib` | [LGPL 2.1 或更高版本](LGPL-2.1-or-later.txt) | [gnome.org](https://download.gnome.org/sources/glib/) |
| gettext runtime | `dylib/libintl.8.dylib` | [LGPL 2.1 或更高版本](LGPL-2.1-or-later.txt) | [gnu.org](https://ftp.gnu.org/gnu/gettext/) |
| Nettle | `dylib/libnettle.9.dylib`, `dylib/libhogweed.7.dylib` | [LGPL 3.0 或更高版本](LGPL-3.0-or-later.txt)，它是对 [GPL 3.0](GPL-3.0-or-later.txt) 的补充 | [gnu.org](https://ftp.gnu.org/gnu/nettle/) |
| GMP | `dylib/libgmp.10.dylib` | [LGPL 3.0 或更高版本](LGPL-3.0-or-later.txt) | [gmplib.org](https://gmplib.org/) |
| pixman | `dylib/libpixman-1.0.dylib` | [MIT](pixman-MIT.txt) | [pixman.org](https://www.pixman.org/) |
| libslirp | `dylib/libslirp.0.dylib` | [BSD 3-Clause](libslirp-BSD-3-Clause.txt) | [freedesktop.org](https://gitlab.freedesktop.org/slirp/libslirp) |
| PCRE2 | `dylib/libpcre2-8.0.dylib` | [BSD 3-Clause](pcre2-BSD-3-Clause.md) | [PCRE2Project/pcre2](https://github.com/PCRE2Project/pcre2) |
| libfdt | `dylib/libfdt.1.dylib` | [GPL 2.0 或更高版本](GPL-2.0-or-later.txt)，或 BSD 2-Clause | [kernel.org](https://git.kernel.org/pub/scm/utils/dtc/dtc.git) |

这些库是 Homebrew 编译的版本，代码没有改动。`build.sh` 只改了它们互相查找的路径。你可以把自己编译的库放进 `dylib/`。

macOS 本身不属于这个项目，也不在发行版里。`bigsur create` 从 Apple 获取它，或者从你给的恢复文件里取。
