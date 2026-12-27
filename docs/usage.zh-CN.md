[返回 EL1EVEN](../README.zh-CN.md)

[English](usage.md) | 简体中文

# 使用 EL1EVEN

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

## 磁盘大小、内存和其他选项

创建虚拟 Mac 的时候可以选大小。把选项加在安装命令后面：

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash -s -- --size 128 --memory 8 --cpus 4
```

如果你有 Apple 的 11.7.11 `InstallAssistant.pkg`，加上 `--installer` 和它的路径，`bigsur` 就不会重新下载那些文件。

`bigsur create --help` 列出全部选项。`--dir` 可以把虚拟 Mac 放到另一个磁盘，之后的命令也要带同样的 `--dir`。`clone` 和 `exec`
则直接用路径代替名字。macOS 可能会问一次，是否允许使用那个磁盘上的文件。

## 共享文件和剪贴板

建一个文件夹放文件，再打开你要的功能。下次启动时生效：

```bash
mkdir -p ~/Shared
bigsur set vm --share ~/Shared --clipboard
bigsur start vm
```

这个文件夹在访达里叫 **Shared**，在“终端”里是 `/Volumes/Shared`。在一台 Mac 上拷贝的文字，可以在另一台粘贴。如果虚拟 Mac 是用
0.5.0 或更早的版本做的，先关机，再运行 `bigsur update`。

![虚拟 Mac 的访达里开着 Shared 文件夹，里面是另一台 Mac 上的图片](shared-folder.jpg)

App 第一次打开这个文件夹时，macOS 会问它能不能使用网络宗卷上的文件。点“好”。

还有几件事：

- 虚拟 Mac 里的任何程序都能读取、修改和删除这个文件夹里的文件。所以请共享放副本的文件夹，不要共享你的“文稿”。
  在 `--share` 后面加 `--read-only`，就只能读取。
- `--no-share` 和 `--no-clipboard` 关掉它们。`bigsur set vm` 显示开了什么。
- 剪贴板只支持文字，最多 1 MB。两台 Mac 都能读到对方拷贝的内容，密码也一样。
- `bigsur exec` 运行的命令打不开这个文件夹，因为那时 macOS 找不到人可以问。改用 [`tar`](#副本脚本和远程登录) 复制文件。
- macOS 会用 `._` 开头的文件保存标签和其他附加信息，你可以在自己的 Mac 上删掉。
- 这两个功能在 `--vz` 下也能用。
- 共享文件夹不会在你的 Mac 上打开任何端口。提供文件的程序碰不到这个文件夹以外的文件。

## 副本、脚本和远程登录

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

这些命令的更多细节：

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

## 用 Virtualization.framework 启动

`bigsur` 平常用 QEMU 运行虚拟 Mac。`bigsur start --vz` 会改用 Apple 的 Virtualization.framework 运行同一台虚拟 Mac。
它只用这个框架的公开接口，系统完整性保护保持开启。这个功能比较新，测试比 QEMU 少。按我们的测量，两者速度差不多。

这个选项只管这一次启动，每次都可以换。换之前先把虚拟 Mac 关机。如果它是用旧版 el1even 做的，第一次用 `--vz` 之前先运行一次
`bigsur update`。

关窗口的时候，`bigsur` 会先问你，再停掉虚拟 Mac。这等于长按真 Mac 的电源键，没保存的文稿下场也一样。

做法另有[一页](virtualization-framework.zh-CN.md)。

## 给 Intel Mac 写的程序

能运行，靠的是 Apple 自己的 Rosetta 2。第一次打开这类程序时，macOS 会问你要不要安装，点“安装”。也可以在虚拟 Mac 里打开“终端”：

```bash
softwareupdate --install-rosetta --agree-to-license
```

Rosetta 直接来自 Apple，许可协议是你和 Apple 之间的事。如果虚拟 Mac 是用 0.2.0 或更早的版本做的，先把它关机，再在你自己的 Mac 上运行
`bigsur update`。DTK 则是 `bigsur update --dtk`。

![虚拟 Mac 上的两个 Intel 程序：Shipyard 里的飞船舰桥，和 Canyon 里的丛林石门](intel-apps.jpg)

这两个是短片里的 Shipyard 和 Canyon，里面没有一点 ARM 代码。
