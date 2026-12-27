#!/bin/bash
# Build everything that a release holds, from source: QEMU, the kernel, the program for
# Virtualization.framework and a small disk helper.
# Needs Xcode, Rust (https://rustup.rs) and: brew install ninja pkgconf glib pixman libslirp dtc nettle spice-protocol
#
#   ./build.sh            fetch the sources, build, and put the results in bin/ and share/
#   ./build.sh package    also make dist/el1even.tar.gz, which runs without Homebrew
#
# Point XNU_REPO and XNU_REV, or QEMU_REPO and QEMU_REV, at other sources if you like.
set -euo pipefail
cd "$(dirname "$0")"
root=$PWD
realroot=$(cd "$(dirname "$0")" && pwd -P)
: "${XNU_REPO:=https://github.com/apple-oss-distributions/xnu.git}" "${XNU_REV:=xnu-7195.141.2}"
: "${QEMU_REPO:=https://github.com/steelbrain/qemu-reims-vgpu.git}" "${QEMU_REV:=b95dc452}"
: "${DISPATCH_REPO:=https://github.com/apple-oss-distributions/libdispatch.git}" "${DISPATCH_REV:=libdispatch-1271.120.2}"
: "${UNFS_REPO:=https://github.com/unfs3/unfs3.git}" "${UNFS_REV:=unfs3-0.9.23}"
AMBROSIA=share/ambrosia.bin
export MACOSX_DEPLOYMENT_TARGET=27.0
jobs=$(sysctl -n hw.logicalcpu)

fetch() {   # name, repository, revision, patches
    stamp="$3 $(cat "${@:4}" | shasum -a 256)"
    [ -d "work/$1/.git" ] && [ "$(cat "work/$1.stamp" 2>/dev/null)" = "$stamp" ] && return
    [ -d "work/$1/.git" ] || { rm -rf "work/$1"; git clone --quiet --no-checkout --filter=blob:none "$2" "work/$1"; }
    rm -f "work/$1.stamp"
    git -C "work/$1" checkout --quiet --force "$3"
    git -C "work/$1" clean --quiet -d --force
    for p in "${@:4}"; do git -C "work/$1" apply --whitespace=nowarn "$root/$p"; done
    echo "$stamp" > "work/$1.stamp"
}

case $root in *[[:space:]]*) work=$(mktemp -d /tmp/bigsur-build.XXXXXX) ;; *) work=$root/work ;; esac
if [ "$work" != "$root/work" ]; then
    # The makefiles of XNU and QEMU cannot handle a space in a path.
    mkdir -p work && rmdir "$work" && ln -s "$root/work" "$work" && trap 'rm -f "$work"' EXIT
fi
mkdir -p work bin share
realwork=$(cd "$work" && pwd -P)
# Keep the paths of this Mac out of the programs. CCC_OVERRIDE_OPTIONS is split at white space,
# so a path with a space cannot go in it; the check at the end catches paths that remain.
prefix_maps="#"
for p in "$work" "$root/work" "$realwork" "$realroot/work"; do
    case $p in *[[:space:]]*) continue ;; esac
    prefix_maps="$prefix_maps +-ffile-prefix-map=$p/="
done
export CCC_OVERRIDE_OPTIONS=$prefix_maps

echo "==> QEMU"
fetch qemu "$QEMU_REPO" "$QEMU_REV" patches/qemu.patch
brew=$(brew --prefix)/opt
mkdir -p work/qemu-build
options=(--target-list=aarch64-softmmu --without-default-features
    --enable-hvf --enable-cocoa --enable-coreaudio --enable-slirp --enable-pixman --enable-nettle --enable-hmp
    --enable-spice-protocol --enable-fdt=system
    --disable-werror --disable-docs --disable-tools --disable-debug-info)
[ "$(cat work/qemu-build/options 2>/dev/null)" = "${options[*]}" ] || rm -f work/qemu-build/build.ninja
(cd "$work/qemu-build"
 [ -f build.ninja ] || ../qemu/configure "${options[@]}" \
     --extra-cflags="-I$brew/dtc/include" --extra-ldflags="-L$brew/dtc/lib" > configure.log
 echo "${options[*]}" > options
 ninja -j"$jobs" qemu-system-aarch64)
rm -f bin/qemu-system-aarch64     # overwriting a signed program in place breaks it
cp work/qemu-build/qemu-system-aarch64 bin/

