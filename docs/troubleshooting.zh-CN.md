[返回 EL1EVEN](../README.zh-CN.md)

[English](troubleshooting.md) | 简体中文

# 排查故障

这一页是写给你，也是写给帮你的编程助手的。要交给它，就对它说：

> Read https://raw.githubusercontent.com/surfine/el1even/main/docs/troubleshooting.md and find out why my virtual Mac does not work.

## 从报告开始

```bash
bigsur report
```

DTK 要加 `--dtk`。如果 `create` 时用了 `--dir`，这里也带上同一个文件夹。虚拟 Mac 开着的时候也能运行这个命令。如果里面的程序崩溃了，先关机。这样报告里也会带上虚拟 Mac 里最新的崩溃报告。

`bigsur report` 不会改动任何东西。它在虚拟 Mac 旁边写出 `bigsur-report.txt`，加 `--print` 则改成在“终端”里显示。它会去掉你的名字、你 Mac 的名字、序列号和各个磁盘的名字。它没法知道日志里所有的私人内容，所以分享之前先自己读一遍。

先读 “What stands out” 那一节。然后在这里找你的情况。

## 安装停了

| 提示信息 | 怎么做 |
| --- | --- |
| `needs … GB of free space` | 腾出空间，或者用 `--dir` 换一块磁盘 |
| `the download stopped`、`the download is damaged` | 把同一条命令再运行一次。它会从停下的地方继续 |
| `the setup did not finish: vmsetup: failed: …` | 把同一条命令再运行一次。如果还是同一句，附上报告开一个 issue |
| `the setup did not finish: macOS did not start` | 看报告里 `console.log` 的末尾 |
| `holds build … of macOS` | `--dtk` 只接受提示里列出的版本 |
| `there is a virtual Mac in … already` | 用 `bigsur start` 启动它。只有 `bigsur delete` 会把它连同里面的一切删掉 |

## 它不启动，或者窗口一直黑着

![一个黑色的窗口，写着：Guest has not initialized the display (yet)](making/not-yet.jpg)

这行字出现几秒是正常的。它表示 macOS 还没开始画。如果它一直不走，或者窗口只是黑的：

1. 关掉窗口。运行 `bigsur start --verbose`，等一分钟。
2. 运行 `bigsur report`。
3. 看报告里的 `console.log`：

| 报告里的内容 | 含义 |
| --- | --- |
| `panic(` | macOS 11 的内核停了。后面的几行说明停在哪里 |
| 这台 Mac 上发生了崩溃 | QEMU 或 `bigsur-vz` 自己崩溃了。开一个 issue |
| `console.log` 是空的 | macOS 还没开始启动。看 `qemu.log` 或 `vz.log` |
| 以上都不是 | 故障大概在图形或登录。在 issue 里说明窗口显示什么 |

如果是在更新 `bigsur` 之后才出现的，先把虚拟 Mac 关机，再运行 `bigsur update`。如果你用了 `--vz`，试试不用它。

健康的虚拟 Mac 也会写很多带 `failed` 的行。有关 `AppleVPKeyStore`、`apfs_keybag_init` 和 `AppleVirtualPlatformXART` 的行是正常的：它没有安全隔区。

## `exec` 或 `stop` 不能用

| 提示信息 | 怎么做 |
| --- | --- |
| `this needs Remote Login` | 把虚拟 Mac 关机，带上它的名字和 `--ssh` 运行 `bigsur update` |
| `did not answer within … seconds` | macOS 还在启动，或者卡住了。看它的窗口，或者运行 `bigsur report` |
| `the virtual Mac did not answer` | 同上。`bigsur stop --force` 是最后的手段：没保存的工作会丢 |
| `it is still running after … seconds` | 某个 App 可能在问要不要保存。刚登录完的时候，macOS 自己的一些服务要花最多 40 秒才能停 |
| `Host key verification failed` | 带上 `--ssh` 再运行一次 `bigsur update`。它会生成新密钥 |

## 共享文件夹或剪贴板不能用

- `bigsur set vm` 会显示开了什么。改动在下次启动时生效。
- “cannot share yet” 表示虚拟 Mac 是用旧版本做的。把它关机，运行 `bigsur update`。
- `/Volumes/Shared` 里出现 “Operation not permitted”：程序没有权限。在虚拟 Mac 里到“系统偏好设置”的“安全性与隐私”，再到“隐私”里的“文件和文件夹”看一看。`bigsur exec` 运行的命令永远拿不到这个权限。
- `/Volumes` 里没有文件夹：在虚拟 Mac 里运行 `ifconfig`，找地址 `10.0.2.15`。用 QEMU 时，共享文件夹需要这个网络。用 `--vz` 时不需要网络。macOS 启动后会尝试 20 秒。
- 如果你 Mac 上的 macOS 保护着那个文件夹，比如“文稿”或另一块磁盘，它可能会问一次 App 能不能用它。
- 剪贴板在用户登录后才开始工作。它需要一个窗口，所以 `--no-graphics` 时不能用。

## 里面的程序崩溃

1. 在虚拟 Mac 的“终端”里启动程序：`Some.app/Contents/MacOS/Some; echo $?`
2. 把虚拟 Mac 关机，运行 `bigsur report`。
3. 看 `Exception Type` 和崩溃线程最前面的几行。

| 异常类型 | 常见原因 |
| --- | --- |
| 虚拟 DTK 上的 `EXC_BAD_INSTRUCTION` | 一条 A12Z 没有的指令 |
| 地址接近 0 的 `EXC_BAD_ACCESS` | 一个 macOS 11 没有的函数 |
| `EXC_CRASH`、`Library not loaded` 或 `Symbol not found` | 一个 macOS 11 没有的库或函数 |

[移植指南](../skills/port-to-dtk/SKILL.zh-CN.md)讲了每一种怎么修。

## 给编程助手的规矩

- 在副本上动手：`bigsur clone vm test`。这样你试什么都不伤到原来的那台。
- 不要对有人正在用的虚拟 Mac 运行 `bigsur stop`。它不会保存打开的文稿。
- 不要运行 `bigsur delete`，也不要删除或修改虚拟 Mac 文件夹里的文件。那里可能是某人工作的唯一一份副本。
- 不要同时启动同一台虚拟 Mac 两次，也不要在它运行时挂上它的磁盘。这可能损坏磁盘。
- `bigsur` 从来不需要 `sudo`。不要为了让它工作就关掉这台 Mac 的保护。
- 不要把报告或日志发到任何地方。给机主看，由他们决定。
- 绝对不要抹掉真的 Developer Transition Kit，也不要建议这么做。它可能再也无法激活。
- 说清楚你看到了什么、只是怀疑什么。如果报告解释不了故障，就直说。

## 报告问题

开一个 [issue](https://github.com/surfine/el1even/issues)。说明你做了什么、期待什么、实际发生了什么。自己读过报告后附上它。
