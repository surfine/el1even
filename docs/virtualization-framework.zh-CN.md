[返回 EL1EVEN](../README.zh-CN.md)

[English](virtualization-framework.md) | 简体中文

# 在 Virtualization.framework 上运行 Big Sur

Apple 的 Virtualization.framework 从 macOS 12 起才能运行 macOS 客户机。EL1EVEN 让它运行 macOS 11.7.11，有 GPU 加速，系统完整性保护也开着。这一页讲怎么做。

想试的话，先把虚拟 Mac 关机，然后运行：

```bash
bigsur start --vz
```

## 给 Linux 用的平台

这个框架有两个平台。Mac 平台带 Apple 的虚拟图形芯片，不能启动 macOS 11。换一份启动 ROM 也许能改变这一点，但框架会拒绝，连 Apple 自己的原样副本也不行：

```
Restricted devices require the com.apple.private.virtualization entitlement.
```

通用平台是给 Linux 用的。它不需要私有授权（entitlement）。它也不认识 macOS 内核，还缺 macOS 需要的两个设备：图形芯片，以及一块存 NVRAM 和密钥的小磁盘。

## 一个看起来像 Linux 的内核

`VZLinuxBootLoader` 接收一个 arm64 Linux 内核，把它放到内存开头，然后跳过去。Linux 内核有一个已知的头部，偏移 56 处写着 `ARM\x64`。

在 Mac 上，固件从磁盘读取内核和它的驱动，把它们排进内存，再填好启动参数。EL1EVEN 在虚拟 Mac 启动之前，在宿主机上做完这些事。[一个小程序](../src/vz/image/src/main.rs) 把 [Ambrosia](https://github.com/steelbrain/ambrosia) 固件作为库使用，把做好的内存写进文件。文件开头是 Linux 头部和[几行汇编](../src/vz/image/src/start.s)。汇编设置指针认证的密钥，关掉 MMU 和缓存，然后跳到 Big Sur 的内核。

## 图形来自宿主机

Big Sur 的图形驱动读写的是一块并不存在的芯片的寄存器。每次访问都会触发外部中止（external abort）。我们的内核接住它，算出驱动要的是哪个寄存器。它把请求放进宿主机能看到的内存，然后等结果。

[宿主机上的程序](../src/vz/main.m) 把请求交给 Apple 的 ParavirtualizedGraphics。驱动察觉不到这一圈绕路。

两边通过一个 `VZCustomVirtioDevice` 互相唤醒。这个类是 macOS 27 新加的，所以 `--vz` 需要宿主机是 macOS 27。

## 名字不对的设备

那块小磁盘是 Virtio 磁盘，带着 Apple 的 PCI 厂商 ID。自定义设备不能选这个 ID，所以 Apple 的驱动会忽略它。EL1EVEN 在设备树里把 PCI 配置指向一个空地址。内核也接住这些访问，读出真正的配置，再把回答里的 ID 改掉。

USB 键盘和指针设备的问题正好相反。它们带着 Apple 的厂商 ID，产品 ID 却是 Big Sur 不认识的，所以它的驱动不理会它们。内核给它们换成另一个厂商 ID。

![先是黑屏，然后是要求识别键盘的桌面，再然后是显示 12345 的计算器](making/vz.jpg)

改好之前，macOS 会为它不认识的键盘打开设置助理，就像第二张图。

## 启动了很多次才找到的两个故障

第一个版本连续启动五次都没有问题。启动次数多了以后，内核大约每七次会停一次。

- 我们的小磁盘原先对 TRIM 请求回答“not supported”，协议允许这样。请求失败时，Big Sur 的磁盘驱动把它释放掉，却没有唤醒等它的线程。之后，别的什么东西在错误的时间唤醒了这个线程。现在磁盘接受 TRIM。
- 宿主机原先先发中断，后清标志位。夹在中间到达的中断就丢了。现在宿主机先清标志位。

修完第一个，连续 20 次启动都没出故障。修完第二个，又启动了 10 次，也没事。

## 剪贴板和共享文件夹

Virtualization.framework 有一个给客户机用的剪贴板，走一个带名字的控制台端口。在 Big Sur 里，这个端口会出现，也能打开，但没有数据通过，关闭它的程序会一直等下去。原因是 Big Sur 驱动里的顺序。它先告诉设备自己准备好了，然后才去设置带名字端口的队列。Virtio 标准要求先设置队列。QEMU 能接受后设置的队列，这个框架不接受。

驱动还有一条给单端口、无名字控制台用的旧路径，那条路上的顺序是对的。框架提供这个端口，叫 `VZVirtioConsoleDeviceSerialPortConfiguration`。它不肯把自己的剪贴板接到这个端口上，所以 EL1EVEN 的宿主机程序自己说剪贴板协议。

共享文件夹用的是 Virtio socket。Big Sur 有它的驱动，里面有一个毛病：一次写入超过 64 KB 之后，一条繁忙的连接可能永远停住。虚拟 Mac 里有一个[小程序](../src/guest/relay.c) 夹在 NFS 和 socket 之间，每次写 32 KB。

## 一直起不来的网络

虚拟 Mac 偶尔启动后没有网络，而且里面的程序都没法把网络弄回来。Big Sur 的网络驱动说它能过滤组播包。框架的网络设备没有这个命令，所以把所有包都放过去。Big Sur 先要求打开过滤，再打开网络，驱动就拒绝，网络一直关着。大多数时候，启动的顺序是反过来的。

最后要重现它很容易：手动把网卡关掉再打开。现在内核会改正驱动报告的内容。

## 速度

下面是在中间没有 Big Sur 的情况下，跑同一个循环的用时：

| 位置 | 秒 |
| --- | --- |
| 在 Mac 本身上 | 5.48 到 5.51 |
| Virtualization.framework | 5.48 到 5.58 |
| 用 Hypervisor.framework 的 QEMU | 5.52 到 5.53 |

这里没有速度可赚。QEMU 仍是默认选项，因为它测试得更多。

## 限制

- 在 Virtualization.framework 这一侧，所有接口都是公开的。ParavirtualizedGraphics 有几个接口不在 Apple 的 SDK 头文件里。macOS 一更新，画面就可能坏掉。
- 内核和图形驱动都改了，所以这不是原封不动的 Big Sur。
- 我们在一台 M5 MacBook Air 上测试，系统是 macOS 27.2。没有测试睡眠和长时间使用。
- 虚拟的 Developer Transition Kit 不能这样启动。

我们没有找到另一个在 Virtualization.framework 上启动 macOS 11 的项目。如果你知道更早的，请开一个 issue。