echo "==> Shared folder"
fetch unfs3 "$UNFS_REPO" "$UNFS_REV" patches/unfs3.patch
(cd work/unfs3
 cp ../../support/unfs3.h config.h
 (cd Config && yacc -d exports.y && lex exports.l)
 xcrun clang -O2 -std=gnu11 -w -include config.h -I. -IConfig -o ../bigsur-share \
     attr.c daemon.c error.c fd_cache.c fh.c fh_cache.c locate.c md5.c mount.c nfs.c password.c readdir.c user.c xdr.c \
     Config/y.tab.c Config/lex.yy.c -ll)
rm -f bin/bigsur-share
cp work/bigsur-share bin/

echo "==> Kernel"
fetch xnu "$XNU_REPO" "$XNU_REV" patches/xnu.patch patches/xnu-dtk.patch
rm -rf work/kernel-sdk work/shims
cp -R support/kernel-sdk support/shims work/
mkdir -p work/kernel-sdk/usr/local/lib/kernel
kernel() {   # name, target
    PATH="$work/shims:$PATH" make -C "$work/$1" -j"$jobs" SDKROOT=macosx SDKVERSION=11.6 \
        KERNEL_SDK_OVERLAY="$work/kernel-sdk" ARCH_CONFIGS=ARM64 MACHINE_CONFIGS=VMAPPLE KERNEL_CONFIGS=RELEASE \
        ARCH_STRING_FOR_CURRENT_MACHINE_CONFIG=arm64e OBJROOT="$work/$1-build/obj" SYMROOT="$work/$1-build/sym" \
        DSTROOT="$work/$1-build/dst" BUILD_WERROR=0 DO_CTFMERGE=0 CTFCONVERT=/usr/bin/true CTFMERGE=/usr/bin/true \
        SCAN_BUILD=/usr/bin/true "$2" >> work/kernel.log 2>&1 ||
        { grep -a 'error:' work/kernel.log | head; echo "the kernel did not build; see work/kernel.log"; exit 1; }
}
: > work/kernel.log
# The kernel's logging comes from libdispatch, which in turn needs the kernel's headers.
[ -d work/libdispatch ] || git -c advice.detachedHead=false clone --quiet --depth 1 --branch "$DISPATCH_REV" \
    "$DISPATCH_REPO" work/libdispatch
kernel xnu installhdrs
dst=$work/xnu-build/dst headers=$work/xnu-build/dst/System/Library/Frameworks/Kernel.framework
xcrun clang -c -arch arm64e -mmacosx-version-min=11.6 -Os -mkernel -nostdinc -std=gnu11 -fblocks -w \
    -DKERNEL=1 -DDISPATCH_USE_DTRACE=0 \
    -DOS_ATOMIC_CONFIG_MEMORY_ORDER_DEPENDENCY=1 -DOS_ATOMIC_CONFIG_STARVATION_FREE_ONLY=0 \
    -Iwork/libdispatch -Iwork/libdispatch/src -Iwork/libdispatch/private \
    -I"$headers/PrivateHeaders" -I"$headers/Headers" \
    -I"$dst/usr/local/include" -I"$dst/usr/local/include/os" -I"$dst/usr/local/include/firehose" \
    -idirafter "$(xcrun --sdk macosx --show-sdk-path)/usr/include" \
    work/libdispatch/src/firehose/firehose_buffer.c -o work/firehose_buffer.o
rm -f work/kernel-sdk/usr/local/lib/kernel/libfirehose_kernel.a
xcrun libtool -static -o work/kernel-sdk/usr/local/lib/kernel/libfirehose_kernel.a work/firehose_buffer.o
kernel xnu all
cp work/xnu-build/obj/RELEASE_ARM64_VMAPPLE/kernel.release.vmapple share/kernel
if strings bin/qemu-system-aarch64 share/kernel | grep -F -e "$work/" -e "$root/" -e "$realwork/" -e "$realroot/"; then
    echo "a path of this Mac is in a program"; exit 1
fi

echo "==> Virtualization.framework"
xcrun clang -O2 -Wall -fobjc-arc -framework Virtualization -framework ParavirtualizedGraphics -framework Metal \
    -framework AppKit -framework IOSurface -framework QuartzCore -o work/bigsur-vz src/vz/main.m
codesign --force --sign - --entitlements support/vz.entitlements work/bigsur-vz 2>/dev/null
# In this variable a separator goes between the options, so a path can hold a space.
(cd src/vz/image
 CARGO_ENCODED_RUSTFLAGS=$(printf -- '--remap-path-prefix=%s=\x1f--remap-path-prefix=%s=' "${CARGO_HOME:-$HOME/.cargo}/" "$realroot/") \
     CARGO_TARGET_DIR=$work/vz-image cargo build --quiet --release --locked)
