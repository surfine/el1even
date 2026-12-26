#!/bin/bash
# Installs bigsur and sets up macOS 11 Big Sur in a virtual Mac. No administrator rights needed.
#   curl -fsSL https://github.com/surfine/el1even/releases/latest/download/install.sh | bash
# Options go to "bigsur create", for example:  ... | bash -s -- --size 128
set -euo pipefail

URL=${BIGSUR_URL:-https://github.com/surfine/el1even/releases/latest/download/el1even.tar.gz}
SHA256=
HOME_DIR="$HOME/Library/Application Support/bigsur"

main() {
    fail() { echo "bigsur: $*" >&2; exit 1; }
    [ "$(uname -s)" = Darwin ] && [ "$(sysctl -n hw.optional.arm64 2>/dev/null)" = 1 ] ||
        fail "this needs a Mac with Apple silicon."
    [ "$(sw_vers -productVersion | cut -d. -f1)" -ge 27 ] || fail "this needs macOS 27 or later."
    # Without the command line tools, /usr/bin/python3 only opens a dialog.
    if ! xcode-select -p >/dev/null 2>&1; then
        xcode-select --install >/dev/null 2>&1 || true
        fail "this needs Apple's command line tools. Install them in the window that just opened, then run this again."
    fi

    tmp=$(mktemp -d)
    trap 'rm -rf "$tmp"' EXIT
    echo "==> Getting bigsur"
    curl -fL --progress-bar -o "$tmp/el1even.tar.gz" "$URL"
    [ -n "$SHA256" ] || fail "use the install.sh of a release; this copy does not know the checksum."
    echo "$SHA256  $tmp/el1even.tar.gz" | shasum -a 256 -c - >/dev/null 2>&1 ||
        fail "the download is damaged. Run this again."
    tar -xzf "$tmp/el1even.tar.gz" -C "$tmp"

    mkdir -p "$HOME_DIR" "$HOME/.local/bin"
    rm -rf "$HOME_DIR/app.old"
    [ ! -e "$HOME_DIR/app" ] || mv "$HOME_DIR/app" "$HOME_DIR/app.old"
    mv "$tmp/el1even" "$HOME_DIR/app"
    rm -rf "$HOME_DIR/app.old"
    ln -sfh "$HOME_DIR/app/bigsur" "$HOME/.local/bin/bigsur"

    if [ -e "$HOME_DIR/vm/settings.json" ] && [[ " $* " != *" --dtk"[\ =]* ]]; then
        echo "==> bigsur is up to date. Your virtual Mac is unchanged; new fixes for it need: bigsur update"
        return
    fi
    # The script itself comes in on standard input, so ask the questions on the terminal.
    if [ -t 0 ] || ! (: < /dev/tty) 2>/dev/null; then
        "$HOME_DIR/app/bigsur" create "$@"
    else
        "$HOME_DIR/app/bigsur" create "$@" < /dev/tty
    fi
}

main "$@"
