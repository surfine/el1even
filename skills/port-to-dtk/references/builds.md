# Build settings by language

English | [简体中文](builds.zh-CN.md)

After each build, run `check.py` on the result. It is the only proof that the settings reached every file.

## C, C++, Objective-C

```bash
xcrun clang -target arm64-apple-macos11.0 -mcpu=apple-a12 -O2 -Werror=unguarded-availability-new ...
```

With `-mcpu=apple-a12`, the compiler no longer sets `__ARM_FEATURE_DOTPROD`, `__ARM_FEATURE_SHA3`,
`__ARM_FEATURE_SHA512`, `__ARM_FEATURE_FP16_FML` and `__ARM_FEATURE_BTI`. Code that tests these takes its older path.
Code that tests only `__APPLE__` and `__aarch64__`, and then uses the instruction, needs a change by hand.
Search assembly files too: `-mcpu` does not choose another path in them.

CMake (use an empty build folder):

```bash
cmake -B build -DCMAKE_OSX_ARCHITECTURES=arm64 -DCMAKE_OSX_DEPLOYMENT_TARGET=11.0 \
  -DCMAKE_C_FLAGS=-mcpu=apple-a12 -DCMAKE_CXX_FLAGS=-mcpu=apple-a12
```

configure and make:

```bash
export MACOSX_DEPLOYMENT_TARGET=11.0 CFLAGS="-O2 -mcpu=apple-a12" CXXFLAGS="-O2 -mcpu=apple-a12"
./configure
```

Libraries from Homebrew are built for the macOS and the processor of your Mac. Build them again from source.

C++20 ranges, `std::filesystem` and `std::atomic::wait` work on macOS 11. `std::to_chars` and `std::format` for
floating-point numbers need macOS 13.3, and the compiler says so.

If a program chooses its code while it runs, it often asks for `hw.optional.arm.FEAT_...`. Those names are not on macOS 11.
The program must treat "not there" as "no". macOS 11 has the older names: `hw.optional.armv8_2_sha3` and
`hw.optional.armv8_2_sha512` are 0 on the kit, and `hw.optional.armv8_1_atomics` and `hw.optional.neon_fp16` are 1.

## Swift without a project

```bash
swiftc -O -target arm64-apple-macos11.0 -target-cpu apple-a12 -Xcc -mcpu=apple-a12 \
  -Xlinker -rpath -Xlinker @executable_path/../Frameworks Sources/*.swift -o Some
```

Add `-parse-as-library` if one file has `@main`. This also works as a way around Xcode for a small app: make the
`.app` folder by hand, with `Info.plist`, `MacOS`, `Resources` and `Frameworks`.

## Swift packages

`.macOS(.v11)` in `Package.swift` is not enough with Xcode 27. The result is for 12.0. `--triple arm64-apple-macosx11.0` stops
with an error. The next command gives an 11.0 program. The linker warns that C files in the package were built for 12.0. That is only their
label, but the compiler then does not check the C code for functions that macOS 11 lacks. Use `probe.c` for that.

```bash
swift build -c release \
  -Xswiftc -target -Xswiftc arm64-apple-macosx11.0 -Xswiftc -target-cpu -Xswiftc apple-a12 \
  -Xcc -target -Xcc arm64-apple-macosx11.0 -Xcc -mcpu=apple-a12
```

## Xcode projects

Xcode 27 stops with "the range of supported deployment target versions is 12.0 to 27.2.x". Apple's
[table](https://developer.apple.com/support/xcode/) gives macOS 11 as the lowest for Xcode 26. We did not test Xcode 26.
In that version, set:

| Setting | Value |
| --- | --- |
| `MACOSX_DEPLOYMENT_TARGET` | `11.0` |
| `ARCHS` | `arm64` |
| `OTHER_CFLAGS` | `$(inherited) -mcpu=apple-a12` |
| `OTHER_SWIFT_FLAGS` | `$(inherited) -target-cpu apple-a12 -Xcc -mcpu=apple-a12` |

Packages that Xcode adds do not take these from your target. Put the settings on the command line of `xcodebuild` to reach them.

## Rust

The lowest macOS is 11.0 already. The standard library is the problem, so build it again:

```bash
rustup component add rust-src
RUSTC_BOOTSTRAP=1 MACOSX_DEPLOYMENT_TARGET=11.0 RUSTFLAGS="-C target-cpu=apple-a12" CFLAGS=-mcpu=apple-a12 \
  cargo build --release -Zbuild-std --target aarch64-apple-darwin
```

`-Zbuild-std` is not a stable option. `RUSTC_BOOTSTRAP=1` allows it in a stable Rust, and nightly Rust does not need that.
`CFLAGS` is for crates that compile C code. The result is in `target/aarch64-apple-darwin/release`.

## Go

Go's compiler uses only the oldest ARM instructions unless `GOARM64` says more, so the processor is not a problem. The system can be.
Go 1.24 is the last version for macOS 11: 1.25 and 1.26 need macOS 12, and
[1.27 needs macOS 13](https://go.dev/wiki/MinimumRequirements). A small program from Go 1.27 did run on the virtual kit. Do not count on
that for a real one. Set the version for one build:

```bash
GOTOOLCHAIN=go1.24.13 CGO_ENABLED=0 go build
```

If the program needs cgo, also set `CGO_CFLAGS="-O2 -mcpu=apple-a12"` and `MACOSX_DEPLOYMENT_TARGET=11.0`.

## Node.js

Node 22 still lists macOS 11 for arm64 in its build instructions. Test the official program on the kit before you put it in an app.
Node 18 ran on a real kit. If a version stops with status 132, build it yourself:

```bash
CC="clang -mcpu=apple-a12" CXX="clang++ -mcpu=apple-a12" MACOSX_DEPLOYMENT_TARGET=11.0 ./configure --dest-cpu=arm64
make -j8
```

We did not test this build.
