[Back to EL1EVEN](../README.md)

English | [简体中文](how-it-works.zh-CN.md)

# How EL1EVEN works

`bigsur create` builds the disk itself, so there is no restore step, no installer to click
through, and no "about 1 minute remaining" for half an hour.

![A slide from the film, taken apart into four layers: the chip, EL1EVEN, macOS Big Sur and the apps](layers.jpg)

1. It gets the files of macOS 11.7.11 out of Apple's installer and builds the system volume from
   them. Apple has no restore file for this version. The download is only the part that a virtual
   Mac needs.
2. It links a kernel from this project's build of XNU and the drivers in Apple's image.
3. It lays out the disk, adds your account, and starts the virtual Mac once to finish the setup.

The files of the system volume are as Apple made them, except the driver for the virtual graphics
chip. System Integrity Protection stays on. Four things differ from a normal Mac:

- The kernel is Apple's open source kernel for Big Sur with [changes](../patches/xnu.patch) for
  virtual hardware that came later, and with [more](../patches/xnu-dtk.patch) for Rosetta. Apple left that
  part out of the source.
- [`lib/gpupatch.py`](../lib/gpupatch.py) corrects errors in Big Sur's driver for the virtual
  graphics chip. Without the corrections, the picture freezes after a while or shows old
  frames. The file explains each one.
- [`lib/gpudriver.py`](../lib/gpudriver.py) adds a [small library](../src/readback.m) to the part of that
  driver that programs load. Without it, programs that read a picture back from the graphics chip
  can get an old or black one.
- QEMU runs the virtual Mac, with [changes](../patches/qemu.patch) for speed, Retina and sound.

The Developer Transition Kit needs more, because its systems came before Apple's drivers for a
virtual Mac. [`lib/dtk.py`](../lib/dtk.py) gives them the ones of 11.7.11 and the hardware
description of the kit. The kernel has [more changes](../patches/xnu-dtk.patch), so that it runs
an older system. QEMU looks through every page of code before the virtual Mac runs it, and
hides the instructions that came after the A12Z. [Another library](../src/dtk) does the same for
Metal. For a copy of an internal build, [`lib/dump.py`](../lib/dump.py) puts back the owners and the protection of the
files, which most copies have lost.

With `--vz`, [a small program](../src/vz/main.m) takes the place of QEMU. Virtualization.framework
starts macOS guests only from version 12, so this program uses the part of it that starts Linux.
[A second program](../src/vz/image/src/main.rs) does the work of the firmware beforehand and gives
the framework a memory image that looks like a Linux kernel. In short, Big Sur walks in with a
penguin costume on, and nobody at the door asks. That part of the framework has no
graphics chip for Macs. The changed kernel therefore passes what the graphics driver asks for to
the first program, which hands it to Apple's ParavirtualizedGraphics.
[This page](virtualization-framework.md) has the details and the limits.

## What it looked like before it worked

![Six screens of one day: a white login screen, a black one, one with a wallpaper, one with a black hole in the wallpaper, a Finder window with doubled icons, and a correct desktop](making/first-day.jpg)

This was 24 December 2026. [More pictures](making-of.md) show how the rest came to be, penguins included.
