#!/bin/bash
# Keeps a Developer Transition Kit (ADP3,2) away from Apple's servers while it uses the internet.
#
#   sudo ./dtk-guard.sh on          block every address that Apple owns: also App Store, iCloud and iMessage
#   sudo ./dtk-guard.sh on --names  block only activation, software updates and diagnostic reports, by name
#   sudo ./dtk-guard.sh off         undo everything
#   ./dtk-guard.sh status           show what is blocked, and test it
#   ./dtk-guard.sh hosts            print the names, for a router or a DNS filter
#
# It changes /etc/hosts between two marks, one packet filter anchor, and one file in /Library/LaunchDaemons.
# It does not work in recoveryOS, which has its own system. It does not stop you from erasing the kit.
set -u
export PATH=/usr/bin:/bin:/usr/sbin:/sbin

HOSTS=/etc/hosts
BEGIN='# dtk-guard begin'
END='# dtk-guard end'
ANCHOR=com.apple/dtk-guard              # /etc/pf.conf of macOS already evaluates com.apple/*
SELF=/usr/local/libexec/dtk-guard.sh
STATE=/usr/local/etc/dtk-guard.mode
JOB=/Library/LaunchDaemons/local.dtk-guard.plist

NAMES='
humb.apple.com tbsc.apple.com albert.apple.com
gs.apple.com gg.apple.com ig.apple.com skl.apple.com
mesu.apple.com gdmf.apple.com swscan.apple.com swdist.apple.com swdownload.apple.com
swcdn.apple.com swquery.apple.com updates.cdn-apple.com updates-http.cdn-apple.com
appldnld.apple.com oscdn.apple.com osrecovery.apple.com
xp.apple.com iphonesubmissions.apple.com cssubmissions.apple.com perfdata.apple.com radarsubmissions.apple.com
'
# Apple's own networks. Content that Apple keeps at other companies is blocked by name only.
NETS='17.0.0.0/8 192.35.50.0/24
2620:149::/32 2403:300::/32 2a01:b740::/32'

die() { echo "dtk-guard: $*" >&2; exit 1; }
need_root() { [ "$(id -u)" = 0 ] || die "run it with sudo"; }

# Everything in the hosts file except our own lines. Fails if the marks do not come in a pair.
other_lines() {
    awk -v b="$BEGIN" -v e="$END" '
        $0 == b { if (inside) exit bad = 1; inside = 1; next }
        $0 == e { if (!inside) exit bad = 1; inside = 0; next }
        !inside
        END { exit bad || inside }' "$HOSTS"
}

write_hosts() {     # on | off
    local new
    new=$(mktemp /etc/hosts.dtk-guard.XXXXXX) || die "cannot write to /etc"
    if ! other_lines > "$new"; then
        rm -f "$new"
        die "the dtk-guard marks in $HOSTS are damaged. Repair that file by hand; nothing was changed."
    fi
    if [ "$1" = on ]; then
        {
            [ -z "$(tail -c1 "$new")" ] || echo
            echo "$BEGIN"
            for n in $NAMES; do printf '0.0.0.0 %s\n:: %s\n' "$n" "$n"; done
            echo "$END"
        } >> "$new"
    fi
    chown root:wheel "$new" && chmod 644 "$new" && mv -f "$new" "$HOSTS" || die "could not replace $HOSTS"
    dscacheutil -flushcache
    killall -HUP mDNSResponder 2>/dev/null
    return 0
}

load_filter() {
    { echo "table <apple> const { $(echo $NETS | sed 's/ /, /g') }"
      echo 'block return out quick from any to <apple>'
      echo 'block drop in quick from <apple> to any'; } | pfctl -q -a "$ANCHOR" -f - 2>/dev/null \
        || die "the packet filter refused the rules"
    # The main rules that point to the anchor are not there if something else emptied the packet filter
    pfctl -s rules 2>/dev/null | grep -q '^anchor "com.apple/\*"' || pfctl -q -f /etc/pf.conf 2>/dev/null
    pfctl -s rules 2>/dev/null | grep -q '^anchor "com.apple/\*"' || die "/etc/pf.conf has no com.apple/* anchor"
    pfctl -s info 2>/dev/null | grep -q 'Status: Enabled' || pfctl -q -E 2>/dev/null
    pfctl -s info 2>/dev/null | grep -q 'Status: Enabled' || die "the packet filter does not start"
    for n in $NETS; do pfctl -q -k 0.0.0.0/0 -k "$n" 2>/dev/null; done
    return 0
}

