# macOS 11 上用这些代替

[English](replacements.md) | 简体中文

第一列需要更新的 macOS。把它们留给新系统，放在 `if #available` 后面。

| 较新的东西 | 从哪个版本开始 | macOS 11 上 |
| --- | --- | --- |
| ScreenCaptureKit | 12.3 | `CGWindowListCreateImage`，见下文 |
| `SMAppService` | 13 | 用辅助 App 配合 `SMLoginItemSetEnabled` |
| `WKDownload` | 11.3 | 11.2.3 上没有。取消导航并告诉用户，或者自己下载文件 |
| `NSScreen.maximumFramesPerSecond` | 12 | `CGDisplayModeGetRefreshRate`。如果它是 0，就用 60 |
| `NavigationStack`、`NavigationSplitView` | 13 | `NavigationView` |
| `Table` | 12 | `NSViewRepresentable` 里的 `NSTableView` |
| `.task { }` | 12 | `.onAppear { Task { } }`，并在 `.onDisappear` 里取消它 |
| `AsyncImage`、`.searchable`、`.refreshable`、`@FocusState` | 12 | 自己写一个小的，或者包装 AppKit 的视图 |
| `AttributedString`、`Text` 里的 Markdown | 12 | `NSAttributedString` |
| 配合 `async` 的 `URLSession.data(from:)` | 12 | `withCheckedThrowingContinuation` 里的 `dataTask` |
| Swift Charts | 13 | 用 `Path` 或 Core Graphics 画 |
| `@Observable`、SwiftData | 14 | `ObservableObject`、Core Data |

Swift 语言本身不是限制。`async`、actor 和 task group 用第 3 步的运行库能在 macOS 11 上运行。

## 不用 ScreenCaptureKit 截取窗口

如果目标是 11.0，编译器接受 `CGWindowListCreateImage`。如果还要为 macOS 15 或更新版本编译，就用 `dlsym` 获取这个函数。这些事花过我们不少时间：

- 窗口可能在你找到它之后、截图之前关闭。截图前一刻再检查它的编号、所有者、大小和层级。
- 有些窗口给出一张空图，还不报错。使用之前，先确认图里有可见的像素。
- 用 `.boundsIgnoreFraming`。在 Retina 显示屏上也用 `.bestResolution`，否则文字会糊。
- 只在点击之后请求屏幕录制权限（`CGRequestScreenCaptureAccess`）。在定时器里用 `CGPreflightScreenCaptureAccess`，它不会弹窗。

## 私有函数

每一个都用 `dlsym` 查找，并准备好公开的做法。macOS 14 上有的名字，在 11 上可能没有。

## 签名

在自己的 DTK 上，临时签名（`codesign -s -`）就够了。权限跟着签名走，所以用临时签名时，每次编译完都要用户重新给一遍。改了 App 里的文件就重新签名：先签库，再签 App。
