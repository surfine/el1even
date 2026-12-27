[返回 EL1EVEN](../README.zh-CN.md)

[English](README.md) | 简体中文

# 短片是怎样做的

这些程序做了 [EL1EVEN 短片](https://www.bilibili.com/video/BV1T1SLzaELX/) 的一部分。每个文件夹都能单独用。它们不用任何下载来的模型、照片或贴图：每个形状、每一处表面都是算出来的。

![两只巴布亚企鹅、一个金色机器人、一台显示器的正反面，以及群山之上的极光](preview.jpg)

| 文件夹 | 做什么 | 需要什么 |
| --- | --- | --- |
| `models` | 巴布亚企鹅、机器人，以及带支架的显示器 | Blender 5.3 |
| `coast` | 五段会动的风景：日出、山脊、极光、云和海湾 | Swift，以及带 NumPy、SciPy 和 Numba 的 Python |
| `music` | 短片的配乐 | 带 NumPy、SciPy、Numba 和 SoundFile 的 Python，以及 [mg-styles-15](https://github.com/vincentwei1021/mg-styles-15) |
| `apps` | Canyon，一段穿行峡谷的飞行，还有 Shipyard，一个部件很多的场景。两个都在短片里的虚拟 Mac 上运行 | Xcode，以及做好的 App |
| `recorder` | 让 QEMU 录下虚拟 Mac 屏幕的补丁 | EL1EVEN 的 QEMU 源码 |

它们在一台搭载 Apple 芯片的 Mac 上测试过。结果写到 `work` 文件夹。想用别的文件夹，就设置 `EL1EVEN_FILM_WORK`。

<details>
<summary>从素模到短片</summary>

![三个阶段：光滑的塑料企鹅、同一场景的绿紫色测试图，以及有羽毛的巴布亚企鹅和一只雏鸟](../docs/making/penguins.jpg)

![三个场景的素模，以及它们在短片里的样子](../docs/making/sets.jpg)

故事见 [EL1EVEN 制作过程](../docs/making-of.zh-CN.md)。

</details>

## 模型

先给 Blender 的路径起个短名字：

```bash
blender() { /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P "$@"; }
cd models
```

企鹅。名字有 `stand`、`sit` 和 `chick`，视角有 `front`、`side`、`back`、`q` 和 `close`：

```bash
blender plumage.py
blender gentoo.py
blender gtsee.py -- size=1200 stand:q chick:q
```

机器人。`v=steel` 给它换成另一种颜色。姿势有 `down`、`rest`、`open` 和 `wide`：

```bash
blender wear.py
swift decal.swift ../work/robot/decal.r8
blender fine.py
blender robot.py -- pose=open
```

显示器。你可以给它放上自己的图片：

```bash
blender disp.py -- q front picture=/path/to/picture.png
```

## 海岸

```bash
cd coast
python3 ridge.py
swiftc -O main.swift -o coast
./coast 4 1920 0 1 16 bay.png
```

这些数字依次是视角（0 到 4）、宽度、起始秒、帧数和每帧的采样数。不给文件名的话，帧会以 RGBA 写到标准输出，比如交给 FFmpeg。

## 配乐

```bash
git clone https://github.com/vincentwei1021/mg-styles-15
export MGAUDIO="$PWD/mg-styles-15/lib/audio"
python3 music/score.py
python3 music/bal.py
```

`cues.json` 存着各场景的时间。配乐跟着它走，但配乐的各个部分是按这些场景的长度写的。大幅挪动一个 cue，音符也要改。

## App

Canyon 和 Shipyard 是给 Intel Mac 写的程序，所以虚拟 Mac 通过 Rosetta 运行它们。它们在 macOS 11 上测试过。它们的模型和图片太大，放不进这个文件夹。做好的 App 里带着这些文件，放在[发行版](https://github.com/surfine/el1even/releases)里。Apple 没有检查过它们。第一次打开时，按住 Control 键，点按 App，选“打开”。

| App | 按键 |
| --- | --- |
| Canyon | W 飞得更快，拖动环顾四周，空格开始和停止镜头飞行，Esc 离开 |
| Shipyard | 拖动环顾四周，空格开始和停止飞行，Esc 离开 |

想改一个，就编辑源代码重新编译。数据来自做好的 App：

```bash
film/apps/build.sh canyon ~/Downloads/Canyon.app
```

新 App 在 `film/work` 里。

## 屏幕录制

在 `patches/qemu.patch` 之后应用这个补丁，然后再编译一次 QEMU。启动虚拟 Mac 时指定一个新文件：

```bash
EL1EVEN_RECORD="$HOME/Movies/guest.mov" bigsur start
```

影片是 HEVC 编码，最高每秒 60 帧，带指针，没有声音。大小跟虚拟 Mac 的屏幕一样。虚拟 Mac 改了屏幕大小，影片就结束。录制器不会覆盖已存在的文件，也不支持 `--vz`。

## 这里没有什么

短片里还出现了 macOS、LibreOffice 和合成语音。那些部分属于别人，所以它们的录屏不在这个文件夹里。显示器是根据公开的测量数据和照片，对 Apple Pro Display XDR 做的研究。Apple 没有做它，也没有认可它，它的名字是 Apple 的商标。

## 许可

这些程序使用 MIT 许可。补丁使用 QEMU 的许可，GPL 2.0 或更高版本。录下来的乐器来自 [Versilian Community Sample Library](https://github.com/sgossner/VCSL)，属于公有领域（CC0）。mg-styles-15 使用 MIT 许可，没有包含在这里。
