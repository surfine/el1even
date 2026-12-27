# 各语言的编译设置

[English](builds.md) | 简体中文

每次编译完，都对结果运行 `check.py`。只有它能证明这些设置传到了每个文件。

## C、C++、Objective-C

```bash
xcrun clang -target arm64-apple-macos11.0 -mcpu=apple-a12 -O2 -Werror=unguarded-availability-new ...
```

用了 `-mcpu=apple-a12` 之后，编译器不再定义 `__ARM_FEATURE_DOTPROD`、`__ARM_FEATURE_SHA3`、`__ARM_FEATURE_SHA512`、`__ARM_FEATURE_FP16_FML` 和 `__ARM_FEATURE_BTI`。检查这些宏的代码会走旧路径。只检查 `__APPLE__` 和 `__aarch64__`，然后直接使用指令的代码，需要手动改。汇编文件也要搜：`-mcpu` 不会让它们换一条路径。

CMake（用一个空的编译文件夹）：

```bash
cmake -B build -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0 \
  -DCMAKE_C_FLAGS=-mcpu=apple-a12 -DCMAKE_CXX_FLAGS=-mcpu=apple-a12
```

configure 和 make：

```bash
export MACOSX_DEPLOYMENT_TARGET=11.0 CFLAGS="-O2 -mcpu=apple-a12" CXXFLAGS="-O2 -mcpu=apple-a12"
./configure
```

Homebrew 的库是按你这台 Mac 的 macOS 和处理器编译的。要从源代码重新编译。

C++20 ranges、`std::filesystem` 和 `std::atomic::wait` 在 macOS 11 上能用。用于浮点数的 `std::to_chars` 和 `std::format` 需要 macOS 13.3，编译器也会这么说。

如果程序在运行时选择代码路径，它常常会问 `hw.optional.arm.FEAT_...`。这些名字在 macOS 11 上没有。程序必须把“没有这一项”视为“不支持”。macOS 11 有旧名字：`hw.optional.armv8_2_sha3` 和 `hw.optional.armv8_2_sha512` 在 DTK 上是 0，`hw.optional.armv8_1_atomics` 和 `hw.optional.neon_fp16` 是 1。

## 不用工程的 Swift

```bash
swiftc -O -target arm64-apple-macos11.0 -target-cpu apple-a12 -Xcc -mcpu=apple-a12 \
  -Xlinker -rpath -Xlinker @executable_path/../Frameworks Sources/*.swift -o Some
```

如果一个文件里有 `@main`，加上 `-parse-as-library`。对小型 App 来说，这也是绕开 Xcode 的办法：手动建 `.app` 文件夹，里面放 `Info.plist`、`MacOS`、`Resources` 和 `Frameworks`。

## Swift 包

用 Xcode 27 时，`Package.swift` 里写 `.macOS(.v11)` 不够。结果仍然面向 12.0。`--triple arm64-apple-macosx11.0` 会报错停下。下面这条命令能给出 11.0 的程序。链接器会警告包里的 C 文件是按 12.0 编译的。那只是它们的标签，但编译器随后不会检查 C 代码里有没有 macOS 11 缺的函数。用 `probe.c` 查这个。

```bash
swift build -c release \
  -Xswiftc -target -Xswiftc arm64-apple-macosx11.0 -Xswiftc -target-cpu -Xswiftc apple-a12 \
  -Xcc -target -Xcc arm64-apple-macosx11.0 -Xcc -mcpu=apple-a12
```

## Xcode 工程

Xcode 27 会停下，说 “the range of supported deployment target versions is 12.0 to 27.2.x”。Apple 的[表格](https://developer.apple.com/support/xcode/)写着 Xcode 26 最低支持 macOS 11。我们没有测试 Xcode 26。在那个版本里这样设置：

| 设置 | 值 |
| --- | --- |
| `MACOSX_DEPLOYMENT_TARGET` | `11.0` |
| `ARCHS` | `arm64` |
| `OTHER_CFLAGS` | `$(inherited) -mcpu=apple-a12` |
| `OTHER_SWIFT_FLAGS` | `$(inherited) -target-cpu apple-a12 -Xcc -mcpu=apple-a12` |

Xcode 加进来的包不会从你的 target 继承这些设置。要把它们写在 `xcodebuild` 的命令行上，才能传到这些包里。

## Rust

最低的 macOS 本来就是 11.0。问题在标准库，所以要重新编译它：

```bash
rustup component add rust-src
RUSTC_BOOTSTRAP=1 MACOSX_DEPLOYMENT_TARGET=11.0 RUSTFLAGS="-C target-cpu=apple-a12" CFLAGS=-mcpu=apple-a12 \
  cargo build --release -Zbuild-std --target aarch64-apple-darwin
```

`-Zbuild-std` 不是稳定选项。`RUSTC_BOOTSTRAP=1` 让稳定版 Rust 允许它，nightly 版 Rust 不需要这个。`CFLAGS` 是给编译 C 代码的 crate 用的。结果在 `target/aarch64-apple-darwin/release`。

## Go

除非 `GOARM64` 另有说明，Go 编译器只用最老的 ARM 指令，所以处理器不是问题。系统可能是。Go 1.24 是最后一个支持 macOS 11 的版本：1.25 和 1.26 需要 macOS 12，[1.27 需要 macOS 13](https://go.dev/wiki/MinimumRequirements)。Go 1.27 编的一个小程序确实在虚拟 DTK 上运行过。真机上不要指望这一点。为一次编译设置版本：

```bash
GOTOOLCHAIN=go1.24.13 CGO_ENABLED=0 go build
```

如果程序需要 cgo，还要设置 `CGO_CFLAGS="-O2 -mcpu=apple-a12"` 和 `MACOSX_DEPLOYMENT_TARGET=11.0`。

## Node.js

Node 22 的编译说明里，arm64 仍然列着 macOS 11。在把官方程序放进 App 之前，先在 DTK 上测试它。Node 18 在真机上运行过。如果某个版本以状态 132 停下，就自己编译：

```bash
CC="clang -mcpu=apple-a12" CXX="clang++ -mcpu=apple-a12" MACOSX_DEPLOYMENT_TARGET=11.0 ./configure --dest-cpu=arm64
make -j8
```

这个编译我们没有测试。
