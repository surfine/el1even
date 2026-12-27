[Back to EL1EVEN](../README.md)

English | [简体中文](usage.zh-CN.md)

# Use EL1EVEN

Open **Big Sur** in the Applications folder of your home folder. To stop it, choose Shut Down
from the Apple menu inside the window.

You can do the same from Terminal. The command is `bigsur`:

| Command | What it does |
| --- | --- |
| `bigsur start` | Starts the virtual Mac |
| `bigsur start --vz` | Starts it on Apple's Virtualization.framework instead of QEMU |
| `bigsur set vm --share ~/Shared --clipboard` | [Shares a folder and the clipboard](#share-files-and-the-clipboard) |
| `bigsur update` | Gives it the newest kernel and graphics driver. Run this after you install a new version of el1even |
| `bigsur stop` | Shuts it down. This needs [Remote Login](#copies-scripts-and-remote-login) |
| `bigsur clone vm test` | Makes a copy with the name `test` |
| `bigsur list` | Shows your virtual Macs |
| `bigsur exec vm sw_vers` | Runs a command in it. This needs [Remote Login](#copies-scripts-and-remote-login) too |
| `bigsur report` | Writes a file that helps to find a fault |
| `bigsur delete` | Deletes the virtual Mac and all files in it |

The usual virtual Mac has the name `vm`, and the Developer Transition Kit has the name `dtk`. Put the name after the command,
as in `bigsur start test`. Without a name, `bigsur` uses `vm`.

If Terminal does not find `bigsur`, use `~/.local/bin/bigsur`.

## Size, memory and other options

You can choose the size of the virtual Mac when you create it. Add options at the end of the
install line:

```bash
curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash -s -- --size 128 --memory 8 --cpus 4
```

If you have Apple's `InstallAssistant.pkg` for 11.7.11, add `--installer` and its path. Then
`bigsur` does not download those files again.

`bigsur create --help` lists all options. `--dir` puts the virtual Mac on another disk. Add the
same `--dir` to the other commands. For `clone` and `exec`, give the path instead of the name. macOS can ask once for permission to use files on
that disk.

## Share files and the clipboard

Make a folder for the files, and turn on what you want. It counts from the next start:

```bash
mkdir -p ~/Shared
bigsur set vm --share ~/Shared --clipboard
bigsur start vm
```

The folder is **Shared** in Finder, and `/Volumes/Shared` in Terminal. Text that you copy on one Mac can be pasted on the
other. If you made the virtual Mac with version 0.5.0 or earlier, shut it down and run `bigsur update` first.

![Finder in the virtual Mac shows the folder Shared, with pictures from the other Mac](shared-folder.jpg)

The first time that an app opens the folder, macOS asks if it may use files on a network volume. Click OK.

More about sharing:

- Everything in the virtual Mac can read, change and delete the files in this folder. So share a folder with copies, not
  your documents. With `--read-only` after `--share`, it can only read.
- `--no-share` and `--no-clipboard` turn it off. `bigsur set vm` shows what is on.
- The clipboard works for text only, up to 1 MB. Each Mac can read what you copy on the other, passwords too.
- Commands from `bigsur exec` cannot open the folder, because macOS has nobody to ask then. Copy the files with
  [`tar`](#copies-scripts-and-remote-login) instead.
- macOS adds files that start with `._` for tags and other extra data. You can delete them on your Mac.
- Both work with `--vz` too.
- No port opens on your Mac for the folder. The program that serves it cannot reach files outside it.

## Copies, scripts and Remote Login

Make a copy before you try something risky. It is ready in a moment, and takes up space only for what you change later:

```bash
bigsur clone vm test
```

`exec` and `stop` use the Remote Login of macOS 11, which is off at first. Shut the virtual Mac down and turn it on:

```bash
bigsur update vm --ssh
```

Then a script can do all of it:

```bash
bigsur start test --no-graphics
bigsur exec --wait 90 test sw_vers
bigsur stop test
```

More about these commands:

The names and options follow [tart](https://github.com/openai/tart) where that is possible.

- `exec` runs the command as the user of the virtual Mac, and ends with the same status. `-i` passes on standard input, and `-t` gives
  the command a terminal. For a pipe or a variable, use `sh -c '...'`.
- To copy files in: `tar cf - Some.app | bigsur exec -i vm tar xf -`. They go to the home folder.
- `stop` does not save open documents. If the virtual Mac does not answer, `--force` stops it at once, as if you pull the plug.
- With QEMU, only programs on your Mac can reach Remote Login. With `--vz`, the virtual Mac has an address of its own,
  and `bigsur ip` shows it.
- Remote Login uses a key that `bigsur` makes for this virtual Mac. Anybody who can read its folder can log in.
  Passwords work too, as on any Mac with Remote Login.
- `bigsur update vm --no-ssh` turns it off again.
- A copy has the same accounts, passwords and key as the original.
- Remote Login does not work with 11.0 beta 1 and the internal builds of the kit.

## Start it on Virtualization.framework

`bigsur` normally runs the virtual Mac on QEMU. `bigsur start --vz` runs the same virtual Mac on
Apple's Virtualization.framework instead. It uses only the framework's public interface and works
with System Integrity Protection on. This is new and has had less testing than QEMU. In our
measurements the two are about equally fast.

The option counts for that one start, and you can change between the two each time. Shut the
virtual Mac down first. If you made it with an older version of el1even, run `bigsur update` once
before you use `--vz`.

If you close the window, `bigsur` asks before it stops the virtual Mac. This is like holding the
power button of a real Mac, with the same effect on the document you did not save.

[How this works](virtualization-framework.md) is on its own page.

## Programs for Intel Macs

They run, through Apple's own Rosetta 2. macOS asks to install it the first time you open
such a program. Click Install. Or open Terminal inside the virtual Mac:

```bash
softwareupdate --install-rosetta --agree-to-license
```

Rosetta comes straight from Apple, and the license is between you and them. If you made your virtual
Mac with version 0.2.0 or earlier, shut it down and run `bigsur update` on your own Mac first. For the
Developer Transition Kit, that is `bigsur update --dtk`.

![Two programs for Intel Macs on the virtual Mac: Shipyard with the bridge of a ship, and Canyon with a stone gate in a jungle](intel-apps.jpg)

These two are Shipyard and Canyon, from the film. There is no ARM code in either of them.
