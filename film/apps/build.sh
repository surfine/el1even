#!/bin/bash
# build.sh canyon|shipyard <App.app>: build the program again, with the data of the app that you
# downloaded, to work/<App>.app. ARCH=arm64 makes a version for Apple silicon.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
arch=${ARCH:-x86_64} old=${2:-}
case ${1:-} in
    canyon) name=Canyon library=canyon shaders=(canyon/bot.metal canyon/canyon.metal) flags=(-DGAME)
        sources=(canyon/common.swift canyon/canyon.swift canyon/render.swift canyon/main.swift) ;;
    shipyard) name=Shipyard library=bridge shaders=(canyon/bot.metal shipyard/bridge.metal) flags=()
        sources=(canyon/common.swift shipyard/main.swift) ;;
    *) echo "usage: build.sh canyon|shipyard <App.app>" >&2; exit 2 ;;
esac
[ -d "$old/Contents/Resources" ] || { echo "Name the $name.app that you downloaded." >&2; exit 2; }
old=$(cd "$old" && pwd)
work=$(dirname "$here")/work
app=$work/$name.app
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
rm -rf "$app"
mkdir -p "$work"
cp -cR "$old" "$app" 2>/dev/null || cp -R "$old" "$app"
cd "$here"
cat "${shaders[@]}" > "$temp/all.metal"
xcrun -sdk macosx metal -std=macos-metal2.2 -mmacosx-version-min=10.15 -ffast-math ${flags[@]+"${flags[@]}"} \
    -c "$temp/all.metal" -o "$temp/all.air"
xcrun -sdk macosx metallib "$temp/all.air" -o "$app/Contents/Resources/$library.metallib"
version=10.15; [ "$arch" = arm64 ] && version=11.0
xcrun swiftc -O -swift-version 5 -suppress-warnings -target "$arch-apple-macos$version" "${sources[@]}" -o "$temp/$name"
rm -f "$app/Contents/MacOS/$name"
cp "$temp/$name" "$app/Contents/MacOS/$name"
xattr -cr "$app"
codesign -f -s - "$app"
echo "$app"
