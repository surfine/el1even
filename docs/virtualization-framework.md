[Back to EL1EVEN](../README.md)

English | [简体中文](virtualization-framework.zh-CN.md)

# Big Sur on Virtualization.framework

Apple's Virtualization.framework runs macOS guests from version 12. EL1EVEN starts macOS 11.7.11 on it, with GPU acceleration and
with System Integrity Protection on. This page says how.

To try it, shut the virtual Mac down and run:

```bash
bigsur start --vz
```

## The platform for Linux

The framework has two platforms. The Mac platform has Apple's virtual graphics chip, and it does not start macOS 11. A different boot
ROM could change that, but the framework refuses one, even an unmodified copy of Apple's own:

```
Restricted devices require the com.apple.private.virtualization entitlement.
```

The generic platform is the one for Linux. It needs no private entitlement. It also does not know the macOS kernel, and it lacks two
devices that macOS needs: the graphics chip, and a small disk for NVRAM and keys.

## A kernel that looks like Linux

`VZLinuxBootLoader` takes an arm64 Linux kernel, puts it at the start of memory and jumps to it. A Linux kernel has a known header, with
`ARM\x64` at offset 56.

On a Mac, the firmware reads the kernel and its drivers from the disk, lays them out in memory and fills in the boot arguments. EL1EVEN
does that on the host, before the virtual Mac starts. [A small program](../src/vz/image/src/main.rs) uses the
[Ambrosia](https://github.com/steelbrain/ambrosia) firmware as a library and writes the finished memory to a file. The file begins with a
Linux header and [a few lines of assembly](../src/vz/image/src/start.s). They set the keys for pointer authentication, turn the MMU
and caches off, and jump to the kernel of Big Sur.

## Graphics from the host

Big Sur's graphics driver reads and writes registers of a chip that is not there. Each access causes an external abort. Our kernel
catches it and works out which register the driver wanted. It puts the request into memory that the host can see, and waits for the result.

[The host program](../src/vz/main.m) passes the request to Apple's ParavirtualizedGraphics. The driver does not notice the detour.

The two sides wake each other through a `VZCustomVirtioDevice`. This class is new in macOS 27, so `--vz` needs macOS 27 on the host.

## Devices with the wrong name

The small disk is a Virtio disk with Apple's PCI vendor ID. A custom device cannot choose that ID, so Apple's driver ignores it. EL1EVEN
points the device tree to an empty address for PCI configuration. The kernel catches those accesses too, reads the real
configuration, and changes the ID in the answer.

The USB keyboard and pointer have the opposite problem. They carry Apple's vendor ID with product IDs that Big Sur does not know, so its
driver leaves them alone. The kernel gives them another vendor ID.

![The first black screen, then a desktop that asks for its keyboard, then a calculator that shows 12345](making/vz.jpg)

Before that, macOS opened the assistant for keyboards that it does not know, as in the second picture.

## Two faults that took many starts to find

The first version started five times in a row without a problem. With more starts, the kernel stopped about once in seven.

- Our small disk answered TRIM requests with "not supported", which the protocol allows. When a request fails, Big Sur's disk
  driver frees it but does not wake the thread that waits for it. Later, something else wakes that thread at the wrong time. The disk now
  accepts TRIM.
- The host delivered an interrupt first and cleared its flag second. An interrupt that arrived in between was lost. The host now clears
  the flag first.

After the first fix, 20 starts in a row had no fault. After the second, 10 more had none.

## The clipboard and the shared folder

Virtualization.framework has a clipboard for guests, on a console port with a name. In Big Sur the port appears and opens, but no data
goes through, and the program that closes it waits forever. The cause is the order in Big Sur's driver. It tells the device that it is
ready, and sets up the queues of a named port after that. The Virtio standard wants the queues first. QEMU accepts the late queues and
the framework does not.

The driver has an older path for a console with one port and no name, and there the order is right. The framework offers that port as
`VZVirtioConsoleDeviceSerialPortConfiguration`. It refuses to connect its own clipboard to it, so EL1EVEN's host program speaks the
clipboard protocol itself.

The shared folder uses a Virtio socket. Big Sur has a driver for it, with one fault: after a single write of more than 64 KB, a busy
connection can stop for good. A [small program in the virtual Mac](../src/guest/relay.c) sits between NFS and the socket and writes
32 KB at a time.

## A network that stayed down

Once in a while the virtual Mac started without a network, and nothing inside it could bring the network back. Big Sur's network driver
says that it can filter multicast packets. The network device of the framework has no command for that, so it passes them all. When
Big Sur asked for the filter before it turned the network on, the driver refused, and the network stayed off. Most starts did this in
the other order.

It was easy to repeat in the end: turn the interface off and on again by hand. The kernel now corrects what the driver says.

## Speed

This is the time for the same loop, without Big Sur in between:

| Where | Seconds |
| --- | --- |
| On the Mac itself | 5.48 to 5.51 |
| Virtualization.framework | 5.48 to 5.58 |
| QEMU with Hypervisor.framework | 5.52 to 5.53 |

There is no speed to gain here. QEMU stays the default, because it has had more testing.

## Limits

- On the side of Virtualization.framework, all interfaces are public. A few interfaces of ParavirtualizedGraphics are not in Apple's SDK
  headers. An update of macOS can break the picture.
- The kernel and the graphics driver are changed, so this is not an untouched Big Sur.
- We tested it on one M5 MacBook Air with macOS 27.2. We did not test sleep or long use.
- The virtual Developer Transition Kit does not start this way.

We did not find another project that starts macOS 11 on Virtualization.framework. If you know an earlier one, please open an issue.
