# A program without source code

English | [简体中文](closed-source.zh-CN.md)

`adapt.py` changes a copy of the finished app. The original stays as it is.

It replaces processor instructions that the A12Z lacks, and it adds a small library with what macOS 11 lacks.
Then it signs the copy again. You need a modern Mac with Xcode.

First look for an older release that supports macOS 11. That is always the better program.

## Before you start

- Check the license of the program. Keep the copy for yourself.
- `adapt.py` refuses programs that the App Store has encrypted. Do not look for a way around it.
- A Mac App Store app can check its receipt and quit after the change. Use the version from the maker's website.
- The copy has a new signature. The keychain, iCloud and app groups treat it as a different program, and the app cannot
  update itself. Install the next release by adapting it again.

## Adapt it

On the modern Mac:

```bash
python3 SKILL/scripts/check.py Some.app --imports imports.txt
```

On the kit, with `probe` from step 5 of the main file:

```bash
./probe imports.txt > missing.txt
```

Back on the modern Mac:

```bash
python3 SKILL/scripts/adapt.py Some.app missing.txt Some-kit.app
```

The first run takes longer, because it compiles the replacements. Copy the result to the kit and start it from Terminal, not from Finder:

```bash
Some-kit.app/Contents/MacOS/Some
```

## An app for iPhone or iPad

`adapt.py` also takes an `.ipa` file, or the app inside it. The copy runs as a Mac Catalyst app, which macOS 11 allows
without Apple's signature. An unchanged iOS app does not start, because the system wants a signature from Apple.

macOS 11.2.3 has the functions of iOS 14.4. Choose an app, or an older release of it, that supports iOS 14.

Use your own app, an open-source app, or an `.ipa` file that its maker offers for download. The App Store encrypts its
apps, and `adapt.py` refuses those. This guide does not cover removing the encryption.

The steps are the same, but compile `probe` differently. It then looks at the iOS side of macOS:

```bash
xcrun clang -target arm64-apple-ios14.0-macabi -mcpu=apple-a12 -o probe-ios probe.c
```

These things do not work in the copy, or work differently:

- The keychain refuses to store anything. An app that keeps your login there can ask for it at each start, or fail.
- Push messages, iCloud, app groups and purchases need Apple's signature.
- Widgets, extensions and Apple Watch apps are removed.
- The app has no folder of its own. It writes to your `Documents` and `Library` folders like a Mac program.
- Controls that need two fingers on the screen, a gyroscope or a rear camera have no replacement.

## Read the result

| It says | Meaning |
| --- | --- |
| Replaced instructions | These now do the same work with older instructions |
| Cannot replace | The program stops if it reaches one of them. Most programs ask the processor first |
| Replacements | Functions and views that work, some with a plainer look |
| Stand-ins | Functions that do nothing and answer zero |
| Others are null | Types and data without a replacement. The program can crash when it uses them |

On the kit, a line such as `macos11: +[SMAppService mainAppService]` means that the program just used a stand-in.
That feature does not work. Tell the user which features these are.

If only a widget or another extension crashes, leave it out:

```bash
python3 SKILL/scripts/adapt.py Some.app missing.txt Some-kit.app --leave-out Contents/PlugIns/Widgets.appex
```

## An app with a root helper

Some apps install a small program that runs as root, for example to read sensors or to delete protected files. macOS
installs it only if both have the signature of their maker. An adapted app has lost that. Make an installer instead:

```bash
python3 SKILL/scripts/helper.py Some-kit.app some-helper
```

Copy the folder and the app to the kit. Run `sudo ./install.sh` in the folder there. `sudo ./install.sh remove` takes
the helper away again.

The helper then answers only to this one copy of the app. If you adapt the app again, install the helper again too.
A line with `look` means that the helper can still ask for its maker. It then refuses the copy.

Remember that this program runs as root. Do this only for an app that you trust.

## If it still crashes

1. Read the crash report in `~/Library/Logs/DiagnosticReports` on the kit. Note the first function of the program itself.
2. Look at what that function calls. `xcrun otool -tV` is enough for one function. For more, use Ghidra or another decompiler.
3. If a stand-in caused it, write a real replacement.

Put Swift in `scripts/replacements.swift`, and C or C++ in `scripts/replacements.cpp`. `adapt.py` finds a replacement
by its name and types, so declare it as Apple does. Apple's declarations are in the `.swiftinterface` files of the SDK.
Three rules prevent hard-to-find crashes:

- A type with `@frozen` needs the same stored properties in the same order as Apple's.
- If macOS 11 has another type or function with the same name, end yours with `On11`. `adapt.py` removes this ending.
- A replacement must not call the function that it replaces.

## What it cannot do

- Compiled Metal libraries (`.metallib`) for newer systems. The graphics compiler of macOS 11 stops on them.
- Whole new frameworks such as Swift Charts, App Intents and ScreenCaptureKit.
- Programs that refuse older systems themselves. Newer versions of Qt do this.
- Code that a program makes while it runs.

## What to expect

We wrote the replacements while we tested ten apps. All ten start, so they say little about your app. We then took 13 other
apps and changed nothing for a single one of them. They showed three general faults in the scripts, which we fixed. This was on a virtual kit with macOS 11.2.3, in December 2026. We
looked at the first window and did not test the features behind it.

| Kind of app | What happened |
| --- | --- |
| AppKit, or little SwiftUI | Three of three start |
| A web view of macOS (Tauri) | The one that we tried starts with an empty window. The kit had no network |
| Electron 37 or older | The one that we tried starts |
| Electron 38 or newer | The one that we tried crashes. Electron itself dropped macOS 11 with version 38 |
| Large apps with much newer SwiftUI | Five of five crash |
| Apps that check the system themselves | Two of two start, say that the system is too old, and quit |

`adapt.py` warns you if much is missing. All five large apps got this warning, and no app that started did.

We also tried apps for iPhone and iPad. Two test apps of our own, built for iOS 14, work: windows, lists, web view, files,
sound, network requests and `async`. The keychain does not. Three published apps that need iOS 15 or 16 crash at the
start. We have not tried a published app that supports iOS 14.

No adapted app has run on a real kit yet.
