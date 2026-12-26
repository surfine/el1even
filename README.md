# EL1EVEN

Run macOS 11 Big Sur in a virtual machine on an Apple silicon Mac. Apple's own virtualization goes
back to macOS 12. This one goes to eleven.

[![A golden robot opens a very large picture of penguins on Big Sur, decides that it is a little crowded, and adds one more penguin](docs/penguins.webp)](https://www.bilibili.com/video/BV1T1SLzaELX/)

**[Watch the full film on Bilibili](https://www.bilibili.com/video/BV1T1SLzaELX/)** (4.5 minutes). We
remade the Mac demo of WWDC20 inside a virtual machine. The Mac screens are real recordings. The
robots and the penguins are computer graphics, and the voices are synthetic. No penguin was asked
to keep its distance.

There are two virtual Macs in here:

- **Big Sur 11.7.11**, the last one, for daily use. It has Metal graphics, network, sound and a Retina
  display. [One command](#install) sets it up, and the files of macOS come straight from Apple.
- **A Developer Transition Kit**, the Mac mini with an iPad chip from 2020. It has the limits of the real one, so you can
  [bring today's software back to it](#bring-your-software-to-the-kit).

![Big Sur 11.7.11 in EL1EVEN, with the About This Mac window open](docs/big-sur.jpg)

Say "eleven". EL1 is the level of an ARM processor at which the kernel of a guest runs. We were
very pleased with ourselves when we noticed.

## Big Sur had a light switch

Before Big Sur was public, its new design hung on one switch inside Apple. The switch was called Glade.
We started two of Apple's internal versions in EL1EVEN and tried it.

![The same internal build twice. On the left, with Glade off, Finder looks like Catalina. On the right, with Glade on, it looks like Big Sur](docs/glade.jpg)

Both halves of this picture are build 20A2314a, from June 2020. With Glade off, you get Catalina, with its grey title bars and old
icons. Turn it on and restart, and Big Sur is there. The Dock did not wait. It has the new shape in both.

- The file on the disk says that Glade is on. It also says that Glade is hidden, and the system does not turn on what is
  hidden. So the new design was in there, marked "on", and nobody saw it.
- An earlier build, 20A2261g from April 2020, calls the same switch `NSApplicationGatherMetrics`. That sounds like the
  most boring thing in macOS, which may have been the idea. It needs a second setting before it does anything.
- That April build still calls itself "Mac OS X". Its version is 10.16. By June it was "macOS", and still 10.16.
- The switch is still in the public beta 1, so you can turn the new design off there. [TheBobPony](https://x.com/TheBobPony/status/1972605516795818072)
  found out how, and it works on the virtual kit. They also [report](https://x.com/TheBobPony/status/2086975850411397458)
  that by beta 5 the switch did nothing.

<details>
<summary>Try it yourself</summary>

You need beta 1 on [the virtual kit](#the-developer-transition-kit). To get Catalina back, open Terminal in the kit:

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:Glade:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

Then restart. To get Big Sur back, delete that file and restart again.

On 20A2314a, use the same commands with `true` to turn the new design on. On 20A2261g, the name is different, and there is a
second setting:

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:NSApplicationGatherMetrics:Enabled bool true" /Library/Preferences/FeatureFlags/Global.plist
defaults write -g NSApplicationEnableMetricsGathering -bool true
```

The apps of 20A2261g keep their old icons.

</details>

## Bring your software to the kit

Real kits still work. A lot of new software does not run on them. Compilers now build for the M1, and an A12Z stops the program at
the first instruction that it does not know. The system also ends at macOS 11.2.3. If you have the source code, you can fix both.
Without it, [a script](skills/port-to-dtk/references/closed-source.md) can change a copy of the finished app. Small apps
often start this way, and large new ones often do not. The page says what to expect for each kind.
Apps for iPhone and iPad that support iOS 14 can start too, unless the App Store has encrypted them.

**[The porting guide](skills/port-to-dtk/SKILL.md)** says how, for C, C++, Swift, Rust, Go and web apps. It comes from two apps that we
brought to a real kit, and from tests on the virtual one. Its checker finds
the instructions that an A12Z does not have, and you do not need a kit for that:

```bash
git clone https://github.com/surfine/el1even
python3 el1even/skills/port-to-dtk/scripts/check.py /Applications/Some.app
```

The guide is also a skill for coding agents. For Claude Code, copy it to your skills:

```bash
mkdir -p ~/.claude/skills && cp -R el1even/skills/port-to-dtk ~/.claude/skills/
```

Then say: "Port this app to the DTK."

### Take a real kit online

Owners report that since December 2024, a kit that has been erased cannot be activated again. So **never erase yours**. We know of no kit that
stopped working because it went online. If you still do not want yours to talk to Apple, copy
[dtk-guard.sh](guest/dtk-guard.sh) to it:

```bash
sudo ./dtk-guard.sh on
```

It blocks every address that Apple owns. The App Store, iCloud, iMessage and Apple's security updates stop working too.
`on --names` blocks only activation, software updates and diagnostic reports. `status` shows what is blocked, and `off`
removes the block.

It does not work in recovery mode. To cover that, block the names from `./dtk-guard.sh hosts` in your router. A proxy
or VPN gets around both. We have tested the script on the virtual kit only.

To see the clock speed and power of the A12Z, there are [patches for mactop, macmon, pumas and asitop](monitors). A script there helps
other programs that read the report of `powermetrics`.

## Install

You need:

- a Mac with Apple silicon and macOS 27 or later. So far our test lab is one M5 MacBook Air with
  macOS 27.2. It has no fan, but it has us
- 50 GB of free space. Nostalgia is heavy
- Apple's command line tools (the installer offers them if they are missing)

Open Terminal and paste this line:

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash
```

The installer asks for an account name and a password for the virtual Mac. Then it downloads
macOS from Apple (9.3 GB), builds the disk and starts Big Sur. It does not need an administrator
password. If the download stops, run the same line again. It continues where it stopped, and
nobody will mention it.

## Use

Open **Big Sur** in the Applications folder of your home folder. To stop it, choose Shut Down
from the Apple menu inside the window.

You can do the same from Terminal. The command is `bigsur`:

| Command | What it does |
| --- | --- |
| `bigsur start` | Starts the virtual Mac |
| `bigsur start --vz` | Starts it on Apple's Virtualization.framework instead of QEMU |
| `bigsur update` | Gives it the newest kernel and graphics driver. Run this after you install a new version of el1even |
| `bigsur delete` | Deletes the virtual Mac and all files in it |

If Terminal does not find `bigsur`, use `~/.local/bin/bigsur`.

<details>
<summary>Size, memory and other options</summary>

You can choose the size of the virtual Mac when you create it. Add options at the end of the
install line:

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash -s -- --size 128 --memory 8 --cpus 4
```

If you have Apple's `InstallAssistant.pkg` for 11.7.11, add `--installer` and its path. Then
`bigsur` does not download those files again.

`bigsur create --help` lists all options. `--dir` puts the virtual Mac on another disk. Add the
same `--dir` to `start`, `update` and `delete`. macOS can ask once for permission to use files on
that disk.

</details>

<details>
<summary>Start it on Apple's Virtualization.framework</summary>

`bigsur` normally runs the virtual Mac on QEMU. `bigsur start --vz` runs the same virtual Mac on
Apple's Virtualization.framework instead. It uses only the framework's public interface and works
with System Integrity Protection on. This is new and has had less testing than QEMU. In our
measurements the two are about equally fast.

The option counts for that one start, and you can change between the two each time. Shut the
virtual Mac down first. If you made it with an older version of el1even, run `bigsur update` once
before you use `--vz`.

If you close the window, `bigsur` asks before it stops the virtual Mac. This is like holding the
power button of a real Mac, with the same effect on the document you did not save.

</details>

## Programs for Intel Macs

They run, through Apple's own Rosetta 2. macOS asks to install it the first time you open
such a program. Click Install. Or open Terminal inside the virtual Mac:

```bash
softwareupdate --install-rosetta --agree-to-license
```

Rosetta comes straight from Apple, and the license is between you and them. If you made your virtual
Mac with version 0.2.0 or earlier, shut it down and run `bigsur update` on your own Mac first. For the
kit below, that is `bigsur update --dtk`.

## The Developer Transition Kit

In June 2020 Apple lent developers a Mac mini with the chip of an iPad. Then it asked for them back.
`bigsur` can make a virtual one. It says that it is an `ADP3,2` with an A12Z, and programs get an illegal
instruction where the A12Z would give them one.

You bring the system. This project does not have the files of macOS, and does not pass them on.

| macOS | Where to get it | Rosetta |
| --- | --- | --- |
| 11.0 beta 1 (20A5299w), the one in the film | A restore file from the [Internet Archive](https://archive.org/details/UniversalMac_11.0_20A5299w_Restore.ipsw) or [BetaArchive](https://www.betaarchive.com/database//view_release.php?uuid=096e119d-b2bc-4c14-900f-5b36ccf1fd2d). Apple's own links [no longer work](https://appledb.dev/firmware/macOS/20A5299w.html) | Part of the file |
| 11.2.3 (20D91) | Still on Apple's server. [`ipsw`](https://github.com/blacktop/ipsw) finds the address | [From Apple](#programs-for-intel-macs) |
| 10.16 (20A2261g and 20A2314a) | Nowhere. Apple never released them. If you have a copy of a kit's disk, `bigsur` takes it | Not tested |

The two archives have nothing to do with Apple or with this project. If you download from them, you do
so at your own risk. Compare the file with the SHA-256 of our copy before you use it:

```
e05ca3bb7b64e529864cdb6bf4f6bb34571c88516f00aea4fce9e15e86f038d3
```

Install el1even first. Then make the virtual kit. For the beta, give the path of the file:

```bash
bigsur create --dtk ~/Downloads/UniversalMac_11.0_20A5299w_Restore.ipsw
```

For 11.2.3, an address is enough. `bigsur` downloads only the system from it (12.2 GB):

```bash
brew install blacktop/tap/ipsw
bigsur create --dtk "$(ipsw download ipsw --macos --build 20D91 --urls)"
```

Each kit also needs the drivers of 11.7.11, which `bigsur` gets from Apple (1.7 GB). The kit lives next to
the usual virtual Mac and has its own app, **Developer Transition Kit**. In Terminal, add `--dtk` to
`start`, `update` and `delete`.

If you do not have el1even yet and only want the kit, add `--dtk` and the path at the end of the
install line instead.

Do not run programs there that you do not trust. The sandbox of these old systems does not
work with the newer kernel, so apps can reach more than they should.

<details>
<summary>What it does like the real kit, and what it cannot do</summary>

Like the real one:

- Metal reports the A12Z's GPU family and limits. Tile shaders and ASTC textures work.
- Memory comes in pages of 16 KB, also for Rosetta. Programs cannot run virtual machines.
- Programs for Intel Macs run. AVX does not, as in 2020.

Not like the real one:

- Atomic operations on data that is not aligned work here, and fail on an A12Z.
- Filtering of 32-bit floating-point textures works, although Metal says that it does not.
- A page of memory that a program uses as code and as data, and changes thousands of times a second, can
  keep newer instructions for a moment.
- The speed is that of your Mac. There is no Secure Enclave of an A12Z either.
- `--vz` does not work with it.

</details>

<details>
<summary>Start a copy of an internal build</summary>

`--dtk` also takes a disk image (`.dmg`) of a kit, or a folder with its files:

```bash
bigsur create --dtk ~/Desktop/kit.dmg
```

- It takes only 20A2261g and 20A2314a. Other builds stop with a message.
- `bigsur` reads only the system. It does not copy accounts or documents, and it does not change your image. You get a new account.
- It needs 100 GB of free space, and copying can take half an hour.
- These builds look for servers inside Apple, so this virtual kit has no network.
- We tested the desktop, Finder, Terminal and Metal. Expect other things to be broken. Apple did not finish these either.

Where the copy comes from, and whether you may use it, is your responsibility. Please do not ask us for one.

</details>

## What does not work

We would rather you read it here than find out at midnight.

- There is no microphone, camera, Bluetooth or Wi-Fi. The network looks like a cable. On the
  bright side, nobody can see you in a video call.
- You cannot copy and paste between the two Macs, or share folders. Use the network.
- You cannot save the state of a running virtual Mac. Shut it down as you would a real one.
- Software Update inside the virtual Mac cannot install a new macOS. If you want a new macOS, you
  are already sitting in front of one.
- If the graphics process of your own Mac crashes, the virtual Mac can stop responding. Close
  its window and start it again.

## If something goes wrong

**The setup did not finish.** Run the same command again. It does not download macOS again.
The message names a log file.

**The window stays black for more than a minute.** That is not dark mode. Close it. Run `bigsur start --verbose`,
wait a minute, and look at `console.log` in `~/Library/Application Support/bigsur/vm` (or `dtk`, for the kit).

**To report a problem,** open an [issue](https://github.com/surfine/el1even/issues). Say which Mac
and which macOS you have, and whether you used `--vz`. Add `console.log`, and `qemu.log` or
`vz.log` from the same folder. The logs can contain names from the virtual Mac, so read them first.

## How it works

`bigsur create` builds the disk itself, so there is no restore step, no installer to click
through, and no "about 1 minute remaining" for half an hour.

<details>
<summary>The long version</summary>

1. It gets the files of macOS 11.7.11 out of Apple's installer and builds the system volume from
   them. Apple has no restore file for this version. The download is only the part that a virtual
   Mac needs.
2. It links a kernel from this project's build of XNU and the drivers in Apple's image.
3. It lays out the disk, adds your account, and starts the virtual Mac once to finish the setup.

The files of the system volume are as Apple made them, except the driver for the virtual graphics
chip. System Integrity Protection stays on. Four things differ from a normal Mac:

- The kernel is Apple's open source kernel for Big Sur with [changes](patches/xnu.patch) for
  virtual hardware that came later, and with [more](patches/xnu-dtk.patch) for Rosetta. Apple left that
  part out of the source.
- [`lib/gpupatch.py`](lib/gpupatch.py) corrects errors in Big Sur's driver for the virtual
  graphics chip. Without the corrections, the picture freezes after a while or shows old
  frames. The file explains each one.
- [`lib/gpudriver.py`](lib/gpudriver.py) adds a [small library](src/readback.m) to the part of that
  driver that programs load. Without it, programs that read a picture back from the graphics chip
  can get an old or black one.
- QEMU runs the virtual Mac, with [changes](patches/qemu.patch) for speed, Retina and sound.

The Developer Transition Kit needs more, because its systems came before Apple's drivers for a
virtual Mac. [`lib/dtk.py`](lib/dtk.py) gives them the ones of 11.7.11 and the hardware
description of the kit. The kernel has [more changes](patches/xnu-dtk.patch), so that it runs
an older system. QEMU looks through every page of code before the virtual Mac runs it, and
hides the instructions that came after the A12Z. [Another library](src/dtk) does the same for
Metal. For a copy of an internal build, [`lib/dump.py`](lib/dump.py) puts back the owners and the protection of the
files, which most copies have lost.

With `--vz`, [a small program](src/vz/main.m) takes the place of QEMU. Virtualization.framework
starts macOS guests only from version 12, so this program uses the part of it that starts Linux.
[A second program](src/vz/image/src/main.rs) does the work of the firmware beforehand and gives
the framework a memory image that looks like a Linux kernel. In short, Big Sur walks in with a
penguin costume on, and nobody at the door asks. That part of the framework has no
graphics chip for Macs. The changed kernel therefore passes what the graphics driver asks for to
the first program, which hands it to Apple's ParavirtualizedGraphics.

</details>

## Build it yourself

You need Xcode 27, Homebrew and [Rust](https://rustup.rs).

```bash
brew install ninja pkgconf glib pixman libslirp dtc nettle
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
- Apple publishes [XNU](https://github.com/apple-oss-distributions/xnu). What the kernel does for Rosetta follows
  the later version 8792.
- [TheBobPony](https://x.com/TheBobPony) found the way to turn Glade off in beta 1.
- [blacktop](https://github.com/blacktop) makes `ipsw`, and [AppleDB](https://appledb.dev) remembers what Apple forgot.

## License

The code of this project is under the [MIT license](LICENSE). The patches, and the programs in a
release, are under the licenses listed in [licenses](licenses/README.md).
