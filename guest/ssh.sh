# Part of setup.sh and update.sh: turns Remote Login on for a key of bigsur, or off again. "ssh-key" holds the
# public key, or nothing.
overrides=$data/private/var/db/com.apple.xpc.launchd/disabled.plist
key=$(cat $here/ssh-key)
off=true
[ -z "$key" ] || off=false

mkdir -p ${overrides%/*}
PlistBuddy -c "Set :com.openssh.sshd $off" $overrides >/dev/null 2>&1 ||
    PlistBuddy -c "Add :com.openssh.sshd bool $off" $overrides >/dev/null 2>&1 || finish "failed: cannot change Remote Login"

# launchd writes this list again at each start. If the virtual Mac loses power at that moment, the entry can be gone, and
# with it Remote Login. This puts it back. It leaves an entry alone that turns Remote Login off.
if [ -n "$key" ]; then
    job LaunchDaemons ssh '<key>ProgramArguments</key><array><string>/bin/sh</string><string>-c</string>
<string>/bin/launchctl print-disabled system | /usr/bin/grep -q com.openssh.sshd ||
/bin/launchctl load -w /System/Library/LaunchDaemons/ssh.plist</string></array>'
else
    rm -f "$data/Library/LaunchDaemons/org.el1even.ssh.plist"
fi

allow() {   # home folder, owner, options of the key
    [ -d "$1/.ssh" ] || { mkdir -p "$1/.ssh" && chmod 700 "$1/.ssh" && chown $2 "$1/.ssh"; }
    list=$1/.ssh/authorized_keys
    # Other keys in the list belong to the user.
    { [ ! -f "$list" ] || grep -v ' bigsur$' "$list"; [ -z "$key" ] || echo "$3$key"; } > "$list.new"
    mv "$list.new" "$list" && chmod 600 "$list" && chown $2 "$list" || finish "failed: cannot write $list"
}

account=
for f in $data/private/var/db/dslocal/nodes/Default/users/*.plist; do
    [ "$(PlistBuddy -c 'Print :uid:0' "$f" 2>/dev/null)" = 501 ] || continue
    account=$(PlistBuddy -c 'Print :name:0' "$f")
    allow "$data$(PlistBuddy -c 'Print :home:0' "$f")" 501:20 "restrict,pty "
done
[ -n "$account" ] || finish "failed: there is no account for Remote Login"
# The administrator's account can do one thing with this key.
allow $data/private/var/root 0:0 'restrict,command="/sbin/shutdown -h now" '
echo "vmaccount: $account"
