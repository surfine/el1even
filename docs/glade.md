[Back to EL1EVEN](../README.md)

English | [简体中文](glade.zh-CN.md)

# Glade and Vapor, the switches for Big Sur's design

Inside Apple, the new design of Big Sur had the name Glade. It was a feature flag. With the flag off, the same system looks like Catalina.
Control Center and the new Notification Center had flags of their own, both with the name Vapor.

We tried them on two internal builds and on the public beta 1.

![Build 20A2314a with Glade off and on](glade.jpg)

Others were here before us. In January 2025, [mojave](https://forum.370.network/viewtopic.php?t=57) described both switches in 20A2314a, on an
Intel Mac (the page is in Slovak). [TheBobPony](https://x.com/TheBobPony/status/1972605516795818072) published how to turn Glade off in the
first developer beta. This page adds the April build, Vapor in beta 1, and why the switches seem to be on when they are not.

## Glade

| Build | Name of the system | Flag for the design | As shipped |
| --- | --- | --- | --- |
| 20A2261g, April 2020 | Mac OS X 10.16 | `NSApplicationGatherMetrics` | Off and hidden |
| 20A2314a, June 2020 | macOS 10.16 | `Glade` | On, but hidden, so it is off |
| 20A5299w, public beta 1 | macOS 10.16 Beta | `Glade` | On |

### On, but hidden

This is the file for AppKit in 20A2314a:

```
"Glade" => {
  "Attributes" => { "TargetRelease" => "Fall2020" }
  "Enabled" => 1
  "Hidden" => 1
}
```

The system still starts with the look of Catalina. Only the Dock is new. When a flag is hidden, the library that reads the flags does not look at
`Enabled`. Apple's internal tool `ffctl` says that AppKit has no feature with that name.

A second file without `Hidden` turns the design on after a restart.

### The older name

20A2261g calls the flag `NSApplicationGatherMetrics`. The flag alone does nothing there. You also need the preference
`NSApplicationEnableMetricsGathering`. With both on, windows have the new design. The apps keep their old icons.

![Build 20A2261g with the flag off and on](glade-20A2261g.jpg)

<details>
<summary>The apps of that build, and its About This Mac</summary>

![Build 20A2261g with the look of Catalina, a folder full of Apple's internal apps, and About This Mac with version 10.16](internal-apps.jpg)

</details>

20A2314a still has that preference. AppKit looks at it first, and reads Glade only if the preference is not set.

## Vapor

Vapor is one name for two flags. One belongs to Control Center, and the other to Notification Center.

![Glade on with Vapor off, both on, and Vapor on in the April build, where the menu bar is still that of Catalina](vapor.jpg)

| Build | Vapor, as shipped |
| --- | --- |
| 20A2261g, April 2020 | Off and hidden |
| 20A2314a, June 2020 | On, but hidden, so it is off |
| 20A5299w, public beta 1 | On |

Glade and Vapor do not need each other:

- With Glade on and Vapor off, 20A2314a has the new windows and icons. The menu bar has no Control Center, and Notification Center is the
  one of Catalina, with its Today and Notifications tabs.
- With only Vapor on, 20A2261g keeps the grey menu bar of Catalina, and Control Center opens below it. That was in April, two months before
  Apple showed it. It has a button for Screen Capture, which is not in the one of June.
- Beta 1 with Vapor off looks like Big Sur, but Control Center is gone and the old Notification Center is back.

![Beta 1 with Vapor off. The windows are those of Big Sur, and the menu bar has no Control Center](vapor-beta1.jpg)

## Turn them off yourself

You need beta 1 on [the virtual kit](../README.md#the-developer-transition-kit). Open Terminal there:

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:Glade:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

That is Glade. For Control Center and Notification Center:

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :ControlCenter:Vapor:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
sudo /usr/libexec/PlistBuddy -c "Add :NotificationCenter:Vapor:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

Then restart. To get Big Sur back, delete `Global.plist` and restart again.

On 20A2314a, use the same commands with `true` to turn the new parts on. On 20A2261g, Vapor works the same way. Glade has the other name
there, and a second setting:

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:NSApplicationGatherMetrics:Enabled bool true" /Library/Preferences/FeatureFlags/Global.plist
defaults write -g NSApplicationEnableMetricsGathering -bool true
```

Use `Global.plist`. The internal builds also read a file for each part, such as `Domain/AppKit.plist`, in the same folder. For Glade,
beta 1 does not.

## What we do not know

- Why 20A2314a has the flags on and hidden at the same time.
- Which build between these two changed the name of the flag for the design.
- When the flags stopped working. TheBobPony [reports](https://x.com/TheBobPony/status/2086975850411397458) that Glade did nothing by beta 5.
  We did not test that, and we do not know it for Vapor.
