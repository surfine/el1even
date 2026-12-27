#!/bin/sh
# Runs in place of setup.sh in a virtual Mac that is in use already, for "bigsur update".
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
    exec perl -e 'syscall(55, 0); sleep'
}

init_data_protection
mount -P 2
mount | grep -q " on $data " || finish "failed: cannot mount the data volume"

# Virtual Macs from before version 0.3.0 have folders that are not locked, so Rosetta cannot be installed.
(cd $template && find . -flags +sunlnk) | while IFS= read -r f; do
    [ ! -e "$data/$f" ] || chflags sunlnk "$data/$f"
done
if [ ! -e /System/Volumes/Preboot/*/var/db/.com.apple.templatemigration ]; then
    for f in $data/Library/Apple $data/private/var/db/oah; do
        [ ! -e $f ] || chflags -R restricted $f
    done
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
