[Back to EL1EVEN](../README.md)

English | [简体中文](README.zh-CN.md)

# How the film was made

These programs made parts of the [EL1EVEN film](https://www.bilibili.com/video/BV1T1SLzaELX/).
Each folder works without the others. They use no downloaded models, photos or textures: every
shape and every surface is computed.

![Two gentoo penguins, a golden robot, a display from both sides, and an aurora above the mountains](preview.jpg)

| Folder | What it makes | What it needs |
| --- | --- | --- |
| `models` | Gentoo penguins, the robot, and a display on its stand | Blender 5.3 |
| `coast` | Five moving landscapes: sunrise, ridge, aurora, clouds and bay | Swift, and Python with NumPy, SciPy and Numba |
| `music` | The score of the film | Python with NumPy, SciPy, Numba and SoundFile, and [mg-styles-15](https://github.com/vincentwei1021/mg-styles-15) |
| `apps` | Canyon, a flight through a canyon, and Shipyard, a scene with many parts. Both run on the virtual Mac in the film | Xcode, and the finished apps |
| `recorder` | A patch that lets QEMU record the screen of the virtual Mac | The QEMU source of EL1EVEN |

They were tested on a Mac with Apple silicon. The results go to the folder `work`. To use another
folder, set `EL1EVEN_FILM_WORK`.

<details>
<summary>From plain shapes to the film</summary>

![Three steps: a smooth plastic penguin, the same scene in green and purple, and gentoo penguins with feathers and a chick](../docs/making/penguins.jpg)

![Three sets as plain shapes, and the same sets in the film](../docs/making/sets.jpg)

The [making of EL1EVEN](../docs/making-of.md) has the story.

</details>

## Models

First, give the path of Blender a short name:

```bash
blender() { /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup -P "$@"; }
cd models
```

A penguin. The names are `stand`, `sit` and `chick`, and the views are `front`, `side`, `back`, `q`
and `close`:

```bash
blender plumage.py
blender gentoo.py
blender gtsee.py -- size=1200 stand:q chick:q
```

The robot. `v=steel` gives it the other colors. The poses are `down`, `rest`, `open` and `wide`:

```bash
blender wear.py
swift decal.swift ../work/robot/decal.r8
blender fine.py
blender robot.py -- pose=open
```

The display. You can put your own picture on it:

```bash
blender disp.py -- q front picture=/path/to/picture.png
```

## Coast

```bash
cd coast
python3 ridge.py
swiftc -O main.swift -o coast
./coast 4 1920 0 1 16 bay.png
```

The numbers are the view (0 to 4), the width, the first second, the number of frames, and the
samples for each frame. Without a file name, the frames go to standard output as RGBA, for example
to FFmpeg.

## Music

```bash
git clone https://github.com/vincentwei1021/mg-styles-15
export MGAUDIO="$PWD/mg-styles-15/lib/audio"
python3 music/score.py
python3 music/bal.py
```

`cues.json` holds the times of the scenes. The score follows them, but its parts were written for
the length of these scenes. If you move a cue far, change the notes too.

## Apps

Canyon and Shipyard are programs for Intel Macs, so the virtual Mac runs them through Rosetta. They were tested on macOS 11.
Their models and pictures are too large for this folder. The finished apps, which hold them, are files of a
[release](https://github.com/surfine/el1even/releases).
Apple has not checked them. The first time, hold Control, click the app, and choose Open.

| App | Keys |
| --- | --- |
| Canyon | W flies faster, drag to look around, Space starts and stops the camera flight, Esc leaves |
| Shipyard | drag to look around, Space starts and stops the flight, Esc leaves |

To change one, edit the source and build it again. The data comes from the finished app:

```bash
film/apps/build.sh canyon ~/Downloads/Canyon.app
```

The new app is in `film/work`.

## Screen recorder

Apply the patch after `patches/qemu.patch`, and build QEMU again. Then name a new file when you
start the virtual Mac:

```bash
EL1EVEN_RECORD="$HOME/Movies/guest.mov" bigsur start
```

The film is HEVC, at up to 60 frames a second, with the pointer and without sound. It has the size
of the screen of the virtual Mac. If the virtual Mac changes that size, the film ends. The recorder
does not replace a file that exists, and it does not work with `--vz`.

## What is not here

The film also shows macOS, LibreOffice and synthetic voices. Those parts belong to others, so their
recordings are not in this folder. The display is a study of Apple's Pro Display XDR from public
measurements and photos. Apple did not make it or approve it, and its name is a trademark of Apple.

## Licenses

The programs are under the MIT license. The patch is under the license of QEMU, GPL 2.0 or later.
The recorded instruments come from the [Versilian Community Sample Library](https://github.com/sgossner/VCSL),
which is in the public domain (CC0). mg-styles-15 is under the MIT license and is not included.
