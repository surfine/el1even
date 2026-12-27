# 没有源代码的程序

[English](closed-source.md) | 简体中文

`adapt.py` 修改做好的 App 的副本。原版保持不动。

它会替换 A12Z 没有的处理器指令，再加上一个小库，补上 macOS 11 缺的东西。然后给副本重新签名。你需要一台带 Xcode 的现代 Mac。

先找找有没有支持 macOS 11 的旧版本。那永远是更好的选择。

## 开始之前

- 检查程序的许可。副本留给自己用。
- `adapt.py` 会拒绝 App Store 加密过的程序。不要想办法绕过。
- Mac App Store 的 App 会检查收据，改动之后可能退出。用开发者网站上的版本。
- 副本有新的签名。钥匙串、iCloud 和 App 组会把它视为另一个程序，App 也不能自己更新。要装下一个版本，就把新版本重新改造一次。

## 改造它

在现代的 Mac 上：

```bash
python3 SKILL/scripts/check.py Some.app --imports imports.txt
```

在 DTK 上，用主文件第 5 步的 `probe`：

```bash
./probe imports.txt > missing.txt
```

回到现代 Mac：

```bash
python3 SKILL/scripts/adapt.py Some.app missing.txt Some-kit.app
```

第一次运行花的时间更长，因为它要编译那些替代代码。把结果复制到 DTK 上，从“终端”里启动，不要从访达启动：

```bash
Some-kit.app/Contents/MacOS/Some
```

## iPhone 或 iPad 的 App

`adapt.py` 也接受 `.ipa` 文件，或者里面的 App。副本作为 Mac Catalyst App 运行，macOS 11 允许这种 App 在没有 Apple 签名的情况下运行。没改过的 iOS App 启动不了，因为系统要 Apple 的签名。

macOS 11.2.3 有 iOS 14.4 的函数。选一个支持 iOS 14 的 App，或者它的旧版本。

用你自己的 App、开源的 App，或者开发者提供下载的 `.ipa` 文件。App Store 会加密里面的 App，`adapt.py` 会拒绝这些。这份指南不包含去除加密的方法。

步骤一样，但 `probe` 要换个方式编译。这样它会看 macOS 的 iOS 那一面：

```bash
xcrun clang -target arm64-apple-ios14.0-macabi -mcpu=apple-a12 -o probe-ios probe.c
```

这些东西在副本里不能用，或者用起来不一样：

- 钥匙串拒绝保存任何东西。把登录信息存在那里的 App 可能每次启动都问你，或者失败。
- 推送消息、iCloud、App 组和内购需要 Apple 的签名。
- 小组件、扩展和 Apple Watch App 会被去掉。
- App 没有自己的文件夹。它像 Mac 程序一样写到你的 `Documents` 和 `Library` 文件夹。
- 需要双指、陀螺仪或后置摄像头的控件没有替代。

## 看结果

| 它说 | 含义 |
| --- | --- |
| Replaced instructions | 这些指令现在用较老的指令做同样的事 |
| Cannot replace | 程序走到其中一条就会停。大多数程序会先问处理器 |
| Replacements | 能用的函数和视图，有些样子更朴素 |
| Stand-ins | 什么都不做、返回零的函数 |
| Others are null | 没有替代的类型和数据。程序用到它们时可能崩溃 |

在 DTK 上，出现 `macos11: +[SMAppService mainAppService]` 这样的行，表示程序刚刚用了一个替身。那个功能不能用。要告诉用户是哪些功能。

如果只有小组件或其他扩展崩溃，就把它排除出去：

```bash
python3 SKILL/scripts/adapt.py Some.app missing.txt Some-kit.app --leave-out Contents/PlugIns/Widgets.appex
```

## 带 root 辅助程序的 App

有些 App 会安装一个小程序，以 root 身份运行，例如读取传感器或删除受保护的文件。只有 App 和辅助程序都有开发者的签名，macOS 才会安装它。改造过的 App 已经没有这个签名。改成做一个安装器：

```bash
python3 SKILL/scripts/helper.py Some-kit.app some-helper
```

把文件夹和 App 复制到 DTK 上。在那里进入文件夹运行 `sudo ./install.sh`。`sudo ./install.sh remove` 会把辅助程序再移除掉。

这样辅助程序只回应这一份 App 副本。如果再改造一次 App，也要重新安装辅助程序。出现带 `look` 的行，表示辅助程序仍可能查验开发者的签名。这时它会拒绝这份副本。

记住这个程序以 root 身份运行。只给信得过的 App 这样做。

## 还是崩溃的话

1. 看 DTK 上 `~/Library/Logs/DiagnosticReports` 里的崩溃报告。记下程序自己的第一个函数。
2. 看那个函数调用了什么。`xcrun otool -tV` 看一个函数就够了。看得更多，就用 Ghidra 或其他反编译器。
3. 如果是替身引起的，就写一个真正的替代。

Swift 写进 `scripts/replacements.swift`，C 或 C++ 写进 `scripts/replacements.cpp`。`adapt.py` 按名字和类型查找替代代码，所以照 Apple 的声明来写。Apple 的声明在 SDK 的 `.swiftinterface` 文件里。三条规则能防止难以排查的崩溃：

- 带 `@frozen` 的类型，存储属性和顺序必须跟 Apple 的一样。
- 如果 macOS 11 里有同名的另一个类型或函数，在你的名字后面加 `On11`。`adapt.py` 会去掉这个后缀。
- 替代代码不能调用它所替代的那个函数。

## 它做不到的事

- 为较新系统编译的 Metal 库（`.metallib`）。macOS 11 的图形编译器遇到它们会停下。
- 全新的框架，比如 Swift Charts、App Intents 和 ScreenCaptureKit。
- 自己就拒绝旧系统的程序。较新版本的 Qt 就是这样。
- 程序运行时生成的代码。

## 大概会怎样

这些替代代码是边测试十个 App 边写的。十个都能启动，所以这个结果说明不了你的 App 会怎样。后来我们又拿了 13 个别的 App，没有专门为其中任何一个改过东西。它们暴露出脚本里的三个普遍问题，我们修好了。这是 2026 年 12 月在一台装了 macOS 11.2.3 的虚拟 DTK 上做的。我们只看了第一个窗口，没有测试后面的功能。

| App 类型 | 发生了什么 |
| --- | --- |
| AppKit，或者只用了少量 SwiftUI | 三个都启动 |
| 使用 macOS 网页视图（Tauri） | 我们试的那个启动了，窗口是空的。DTK 没有网络 |
| Electron 37 或更早 | 我们试的那个能启动 |
| Electron 38 或更新 | 我们试的那个崩溃了。Electron 自己从版本 38 起就不再支持 macOS 11 |
| 大量使用较新 SwiftUI 的大型 App | 五个都崩溃 |
| 自己检查系统的 App | 两个都能启动，说系统太旧，然后退出 |

缺的东西多时，`adapt.py` 会提醒你。五个大型 App 都收到了这个警告，能启动的 App 都没有收到。

我们也试了 iPhone 和 iPad 的 App。我们自己为 iOS 14 写的两个测试 App 能用：窗口、列表、网页视图、文件、声音、网络请求和 `async`。钥匙串不能用。三个需要 iOS 15 或 16 的已发布 App 启动时崩溃。支持 iOS 14 的已发布 App 我们还没有试过。

改造过的 App 还没有在真机上运行过。
