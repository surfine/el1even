#!/bin/sh
# Runs as the first process, in place of launchd, when the kernel gets the boot-arg -vmsetup.
# The host builds the disk without root rights; this gives the data volume its contents
# with the right owners, then restarts. The system volume is not touched.
export PATH=/bin:/sbin:/usr/bin:/usr/sbin:/usr/libexec
here=/System/Volumes/Preboot/VMSetup
data=/System/Volumes/Data
template=/System/Library/Templates/Data

finish() {
    echo "vmsetup: $1"
    cd /
    sync
    umount $data
    sleep 1
    # The first process may never exit, so it asks the kernel to restart by itself.
    exec perl -e 'syscall(55, 0); sleep'
}

# The kernel has run "mount -P 1"; these are launchd's next steps.
init_data_protection
mount -P 2
mount | grep -q " on $data " || finish "failed: cannot mount the data volume"

# ditto may not write the labels of System Integrity Protection, so it always reports errors.
# rootless-init writes them at the next start; mkdisk.py leaves the marker file that it looks for.
# The systems of the Developer Transition Kit cannot do that (see mkdisk.py), so the folders of Rosetta get
# them below.
chown 0:80 $data && chmod 775 $data
ditto $template $data 2>/dev/null
# com.apple.Boot.plist is protected too; only Intel Macs read it.
missing=$(cd $template && find . ! -name com.apple.Boot.plist | while IFS= read -r f; do [ -e "$data/$f" ] || [ -L "$data/$f" ] || echo "$f"; done)
[ -z "$missing" ] || finish "failed: files are missing: $missing"

# rootless-init leaves out folders such as /Library, and in a running macOS nobody can lock them. The
# installer of Rosetta only works if every folder above its files is locked (see also update.sh).
(cd $template && find . -flags +sunlnk) | while IFS= read -r f; do
    [ ! -e "$data/$f" ] || chflags sunlnk "$data/$f"
done
if [ ! -e /System/Volumes/Preboot/*/var/db/.com.apple.templatemigration ]; then
    for f in $data/Library/Apple $data/private/var/db/oah; do
        [ ! -e $f ] || chflags -R restricted $f
    done
fi

if [ -f $here/data/.account ]; then
    { read -r user; read -r id; read -r zone; } < $here/data/.account
    rm $here/data/.account
    home=$data/Users/$user
    ds=$data/private/var/db/dslocal/nodes/Default
    # Copy only files, so that existing folders keep their owners.
    (cd $here/data && find . -type f) | while IFS= read -r f; do
        mkdir -p "$data/${f%/*}" && cp "$here/data/$f" "$data/$f" && chown 0:0 "$data/$f"
    done
    for t in Non_localized English.lproj; do
        ditto "$data/Library/User Template/$t" "$home"
    done
    chown -R 501:20 "$home" && chmod 755 "$home"
    [ -z "$zone" ] || ln -sfh "/var/db/timezone/zoneinfo/$zone" $data/private/etc/localtime
    PlistBuddy -c "Add :users: string $user" -c "Add :groupmembers: string $id" $ds/groups/admin.plist &&
        [ -s "$ds/users/$user.plist" ] && [ -d "$home/Library" ] || finish "failed: cannot add the account"
fi
# Core Animation compresses the pictures of apps on all but a few Apple chips. The virtual graphics card cannot read
# them, and an app that draws with Metal through SwiftUI then stops.
global=$data/Library/Preferences/.GlobalPreferences.plist
PlistBuddy -c "Add :CAEnableIOSurfaceCompression bool false" $global >/dev/null 2>&1
chown 0:0 $global && chmod 644 $global
[ ! -f $here/share.sh ] || . $here/share.sh
[ ! -f $here/ssh.sh ] || . $here/ssh.sh
rm -rf $here
finish "done"
