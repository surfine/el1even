<h1 align="center">EL1EVEN</h1>

<p align="center"><b>在搭载 Apple 芯片的 Mac 上，运行虚拟的 Developer Transition Kit 和 macOS 11 Big Sur</b></p>

<p align="center">
  <a href="https://github.com/surfine/el1even/releases/latest"><img alt="最新版本" src="https://img.shields.io/github/v/release/surfine/el1even?label=release&color=0a84ff"></a>
  <a href="#安装"><img alt="需要 Apple 芯片和 macOS 27 或更新版本" src="https://img.shields.io/badge/host-macOS%2027%2B%2C%20Apple%20silicon-555"></a>
  <a href="LICENSE"><img alt="MIT 许可" src="https://img.shields.io/badge/license-MIT-555"></a>
</p>

<p align="center"><a href="README.md">English</a> | <b>简体中文</b></p>

<p align="center">
  <a href="https://www.bilibili.com/video/BV1T1SLzaELX/"><img src="docs/penguins.webp" width="820" alt="一个金色机器人打开一张 Big Sur 海岸的巨幅企鹅照片，觉得有点挤，然后又加了一只企鹅"></a>
  <br>
  <sub>我们重拍了 WWDC20 的 Mac 演示，画面就录自虚拟 DTK。<a href="https://www.bilibili.com/video/BV1T1SLzaELX/">在 B 站看完整短片</a>（4 分半）。</sub>
</p>

2020 年 6 月，Apple 借给开发者一台装着 iPad 芯片的 Mac mini，也就是 Developer Transition Kit（DTK），后来又收了回去。EL1EVEN
可以做一台虚拟的，连 A12Z 的限制也一起带上。今天的程序放到第一台 Apple 芯片的 Mac 上会怎样，你可以自己看。它还能做一台装着最后一版
Big Sur 的虚拟 Mac，留给日常使用。Apple 自家的虚拟化最早只支持到 macOS 12，这个项目支持到 11。

