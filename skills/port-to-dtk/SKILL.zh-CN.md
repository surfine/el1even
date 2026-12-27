# 把程序移植到 Developer Transition Kit

[English](SKILL.md) | 简体中文

给今天的 Mac 写的程序，在 DTK 上会因为两个互不相干的原因失败：

1. **处理器。** A12Z 是 ARMv8.3 芯片。面向 Mac 的编译器默认按 M1 或更新的芯片来编译。程序能启动，然后以 `illegal instruction` 停下（状态 132）。
2. **系统。** DTK 停在 macOS 11.2.3。更新的函数、框架和 Swift 库都不在里面。

这两个问题都要在源代码里修。没有源代码，就读[没有源代码的程序](references/closed-source.zh-CN.md)，不要按这里的步骤做。一个脚本会修改做好的 App 的副本，很多 App 改完就能在 macOS 11 上启动。它也接受支持 iOS 14 的 iPhone 和 iPad App，前提是 App Store 没有给它们加密。

下面命令里的 `SKILL` 指这个文件所在的文件夹。

## 1. 找出是什么让它停下

```bash
python3 SKILL/scripts/check.py Some.app --imports imports.txt
```

在一台带 Xcode 工具的现代 Mac 上运行。它读取程序，不会启动它。从做好的 App 开始，不要只从你自己那部分开始：App 里的库也算。

| 它说 | 怎么做 |
| --- | --- |
| 某个函数里有一条指令（`sdot`、`ldapur`、`eor3` ……） | 对函数所属的部分做第 2 步 |
| 是为 macOS 12 或更新版本编译的 | 第 2 步 |
| 没有 arm64 的代码 | 编译 arm64 版本。DTK 也能通过 Rosetta 运行 Intel 程序，但不支持 AVX |
| 需要 `@rpath/libswift_Concurrency.dylib` | 第 3 步 |
| 列出了它不能调用的函数 | 第 4 步 |

如果函数在使用指令之前先向系统询问处理器，这条发现没有害处。很多编解码库和加密库都这么做。先读那个函数，再下结论。

## 2. 为 A12 和 macOS 11 编译

真正要紧的是这两个设置。程序里的每一个库都需要，不只是你自己的代码。

```
-target arm64-apple-macos11.0 -mcpu=apple-a12
```

不要省掉 `-mcpu`。只写 `arm64-apple-macos11.0`，clang 会用 `apple-m1`。不要用 `-march=native`。然后到 [各语言的编译设置](references/builds.zh-CN.md) 里读你那种语言的部分。两个坑很常见：

- **Xcode 27 拒绝 11.0。** 它的范围从 12.0 开始。`swift build` 不拒绝，它会一声不吭地按 12.0 编译。直接把 target 交给编译器，或者用 Xcode 26。
- **Rust 的标准库是按 M1 编译的。** `-C target-cpu=apple-a12` 只改你自己的代码。程序打印完第一行，到第一个线程就停。标准库也要重新编译。

## 3. 把 Swift 运行库放进 App

macOS 11 没有 `libswift_Concurrency.dylib`。没有它，用了 `async` 的程序会在第一个 `Task` 处崩溃（段错误）。从 Xcode 里复制 Apple 为旧系统准备的版本：

```bash
TOOLCHAIN="$(xcode-select -p)/Toolchains/XcodeDefault.xctoolchain"
mkdir -p Some.app/Contents/Frameworks
cp "$TOOLCHAIN/usr/lib/swift-5.5/macosx/libswift_Concurrency.dylib" Some.app/Contents/Frameworks/
```

链接程序时加上 `-Xlinker -rpath -Xlinker @executable_path/../Frameworks`。不要复制 `libswiftCore.dylib`：macOS 有自己的。先给库签名，再给 App 签名。

## 4. 替换 macOS 11 没有的东西

用 `-Werror=unguarded-availability-new` 编译（C、Objective-C）。Swift 自己会把同样的东西报成错误。然后按这个顺序处理每一处：

