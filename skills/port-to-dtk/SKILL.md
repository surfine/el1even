---
name: port-to-dtk
description: Port a modern Mac program to Apple's Developer Transition Kit (Mac mini with A12Z, ADP3,2) and macOS 11 Big Sur. Use when a program stops with "illegal instruction" (SIGILL) on a DTK, when something must be compiled for apple-a12, or when an app must run on macOS 11 again, with source code (Swift, C, C++, Rust, Go, Electron, web views) or without it (a finished .app, or an unencrypted .ipa for iOS 14).
---

# Port a program to the Developer Transition Kit

English | [简体中文](SKILL.zh-CN.md)

A program for today's Macs fails on the kit for two separate reasons:

1. **The processor.** The A12Z is an ARMv8.3 chip. Compilers for the Mac assume an M1 or later. The
   program starts, then stops with `illegal instruction` (status 132).
2. **The system.** The kit stops at macOS 11.2.3. Newer functions, frameworks and Swift libraries are not there.

Fix both in the source code. If you do not have it, read [references/closed-source.md](references/closed-source.md)
instead of the steps here. A script changes a copy of the finished app, and many apps then start on macOS 11.
It also takes apps for iPhone and iPad that support iOS 14, if the App Store has not encrypted them.

The folder of this file is `SKILL` in the commands below.

## 1. Find out what stops it

```bash
python3 SKILL/scripts/check.py Some.app --imports imports.txt
```

Run it on a modern Mac with Xcode's tools. It reads the program and does not start it. Start with the
finished app, not with your own part of it: libraries inside the app count too.

| It says | Do this |
| --- | --- |
| an instruction in a function (`sdot`, `ldapur`, `eor3` ...) | Step 2 for the part that the function belongs to |
| built for macOS 12 or later | Step 2 |
| no code for arm64 | Build for arm64. The kit can also run Intel programs through Rosetta, but without AVX |
| needs `@rpath/libswift_Concurrency.dylib` | Step 3 |
| functions that it must not call | Step 4 |

If a function asks the system about the processor before it uses the instruction, the finding is harmless.
Many codecs and crypto libraries do this. Read the function before you decide.

## 2. Build for the A12 and macOS 11

These are the two settings that matter. Every library in the program needs them, not only your code.

```
-target arm64-apple-macos11.0 -mcpu=apple-a12
```

Do not leave out `-mcpu`. For `arm64-apple-macos11.0`, clang takes `apple-m1`. Do not use `-march=native`.
Then read the part for your language in [references/builds.md](references/builds.md). Two traps are common:

- **Xcode 27 refuses 11.0.** Its range starts at 12.0. `swift build` does not refuse. It builds for 12.0 without a word.
  Give the target to the compiler directly, or use Xcode 26.
- **Rust's standard library is compiled for the M1.** `-C target-cpu=apple-a12` changes only your code.
  The program prints its first line and stops at the first thread. Build the standard library too.

## 3. Put the Swift runtime in the app

macOS 11 has no `libswift_Concurrency.dylib`. Without it, a program that uses `async` crashes at the first
`Task` (segmentation fault). Copy Apple's version for older systems out of Xcode:

```bash
TOOLCHAIN="$(xcode-select -p)/Toolchains/XcodeDefault.xctoolchain"
mkdir -p Some.app/Contents/Frameworks
cp "$TOOLCHAIN/usr/lib/swift-5.5/macosx/libswift_Concurrency.dylib" Some.app/Contents/Frameworks/
```

Link the program with `-Xlinker -rpath -Xlinker @executable_path/../Frameworks`. Do not copy
`libswiftCore.dylib`: macOS has its own. Sign the library first, and the app after it.

## 4. Replace what macOS 11 does not have

Compile with `-Werror=unguarded-availability-new` (C, Objective-C). Swift reports the same as errors by itself.
Then handle each place in this order:

1. Put the new function behind `if #available(macOS 12, *)` and give older systems another way.
2. If there is no other way, turn off that one feature and say so in the app. Keep the rest.
3. If a whole framework is newer, link it weakly: `-Xlinker -weak_framework -Xlinker ScreenCaptureKit`.
   Keep all code that names its types in one file, behind `@available`.

[references/replacements.md](references/replacements.md) lists replacements that we know.
Set `LSMinimumSystemVersion` in `Info.plist` to 11.0. If it is higher, Finder refuses to open the app.

For a web view or Electron, read [references/web.md](references/web.md). The web page is usually more work than the app.

## 5. Try it on a kit

Compile `probe.c` once, and take it with the program and `imports.txt`:

```bash
xcrun clang -target arm64-apple-macos11.0 -mcpu=apple-a12 -o probe SKILL/scripts/probe.c
```

If you have no kit, [EL1EVEN](https://github.com/surfine/el1even) makes a virtual one that gives programs an
illegal instruction where the A12Z would. Its network reaches your Mac at `10.0.2.2`. On your Mac:

```bash
python3 -m http.server 8000 --bind 127.0.0.1
```

On the virtual kit:

```bash
curl -O http://10.0.2.2:8000/Some.zip
```

This server gives every file in its folder to any program on your Mac. Start it in a folder with nothing else in it.

A virtual kit with 11.2.3 can also do this from a script. Turn on Remote Login once, while the kit is off:

```bash
bigsur update dtk --ssh
bigsur start dtk --no-graphics
tar cf - probe imports.txt | bigsur exec --wait 90 -i dtk tar xf -
bigsur exec dtk ./probe imports.txt
```

Then, on the kit:

1. Run `./probe imports.txt`. A line with `strong` is a function that is not there. Go back to step 4.
   A line with `moved` is harmless if you compile the program for macOS 11.
2. Start the program from Terminal: `Some.app/Contents/MacOS/Some; echo $?`
3. Use every feature once. A program stops only when it reaches the bad instruction.

On the virtual kit, you do not have to copy the crash reports out by hand. Shut it down, and run `bigsur report --dtk --print`
on your Mac.

| Status | Meaning |
| --- | --- |
| 132 | Illegal instruction. The crash report names the library. Step 2 for that library |
| 134 | The program stopped itself. `unrecognized selector` is an Objective-C method that is newer than the system. Step 4 |
| 139 | Often a null pointer: a missing Swift runtime (step 3), or a weak function that nobody tested (step 4) |

`check.py` cannot see Objective-C methods that are missing, or code that the program makes while it runs.
Only step 5 finds those.

## 6. Say what you tested

Write down which machine, which macOS, and which features. A virtual kit is not proof for these:

- atomic operations on data that is not aligned. They work there and fail on an A12Z
- speed, heat and memory. A real kit has 16 GB of memory and four fast cores
- permission windows, and Gatekeeper with an app from the internet

Keep the port in a separate build. Do not lower the language level or the libraries of the main product for it.

## Where this comes from

- On a real kit with macOS 11.2.3, July 2026: an AppKit menu bar app and an app around a web view. Steps 3
  and 4, `replacements.md` and `web.md` come mostly from these.
- On virtual kits with 11.0 beta 1 and 11.2.3, December 2026: the failures and the fixes in steps 2, 3 and 5,
  with small test programs in C, C++, Swift, Rust and Go. Tools: Xcode 27.2, Rust 1.100, Go 1.27.