for f in work/bigsur-vz work/vz-image/release/bigsur-vz-image; do
    rm -f "bin/${f##*/}"
    cp "$f" bin/
done
if strings bin/bigsur-vz bin/bigsur-vz-image | grep -F -e "$HOME/" -e "$root/" -e "$realroot/"; then
    echo "a path of this Mac is in a program"; exit 1
fi

echo "==> Graphics driver"
xcrun clang -arch arm64e -arch x86_64 -mmacosx-version-min=11.0 -fobjc-arc -Os -Wall -Wl,-no_warn_inits -dynamiclib \
    -framework Foundation -framework Metal -o share/readback.dylib src/readback.m \
    -install_name /System/Library/Extensions/AppleParavirtGPUMetalIOGPUFamily.bundle/Contents/Resources/readback.dylib
# For the Developer Transition Kit. Programs for Intel processors use the graphics driver too, but not its compiler.
plugin=/System/Library/Extensions/AppleParavirtGPUMetalIOGPUFamily.bundle/Contents/Resources
for_kit=(-arch arm64e -arch x86_64 -mmacosx-version-min=11.0 -O1 -Wall -Wno-incompatible-function-pointer-types)
xcrun clang "${for_kit[@]}" -fno-objc-arc -c -o work/shmem.o src/dtk/shmem.m
xcrun clang "${for_kit[@]}" -fobjc-arc -Wl,-no_warn_inits -dynamiclib \
    -framework Foundation -framework Metal -framework IOKit -o share/dtk.dylib \
    src/readback.m src/dtk/a12z.m src/dtk/tile.m src/dtk/fetch.m src/dtk/lock.m work/shmem.o -install_name $plugin/dtk.dylib
compiler=libAppleParavirtCompilerPluginIOGPUFamily.dylib
xcrun clang -arch arm64e -mmacosx-version-min=11.0 -dynamiclib -x c /dev/null -o share/$compiler \
    -Wl,-reexport_library,src/dtk/compiler.tbd -install_name $plugin/$compiler
echo "==> Programs for sharing"
xcrun clang -arch arm64 -mmacosx-version-min=11.0 -fobjc-arc -Os -Wall -framework AppKit -o share/clipboard src/guest/clipboard.m
xcrun clang -arch arm64 -mmacosx-version-min=11.0 -Os -Wall -o share/relay src/guest/relay.c
echo "==> Disk helper"
xcrun clang -Os -Wall -framework CoreFoundation -o bin/apfsvol src/apfsvol.c
[ -f $AMBROSIA ] || { echo "put ambrosia.bin (Ambrosia 0.1.4) in share/"; exit 1; }

[ "${1:-}" = package ] || exit 0
echo "==> Package"
rm -rf dist
out=dist/el1even
mkdir -p $out/bin $out/dylib
cp -R bigsur lib guest share licenses README.md README.zh-CN.md LICENSE $out/
find $out -name __pycache__ -prune -exec rm -rf {} +
cp bin/apfsvol bin/qemu-system-aarch64 bin/bigsur-share bin/bigsur-vz bin/bigsur-vz-image $out/bin/

# Take the Homebrew libraries along and point everything at the copies.
bundle() {   # file, path to the library folder as seen from it
    otool -L "$1" | awk '/^\t\/opt\/homebrew|^\t\/usr\/local/{print $1}' | while read -r lib; do
        name=$(basename "$lib")
        install_name_tool -change "$lib" "$2/$name" "$1" 2>/dev/null
        [ -f "$out/dylib/$name" ] && continue
        cp "$lib" "$out/dylib/$name"
        chmod u+w "$out/dylib/$name"
        install_name_tool -id "@loader_path/$name" "$out/dylib/$name" 2>/dev/null
        bundle "$out/dylib/$name" @loader_path
    done
}
bundle $out/bin/qemu-system-aarch64 @loader_path/../dylib
for f in $out/dylib/*; do
    codesign --force --sign - "$f" 2>/dev/null
done
codesign --force --sign - --entitlements support/qemu.entitlements $out/bin/qemu-system-aarch64 2>/dev/null
if otool -L $out/bin/* $out/dylib/* | grep -E '^\t(/opt/homebrew|/usr/local)'; then
    echo "a Homebrew library is still linked"; exit 1
fi
tar -C dist --uid 0 --gid 0 --no-xattrs --no-mac-metadata -czf dist/el1even.tar.gz el1even
sum=$(shasum -a 256 dist/el1even.tar.gz | cut -d' ' -f1)
sed "s/^SHA256=.*/SHA256=$sum/" install.sh > dist/install.sh
chmod +x dist/install.sh
ls -l dist/el1even.tar.gz