[DTK](#developer-transition-kit) | [Virtualization.framework](#用-virtualizationframework-运行-big-sur) | [安装](#安装) |
[移植软件](#把你的软件带到-dtk-上) | [使用](#使用) | [做不到的事](#做不到的事) | [文档](#文档) |
[下载](https://github.com/surfine/el1even/releases)

## Developer Transition Kit

![虚拟 DTK 的“关于本机”：版本 10.16 Beta，Apple Development Platform，Apple A12Z Bionic](docs/kit.jpg)

改掉“关于本机”里的名字很容易，难的是让新芯片守旧芯片的规矩。你的 Mac 认识 A12Z 之后才有的指令，遇到了会直接执行。所以我们改了这些：

- 虚拟 Mac 运行每一页代码之前，EL1EVEN 先检查一遍，把较新的指令藏起来。程序在 A12Z 上因为这些指令停下，在这里也会停下。其余的代码直接在你 Mac 的处理器上运行。
- Metal 报告的是 A12Z 的 GPU 家族和各项上限。Tile shader 和 ASTC 纹理都能用。
- 给 Intel Mac 写的程序能运行。Apple 公开 Big Sur 内核源码时，去掉了 Rosetta 需要的部分。我们参照 Apple 后来的内核补了回来，用的是 DTK 的 16 KB 内存页。AVX 不能用，跟 2020 年一样。

它怎样介绍自己，我们拿真机对照过。目前我们没有找到第二个能做虚拟 DTK 的项目。它能运行 macOS 11.0 beta 1 和 11.2.3，也能启动两个内部版本的副本，分别来自 2020 年 4 月和 6 月。系统要你自己准备，因为这个项目不转发 macOS 的文件。11.2.3 只要有 Apple 服务器上的地址就够了。

[DTK 那一页](docs/developer-transition-kit.zh-CN.md)写了系统从哪里来，以及虚拟 DTK 跟真机哪里不同。不要在 DTK 里运行你信不过的程序。这些旧系统的沙盒跟较新的内核配合不了。

## 用 Virtualization.framework 运行 Big Sur

![EL1EVEN 里的 Big Sur 11.7.11，开着“关于本机”窗口](docs/big-sur.jpg)

Apple 的这个框架不肯启动 macOS 12 之前的版本，却肯启动 Linux。EL1EVEN 就给它一份看起来像 Linux 内核的内存映像，Big Sur 穿着企鹅装走了进去。Metal 能用，系统完整性保护也开着。我们没有找到另一个这样启动 macOS 11 的项目。[这一页](docs/virtualization-framework.zh-CN.md)讲了具体做法。

运行 Big Sur 有两种方式。默认是 QEMU 加 Hypervisor.framework，因为我们对它测试得更多。加上 `--vz` 就改用 Virtualization.framework。在我们的处理器测试里，两种方式的用时跟 Mac 本身相差都不到 2%。

## 两台虚拟 Mac

| | Developer Transition Kit | Big Sur |
| --- | --- | --- |
| 用途 | 把软件带到 A12Z 的 Mac 上 | 日常使用 |
| macOS | 11.0 beta 1 或 11.2.3 | 11.7.11，最后一版 |
| macOS 的文件 | 恢复文件或它的地址，由你自己准备 | 自动从 Apple 下载 |
| 图形 | Metal，带着 A12Z 的限制 | Metal |
| 给 Intel Mac 写的程序 | 能运行，靠 Rosetta 2 | 能运行，靠 Rosetta 2 |
| 运行在 | QEMU 加 Hypervisor.framework | 同左，或 Virtualization.framework |

名字念 “eleven”。EL1 是 ARM 处理器上虚拟机内核运行的级别，正好能拼进 eleven。发现这一点的时候，我们得意了好一阵。

## Big Sur 有几个电灯开关

Big Sur 公开之前，新设计在 Apple 内部就挂在几个开关上。管窗口和图标的叫 Glade。控制中心和通知中心各有一个，都叫
Vapor。我们在 EL1EVEN 里启动了两个 Apple 内部版本，挨个试了一遍。

![同一个内部版本的两种样子。左边关掉 Glade，访达像 Catalina；右边打开 Glade，访达像 Big Sur](docs/glade.jpg)

这张图的左右两边都是 2020 年 6 月的 20A2314a。关掉 Glade 就是 Catalina，灰色标题栏，老图标。打开再重启，Big Sur
就在那里。磁盘上的文件写着这个开关是开的，也写着它是隐藏的，而系统不会打开隐藏的东西。新设计就在里面，标着“开”，谁也没看见。

<details>
<summary>Vapor，和 2020 年 4 月的版本</summary>

![三个菜单栏。左边是新设计配旧通知中心；中间是 6 月的控制中心；右边是 4 月的控制中心，上面还是 Catalina 的灰色菜单栏](docs/vapor.jpg)

Vapor 不依赖 Glade，所以新旧可以混搭。右边是 2020 年 4 月的 20A2261g：菜单栏还是 Catalina 那条灰的，下面却弹出了能用的控制中心，比外界第一次见到它早了两个月。

- 4 月版管 Glade 叫 `NSApplicationGatherMetrics`，听起来是 macOS 里最无聊的东西，也许这正是目的。它还要配合另一个设置才有反应。Vapor 那时已经叫 Vapor 了。
- 在“终端”里，4 月版还自称“Mac OS X”，版本号是 10.16。到 6 月改叫“macOS”，版本号仍是 10.16。
- “应用程序”里全是 Apple 的内部工具，有 Bloodhound、Cauldron，还有 Crash Test Dummy。“关于本机”里的处理器是 0 MHz，相当谦虚。

![20A2261g，外观还是 Catalina，“应用程序”里全是 Apple 的内部 App，“关于本机”写着版本 10.16](docs/internal-apps.jpg)

</details>

公开的 beta 1 里还留着这些开关，所以你可以在那里关掉新设计，做法见 [Glade 和 Vapor](docs/glade.zh-CN.md)。[mojave](https://forum.370.network/viewtopic.php?t=57) 在 2025 年 1 月写过 6 月版里的这两个开关。在 beta 1 里关掉 Glade 的办法来自
[TheBobPony](https://x.com/TheBobPony/status/1972605516795818072)。

## 安装

你需要：

- 一台搭载 Apple 芯片的 Mac，系统是 macOS 27 或更新版本。我们的测试实验室目前是一台 M5 MacBook Air，macOS 27.2。它没有风扇，但它有我们
- 每台虚拟 Mac 50 GB 可用空间。情怀是很重的
- Apple 的命令行工具（没装的话，安装程序会提示你装）

想要装着 macOS 11.2.3 的 DTK，打开“终端”，粘贴下面几行。它们需要 [Homebrew](https://brew.sh)：

```bash
brew install blacktop/tap/ipsw
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | \
  bash -s -- --dtk "$(ipsw download ipsw --macos --build 20D91 --urls)"
```

想要 Big Sur，一行就够：

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash
```

两台可以都装。安装程序会问你虚拟 Mac 的账户名和密码，然后从 Apple 下载 macOS，做好磁盘，启动虚拟 Mac。DTK 要下载 12.2 GB，外加
1.7 GB 驱动；Big Sur 是 9.3 GB。整个过程不需要管理员密码。下载中断了，就把同一条命令再运行一次。它会接着下载，并且绝口不提这件事。

## 把你的软件带到 DTK 上

真的 DTK 还能用，只是很多新软件在上面跑不起来。现在的编译器默认面向 M1，A12Z 遇到不认识的指令，程序当场就停。系统也停在
macOS 11.2.3。有源代码的话，这两个问题都能解决。

[**移植指南**](skills/port-to-dtk/SKILL.zh-CN.md)讲了 C、C++、Swift、Rust、Go 和网页 App 的做法。内容来自我们搬上真机的两个 App，以及虚拟 DTK 上的测试。附带的检查工具能找出 A12Z 没有的指令，用它不需要 DTK：

```bash
git clone https://github.com/surfine/el1even
python3 el1even/skills/port-to-dtk/scripts/check.py /Applications/Some.app
```

没有源代码，也可以用[一个脚本](skills/port-to-dtk/references/closed-source.zh-CN.md)修改 App 的副本。小 App 常常能这样启动，新的大型 App 往往不行。支持 iOS 14 的 iPhone 和 iPad App 也有机会启动，前提是没有被 App Store 加密。

这份指南也是给编程助手用的 skill。用 Claude Code 的话，复制过去就行：

```bash
mkdir -p ~/.claude/skills && cp -R el1even/skills/port-to-dtk ~/.claude/skills/
```

然后说：“把这个 App 移植到 DTK。”

如果你有真的 DTK，**千万不要抹掉它**。[有机主反映](https://blog.crystall1ne.dev/posts/2024/12/18/activating-after-death.html)，从 2024 年 12 月起，抹掉的 DTK 无法再次激活。[dtk-guard.sh](docs/developer-transition-kit.zh-CN.md#让真的-dtk-联网) 可以不让它联系 Apple，[几个监控工具的补丁](monitors/README.zh-CN.md)能显示
A12Z 的频率和功耗。

## 使用

在你个人文件夹的“应用程序”里打开 **Developer Transition Kit** 或 **Big Sur**。要关机，就在窗口里的苹果菜单选“关机”。在“终端”里也能操作：

```bash
bigsur start --dtk    # start the virtual kit
bigsur start          # start Big Sur
bigsur start --vz     # start Big Sur on Virtualization.framework
bigsur clone vm test  # make a copy with the name "test"
bigsur report         # write a file that helps to find a fault
```

这五条依次是：启动虚拟 DTK，启动 Big Sur，用 Virtualization.framework 启动 Big Sur，做一个叫 `test` 的副本，写一份方便查问题的报告。

要跟 Big Sur 共享文件夹和剪贴板，先把它关机，然后：

```bash
mkdir -p ~/Shared
bigsur set vm --share ~/Shared --clipboard
bigsur start vm
```

![虚拟 Mac 的访达里开着 Shared 文件夹，里面是另一台 Mac 上的图片](docs/shared-folder.jpg)

给 Intel Mac 写的程序也能运行，靠的是 Apple 自己的 Rosetta 2。第一次打开这类程序时，macOS 会问你要不要安装。

![虚拟 Mac 上的两个 Intel 程序：Shipyard 里的飞船舰桥，和 Canyon 里的丛林石门](docs/intel-apps.jpg)

[全部命令和选项](docs/usage.zh-CN.md)另有一页，那里还有远程登录、脚本和共享的更多细节。

## 做不到的事

我们宁愿你在这里读到，也不想你半夜才发现。

- 没有麦克风、摄像头、蓝牙和 Wi-Fi。网络在虚拟 Mac 里看起来像有线网。好处是，视频通话时谁也看不见你。
- 两台 Mac 之间可以拷贝粘贴文字，图片和文件不行。请用共享文件夹。
- 不能保存运行中的状态。请像真 Mac 一样关机。
- 虚拟 Mac 里的“软件更新”装不了新的 macOS。想要新的 macOS，你面前就有一台。
- 如果你自己 Mac 的图形进程崩溃，虚拟 Mac 可能会没有反应。关掉窗口，再启动一次。

## 文档

| 页面 | 内容 |
| --- | --- |
| [Developer Transition Kit](docs/developer-transition-kit.zh-CN.md) | 系统从哪里来、哪些跟真机一样、内部版本、`dtk-guard.sh` |
| [移植指南](skills/port-to-dtk/SKILL.zh-CN.md) | 怎样为 A12Z 和 macOS 11 编译或改造程序 |
| [在 Virtualization.framework 上运行 Big Sur](docs/virtualization-framework.zh-CN.md) | 一个从 macOS 12 起步的框架，怎样启动 macOS 11 |
| [使用 EL1EVEN](docs/usage.zh-CN.md) | 全部命令、选项、共享、副本、远程登录、Rosetta |
| [排错说明](docs/troubleshooting.zh-CN.md) | 各种提示是什么意思，以及编程助手帮你时要守的规矩 |
| [EL1EVEN 的工作原理](docs/how-it-works.zh-CN.md) | 磁盘、内核、图形驱动和固件 |
| [Glade 和 Vapor](docs/glade.zh-CN.md) | Big Sur 新设计的开关，在三个版本里的样子 |
| [制作过程中的图片](docs/making-of.zh-CN.md) | 白屏、黑屏和企鹅 |
| [短片是怎样做的](film/README.zh-CN.md) | 画企鹅和机器人、写配乐的程序 |
| [处理器监控工具](monitors/README.zh-CN.md) | 让 mactop、macmon、pumas 和 asitop 在 macOS 11 上运行的补丁 |

## 帮助和反馈

如果安装没有完成，把同一条命令再运行一次，不会重新下载 macOS。如果窗口黑了一分钟以上，那不是深色模式。关掉它，运行
`bigsur start --verbose`，等一分钟，再运行 `bigsur report`。[排错说明](docs/troubleshooting.zh-CN.md)教你怎么读这份报告。

要反馈问题，请开一个 [issue](https://github.com/surfine/el1even/issues)，附上报告，中文也可以。`bigsur` 会去掉你的名字和序列号，但日志里可能还有别的私人内容。请先自己看一遍。

## 自己编译

你需要 Xcode 27、Homebrew 和 [Rust](https://rustup.rs)。

```bash
brew install ninja pkgconf glib pixman libslirp dtc nettle spice-protocol
./build.sh
./bigsur create
```

`./build.sh package` 会在 `dist/` 里生成发行用的文件。

## 致谢

最难的部分是这些人做的，我们站在他们的肩膀上：

- [steelbrain](https://github.com/steelbrain) 让 macOS 在 QEMU 的 `vmapple` 机器上启动，还写了
  [Ambrosia](https://github.com/steelbrain/ambrosia) 固件。`--vz` 也用它。
- [QEMU](https://www.qemu.org) 项目，以及做出 `vmapple` 机器和半虚拟化图形设备的 Alexander Graf 和 Phil Dennis-Jordan。
- [unfs3](https://github.com/unfs3/unfs3) 负责共享文件夹，我们做了[改动](patches/unfs3.patch)。
- Apple 公开了 [XNU](https://github.com/apple-oss-distributions/xnu)。内核里跟 Rosetta 有关的行为参照了较新的 8792 版。
- [mojave](https://forum.370.network/viewtopic.php?t=57) 写过内部版本里的 Glade 和 Vapor，[TheBobPony](https://x.com/TheBobPony)
  找到了在 beta 1 里关掉 Glade 的办法。
- [blacktop](https://github.com/blacktop) 做了 `ipsw`。[AppleDB](https://appledb.dev) 记得 Apple 忘掉的东西。

还要感谢没有让 DTK 被遗忘的人：

- [Kosutami](https://x.com/Kosutami_Ito) 花了很多时间提取它的早期版本，并在 2023 年展示了 20A2261g。
- [dosdude1](https://x.com/dosdude1) [修好了几台](https://x.com/dosdude1/status/1790897041209467312)被 Apple 切坏的 DTK。
- [crystall1nedev](https://github.com/crystall1nedev) 记下了真的 DTK 能做什么、不能做什么。自己那台恢复系统后无法激活，又跟大家一起[查出了原因](https://blog.crystall1ne.dev/posts/2024/12/18/activating-after-death.html)。我们劝你千万不要抹掉 DTK，依据就是这些记录。
- AppleInternal 社群里还有很多人在保存、研究和记录这些机器。如果漏了你的名字，请告诉我们。

短片里的 Mac 画面是真实录屏，机器人和企鹅是电脑动画，人声是合成的。没有企鹅被要求保持社交距离。

## 许可

本项目的代码使用 [MIT 许可](LICENSE)。补丁和发行包里的程序，使用 [licenses](licenses/README.zh-CN.md) 里列出的许可。
