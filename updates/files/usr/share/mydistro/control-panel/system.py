"""Facts about this computer and its updates. Nothing here needs admin rights."""
import glob
import gzip
import json
import os
import re
import shutil
import subprocess
import time

STATUS = "/run/mydistro/status.json"
OS_PACKAGE = "mydistro-desktop"
ENV = dict(os.environ, LC_ALL="C.UTF-8")


def read(path, default=""):
    try:
        with open(path, errors="replace") as f:
            return f.read().strip()
    except OSError:
        return default


def output(*command):
    try:
        return subprocess.run(command, env=ENV, text=True, capture_output=True).stdout
    except OSError:
        return ""


def os_release():
    pairs = (line.split("=", 1) for line in read("/etc/os-release").splitlines() if "=" in line)
    return {key: value.strip('"') for key, value in pairs}


def size(number):
    for unit in ("bytes", "KB", "MB", "GB"):
        if number < 1000:
            break
        number /= 1000
    else:
        unit = "TB"
    return f"{number:.0f} {unit}" if number >= 10 or unit == "bytes" else f"{number:.1f} {unit}"


def is_live():
    return os.path.isdir("/run/live/medium")


# --- About this computer ---------------------------------------------------

def about():
    cpu = re.search(r"^model name\s*:\s*(.+)$", read("/proc/cpuinfo"), re.M)
    memory = re.search(r"^MemTotal:\s*(\d+)", read("/proc/meminfo"), re.M)
    model = " ".join(filter(None, (read("/sys/class/dmi/id/sys_vendor"),
                                   read("/sys/class/dmi/id/product_name"))))
    rows = [
        ("Computer name", os.uname().nodename),
        ("Model", model),
        ("Processor", re.sub(r"\((R|TM)\)", "", cpu[1]) if cpu else ""),
        ("Memory", f"{int(memory[1]) * 1024 / 2**30:.1f} GB" if memory else ""),
        ("Built on", f"Debian {read('/etc/debian_version')}"),
        ("Linux version", os.uname().release),
    ]
    return [(name, value) for name, value in rows if value]


def disk():
    usage = shutil.disk_usage("/")
    return 1 - usage.free / usage.total, f"{size(usage.free)} free of {size(usage.total)}"


# --- Updates ---------------------------------------------------------------

def worker_status():
    """What the background update service is doing, or {} if nothing."""
    try:
        data = json.loads(read(STATUS) or "{}")
    except ValueError:
        return {}
    if data.get("state") in ("checking", "installing") and not os.path.exists(f"/proc/{data.get('pid')}"):
        return {"state": "error", "time": data.get("time", 0), "error": "The last update was interrupted. Try again."}
    return data


def available():
    """Updates that can be installed now: (the OS update or None, other updates)."""
    found = {}
    plan = output("apt-get", "-s", "-o", "Debug::NoLocking=1", "upgrade", "--with-new-pkgs")
    for name, old, new in re.findall(r"^Inst (\S+)(?: \[(\S+)\])? \((\S+) ", plan, re.M):
        found[name] = {"name": name, "old": old, "new": new, "about": "", "notes": "", "size": 0}
    if found:
        for record in output("apt-cache", "show", "--no-all-versions", *found).split("\n\n"):
            fields = dict(re.findall(r"^([\w-]+): (.*)$", record, re.M))
            item = found.get(fields.get("Package"))
            if item:
                item["about"] = fields.get("Description-en") or fields.get("Description", "")
                item["notes"] = fields.get("Whats-New", "")
                item["size"] = int(fields.get("Size", 0))
    main = found.pop(OS_PACKAGE, None)
    return main, sorted(found.values(), key=lambda item: item["name"])


def last_checked():
    stamps = ("/var/lib/mydistro/last-check", "/var/lib/apt/periodic/update-stamp")
    times = [os.path.getmtime(path) for path in stamps if os.path.exists(path)]
    return max(times) if times else None


def when(moment):
    day = time.strftime("%Y-%j", time.localtime(moment))
    clock = time.strftime("%H:%M", time.localtime(moment))
    if day == time.strftime("%Y-%j"):
        return f"today at {clock}"
    if day == time.strftime("%Y-%j", time.localtime(time.time() - 86400)):
        return f"yesterday at {clock}"
    return time.strftime("%d %B at %H:%M", time.localtime(moment)).lstrip("0")


def automatic():
    return '"0"' not in output("apt-config", "dump", "APT::Periodic::Unattended-Upgrade")


def connected():
    """False if this copy was built without a signing key (see updates/setup.sh)."""
    return os.path.exists("/etc/apt/sources.list.d/mydistro.sources")


def restart_needed():
    return os.path.exists("/run/reboot-required")


def sign_out_needed():
    seen = read(os.path.expanduser("~/.local/state/mydistro-version"))
    return bool(seen) and seen != os_release().get("VERSION_ID")


def history(limit=12):
    """Past updates, newest first: (title, names, date)."""
    entries = []
    for path in sorted(glob.glob("/var/log/apt/history.log*"), key=os.path.getmtime, reverse=True):
        try:
            with (gzip.open if path.endswith(".gz") else open)(path, "rt", errors="replace") as f:
                blocks = f.read().split("\n\n")
        except OSError:
            continue
        for block in reversed(blocks):
            fields = dict(re.findall(r"^([\w-]+): (.*)$", block, re.M))
            if "Upgrade" not in fields:
                continue
            changes = re.findall(r"([^\s,:]+):\w+ \(([^,]+), ([^)]+)\)", fields["Upgrade"])
            names = [name for name, _, _ in changes if name != OS_PACKAGE]
            own = next((new for name, _, new in changes if name == OS_PACKAGE), None)
            parts = [f"{os_release().get('NAME')} {own}"] if own else []
            if names:
                parts.append(f"{len(names)} other update{'s' if len(names) > 1 else ''}" if own
                             else f"{len(names)} update{'s' if len(names) > 1 else ''}")
            try:
                date = when(time.mktime(time.strptime(fields["Start-Date"], "%Y-%m-%d  %H:%M:%S")))
            except (KeyError, ValueError):
                date = ""
            if "Error" in fields:
                parts.append("didn't finish")
            entries.append((", ".join(parts), ", ".join(names), date))
            if len(entries) == limit:
                return entries
    return entries