1. 把新函数放进 `if #available(macOS 12, *)` 后面，给旧系统另一种做法。
2. 没有别的做法，就关掉这一个功能，并在 App 里说明。其余部分保留。
3. 如果整个框架都是新的，就弱链接它：`-Xlinker -weak_framework -Xlinker ScreenCaptureKit`。把所有提到它的类型的代码放在同一个文件里，放在 `@available` 后面。

我们知道的替换见 [macOS 11 上用这些代替](references/replacements.zh-CN.md)。把 `Info.plist` 里的 `LSMinimumSystemVersion` 设成 11.0。如果更高，访达不会打开这个 App。

如果用到网页视图或 Electron，读[网页视图和 Electron](references/web.zh-CN.md)。网页通常比 App 更费事。

## 5. 在 DTK 上试

把 `probe.c` 编译一次，和程序、`imports.txt` 一起带过去：

```bash
xcrun clang -target arm64-apple-macos11.0 -mcpu=apple-a12 -o probe SKILL/scripts/probe.c
```

没有 DTK 的话，[EL1EVEN](https://github.com/surfine/el1even) 能做一台虚拟的，A12Z 会报非法指令的地方，它也会报。它的网络通过 `10.0.2.2` 连到你的 Mac。在你的 Mac 上：

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

在虚拟 DTK 上：

```bash
curl -O http://10.0.2.2:8000/Some.zip
```

这个服务器会把它文件夹里的每个文件交给你 Mac 上的任何程序。要在一个没有其他文件的文件夹里启动它。

装了 11.2.3 的虚拟 DTK 也能用脚本完成这些。先趁 DTK 关机时打开一次远程登录：

```bash
bigsur update dtk --ssh
bigsur start dtk --no-graphics
tar cf - probe imports.txt | bigsur exec --wait 90 -i dtk tar xf -
bigsur exec dtk ./probe imports.txt
```

然后在 DTK 上：

1. 运行 `./probe imports.txt`。带 `strong` 的行表示一个不存在的函数。回到第 4 步。带 `moved` 的行，只要你为 macOS 11 编译程序，就没有害处。
2. 在“终端”里启动程序：`Some.app/Contents/MacOS/Some; echo $?`
3. 每个功能都用一次。程序只有走到坏指令那里才会停。

在虚拟 DTK 上，你不用手动把崩溃报告拷出来。把它关机，在你的 Mac 上运行 `bigsur report --dtk --print`。

| 状态 | 含义 |
| --- | --- |
| 132 | 非法指令。崩溃报告会写出是哪个库。对那个库做第 2 步 |
| 134 | 程序自己停了下来。`unrecognized selector` 表示一个比系统新的 Objective-C 方法。第 4 步 |
| 139 | 常常是空指针：缺了 Swift 运行库（第 3 步），或者弱链接的函数用之前没有检查它在不在（第 4 步） |

`check.py` 看不到缺失的 Objective-C 方法，也看不到程序运行期间生成的代码。只有第 5 步能找到这些。

## 6. 写清楚你测试了什么

写下是哪台机器、哪个 macOS、哪些功能。虚拟 DTK 不能证明这些：

- 对没有对齐的数据做原子操作。它们在虚拟 DTK 上能用，在 A12Z 上会失败
- 速度、发热和内存。真机有 16 GB 内存和四个性能核
- 权限弹窗，以及 Gatekeeper 面对来自互联网的 App

把移植放在单独的构建里。不要为它降低主产品的语言级别或库版本。

## 这些内容从哪来

- 2026 年 7 月，在一台装了 macOS 11.2.3 的真机上：一个 AppKit 菜单栏 App，以及一个以网页视图为主体的 App。第 3 步、第 4 步、`replacements.md` 和 `web.md` 大多来自它们。
- 2026 年 12 月，在装了 11.0 beta 1 和 11.2.3 的虚拟 DTK 上：第 2 步、第 3 步和第 5 步里的失败和修法，用的是 C、C++、Swift、Rust 和 Go 的小测试程序。工具：Xcode 27.2、Rust 1.100、Go 1.27。
