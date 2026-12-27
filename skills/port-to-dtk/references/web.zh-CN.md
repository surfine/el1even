# 网页视图和 Electron

[English](web.md) | 简体中文

## Electron

Electron 38 需要 macOS 12。[Electron 37 是最后一个支持 macOS 11 的系列](https://www.electronjs.org/docs/latest/breaking-changes)，而且它不再获得安全更新。不要在里面打开互联网上的页面。macOS 11 只是问题的一半：Electron 的 App 在真机上会崩溃，这是已知的。对整个 App 运行 `check.py`，因为原生模块（`.node` 文件）也算。如果只有某个原生模块失败，就用 `-mcpu=apple-a12` 重新编译那个模块。原则上可以为 A12 编译 Chromium。我们没有做。

用 `WKWebView` 写一个小 Swift App 通常更省事。那样网页必须在系统的 Safari 里能用。

## 11.2.3 上的 WKWebView 是 Safari 14.0

`WKWebView` 用的是 macOS 自带的网页引擎，比大多数网页工具想象的旧。

**语法。** 公有的 class field 会让整个文件在你的代码运行之前就停下，在库里面也一样。每个脚本都要转译，懒加载的和库也不例外：

```bash
npx esbuild app.js --target=safari13 --outfile=app.legacy.js
```

**缺少的函数。** 先加载你的替代代码，它要用 Safari 14.0 看得懂的语法写：`Array.prototype.at`、`crypto.randomUUID`、`structuredClone`、`Element.replaceChildren`，还有给 `<dialog>` 用的 `showModal`。没有 `<dialog>` 时，带 `method="dialog"` 的表单就是普通表单。它的“取消”按钮会重新加载页面，用户的工作就丢了。给这类表单接住 `submit`。

**样式。**

| Safari 14.0 没有 | 会发生什么 | 怎么做 |
| --- | --- | --- |
| `@layer` | 整个块被丢掉，页面没有样式 | 做一份不分层的样式表。规则的顺序会变，所以每一页都要看 |
| flex 布局里的 `gap` | 元素挨在一起 | 看到哪里挨住，就在哪里加外边距。grid 布局里的 `gap` 能用 |
| `:has()`、`@container` | 规则被丢掉。一个不认识的选择器会丢掉整组规则 | 用脚本设置 class |
| `aspect-ratio`、`:focus-visible` | 没有效果 | 固定大小，用 `:focus` |

不要写脚本给所有 flex 布局加外边距。我们写过，第二天又取掉了：检测 `gap` 并不可靠，脚本还改掉了本来对的距离。

**网络。** App 里的服务器用 `127.0.0.1`，不要用 `localhost`。在 DTK 上，网页视图把 `localhost` 认成 `::1`，而服务器只监听了 IPv4。

**下载。** `WKDownload` 从 11.3 开始有。见 [macOS 11 上用这些代替](replacements.zh-CN.md)。
