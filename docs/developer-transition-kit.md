[Back to EL1EVEN](../README.md)

English | [简体中文](developer-transition-kit.zh-CN.md)

# The Developer Transition Kit

In June 2020 Apple lent developers a Mac mini with the chip of an iPad. Then it asked for them back.
`bigsur` can make a virtual one. It says that it is an `ADP3,2` with an A12Z, and programs get an illegal
instruction where the A12Z would give them one.

![About This Mac in the virtual kit: version 10.16 Beta, Apple Development Platform, Apple A12Z Bionic](kit.jpg)

You bring the system. This project does not have the files of macOS, and does not pass them on.

| macOS | Where to get it | Rosetta |
| --- | --- | --- |
| 11.0 beta 1 (20A5299w), the one in the film | A restore file from the [Internet Archive](https://archive.org/details/UniversalMac_11.0_20A5299w_Restore.ipsw) or [BetaArchive](https://www.betaarchive.com/database//view_release.php?uuid=096e119d-b2bc-4c14-900f-5b36ccf1fd2d). Apple's own links [no longer work](https://appledb.dev/firmware/macOS/20A5299w.html) | Part of the file |
| 11.2.3 (20D91) | Still on Apple's server. [`ipsw`](https://github.com/blacktop/ipsw) finds the address | [From Apple](usage.md#programs-for-intel-macs) |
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

If you do not have el1even yet and only want the kit, one line does both:

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash -s -- --dtk ~/Downloads/UniversalMac_11.0_20A5299w_Restore.ipsw
```

Do not run programs there that you do not trust. The sandbox of these old systems does not
work with the newer kernel, so apps can reach more than they should.

## What it does like the real kit, and what it cannot do

Like the real one:

- Metal reports the A12Z's GPU family and limits. Tile shaders and ASTC textures work.
- Memory comes in pages of 16 KB, also for Rosetta. Programs cannot run virtual machines.
- Programs for Intel Macs run. AVX does not, as in 2020.

Not like the real one:

- Atomic operations on data that is not aligned work here, and fail on an A12Z.
- Filtering of 32-bit floating-point textures works, although Metal says that it does not.
- A program can use the same page of memory for code and data, and change it thousands of times a second. Such a page can
  keep newer instructions for a moment.
- The speed is that of your Mac. There is no Secure Enclave of an A12Z either.
- `--vz` does not work with it.

## Start a copy of an internal build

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

## Take a real kit online

[Owners report](https://blog.crystall1ne.dev/posts/2024/12/18/activating-after-death.html) that since December 2024, a kit that has been erased cannot be activated again. So **never erase yours**. We know of no kit that
stopped working because it went online. If you still do not want yours to talk to Apple, copy
[dtk-guard.sh](../guest/dtk-guard.sh) to it:

```bash
sudo ./dtk-guard.sh on
```

It blocks every address that Apple owns. The App Store, iCloud, iMessage and Apple's security updates stop working too.
`on --names` blocks only activation, software updates and diagnostic reports. `status` shows what is blocked, and `off`
removes the block.

It does not work in recovery mode. To cover that, block the names from `./dtk-guard.sh hosts` in your router. A proxy
or VPN gets around both. We have tested the script on the virtual kit only.

To see the clock speed and power of the A12Z, there are [patches for mactop, macmon, pumas and asitop](../monitors/README.md). A script there helps
other programs that read the report of `powermetrics`.
