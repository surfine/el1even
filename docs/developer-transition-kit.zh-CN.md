[返回 EL1EVEN](../README.zh-CN.md)

[English](developer-transition-kit.md) | 简体中文

# Developer Transition Kit

2020 年 6 月，Apple 借给开发者一台装着 iPad 芯片的 Mac mini，后来又收了回去。`bigsur` 可以做一台虚拟的。它自称 `ADP3,2`，芯片是 A12Z。A12Z 会报非法指令的地方，它也会报。

![虚拟 DTK 的“关于本机”：版本 10.16 Beta，Apple Development Platform，Apple A12Z Bionic](kit.jpg)

系统要你自己准备。这个项目不带 macOS 的文件，也不转发。

| macOS | 从哪里来 | Rosetta |
| --- | --- | --- |
| 11.0 beta 1（20A5299w），短片里用的那个 | [Internet Archive](https://archive.org/details/UniversalMac_11.0_20A5299w_Restore.ipsw) 或 [BetaArchive](https://www.betaarchive.com/database//view_release.php?uuid=096e119d-b2bc-4c14-900f-5b36ccf1fd2d) 上的恢复文件。Apple 自己的链接[已经失效](https://appledb.dev/firmware/macOS/20A5299w.html) | 文件里自带 |
| 11.2.3（20D91） | 还在 Apple 的服务器上，用 [`ipsw`](https://github.com/blacktop/ipsw) 可以找到地址 | [从 Apple 安装](usage.zh-CN.md#给-intel-mac-写的程序) |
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

如果你还没装 el1even，又只想要 DTK，一行就能做完这两件事：

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash -s -- --dtk ~/Downloads/UniversalMac_11.0_20A5299w_Restore.ipsw
```

不要在 DTK 里运行你信不过的程序。这些旧系统的沙盒跟较新的内核配合不了，App 能碰到的东西比应有的多。

## 哪些跟真机一样，哪些做不到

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

## 启动内部版本的副本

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

## 让真的 DTK 联网

[有机主反映](https://blog.crystall1ne.dev/posts/2024/12/18/activating-after-death.html)，从 2024 年 12 月起，抹掉的 DTK 无法再次激活。所以**千万不要抹掉你的 DTK**。据我们所知，还没有哪台 DTK 因为联网而不能用。如果你还是不想让它联系 Apple，就把 [dtk-guard.sh](../guest/dtk-guard.sh) 复制到 DTK 上：

```bash
sudo ./dtk-guard.sh on
```

它会屏蔽 Apple 拥有的全部地址，App Store、iCloud、iMessage 和 Apple 的安全更新也会一起停用。`on --names` 只屏蔽激活、软件更新和诊断报告。`status` 显示屏蔽了什么，`off` 取消屏蔽。

它在恢复模式里不起作用。要管住恢复模式，请在路由器上屏蔽 `./dtk-guard.sh hosts` 列出的域名。代理和 VPN 会绕过这两种屏蔽。这个脚本我们只在虚拟 DTK 上测试过。

想看 A12Z 的频率和功耗，可以用[给 mactop、macmon、pumas 和 asitop 的补丁](../monitors/README.zh-CN.md)。那里还有一个脚本，能帮到其他读取
`powermetrics` 报告的程序。
