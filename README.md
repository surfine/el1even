# EL1EVEN

Run macOS 11 Big Sur in a virtual machine on an Apple silicon Mac. Apple's own virtualization goes
back to macOS 12. This one goes to eleven.

[![A golden robot opens a very large picture of penguins on Big Sur, decides that it is a little crowded, and adds one more penguin](docs/penguins.webp)](https://www.bilibili.com/video/BV1T1SLzaELX/)

**[Watch the full film on Bilibili](https://www.bilibili.com/video/BV1T1SLzaELX/)** (4.5 minutes). We
remade the Mac demo of WWDC20 inside a virtual machine. The Mac screens are real recordings. The
robots and the penguins are computer graphics, and the voices are synthetic. No penguin was asked
to keep its distance.

What you install here is the grown-up version: 11.7.11, the last Big Sur. It uses the graphics chip
of your Mac through Metal, and has network, sound and a Retina display. One command sets it up, and
the files of macOS come straight from Apple.

The film itself runs the very first Big Sur beta, on a virtual
[Developer Transition Kit](#the-developer-transition-kit). You can have that one too, if you bring
the beta.

![Big Sur 11.7.11 in EL1EVEN, with the About This Mac window open](docs/big-sur.jpg)

Say "eleven". EL1 is the level of an ARM processor at which the kernel of a guest runs. We were
very pleased with ourselves when we noticed.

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
| `bigsur start --vz` | Starts it on Apple's Virtualization.framework, see below |
| `bigsur update` | Gives it the newest kernel and graphics driver. Run this after you install a new version of el1even |
| `bigsur delete` | Deletes the virtual Mac and all files in it |

If Terminal does not find `bigsur`, use `~/.local/bin/bigsur`.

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

### Start it on Apple's framework

`bigsur` normally runs the virtual Mac on QEMU. `bigsur start --vz` runs the same virtual Mac on
Apple's Virtualization.framework instead. It uses only the framework's public interface and works
with System Integrity Protection on. This is new and has had less testing than QEMU. In our
measurements the two are about equally fast.

The option counts for that one start, and you can change between the two each time. Shut the
virtual Mac down first. If you made it with an older version of el1even, run `bigsur update` once
before you use `--vz`.

If you close the window, `bigsur` asks before it stops the virtual Mac. This is like holding the
power button of a real Mac, with the same effect on the document you did not save.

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
`bigsur` can make a virtual one. It says that it is an `ADP3,2` with an A12Z, and it also has the
A12Z's limits. That makes it useful for more than nostalgia: you can find out whether
your software depends on something that only the M1 and later have.

It takes two versions of macOS 11. Get the restore file (IPSW) yourself. This project does not have
the files of macOS, and does not pass them on.

| macOS | Where to get it | Rosetta |
| --- | --- | --- |
| 11.0 beta 1 (20A5299w), the one in the film | Apple's own links [no longer work](https://appledb.dev/firmware/macOS/20A5299w.html). Other people keep copies at the [Internet Archive](https://archive.org/details/UniversalMac_11.0_20A5299w_Restore.ipsw) and [BetaArchive](https://www.betaarchive.com/database//view_release.php?uuid=096e119d-b2bc-4c14-900f-5b36ccf1fd2d). The file is `UniversalMac_11.0_20A5299w_Restore.ipsw`, 14,279,816,320 bytes | Part of the file |
| 11.2.3 (20D91) | Still on Apple's server. [`ipsw`](https://github.com/blacktop/ipsw) finds the address | [From Apple](#programs-for-intel-macs) |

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

Both also need the drivers of 11.7.11, which `bigsur` gets from Apple (1.7 GB). The kit lives next to
the usual virtual Mac and has its own app, **Developer Transition Kit**. In Terminal, add `--dtk` to
`start`, `update` and `delete`.

If you do not have el1even yet and only want the kit, add `--dtk` and the path at the end of the
install line instead.

What it does like the real one:

- Programs get an illegal instruction where the A12Z would give them one.
- Metal reports the A12Z's GPU family and limits. Tile shaders and ASTC textures work.
- Memory comes in pages of 16 KB, also for Rosetta. Programs cannot run virtual machines.
- Programs for Intel Macs run. AVX does not, as in 2020.

What it cannot do:

- Atomic operations on data that is not aligned work here, and fail on an A12Z.
- Filtering of 32-bit floating-point textures works, although Metal says that it does not.
- A page of memory that a program uses as code and as data at the same time can keep newer
  instructions.
- The speed is that of your Mac. There is no Secure Enclave of an A12Z either.
- `--vz` does not work with it.

Do not run programs there that you do not trust. The sandbox of these two old systems does not
work with the newer kernel, so apps can reach more than they should.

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
through, and no "about 1 minute remaining" for half an hour:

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

The Developer Transition Kit needs more, because its two systems came before Apple's drivers for a
virtual Mac. [`lib/dtk.py`](lib/dtk.py) gives them the ones of 11.7.11 and the hardware
description of the kit. The kernel has [more changes](patches/xnu-dtk.patch), so that it runs
an older system. QEMU looks through every page of code before the virtual Mac runs it, and
hides the instructions that came after the A12Z. [Another library](src/dtk) does the same for
Metal.

With `--vz`, [a small program](src/vz/main.m) takes the place of QEMU. Virtualization.framework
starts macOS guests only from version 12, so this program uses the part of it that starts Linux.
[A second program](src/vz/image/src/main.rs) does the work of the firmware beforehand and gives
the framework a memory image that looks like a Linux kernel. In short, Big Sur walks in with a
penguin costume on, and nobody at the door asks. That part of the framework has no
graphics chip for Macs. The changed kernel therefore passes what the graphics driver asks for to
the first program, which hands it to Apple's ParavirtualizedGraphics.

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
- [blacktop](https://github.com/blacktop) makes `ipsw`, and [AppleDB](https://appledb.dev) remembers what Apple forgot.

## License

The code of this project is under the [MIT license](LICENSE). The patches, and the programs in a
release, are under the licenses listed in [licenses](licenses/README.md).
