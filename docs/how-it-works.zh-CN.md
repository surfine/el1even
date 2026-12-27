[返回 EL1EVEN](../README.zh-CN.md)

[English](how-it-works.md) | 简体中文

# EL1EVEN 的工作原理

`bigsur create` 自己制作磁盘。没有恢复的步骤，没有要一路点下去的安装器，也没有持续半小时的“大约还剩 1 分钟”。

![短片里的一页幻灯片，拆成四层：芯片、EL1EVEN、macOS Big Sur 和 App](layers.jpg)

1. 它从 Apple 的安装器里取出 macOS 11.7.11 的文件，做成系统卷。Apple 没有为这个版本提供恢复文件。下载的只是虚拟 Mac
   需要的部分。
2. 它把本项目编译的 XNU 和 Apple 映像里的驱动链接成一个内核。
3. 它划分磁盘，加入你的账户，然后启动虚拟 Mac 一次，完成设置。

系统卷里的文件都是 Apple 的原样，只有虚拟图形芯片的驱动除外。系统完整性保护保持开启。跟普通 Mac 不同的有四处：

- 内核来自 Apple 为 Big Sur 公开的源代码。我们为后来才有的虚拟硬件做了[改动](../patches/xnu.patch)，又为 Rosetta
  做了[一些改动](../patches/xnu-dtk.patch)，因为 Apple 公开源代码时去掉了那一部分。
- [`lib/gpupatch.py`](../lib/gpupatch.py) 修正 Big Sur 虚拟图形芯片驱动里的错误。不修的话，画面过一阵会冻住，或者显示旧的画面。
  每一处错误在文件里都有说明。
- [`lib/gpudriver.py`](../lib/gpudriver.py) 在程序会加载的那部分驱动里加了一个[小程序库](../src/readback.m)。没有它，程序从图形芯片
  读回图像时，可能拿到旧的或全黑的。
- 虚拟 Mac 由 QEMU 运行，我们为速度、Retina 和声音做了[改动](../patches/qemu.patch)。

DTK 要做的更多，因为它的系统比 Apple 的虚拟 Mac 驱动还早。[`lib/dtk.py`](../lib/dtk.py) 给它装上 11.7.11 的驱动和 DTK 的硬件描述。
内核也有[更多改动](../patches/xnu-dtk.patch)，好运行较旧的系统。QEMU 会在虚拟 Mac 运行每一页代码之前先检查一遍，把 A12Z
之后才有的指令藏起来。[另一个程序库](../src/dtk)对 Metal 做同样的事。如果用的是内部版本的副本，[`lib/dump.py`](../lib/dump.py)
会补回文件的所有者和保护标记，大多数副本都丢了这些。

用 `--vz` 时，[一个小程序](../src/vz/main.m)代替 QEMU。Virtualization.framework 只能启动 macOS 12 及以后的客户机，所以这个程序用的是它
启动 Linux 的那一部分。[另一个程序](../src/vz/image/src/main.rs)事先做完固件的工作，交给框架一份看起来像 Linux 内核的内存映像。
简单说，Big Sur 穿着企鹅装走了进去，门口没人问。框架的这一部分没有给 Mac 用的图形芯片，所以改过的内核把图形驱动的请求转给
第一个程序，再由它交给 Apple 的 ParavirtualizedGraphics。细节和限制见[这一页](virtualization-framework.zh-CN.md)。

## 成功之前是什么样子

![同一天的六个画面：全白的登录界面、全黑的登录界面、有壁纸的登录界面、壁纸中间有个黑洞、图标重影的访达窗口、正常的桌面](making/first-day.jpg)

这是 2026 年 12 月 24 日。[更多图片](making-of.zh-CN.md)记着其他部分是怎么做出来的，企鹅也在里面。
