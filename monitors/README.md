[Back to EL1EVEN](../README.md)

English | [简体中文](README.zh-CN.md)

# Processor monitors for Big Sur

mactop, macmon, pumas and asitop show what an Apple chip does and how much power it uses. Their current
versions expect a newer macOS than the one on a Developer Transition Kit. These patches make them work with macOS 11.

They have run only on the virtual kit, which has no power sensors. mactop shows zero for power and GPU there.
The power figures of pumas and asitop were checked against a report from a real kit. The programs themselves have not
run on a real kit yet.

| Program | What stopped it on macOS 11 |
| --- | --- |
| [mactop](https://github.com/metaspartan/mactop) | It crashed at the start, and looked for the frequencies under names that the A12Z does not use. It also quit on a machine without power reports |
| [macmon](https://github.com/vladkens/macmon) | It found no processor cores, and no frequencies |
| [pumas](https://github.com/graelo/pumas) | It could not read the report of the older `powermetrics` |
| [asitop](https://github.com/tlkh/asitop) | The same, and it passed an option that the older `powermetrics` understands differently |

## Build

You need a Mac with Xcode, Go and Rust. The first line of each patch names the commit that it belongs to.

```bash
git clone https://github.com/vladkens/macmon && cd macmon
git checkout "$(head -1 ../macmon.patch | awk '{print $3}')"
tail -n +2 ../macmon.patch | git apply
```

For macmon and pumas (Rust):

```bash
rustup component add rust-src
MACOSX_DEPLOYMENT_TARGET=11.0 RUSTC_BOOTSTRAP=1 RUSTFLAGS="-C target-cpu=apple-a12" CFLAGS=-mcpu=apple-a12 \
  cargo build --release -Zbuild-std --target aarch64-apple-darwin
```

For mactop (Go):

```bash
CGO_CFLAGS="-O2 -mcpu=apple-a12 -mmacosx-version-min=11.0" CGO_LDFLAGS="-mmacosx-version-min=11.0" go build -o mactop .
```

Go itself no longer supports macOS 11, so mactop can meet problems that the others do not have.

asitop is a Python program and needs no build. Install it on the kit with `pip3 install .`.

## Use

`macmon` and `mactop` run as they are. `pumas run` and `asitop` need `sudo`. Try `macmon debug` first: a kit has
four efficiency cores and four performance cores (`4E + 4P`).

All four programs have the MIT license, and so do these patches.

## Other programs that read powermetrics

Many monitors start Apple's `powermetrics` and read its report. The report of macOS 11 has other names for the power
figures, and it gives energy instead of power. The script [`powermetrics`](powermetrics) in this folder starts Apple's
program and adds the names that later systems use. It works for reports in the `plist` format.

Put the folder in front of the `PATH` of the monitor:

```bash
sudo env PATH="$PWD:$PATH" some-monitor
```

This does not help a program that asks for `/usr/bin/powermetrics` by its full path, and it cannot add figures that
macOS 11 does not measure.

For an app without source code whose root helper reads the report, give the script to the helper:

```bash
python3 ../skills/port-to-dtk/scripts/helper.py Some-kit.app some-helper --add powermetrics
```

[A program without source code](../skills/port-to-dtk/references/closed-source.md) explains the rest. We checked this with
Mx Power Gadget and made-up figures. A virtual kit also lists no graphics chip, and an app that asks for one can crash
there.
