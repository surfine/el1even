"""Prepare what Setup Assistant would set up on a new Mac: the first account and the network.

The disk only gets a salted PBKDF2 hash of the password, the form that macOS stores.
Language, region, time zone and keyboard come from this Mac.
"""
import hashlib
import os
import plistlib
import re
import subprocess
import uuid

ROUNDS = 100_000


def valid_name(short):
    return bool(re.fullmatch(r"[a-z_][a-z0-9_-]{0,30}", short)) and \
        short not in ("root", "daemon", "nobody", "shared", "admin", "guest")


def locale():
    out = subprocess.run(["defaults", "export", "-g", "-"], capture_output=True).stdout
    prefs = plistlib.loads(out) if out else {}
    return {k: prefs[k] for k in ("AppleLanguages", "AppleLocale", "AppleMeasurementUnits",
                                  "AppleMetricUnits", "AppleTemperatureUnit") if k in prefs}


def network(model):
    """One Ethernet service with DHCP. Setup Assistant would make it; the new disk skips that."""
    service, location = str(uuid.uuid4()).upper(), str(uuid.uuid4()).upper()
    return {
        "__VERSION__": 20191120, "Model": model, "CurrentSet": f"/Sets/{location}",
        "NetworkServices": {service: {
            "UserDefinedName": "Ethernet", "DNS": {}, "SMB": {},
            "IPv4": {"ConfigMethod": "DHCP"}, "IPv6": {"ConfigMethod": "Automatic"},
            "Interface": {"DeviceName": "en0", "Hardware": "Ethernet", "Type": "Ethernet",
                          "UserDefinedName": "Ethernet"},
            "Proxies": {"ExceptionsList": ["*.local", "169.254/16"], "FTPPassive": 1}}},
        "Sets": {location: {"UserDefinedName": "Automatic", "Network": {
            "Global": {"IPv4": {"ServiceOrder": [service]}},
            "Service": {service: {"__LINK__": f"/NetworkServices/{service}"}}}}},
        "System": {"Network": {"HostNames": {"LocalHostName": "Big-Sur"}},
                   "System": {"ComputerName": "Big Sur", "ComputerNameEncoding": 0}}}


def write(out, short, full, password, model="VirtualMac2,1"):
    """Write the files for the data volume into the folder `out`."""
    salt = os.urandom(32)
    shadow = {"SALTED-SHA512-PBKDF2": {
        "entropy": hashlib.pbkdf2_hmac("sha512", password.encode(), salt, ROUNDS, 128),
        "iterations": ROUNDS, "salt": salt}}
    user = {
        "authentication_authority": [";ShadowHash;HASHLIST:<SALTED-SHA512-PBKDF2>"],
        "generateduid": [str(uuid.uuid4()).upper()],
        "gid": ["20"], "home": [f"/Users/{short}"], "name": [short], "passwd": ["********"],
        "realname": [full], "shell": ["/bin/zsh"], "uid": ["501"],
        "ShadowHashData": [plistlib.dumps(shadow, fmt=plistlib.FMT_BINARY)],
    }
    seen = {f"DidSee{k}": True for k in (
        "Accessibility", "ActivationLock", "AppearanceSetup", "ApplePaySetup", "AppStore", "AvatarSetup",
        "CloudSetup", "iCloudLoginForStorageServices", "Privacy", "ScreenTime", "SiriSetup", "SyncSetup",
        "SyncSetup2", "TouchIDSetup", "TrueTone")}
    # The leading "private" is where the data volume itself keeps /var.
    secret = {f"private/var/db/dslocal/nodes/Default/users/{short}.plist"}
    files = {
        f"private/var/db/dslocal/nodes/Default/users/{short}.plist": plistlib.dumps(user, fmt=plistlib.FMT_BINARY),
        "private/var/db/.AppleSetupDone": b"",
        f"Users/{short}/.skipbuddy": b"",
        f"Users/{short}/Library/Preferences/com.apple.SetupAssistant.plist":
            plistlib.dumps(seen, fmt=plistlib.FMT_BINARY),
        "Library/Preferences/.GlobalPreferences.plist": plistlib.dumps(locale()),
        "Library/Preferences/SystemConfiguration/preferences.plist": plistlib.dumps(network(model)),
        # QEMU's keyboard (product 1, vendor 0x627) is an ANSI one; otherwise macOS asks.
        "Library/Preferences/com.apple.keyboardtype.plist": plistlib.dumps({"keyboardtype": {"1-1575-0": 40}}),
    }
    for name, data in files.items():
        p = out / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
        p.chmod(0o600 if name in secret else 0o644)
    zone = os.path.realpath("/etc/localtime").partition("/zoneinfo/")[2]
    (out / ".account").write_text(f"{short}\n{user['generateduid'][0]}\n{zone}\n")

