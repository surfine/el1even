# EL1EVEN

[English](README.md) | 简体中文

在搭载 Apple 芯片的 Mac 上，用虚拟机运行 macOS 11 Big Sur。Apple 自家的虚拟化最早只支持到
macOS 12，这个项目支持到 11。

[![一个金色机器人打开一张 Big Sur 海岸的巨幅企鹅照片，觉得有点挤，然后又加了一只企鹅](docs/penguins.webp)](https://www.bilibili.com/video/BV1T1SLzaELX/)

**[在 B 站看完整短片](https://www.bilibili.com/video/BV1T1SLzaELX/)**（4 分半）。我们在虚拟机里重拍了 WWDC20 的
Mac 演示。Mac 画面是真实录屏，机器人和企鹅是电脑动画，人声是合成的。没有企鹅被要求保持社交距离。
画企鹅和写配乐的程序都在 [film](film)（英文）。

这里有两台虚拟 Mac：

- **Big Sur 11.7.11**，Big Sur 的最后一版，适合日常使用。支持 Metal 图形、网络、声音和 Retina 屏幕。
  [一行命令](#安装)就能装好，macOS 的文件直接从 Apple 下载。
- **Developer Transition Kit（DTK）**，2020 年那台装着 iPad 芯片的 Mac mini。真机有的限制它也有，所以你可以用它
  [把今天的软件带回 DTK](#把你的软件带到-dtk-上)。

![EL1EVEN 里的 Big Sur 11.7.11，开着“关于本机”窗口](docs/big-sur.jpg)

**快速跳转：**[安装](#安装) | [使用](#使用) | [共享文件](#共享文件和剪贴板) | [DTK](#developer-transition-kit) |
[移植软件](#把你的软件带到-dtk-上) | [做不到的事](#做不到的事) | [出了问题](#出了问题) | [工作原理](#工作原理)

名字念 “eleven”。EL1 是 ARM 处理器上虚拟机内核运行的级别，正好能拼进 eleven。发现这一点的时候，我们得意了好一阵。

## Big Sur 有几个电灯开关

Big Sur 公开之前，新设计在 Apple 内部就挂在几个开关上。管窗口和图标的叫 Glade。控制中心和通知中心各有一个，都叫
Vapor。我们在 EL1EVEN 里启动了两个 Apple 内部版本，挨个试了一遍。

![同一个内部版本的两种样子。左边关掉 Glade，访达像 Catalina；右边打开 Glade，访达像 Big Sur](docs/glade.jpg)

这张图的左右两边都是 2020 年 6 月的 20A2314a。关掉 Glade 就是 Catalina，灰色标题栏，老图标。打开再重启，Big Sur
就在那里。程序坞没等它，两边都已经是新形状。

![三个菜单栏。左边是新设计配旧通知中心；中间是 6 月的控制中心；右边是 4 月的控制中心，上面还是 Catalina 的灰色菜单栏](docs/vapor.jpg)

Vapor 不依赖 Glade，所以新旧可以混搭。右边是 2020 年 4 月的 20A2261g：菜单栏还是 Catalina 那条灰的，下面却弹出了
能用的控制中心，比外界第一次见到它早了两个月。

- 6 月版磁盘上的文件写着，Glade 和 Vapor 都是开的。文件也写着它们是隐藏的，而系统不会打开隐藏的东西。
  新设计就在里面，标着“开”，谁也没看见。
- 4 月版管 Glade 叫 `NSApplicationGatherMetrics`，听起来是 macOS 里最无聊的东西，也许这正是目的。它还要配合另一个设置才有反应。
  Vapor 那时已经叫 Vapor 了。
- 4 月版还自称“Mac OS X”，版本号是 10.16。到 6 月改叫“macOS”，版本号仍是 10.16。
- 公开的 beta 1 里还留着这些开关，所以你可以在那里关掉新设计。TheBobPony
  [说](https://x.com/TheBobPony/status/2086975850411397458)，到 beta 5，Glade 已经不起作用了。

[mojave](https://forum.370.network/viewtopic.php?t=57) 在 2025 年 1 月写过 6 月版里的 Glade 和 Vapor。在 beta 1 里关掉 Glade 的办法来自
[TheBobPony](https://x.com/TheBobPony/status/1972605516795818072)。

<details>
<summary>自己试试</summary>

你需要在[虚拟 DTK](#developer-transition-kit) 上装 beta 1。想回到 Catalina，就在 DTK 里打开“终端”：

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:Glade:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

想去掉控制中心、换回旧的通知中心，用这几行：

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :ControlCenter:Vapor:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
sudo /usr/libexec/PlistBuddy -c "Add :NotificationCenter:Vapor:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

然后重启。想换回 Big Sur，删掉 `Global.plist` 再重启。

在 20A2314a 上，把同样的命令里的 `false` 换成 `true`，就能打开新设计。在 20A2261g 上，Vapor 的用法一样，Glade 则是另一个名字，
还要多一个设置：

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:NSApplicationGatherMetrics:Enabled bool true" /Library/Preferences/FeatureFlags/Global.plist
defaults write -g NSApplicationEnableMetricsGathering -bool true
```

20A2261g 的 App 会保留老图标。

</details>

更多细节见 [Glade 和 Vapor](docs/glade.md)（英文），里面有 4 月版新窗口的图。

## 把你的软件带到 DTK 上

真的 DTK 还能用，只是很多新软件在上面跑不起来。现在的编译器默认面向 M1，A12Z 遇到不认识的指令，程序当场就停。系统也停在
macOS 11.2.3。有源代码的话，这两个问题都能解决。没有源代码，也可以用[一个脚本](skills/port-to-dtk/references/closed-source.md)
修改 App 的副本。小 App 常常能这样启动，新的大型 App 往往不行，那一页写了每一类大概会怎样。支持 iOS 14 的 iPhone 和 iPad App
也有机会启动，前提是没有被 App Store 加密。

**[移植指南](skills/port-to-dtk/SKILL.md)**（英文）讲了 C、C++、Swift、Rust、Go 和网页 App 的做法。内容来自我们搬上真机的两个 App，
以及虚拟 DTK 上的测试。附带的检查工具能找出 A12Z 没有的指令，用它不需要 DTK：

```bash
git clone https://github.com/surfine/el1even
python3 el1even/skills/port-to-dtk/scripts/check.py /Applications/Some.app
```

这份指南也是给编程助手用的 skill。用 Claude Code 的话，复制过去就行：

```bash
mkdir -p ~/.claude/skills && cp -R el1even/skills/port-to-dtk ~/.claude/skills/
```

然后说：“把这个 App 移植到 DTK。”

### 让真的 DTK 联网

有机主反映，从 2024 年 12 月起，抹掉的 DTK 无法再次激活。所以**千万不要抹掉你的 DTK**。据我们所知，还没有哪台 DTK 因为联网而不能用。
如果你还是不想让它联系 Apple，就把 [dtk-guard.sh](guest/dtk-guard.sh) 复制到 DTK 上：

```bash
sudo ./dtk-guard.sh on
```

它会屏蔽 Apple 拥有的全部地址，App Store、iCloud、iMessage 和 Apple 的安全更新也会一起停用。`on --names` 只屏蔽激活、软件更新和
诊断报告。`status` 显示屏蔽了什么，`off` 取消屏蔽。

它在恢复模式里不起作用。要管住恢复模式，请在路由器上屏蔽 `./dtk-guard.sh hosts` 列出的域名。代理和 VPN 会绕过这两种屏蔽。
这个脚本我们只在虚拟 DTK 上测试过。

想看 A12Z 的频率和功耗，可以用[给 mactop、macmon、pumas 和 asitop 的补丁](monitors)（英文）。那里还有一个脚本，能帮到其他读取
`powermetrics` 报告的程序。

## 安装

你需要：

- 一台搭载 Apple 芯片的 Mac，系统是 macOS 27 或更新版本。我们的测试实验室目前是一台 M5 MacBook Air，macOS 27.2。
  它没有风扇，但它有我们
- 50 GB 可用空间。情怀是很重的
- Apple 的命令行工具（没装的话，安装程序会提示你装）

打开“终端”，粘贴这一行：

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash
```

安装程序会问你虚拟 Mac 的账户名和密码，然后从 Apple 下载 macOS（9.3 GB），做好磁盘，启动 Big Sur。整个过程不需要管理员密码。
下载中断了，就把同一行再运行一次。它会接着下载，并且绝口不提这件事。

## 使用

在你个人文件夹的“应用程序”里打开 **Big Sur**。要关机，就在窗口里的苹果菜单选“关机”。

在“终端”里也能操作，命令叫 `bigsur`：

| 命令 | 作用 |
| --- | --- |
| `bigsur start` | 启动虚拟 Mac |
| `bigsur start --vz` | 用 Apple 的 Virtualization.framework 启动，不用 QEMU |
| `bigsur set vm --share ~/Shared --clipboard` | [共享文件夹和剪贴板](#共享文件和剪贴板) |
| `bigsur update` | 换上最新的内核和图形驱动。装了新版 el1even 之后运行一次 |
| `bigsur stop` | 关机。需要先开启[远程登录](#副本脚本和远程登录) |
| `bigsur clone vm test` | 做一个叫 `test` 的副本 |
| `bigsur list` | 列出你的虚拟 Mac |
| `bigsur exec vm sw_vers` | 在虚拟 Mac 里运行命令。也需要[远程登录](#副本脚本和远程登录) |
| `bigsur report` | 写一份方便查问题的报告 |
| `bigsur delete` | 删除虚拟 Mac 和里面的所有文件 |

普通的虚拟 Mac 叫 `vm`，DTK 叫 `dtk`。名字写在命令后面，例如 `bigsur start test`。不写名字就是 `vm`。

如果“终端”找不到 `bigsur`，就用 `~/.local/bin/bigsur`。

<details>
<summary>磁盘大小、内存和其他选项</summary>

创建虚拟 Mac 的时候可以选大小。把选项加在安装命令后面：

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash -s -- --size 128 --memory 8 --cpus 4
```

如果你有 Apple 的 11.7.11 `InstallAssistant.pkg`，加上 `--installer` 和它的路径，`bigsur` 就不会重新下载那些文件。

`bigsur create --help` 列出全部选项。`--dir` 可以把虚拟 Mac 放到另一个磁盘，之后的命令也要带同样的 `--dir`。`clone` 和 `exec`
则直接用路径代替名字。macOS 可能会问一次，是否允许使用那个磁盘上的文件。

</details>

### 共享文件和剪贴板

建一个文件夹放文件，再打开你要的功能。下次启动时生效：

```bash
mkdir -p ~/Shared
bigsur set vm --share ~/Shared --clipboard
bigsur start vm
```

这个文件夹在访达里叫 **Shared**，在“终端”里是 `/Volumes/Shared`。在一台 Mac 上拷贝的文字，可以在另一台粘贴。如果虚拟 Mac 是用
0.5.0 或更早的版本做的，先关机，再运行 `bigsur update`。

App 第一次打开这个文件夹时，macOS 会问它能不能使用网络宗卷上的文件。点“好”。

<details>
<summary>共享的更多细节</summary>

- 虚拟 Mac 里的任何程序都能读取、修改和删除这个文件夹里的文件。所以请共享放副本的文件夹，不要共享你的“文稿”。
  在 `--share` 后面加 `--read-only`，就只能读取。
- `--no-share` 和 `--no-clipboard` 关掉它们。`bigsur set vm` 显示开了什么。
- 剪贴板只支持文字，最多 1 MB。两台 Mac 都能读到对方拷贝的内容，密码也一样。
- `bigsur exec` 运行的命令打不开这个文件夹，因为那时 macOS 找不到人可以问。改用 [`tar`](#副本脚本和远程登录) 复制文件。
- macOS 会用 `._` 开头的文件保存标签和其他附加信息，你可以在自己的 Mac 上删掉。
- 这两个功能在 `--vz` 下也能用。
- 共享文件夹不会在你的 Mac 上打开任何端口。提供文件的程序碰不到这个文件夹以外的文件。

</details>

### 副本、脚本和远程登录

做有风险的事之前，先做个副本。副本马上就好，之后改动的部分才占空间：

```bash
bigsur clone vm test
```

`exec` 和 `stop` 要用 macOS 11 的“远程登录”，它默认是关的。先把虚拟 Mac 关机，再打开它：

```bash
bigsur update vm --ssh
```

然后全程都可以交给脚本：

```bash
bigsur start test --no-graphics
bigsur exec --wait 90 test sw_vers
bigsur stop test
```

<details>
<summary>这些命令的更多细节</summary>

名字和选项尽量跟 [tart](https://github.com/openai/tart) 一致。

- `exec` 以虚拟 Mac 的用户身份运行命令，并返回同样的退出状态。`-i` 传入标准输入，`-t` 给命令一个终端。要用管道或变量，就写
  `sh -c '...'`。
- 复制文件进去：`tar cf - Some.app | bigsur exec -i vm tar xf -`。文件会放在个人文件夹。
- `stop` 不会保存打开的文稿。虚拟 Mac 没有反应时，`--force` 会立刻停掉它，相当于拔电源。
- 用 QEMU 时，只有你 Mac 上的程序能连到远程登录。用 `--vz` 时，虚拟 Mac 有自己的地址，`bigsur ip` 会显示出来。
- 远程登录用的是 `bigsur` 为这台虚拟 Mac 生成的密钥。能读取它那个文件夹的人，都能登录。密码也能用，跟普通 Mac 的远程登录一样。
- `bigsur update vm --no-ssh` 把它关掉。
- 副本的账户、密码和密钥都跟原来的一样。
- DTK 的 11.0 beta 1 和内部版本不支持远程登录。

</details>

<details>
<summary>用 Apple 的 Virtualization.framework 启动</summary>

`bigsur` 平常用 QEMU 运行虚拟 Mac。`bigsur start --vz` 会改用 Apple 的 Virtualization.framework 运行同一台虚拟 Mac。
它只用这个框架的公开接口，系统完整性保护保持开启。这个功能比较新，测试比 QEMU 少。按我们的测量，两者速度差不多。

这个选项只管这一次启动，每次都可以换。换之前先把虚拟 Mac 关机。如果它是用旧版 el1even 做的，第一次用 `--vz` 之前先运行一次
`bigsur update`。

关窗口的时候，`bigsur` 会先问你，再停掉虚拟 Mac。这等于长按真 Mac 的电源键，没保存的文稿下场也一样。

</details>

## 给 Intel Mac 写的程序

能运行，靠的是 Apple 自己的 Rosetta 2。第一次打开这类程序时，macOS 会问你要不要安装，点“安装”。也可以在虚拟 Mac 里打开“终端”：

```bash
softwareupdate --install-rosetta --agree-to-license
```

Rosetta 直接来自 Apple，许可协议是你和 Apple 之间的事。如果虚拟 Mac 是用 0.2.0 或更早的版本做的，先把它关机，再在你自己的 Mac 上运行
`bigsur update`。下面的 DTK 则是 `bigsur update --dtk`。

## Developer Transition Kit

2020 年 6 月，Apple 借给开发者一台装着 iPad 芯片的 Mac mini，后来又收了回去。`bigsur` 可以做一台虚拟的。它自称 `ADP3,2`，芯片是 A12Z。
A12Z 会报非法指令的地方，它也会报。

系统要你自己准备。这个项目不带 macOS 的文件，也不转发。

| macOS | 从哪里来 | Rosetta |
| --- | --- | --- |
| 11.0 beta 1（20A5299w），短片里用的那个 | [Internet Archive](https://archive.org/details/UniversalMac_11.0_20A5299w_Restore.ipsw) 或 [BetaArchive](https://www.betaarchive.com/database//view_release.php?uuid=096e119d-b2bc-4c14-900f-5b36ccf1fd2d) 上的恢复文件。Apple 自己的链接[已经失效](https://appledb.dev/firmware/macOS/20A5299w.html) | 文件里自带 |
| 11.2.3（20D91） | 还在 Apple 的服务器上，用 [`ipsw`](https://github.com/blacktop/ipsw) 可以找到地址 | [从 Apple 安装](#给-intel-mac-写的程序) |
| 10.16（20A2261g 和 20A2314a） | 没有地方可以下载，Apple 从未发布。如果你有 DTK 磁盘的副本，`bigsur` 可以用它 | 没有测试 |

那两个存档网站跟 Apple、跟这个项目都没有关系，从那里下载风险自负。使用之前，请跟我们这份文件的 SHA-256 比对：

```
e05ca3bb7b64e529864cdb6bf4f6bb34571c88516f00aea4fce9e15e86f038d3
```

先安装 el1even，再做虚拟 DTK。用 beta 的话，给出文件的路径：

```bash
bigsur create --dtk ~/Downloads/UniversalMac_11.0_20A5299w_Restore.ipsw
```

用 11.2.3 的话，有地址就够了。`bigsur` 只从里面下载系统（12.2 GB）：

```bash
brew install blacktop/tap/ipsw
bigsur create --dtk "$(ipsw download ipsw --macos --build 20D91 --urls)"
```

每台 DTK 还需要 11.7.11 的驱动，`bigsur` 会从 Apple 下载（1.7 GB）。DTK 跟普通的虚拟 Mac 并存，有自己的 App，叫
**Developer Transition Kit**。在“终端”里，给 `start`、`update` 和 `delete` 加上 `--dtk`。

如果你还没装 el1even，又只想要 DTK，就在安装命令后面加上 `--dtk` 和路径。

不要在 DTK 里运行你信不过的程序。这些旧系统的沙盒跟较新的内核配合不了，App 能碰到的东西比应有的多。

<details>
<summary>哪些跟真机一样，哪些做不到</summary>

跟真机一样的：

- Metal 报告的是 A12Z 的 GPU 系列和限制。Tile shader 和 ASTC 纹理可用。
- 内存以 16 KB 为一页，Rosetta 也一样。程序不能运行虚拟机。
- 能运行给 Intel Mac 写的程序，但不支持 AVX，跟 2020 年一样。

跟真机不一样的：

- 对没有对齐的数据做原子操作，这里可以，A12Z 上会失败。
- 32 位浮点纹理的过滤可以用，虽然 Metal 说不行。
- 有的程序把同一页内存既当代码又当数据，每秒改动几千次。这种内存页里，较新的指令可能会多留一会儿。
- 速度是你这台 Mac 的速度。也没有 A12Z 的安全隔区。
- 不能用 `--vz`。

</details>

<details>
<summary>启动内部版本的副本</summary>

`--dtk` 也接受 DTK 的磁盘映像（`.dmg`），或者装着它的文件的文件夹：

```bash
bigsur create --dtk ~/Desktop/kit.dmg
```

- 只支持 20A2261g 和 20A2314a。其他版本会停下来并显示提示。
- `bigsur` 只读取系统，不复制账户和文稿，也不改动你的映像。你会得到一个新账户。
- 需要 100 GB 可用空间，复制可能要半小时。
- 这些版本会去找 Apple 内部的服务器，所以这台虚拟 DTK 没有网络。
- 我们测试了桌面、访达、“终端”和 Metal。其他地方有毛病很正常，Apple 自己也没做完。

副本从哪里来、你能不能用，由你自己负责。请不要向我们要。

</details>

## 做不到的事

我们宁愿你在这里读到，也不想你半夜才发现。

- 没有麦克风、摄像头、蓝牙和 Wi-Fi。网络在虚拟 Mac 里看起来像有线网。好处是，视频通话时谁也看不见你。
- 两台 Mac 之间可以拷贝粘贴文字，图片和文件不行。请用共享文件夹。
- 不能保存运行中的状态。请像真 Mac 一样关机。
- 虚拟 Mac 里的“软件更新”装不了新的 macOS。想要新的 macOS，你面前就有一台。
- 如果你自己 Mac 的图形进程崩溃，虚拟 Mac 可能会没有反应。关掉窗口，再启动一次。

## 出了问题

**安装没有完成。** 把同一条命令再运行一次，不会重新下载 macOS。提示里会写日志文件的名字。

**窗口黑了一分钟以上。** 那不是深色模式。关掉它，运行 `bigsur start --verbose`，等一分钟，再运行 `bigsur report`。

**别的问题，或者想知道原因。** `bigsur report` 会写一份文件，里面有设置、日志和虚拟 Mac 里最近的崩溃报告。DTK 要加 `--dtk`。
[排错说明](docs/troubleshooting.md)（英文）教你怎么读。用编程助手的话，把那一页交给它，上面也写了助手不能碰什么。

**要反馈问题，** 请开一个 [issue](https://github.com/surfine/el1even/issues)，附上报告，中文也可以。`bigsur` 会去掉你的名字和序列号，
但日志里可能还有别的私人内容。请先自己看一遍。

## 工作原理

`bigsur create` 自己制作磁盘。没有恢复的步骤，没有要一路点下去的安装器，也没有持续半小时的“大约还剩 1 分钟”。

<details>
<summary>详细版本</summary>

1. 它从 Apple 的安装器里取出 macOS 11.7.11 的文件，做成系统卷。Apple 没有为这个版本提供恢复文件。下载的只是虚拟 Mac
   需要的部分。
2. 它把本项目编译的 XNU 和 Apple 映像里的驱动链接成一个内核。
3. 它划分磁盘，加入你的账户，然后启动虚拟 Mac 一次，完成设置。

系统卷里的文件都是 Apple 的原样，只有虚拟图形芯片的驱动除外。系统完整性保护保持开启。跟普通 Mac 不同的有四处：

- 内核来自 Apple 为 Big Sur 公开的源代码。我们为后来才有的虚拟硬件做了[改动](patches/xnu.patch)，又为 Rosetta
  做了[一些改动](patches/xnu-dtk.patch)，因为 Apple 公开源代码时去掉了那一部分。
- [`lib/gpupatch.py`](lib/gpupatch.py) 修正 Big Sur 虚拟图形芯片驱动里的错误。不修的话，画面过一阵会冻住，或者显示旧的画面。
  每一处错误在文件里都有说明。
- [`lib/gpudriver.py`](lib/gpudriver.py) 在程序会加载的那部分驱动里加了一个[小程序库](src/readback.m)。没有它，程序从图形芯片
  读回图像时，可能拿到旧的或全黑的。
- 虚拟 Mac 由 QEMU 运行，我们为速度、Retina 和声音做了[改动](patches/qemu.patch)。

DTK 要做的更多，因为它的系统比 Apple 的虚拟 Mac 驱动还早。[`lib/dtk.py`](lib/dtk.py) 给它装上 11.7.11 的驱动和 DTK 的硬件描述。
内核也有[更多改动](patches/xnu-dtk.patch)，好运行较旧的系统。QEMU 会在虚拟 Mac 运行每一页代码之前先检查一遍，把 A12Z
之后才有的指令藏起来。[另一个程序库](src/dtk)对 Metal 做同样的事。如果用的是内部版本的副本，[`lib/dump.py`](lib/dump.py)
会补回文件的所有者和保护标记，大多数副本都丢了这些。

用 `--vz` 时，[一个小程序](src/vz/main.m)代替 QEMU。Virtualization.framework 只能启动 macOS 12 及以后的客户机，所以这个程序用的是它
启动 Linux 的那一部分。[另一个程序](src/vz/image/src/main.rs)事先做完固件的工作，交给框架一份看起来像 Linux 内核的内存映像。
简单说，Big Sur 穿着企鹅装走了进去，门口没人问。框架的这一部分没有给 Mac 用的图形芯片，所以改过的内核把图形驱动的请求转给
第一个程序，再由它交给 Apple 的 ParavirtualizedGraphics。细节和限制见[这一页](docs/virtualization-framework.md)（英文）。

</details>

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

## 许可

本项目的代码使用 [MIT 许可](LICENSE)。补丁和发行包里的程序，使用 [licenses](licenses/README.md)（英文）里列出的许可。
