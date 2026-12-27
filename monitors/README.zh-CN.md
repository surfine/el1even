[返回 EL1EVEN](../README.zh-CN.md)

[English](README.md) | 简体中文

# Big Sur 上的处理器监控工具

mactop、macmon、pumas 和 asitop 能显示 Apple 芯片在做什么、用了多少电。它们现在的版本要求的 macOS 比 Developer Transition Kit 上的新。这些补丁让它们在 macOS 11 上运行。

它们只在虚拟 DTK 上运行过，那里没有功耗传感器。mactop 在那里把功耗和 GPU 都显示为零。pumas 和 asitop 的功耗数字对照过一份真机的报告。这些程序本身还没有在真机上运行过。

| 程序 | 在 macOS 11 上卡在哪里 |
| --- | --- |
| [mactop](https://github.com/metaspartan/mactop) | 启动时就崩溃，而且按 A12Z 不用的名字找频率。在没有功耗报告的机器上还会退出 |
| [macmon](https://github.com/vladkens/macmon) | 找不到处理器核心，也找不到频率 |
| [pumas](https://github.com/graelo/pumas) | 读不了旧版 `powermetrics` 的报告 |
| [asitop](https://github.com/tlkh/asitop) | 同上，而且它传的一个选项，旧版 `powermetrics` 理解得不一样 |

## 编译

你需要一台装了 Xcode、Go 和 Rust 的 Mac。每个补丁的第一行写着它对应的 commit。

```bash
git clone https://github.com/vladkens/macmon && cd macmon
git checkout "$(head -1 ../macmon.patch | awk '{print $3}')"
tail -n +2 ../macmon.patch | git apply
```

macmon 和 pumas 用 Rust：

```bash
rustup component add rust-src
MACOSX_DEPLOYMENT_TARGET=11.0 RUSTC_BOOTSTRAP=1 RUSTFLAGS="-C target-cpu=apple-a12" CFLAGS=-mcpu=apple-a12 \
  cargo build --release -Zbuild-std --target aarch64-apple-darwin
```

mactop 用 Go：

```bash
CGO_CFLAGS="-O2 -mcpu=apple-a12 -mmacosx-version-min=11.0" CGO_LDFLAGS="-mmacosx-version-min=11.0" go build -o mactop .
```

Go 自己已经不支持 macOS 11，所以 mactop 可能遇到其他几个没有的问题。

asitop 是 Python 程序，不用编译。在 DTK 上用 `pip3 install .` 安装。

## 使用

`macmon` 和 `mactop` 直接运行。`pumas run` 和 `asitop` 需要 `sudo`。先试 `macmon debug`：一台 DTK 有四个能效核和四个性能核（`4E + 4P`）。

这四个程序都使用 MIT 许可，这些补丁也是。

## 其他读取 powermetrics 的程序

很多监控工具会启动 Apple 的 `powermetrics`，读它的报告。macOS 11 的报告里功耗数字叫别的名字，而且给的是能量，不是功率。这个文件夹里的脚本 [`powermetrics`](powermetrics) 会启动 Apple 的程序，补上后来系统用的名字。它适用于 `plist` 格式的报告。

把这个文件夹放到监控工具 `PATH` 的最前面：

```bash
sudo env PATH="$PWD:$PATH" some-monitor
```

如果程序用完整路径 `/usr/bin/powermetrics` 启动它，这招不管用，而且 macOS 11 没测出来的数字它也补不了。

如果 App 没有源代码，由 root 辅助程序读报告，就把这个脚本交给辅助程序：

```bash
python3 ../skills/port-to-dtk/scripts/helper.py Some-kit.app some-helper --add powermetrics
```

[没有源代码的程序](../skills/port-to-dtk/references/closed-source.zh-CN.md)讲了剩下的。我们用 Mx Power Gadget 和自拟的数字检查过。虚拟 DTK 也不会列出图形芯片，向它要图形芯片的 App 可能在那里崩溃。
