# Web views and Electron

English | [简体中文](web.zh-CN.md)

## Electron

Electron 38 needs macOS 12. [Electron 37 is the last line for macOS 11](https://www.electronjs.org/docs/latest/breaking-changes), and it gets no more
security updates. Do not open pages from the internet in it. macOS 11 is only half of the problem: apps with Electron are
known to crash on real kits. Run `check.py` on the whole app, because native modules (`.node` files) count too. If only a native module fails, build that
module again with `-mcpu=apple-a12`. Compiling Chromium for the A12 is possible in principle. We did not do it.

A small Swift app with `WKWebView` is often less work. Then the page must work in the Safari of the system.

## WKWebView on 11.2.3 is Safari 14.0

`WKWebView` uses the web engine of macOS, which is older than most web tools expect.

**Syntax.** Public class fields stop the whole file before any of your code runs, also inside libraries. Translate every script,
the lazy ones and the libraries too:

```bash
npx esbuild app.js --target=safari13 --outfile=app.legacy.js
```

**Missing functions.** Load your replacements first, in syntax that Safari 14.0 understands: `Array.prototype.at`,
`crypto.randomUUID`, `structuredClone`, `Element.replaceChildren`, and `showModal` for `<dialog>`.
Without `<dialog>`, a form with `method="dialog"` is an ordinary form. Its Cancel button loads the page again, and the user loses the work.
Catch `submit` for those forms.

**Styles.**

| Not in Safari 14.0 | What happens | Do this |
| --- | --- | --- |
| `@layer` | The whole block is dropped, and the page has no style | Make a style sheet without layers. The order of rules changes, so look at every page |
| `gap` in flex layouts | Things touch each other | Add margins where you see it. `gap` in grid layouts works |
| `:has()`, `@container` | The rule is dropped. One unknown selector drops its whole list | Set a class from a script |
| `aspect-ratio`, `:focus-visible` | No effect | Fixed sizes, `:focus` |

Do not write a script that adds margins to all flex layouts. We did, and took it out the next day: the test for `gap` was not reliable, and
the script changed distances that were right.

**Network.** Use `127.0.0.1` for a server inside the app, not `localhost`. On the kit, the web view took `localhost` as `::1`, and the server
listened only on IPv4.

**Downloads.** `WKDownload` starts with 11.3. See [replacements.md](replacements.md).
