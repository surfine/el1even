# Glade, the switch for Big Sur's design

Inside Apple, the new design of Big Sur had the name Glade. It was a feature flag. With the flag off, the same system looks like Catalina.

We tried it on two internal builds and on the public beta 1.

![Build 20A2314a with Glade off and on](glade.jpg)

[TheBobPony](https://x.com/TheBobPony/status/1972605516795818072) published how to turn Glade off in the first developer beta. This page adds
what came before that.

| Build | Name of the system | Flag | As shipped |
| --- | --- | --- | --- |
| 20A2261g, April 2020 | Mac OS X 10.16 | `NSApplicationGatherMetrics` | Off and hidden |
| 20A2314a, June 2020 | macOS 10.16 | `Glade` | On, but hidden, so it is off |
| 20A5299w, public beta 1 | macOS 11.0 | `Glade` | On |

## On, but hidden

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

## The older name

20A2261g calls the flag `NSApplicationGatherMetrics`. The flag alone does nothing there. You also need the preference
`NSApplicationEnableMetricsGathering`. With both on, windows have the new design. The apps keep their old icons.

![Build 20A2261g with the flag off and on](glade-20A2261g.png)

20A2314a still has that preference. AppKit looks at it first, and reads Glade only if the preference is not set.

## Turn it off yourself

You need beta 1 on [the virtual kit](../README.md#the-developer-transition-kit). Open Terminal there:

```bash
sudo mkdir -p /Library/Preferences/FeatureFlags
sudo /usr/libexec/PlistBuddy -c "Add :AppKit:Glade:Enabled bool false" /Library/Preferences/FeatureFlags/Global.plist
```

Then restart. To get Big Sur back, delete that file and restart again.

Use `Global.plist`. The internal builds also read `Domain/AppKit.plist` in the same folder, but beta 1 does not.

## What we do not know

- Why 20A2314a has the flag on and hidden at the same time.
- Which build between these two changed the name.
- When the flag stopped working. TheBobPony [reports](https://x.com/TheBobPony/status/2086975850411397458) that it did nothing by beta 5. We
  did not test that.
