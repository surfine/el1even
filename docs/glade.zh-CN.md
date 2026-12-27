[返回 EL1EVEN](../README.zh-CN.md)

[English](glade.md) | 简体中文

# Glade 和 Vapor：Big Sur 新设计的开关

在 Apple 内部，Big Sur 的新设计叫 Glade。它是一个功能开关。关掉这个开关，同一套系统看起来就是 Catalina。控制中心和新的通知中心各有自己的开关，都叫 Vapor。

我们在两个内部版本和公开的 beta 1 上试过这些开关。

![20A2314a 关掉 Glade 和打开 Glade 的样子](glade.jpg)

在我们之前已经有人来过这里。2025 年 1 月，[mojave](https://forum.370.network/viewtopic.php?t=57) 写过 20A2314a 里的这两个开关，用的是一台 Intel Mac（页面是斯洛伐克语）。[TheBobPony](https://x.com/TheBobPony/status/1972605516795818072) 公布了在第一个开发者 beta 里关掉 Glade 的办法。这一页补上 4 月的版本、beta 1 里的 Vapor，以及这些开关为什么看起来开着、实际没开。

## Glade

| 版本 | 系统的名字 | 管新设计的开关 | 发布时的状态 |
| --- | --- | --- | --- |
| 20A2261g，2020 年 4 月 | Mac OS X 10.16 | `NSApplicationGatherMetrics` | 关，而且隐藏 |
| 20A2314a，2020 年 6 月 | macOS 10.16 | `Glade` | 开着，但被隐藏，所以是关的 |
| 20A5299w，公开 beta 1 | macOS 10.16 Beta | `Glade` | 开 |

### 开着，但被隐藏

这是 20A2314a 里 AppKit 的那份文件：

```
"Glade" => {
  "Attributes" => { "TargetRelease" => "Fall2020" }
  "Enabled" => 1
  "Hidden" => 1
}
```

系统启动后仍是 Catalina 的样子。只有程序坞是新的。开关被隐藏时，读取开关的库不会看 `Enabled`。Apple 的内部工具 `ffctl` 会说 AppKit 里没有这个名字的功能。

再放一份没有 `Hidden` 的文件，重启后就会打开新设计。

### 更早的名字

20A2261g 把这个开关叫 `NSApplicationGatherMetrics`。只开这个开关在那里没有用，还要有偏好设置 `NSApplicationEnableMetricsGathering`。两个都开，窗口才会用新设计。App 还是原来的旧图标。

![20A2261g 关掉和打开这个开关的样子](glade-20A2261g.jpg)

<details>
<summary>那个版本的 App，以及它的“关于本机”</summary>

![20A2261g 还是 Catalina 的样子，“应用程序”里全是 Apple 的内部 App，“关于本机”写着版本 10.16](internal-apps.jpg)

</details>

20A2314a 里还有这个偏好设置。AppKit 先看它，只有在没有设置它时才读 Glade。

## Vapor

Vapor 是两个开关共用的名字。一个属于控制中心，另一个属于通知中心。

![打开 Glade、关掉 Vapor；两个都开；以及 4 月版里打开 Vapor，菜单栏还是 Catalina 的样子](vapor.jpg)

| 版本 | Vapor 发布时的状态 |
| --- | --- |
| 20A2261g，2020 年 4 月 | 关，而且隐藏 |
| 20A2314a，2020 年 6 月 | 开着，但被隐藏，所以是关的 |
| 20A5299w，公开 beta 1 | 开 |

Glade 和 Vapor 互不依赖：

- 打开 Glade、关掉 Vapor，20A2314a 就有新窗口和新图标。菜单栏里没有控制中心，通知中心还是 Catalina 那个，带着“今天”和“通知”两个标签页。
- 只开 Vapor，20A2261g 保留 Catalina 的灰色菜单栏，控制中心能在下面打开。那是 4 月的事，比 Apple 拿出来展示早两个月。它还有一个“屏幕捕捉”按钮，6 月的版本里没有。
- beta 1 关掉 Vapor，看起来像 Big Sur，但控制中心不见了，旧的通知中心回来了。

![beta 1 关掉 Vapor。窗口是 Big Sur 的，菜单栏里没有控制中心](vapor-beta1.jpg)

## 自己关掉它们

你需要在[虚拟 DTK](../README.zh-CN.md#developer-transition-kit) 上运行 beta 1。打开那里的“终端”：

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:Glade:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

这是 Glade。控制中心和通知中心用：

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :ControlCenter:Vapor:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
sudo /usr/libexec/PlistBuddy -c "Add :NotificationCenter:Vapor:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

然后重启。想换回 Big Sur，删掉 `Global.plist`，再重启一次。

在 20A2314a 上，同样的命令改用 `true` 就能打开新的部分。在 20A2261g 上，Vapor 的用法一样。Glade 在那里换了个名字，还要多一个设置：

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:NSApplicationGatherMetrics:Enabled bool true" /Library/Preferences/FeatureFlags/Global.plist
defaults write -g NSApplicationEnableMetricsGathering -bool true
```

用 `Global.plist`。内部版本还会读取同一文件夹里每个部分各自的文件，比如 `Domain/AppKit.plist`。但 beta 1 里的 Glade 不读这种文件。

## 我们不知道的事

- 20A2314a 为什么把这些开关同时设成开着又隐藏。
- 这两个版本之间，是哪个版本给新设计的开关改了名。
- 这些开关是从什么时候失效的。TheBobPony [说](https://x.com/TheBobPony/status/2086975850411397458) Glade 到 beta 5 就没用了。我们没有测试，Vapor 的情况也不知道。
