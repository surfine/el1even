# Part of setup.sh and update.sh: the programs in the virtual Mac for a shared folder and a shared clipboard. macOS
# mounts the folder itself, over NFS. Both programs do nothing if "bigsur set" has not turned them on.
job() {   # folder, name, more of the property list
    file=$data/Library/$1/org.el1even.$2.plist
    mkdir -p "${file%/*}"
    cat > "$file" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict><key>Label</key><string>org.el1even.$2</string><key>RunAtLoad</key><true/>$3</dict></plist>
EOF
    chown 0:0 "$file" && chmod 644 "$file" || finish "failed: cannot write $file"
}
# With QEMU, the folder is at an address that belongs to QEMU, so look for its network first. With Virtualization.framework,
# the program "relay" makes it available. Both take a moment to start.
job LaunchDaemons share '<key>ProgramArguments</key><array><string>/bin/sh</string><string>-c</string>
<string>for i in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do
if /sbin/ifconfig | /usr/bin/grep -q "inet 10.0.2.15 "; then at=10.0.2.100 port=2049; else at=127.0.0.1 port=12049; fi
if /usr/bin/nc -z -G 2 $at $port; then
mkdir -p /Volumes/Shared
/sbin/mount_nfs -o vers=3,tcp,port=$port,mountport=$port,locallocks,soft,intr,actimeo=1,rsize=131072,wsize=131072 $at:/ /Volumes/Shared &amp;&amp; exit
rmdir /Volumes/Shared
fi; sleep 1; done</string></array>'

programs="$data/Library/Application Support/EL1EVEN"
mkdir -p "$programs" && cp $here/clipboard $here/relay "$programs/" && chown -R 0:0 "$programs" &&
    chmod 755 "$programs" "$programs/clipboard" "$programs/relay" || finish "failed: cannot copy the programs for sharing"
job LaunchDaemons relay '<key>ProgramArguments</key><array>
<string>/Library/Application Support/EL1EVEN/relay</string></array>
<key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>'
job LaunchAgents clipboard '<key>ProgramArguments</key><array>
<string>/Library/Application Support/EL1EVEN/clipboard</string></array>
<key>LimitLoadToSessionType</key><string>Aqua</string>
<key>KeepAlive</key><dict><key>SuccessfulExit</key><false/></dict>'
