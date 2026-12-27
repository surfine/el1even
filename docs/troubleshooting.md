[Back to EL1EVEN](../README.md)

English | [简体中文](troubleshooting.zh-CN.md)

# Find a fault

This page is for you, and for a coding agent that helps you. To hand it over, tell your agent:

> Read https://raw.githubusercontent.com/surfine/el1even/main/docs/troubleshooting.md and find out why my virtual Mac does not work.

## Start with the report

```bash
bigsur report
```

Add `--dtk` for the Developer Transition Kit, or `--dir` with the folder that you gave to `create`. The command works
while the virtual Mac is on. Shut it down first if a program inside it crashed. The report then also has the newest
crash reports from inside.

`bigsur report` changes nothing. It writes `bigsur-report.txt` next to the virtual Mac, and `--print` shows it in
Terminal instead. It leaves out your name, the name of your Mac, its serial number and the names of your disks. It
cannot know every private word in a log, so read the file before you share it.

Read the part "What stands out" first. Then look for your case here.

## The setup stops

| Message | What to do |
| --- | --- |
| `needs … GB of free space` | Make room, or give another disk with `--dir` |
| `the download stopped`, `the download is damaged` | Run the same command again. It goes on where it stopped |
| `the setup did not finish: vmsetup: failed: …` | Run the same command again. If the same line comes back, open an issue with the report |
| `the setup did not finish: macOS did not start` | Look at the end of `console.log` in the report |
| `holds build … of macOS` | `--dtk` takes only the builds that the message lists |
| `there is a virtual Mac in … already` | Start it with `bigsur start`. Only `bigsur delete` removes it, with everything in it |

## It does not start, or the window stays black

![A black window with the words: Guest has not initialized the display (yet)](making/not-yet.jpg)

This text is normal for some seconds. It means that macOS has not begun to draw. If it stays, or the window is only black:

1. Close the window. Run `bigsur start --verbose` and wait a minute.
2. Run `bigsur report`.
3. Look at `console.log` in the report:

| In the report | Meaning |
| --- | --- |
| `panic(` | The kernel of macOS 11 stopped. The lines after it say where |
| A crash on this Mac | QEMU or `bigsur-vz` itself crashed. Open an issue |
| `console.log` is empty | macOS did not begin to start. Look at `qemu.log` or `vz.log` |
| None of these | The fault is probably in graphics or the login. Say in the issue what the window shows |

If it began after an update of `bigsur`, shut the virtual Mac down and run `bigsur update`. If you used `--vz`, try without it.

A healthy virtual Mac also writes many lines with `failed`. Lines about `AppleVPKeyStore`, `apfs_keybag_init` and
`AppleVirtualPlatformXART` are normal: it has no Secure Enclave.

## `exec` or `stop` does not work

| Message | What to do |
| --- | --- |
| `this needs Remote Login` | Shut the virtual Mac down, and run `bigsur update` with its name and `--ssh` |
| `did not answer within … seconds` | macOS is still starting, or it hangs. Look at its window, or run `bigsur report` |
| `the virtual Mac did not answer` | The same. `bigsur stop --force` is the last resort: unsaved work is lost |
| `it is still running after … seconds` | An app may ask to save something. Right after a login, some of macOS's own services need up to 40 seconds to stop |
| `Host key verification failed` | Run `bigsur update` with `--ssh` again. It makes new keys |

## The shared folder or the clipboard does not work

- `bigsur set vm` says what is on. A change counts from the next start.
- "cannot share yet" means that the virtual Mac was made with an older version. Shut it down and run `bigsur update`.
- "Operation not permitted" in `/Volumes/Shared`: the program does not have permission. In the virtual Mac, look in System
  Preferences, Security & Privacy, Privacy, Files and Folders. Commands from `bigsur exec` never get this permission.
- No folder in `/Volumes`: in the virtual Mac, run `ifconfig` and look for the address `10.0.2.15`. With QEMU, the folder
  needs that network. With `--vz` it needs no network. macOS tries for 20 seconds after it starts.
- If macOS on your Mac protects the folder, for example Documents or another disk, it can ask once if the app may use it.
- The clipboard starts when the user logs in. It needs a window, so it does not work with `--no-graphics`.

## A program inside it crashes

1. Start the program from Terminal in the virtual Mac: `Some.app/Contents/MacOS/Some; echo $?`
2. Shut the virtual Mac down, and run `bigsur report`.
3. Look at `Exception Type` and the first lines of the thread that crashed.

| Exception type | Usual reason |
| --- | --- |
| `EXC_BAD_INSTRUCTION` on the virtual kit | An instruction that an A12Z does not have |
| `EXC_BAD_ACCESS` at an address near 0 | A function that macOS 11 does not have |
| `EXC_CRASH`, `Library not loaded` or `Symbol not found` | A library or function that macOS 11 does not have |

The [porting guide](../skills/port-to-dtk/SKILL.md) says how to fix each of them.

## Rules for an agent

- Work on a copy: `bigsur clone vm test`. Then nothing that you try can harm the original.
- Do not run `bigsur stop` on a virtual Mac that somebody uses. It does not save open documents.
- Do not run `bigsur delete`, and do not remove or change files in the folder of the virtual Mac. They can hold the only
  copy of somebody's work.
- Do not start the same virtual Mac twice, and do not attach its disk while it runs. That can damage the disk.
- `bigsur` never needs `sudo`. Do not turn off protections of this Mac to make something work.
- Do not post the report or a log anywhere. Show it to the owner, and let them decide.
- Never erase a real Developer Transition Kit, and do not suggest it. It may not activate again.
- Say what you saw and what you only suspect. If the report does not explain the fault, say so.

## Report a problem

Open an [issue](https://github.com/surfine/el1even/issues). Say what you did, what you expected and what happened. Add the
report after you have read it.
