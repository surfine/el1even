# What to use on macOS 11 instead

English | [简体中文](replacements.zh-CN.md)

The first column needs a newer macOS. Keep it for newer systems, behind `if #available`.

| Newer | Since | On macOS 11 |
| --- | --- | --- |
| ScreenCaptureKit | 12.3 | `CGWindowListCreateImage`, see below |
| `SMAppService` | 13 | `SMLoginItemSetEnabled` with a helper app |
| `WKDownload` | 11.3 | None on 11.2.3. Cancel the navigation and tell the user, or fetch the file yourself |
| `NSScreen.maximumFramesPerSecond` | 12 | `CGDisplayModeGetRefreshRate`. If it is 0, use 60 |
| `NavigationStack`, `NavigationSplitView` | 13 | `NavigationView` |
| `Table` | 12 | `NSTableView` in `NSViewRepresentable` |
| `.task { }` | 12 | `.onAppear { Task { } }`, and cancel it in `.onDisappear` |
| `AsyncImage`, `.searchable`, `.refreshable`, `@FocusState` | 12 | Write a small one, or wrap the AppKit view |
| `AttributedString`, Markdown in `Text` | 12 | `NSAttributedString` |
| `URLSession.data(from:)` with `async` | 12 | `dataTask` inside `withCheckedThrowingContinuation` |
| Swift Charts | 13 | Draw with `Path`, or Core Graphics |
| `@Observable`, SwiftData | 14 | `ObservableObject`, Core Data |

The Swift language itself is not the limit. `async`, actors and task groups run on macOS 11 with the library from step 3.

## Capture a window without ScreenCaptureKit

If the target is 11.0, the compiler accepts `CGWindowListCreateImage`. If you also build for macOS 15 or later, get the
function with `dlsym`. These cost us time:

- A window can close between the moment you find it and the moment you take the picture. Check its number, owner, size and
  layer immediately before.
- Some windows give an empty picture and no error. Look for a visible pixel before you use it.
- Use `.boundsIgnoreFraming`. On a Retina display also use `.bestResolution`, or text is blurred.
- Ask for the Screen Recording permission (`CGRequestScreenCaptureAccess`) only after a click. In a timer, use
  `CGPreflightScreenCaptureAccess`, which does not ask.

## Private functions

Look up each one with `dlsym` and have a public way ready. Names that exist on macOS 14 can be missing on 11.

## Signing

An ad-hoc signature (`codesign -s -`) is enough on your own kit. Permissions belong to the signature, so with an ad-hoc one the user
gives them again after each build. If you change a file in the app, sign again: first the libraries, then the app.
