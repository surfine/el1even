<h1 align="center">EL1EVEN</h1>

<p align="center"><b>A virtual Developer Transition Kit, and macOS 11 Big Sur, on a Mac with Apple silicon</b></p>

<p align="center">
  <a href="https://github.com/surfine/el1even/releases/latest"><img alt="Latest release" src="https://img.shields.io/github/v/release/surfine/el1even?label=release&color=0a84ff"></a>
  <a href="#install"><img alt="Needs macOS 27 or later on Apple silicon" src="https://img.shields.io/badge/host-macOS%2027%2B%2C%20Apple%20silicon-555"></a>
  <a href="LICENSE"><img alt="MIT license" src="https://img.shields.io/badge/license-MIT-555"></a>
</p>

<p align="center"><b>English</b> | <a href="README.zh-CN.md">简体中文</a></p>

<p align="center">
  <a href="https://www.bilibili.com/video/BV1T1SLzaELX/"><img src="docs/penguins.webp" width="820" alt="A golden robot opens a very large picture of penguins on Big Sur, decides that it is a little crowded, and adds one more penguin"></a>
  <br>
  <sub>We remade the Mac demo of WWDC20, and recorded it on the virtual kit. <a href="https://www.bilibili.com/video/BV1T1SLzaELX/">Watch the full film on Bilibili</a> (4.5 minutes).</sub>
</p>

In June 2020 Apple lent developers a Mac mini with the chip of an iPad. Then it asked for them back. EL1EVEN makes a virtual one,
with the limits of its A12Z, so you can see today what a program does on the first Mac of its kind. It also makes a virtual Mac with the
last version of Big Sur, for every day. Apple's own virtualization goes back to macOS 12. This one goes to eleven.