unload_filter() { pfctl -q -a "$ANCHOR" -F all 2>/dev/null; return 0; }

install_job() {
    mkdir -p "$(dirname "$SELF")" "$(dirname "$STATE")"
    [ "$0" -ef "$SELF" ] || install -o root -g wheel -m 755 "$0" "$SELF" || die "cannot install $SELF"
    echo "$1" > "$STATE"
    cat > "$JOB" <<PLIST
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>Label</key><string>local.dtk-guard</string>
<key>ProgramArguments</key><array><string>/bin/bash</string><string>$SELF</string><string>boot</string></array>
<key>RunAtLoad</key><true/>
<key>StartInterval</key><integer>300</integer>
</dict></plist>
PLIST
    chown root:wheel "$JOB" && chmod 644 "$JOB"
    launchctl bootout system "$JOB" 2>/dev/null
    launchctl bootstrap system "$JOB" 2>/dev/null || die "the job that repeats this after a restart does not load"
}

name_blocked() {
    ! dscacheutil -q host -a name "$1" | awk '/^ip/ { if ($2 != "0.0.0.0" && $2 != "::") real = 1 } END { exit !real }'
}

status() {
    local bad=0 n total=0
    grep -qxF "$BEGIN" "$HOSTS" || { echo "off: nothing is blocked"; return 1; }
    for n in $NAMES; do
        total=$((total + 1))
        name_blocked "$n" || { echo "NOT BLOCKED: $n"; bad=1; }
    done
    [ $bad = 0 ] && echo "names: all $total are blocked"
    if [ "$(cat "$STATE" 2>/dev/null)" = all ]; then
        if [ "$(id -u)" != 0 ]; then
            echo "networks: run status with sudo to test them"
        elif pfctl -s info 2>/dev/null | grep -q 'Status: Enabled' &&
             pfctl -s rules 2>/dev/null | grep -q '^anchor "com.apple/\*"' &&
             pfctl -a "$ANCHOR" -s rules 2>/dev/null | grep -q '^block return out quick.*<apple>'; then
            echo "networks: Apple's own addresses are blocked"
        else
            echo "NOT BLOCKED: Apple's own addresses"; bad=1
        fi
    else
        echo "networks: Apple's other addresses are not blocked"
    fi
    [ -f "$JOB" ] || { echo "NOT INSTALLED: the job that repeats this after a restart"; bad=1; }
    if scutil --proxy | grep -Eq '(HTTPS?|SOCKS|ProxyAutoConfig)Enable : 1'; then
        echo "WARNING: a proxy is on. It looks names up by itself, so this block does not hold for it."; bad=1
    fi
    return $bad
}

case "${1:-}" in
on)
    [ $# = 1 ] || { [ $# = 2 ] && [ "$2" = --names ]; } || die "use: on, or on --names"
    [ "$(sysctl -n hw.model)" = ADP3,2 ] || die "this Mac is not a Developer Transition Kit"
    need_root
    write_hosts on
    if [ $# = 1 ]; then load_filter; install_job all; else unload_filter; install_job names; fi
    defaults write /Library/Preferences/com.apple.SoftwareUpdate AutomaticDownload -bool false
    defaults write /Library/Preferences/com.apple.SoftwareUpdate AutomaticallyInstallMacOSUpdates -bool false
    status ;;
boot)
    need_root
    grep -qxF "$BEGIN" "$HOSTS" || write_hosts on
    [ "$(cat "$STATE" 2>/dev/null)" != all ] || load_filter ;;
off)
    need_root
    write_hosts off
    launchctl bootout system "$JOB" 2>/dev/null
    unload_filter
    rm -f "$JOB" "$STATE" "$SELF"
    echo "off: nothing is blocked. Automatic macOS updates stay off; System Preferences can turn them on." ;;
status) status ;;
hosts) printf '%s\n' $NAMES ;;
*) sed -n '2,12s/^# \{0,1\}//p' "$0"; exit 2 ;;
esac