[The kit](#the-developer-transition-kit) | [Virtualization.framework](#big-sur-on-virtualizationframework) | [Install](#install) |
[Port an app](#bring-your-software-to-the-kit) | [Use](#use) | [Limits](#what-does-not-work) | [Documentation](#documentation) |
[Releases](https://github.com/surfine/el1even/releases)

## The Developer Transition Kit

![About This Mac in the virtual kit: version 10.16 Beta, Apple Development Platform, Apple A12Z Bionic](docs/kit.jpg)

A name in About This Mac is easy to change. The hard part is a new chip that has to act like an old one. Your Mac knows instructions that
came after the A12Z, and would simply run them. So this is what we changed:

- EL1EVEN looks through every page of code before the virtual Mac runs it, and hides the newer
  instructions. A program that stops on an A12Z because of one of them stops here too. The rest runs directly on your Mac's processor.
- Metal reports the GPU family and the limits of the A12Z. Tile shaders and ASTC textures work.
- Programs for Intel Macs run. Apple left the part for Rosetta out of the open source kernel of Big Sur. We put it back, with a later kernel of Apple
  as the model and the 16 KB pages of the kit. AVX does not work, as in 2020.

We compared the way it describes itself with a real kit. We have not found another project that makes a virtual one. It runs macOS 11.0 beta 1
and 11.2.3, and it can start a copy of two internal builds, from April and June 2020. You bring the system, because this project does not pass on
files of macOS. For 11.2.3, the address on Apple's server is enough.

[The page about the kit](docs/developer-transition-kit.md) says where the systems come from and where the virtual kit differs from a real one.
Do not run programs there that you do not trust. The sandbox of these old systems does not work with the newer kernel.

## Big Sur on Virtualization.framework

![Big Sur 11.7.11 in EL1EVEN, with the About This Mac window open](docs/big-sur.jpg)

Apple's framework refuses to start a version of macOS before 12. It does start Linux. So EL1EVEN gives it a memory image that looks like
a Linux kernel, and Big Sur walks in with a penguin costume on. Metal works, and System Integrity Protection stays on. We have not found another project that
starts macOS 11 this way. [This page](docs/virtualization-framework.md) shows how it works.

You can choose between two ways to run Big Sur. QEMU with Hypervisor.framework is the default, because we tested it more. `--vz` uses
Virtualization.framework. In our processor test, both took within 2% of the time that the Mac itself needs.

## Two virtual Macs

| | Developer Transition Kit | Big Sur |
| --- | --- | --- |
| For | Bringing software to a Mac with an A12Z | Daily use |
| macOS | 11.0 beta 1 or 11.2.3 | 11.7.11, the last one |
| Files of macOS | You bring the restore file, or its address | Downloaded from Apple for you |
| Graphics | Metal, with the limits of the A12Z | Metal |
| Programs for Intel Macs | Yes, with Rosetta 2 | Yes, with Rosetta 2 |
| Runs on | QEMU with Hypervisor.framework | The same, or Virtualization.framework |

Say "eleven". EL1 is the level of an ARM processor at which the kernel of
a guest runs. We were very pleased with ourselves when we noticed.

## Big Sur had light switches

Before Big Sur was public, its new design hung on a few switches inside Apple. The windows and icons had one called Glade.
Control Center and Notification Center had two, both called Vapor. We started two of Apple's internal versions in EL1EVEN
and tried them.

![The same internal build twice. On the left, with Glade off, Finder looks like Catalina. On the right, with Glade on, it looks like Big Sur](docs/glade.jpg)

Both halves of this picture are build 20A2314a, from June 2020. With Glade off, you get Catalina, with its grey title bars and old
icons. Turn it on and restart, and Big Sur is there. The files on the disk say that the switch is on. They also say that it is hidden, and
the system does not turn on what is hidden. So the new design was in there, marked "on", and nobody saw it.

<details>
<summary>Vapor, and a build from April 2020</summary>

![Three menu bars. On the left, new design and old Notification Center. In the middle, Control Center of June. On the right, Control Center of April under the grey menu bar of Catalina](docs/vapor.jpg)

Vapor works without Glade, so you can mix old and new. On the right is build 20A2261g, from April 2020: a grey Catalina menu bar with
a working Control Center under it, two months before anybody outside saw one.

- The April build calls Glade `NSApplicationGatherMetrics`. That sounds like the most boring thing in macOS, which may have
  been the idea. It needs a second setting before it does anything. Vapor already had its name.
- In Terminal, that April build still calls itself "Mac OS X". Its version is 10.16. By June it was "macOS", and still 10.16.
- Its Applications folder is full of tools from inside Apple. There is a Bloodhound, a Cauldron and a Crash Test Dummy.
  The processor in About This Mac runs at 0 MHz, which is modest.

![Build 20A2261g with the look of Catalina, a folder full of Apple's internal apps, and About This Mac with version 10.16](docs/internal-apps.jpg)

</details>

The switches are still in the public beta 1, so you can turn the new design off there. [Glade and Vapor](docs/glade.md) says how.
[mojave](https://forum.370.network/viewtopic.php?t=57) described both in the June build in January 2025, and
[TheBobPony](https://x.com/TheBobPony/status/1972605516795818072) found the way to turn Glade off in beta 1.

## Install

You need:

- a Mac with Apple silicon and macOS 27 or later. So far our test lab is one M5 MacBook Air with
  macOS 27.2. It has no fan, but it has us
- 50 GB of free space for each virtual Mac. Nostalgia is heavy
- Apple's command line tools (the installer offers them if they are missing)

For the kit with macOS 11.2.3, open Terminal and paste these lines. They need [Homebrew](https://brew.sh):

```bash
brew install blacktop/tap/ipsw
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | \
  bash -s -- --dtk "$(ipsw download ipsw --macos --build 20D91 --urls)"
```

For Big Sur, one line is enough:

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash
```

You can have both. The installer asks for an account name and a password for the virtual Mac. Then it downloads macOS from Apple, builds the
disk and starts the virtual Mac. That is 12.2 GB for the kit, plus 1.7 GB of drivers, and 9.3 GB for Big Sur. It does not need an
administrator password. If the download stops, run the same line again. It continues where it stopped, and nobody will mention it.

## Bring your software to the kit

Real kits still work, but a lot of new software does not run on them. Compilers now build for the M1, and an A12Z stops the program at
the first instruction that it does not know. The system also ends at macOS 11.2.3. If you have the source code, you can fix both.

**[The porting guide](skills/port-to-dtk/SKILL.md)** says how, for C, C++, Swift, Rust, Go and web apps. It comes from two apps that we
brought to a real kit, and from tests on the virtual one. Its checker finds
the instructions that an A12Z does not have, and you do not need a kit for that:

```bash
git clone https://github.com/surfine/el1even
python3 el1even/skills/port-to-dtk/scripts/check.py /Applications/Some.app
```

Without the source code, [a script](skills/port-to-dtk/references/closed-source.md) can change a copy of the finished app. Small apps
often start this way, and large new ones often do not. Apps for iPhone and iPad that support iOS 14 can start too, unless the App Store
has encrypted them.

The guide is also a skill for coding agents. For Claude Code, copy it to your skills:

```bash
mkdir -p ~/.claude/skills && cp -R el1even/skills/port-to-dtk ~/.claude/skills/
```

Then say: "Port this app to the DTK."

If you own a real kit, **never erase it**. [Owners report](https://blog.crystall1ne.dev/posts/2024/12/18/activating-after-death.html) that since December 2024, a kit that has been erased cannot be activated again.
[dtk-guard.sh](docs/developer-transition-kit.md#take-a-real-kit-online) can keep yours from talking to Apple, and
[patched monitors](monitors/README.md) show the clock speed and power of its A12Z.

## Use

Open **Developer Transition Kit** or **Big Sur** in the Applications folder of your home folder. To stop it, choose Shut Down
from the Apple menu inside the window. You can do the same from Terminal:

```bash
bigsur start --dtk    # start the virtual kit
bigsur start          # start Big Sur
bigsur start --vz     # start Big Sur on Virtualization.framework
bigsur clone vm test  # make a copy with the name "test"
bigsur report         # write a file that helps to find a fault
```

To share a folder and the clipboard with Big Sur, shut it down, and then:

```bash
mkdir -p ~/Shared
bigsur set vm --share ~/Shared --clipboard
bigsur start vm
```

![Finder in the virtual Mac shows the folder Shared, with pictures from the other Mac](docs/shared-folder.jpg)

Programs for Intel Macs run through Apple's own Rosetta 2. macOS asks to install it the first time you open one.

![Two programs for Intel Macs on the virtual Mac: Shipyard with the bridge of a ship, and Canyon with a stone gate in a jungle](docs/intel-apps.jpg)

[All commands and options](docs/usage.md) are on their own page, with Remote Login, scripts and more about sharing.

## What does not work

We would rather you read it here than find out at midnight.

- There is no microphone, camera, Bluetooth or Wi-Fi. The network looks like a cable. On the
  bright side, nobody can see you in a video call.
- You can copy and paste text between the two Macs, but not pictures or files. Use the shared folder for those.
- You cannot save the state of a running virtual Mac. Shut it down as you would a real one.
- Software Update inside the virtual Mac cannot install a new macOS. If you want a new macOS, you
  are already sitting in front of one.
- If the graphics process of your own Mac crashes, the virtual Mac can stop responding. Close
  its window and start it again.

## Documentation

| Page | What is in it |
| --- | --- |
| [The Developer Transition Kit](docs/developer-transition-kit.md) | Where the system comes from, what is like the real kit, internal builds, `dtk-guard.sh` |
| [The porting guide](skills/port-to-dtk/SKILL.md) | How to build or adapt a program for the A12Z and macOS 11 |
| [Big Sur on Virtualization.framework](docs/virtualization-framework.md) | How macOS 11 starts on a framework that begins with 12 |
| [Use EL1EVEN](docs/usage.md) | All commands, options, sharing, copies, Remote Login, Rosetta |
| [Find a fault](docs/troubleshooting.md) | What the messages mean, and rules for a coding agent that helps you |
| [How EL1EVEN works](docs/how-it-works.md) | The disk, the kernel, the graphics driver and the firmware |
| [Glade and Vapor](docs/glade.md) | The switches for the design of Big Sur, in three builds |
| [Pictures from the making](docs/making-of.md) | White screens, black screens and penguins |
| [How the film was made](film/README.md) | The programs behind the penguins, the robots and the music |
| [Processor monitors](monitors/README.md) | Patches for mactop, macmon, pumas and asitop on macOS 11 |

## Help and problems

If the setup did not finish, run the same command again. It does not download macOS again. If the window stays black for more than a
minute, that is not dark mode. Close it, run `bigsur start --verbose`, wait a minute, and then run `bigsur report`.
[Find a fault](docs/troubleshooting.md) says how to read the report.

To report a problem, open an [issue](https://github.com/surfine/el1even/issues) and add the report. `bigsur` leaves out
your name and serial number, but a log can contain other private words. Read the file first.

## Build it yourself

You need Xcode 27, Homebrew and [Rust](https://rustup.rs).

```bash
brew install ninja pkgconf glib pixman libslirp dtc nettle spice-protocol
./build.sh
./bigsur create
```

`./build.sh package` makes the files of a release in `dist/`.

## Credits

We stand on the shoulders of people who did the hard parts:

- [steelbrain](https://github.com/steelbrain) made macOS start on QEMU's `vmapple` machine and
  wrote the [Ambrosia](https://github.com/steelbrain/ambrosia) firmware. `--vz` uses it too.
- The [QEMU](https://www.qemu.org) project, and Alexander Graf and Phil Dennis-Jordan for the
  `vmapple` machine and the paravirtual graphics device.
- [unfs3](https://github.com/unfs3/unfs3) serves the shared folder, with [changes](patches/unfs3.patch).
- Apple publishes [XNU](https://github.com/apple-oss-distributions/xnu). What the kernel does for Rosetta follows
  the later version 8792.
- [mojave](https://forum.370.network/viewtopic.php?t=57) described Glade and Vapor in an internal build, and
  [TheBobPony](https://x.com/TheBobPony) found the way to turn Glade off in beta 1.
- [blacktop](https://github.com/blacktop) makes `ipsw`, and [AppleDB](https://appledb.dev) remembers what Apple forgot.

And we thank the people who kept the Developer Transition Kit from being forgotten:

- [Kosutami](https://x.com/Kosutami_Ito) spent a lot of time dumping its early builds, and showed 20A2261g in 2023.
- [dosdude1](https://x.com/dosdude1) [repaired kits](https://x.com/dosdude1/status/1790897041209467312) that Apple had cut up.
- [crystall1nedev](https://github.com/crystall1nedev) wrote down what a real kit can and cannot do. When their own kit did not activate after a
  restore, they helped to [find out why](https://blog.crystall1ne.dev/posts/2024/12/18/activating-after-death.html). Our advice never to erase one rests on that work.
- Many others in the AppleInternal community save, study and document these machines. If your name is missing, please tell us.

The Mac screens in the film are real recordings. The robots and the penguins are computer graphics, and the voices are synthetic.
No penguin was asked to keep its distance.

## License

The code of this project is under the [MIT license](LICENSE). The patches, and the programs in a
release, are under the licenses listed in [licenses](licenses/README.md).
