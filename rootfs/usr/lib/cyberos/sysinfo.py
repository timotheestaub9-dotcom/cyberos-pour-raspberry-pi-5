"""Lecture des capteurs et de l'état réseau (sans dépendance)."""
import os
import re
import subprocess
import time
from pathlib import Path


def _read(p, d=""):
    try:
        return Path(p).read_text().strip()
    except OSError:
        return d


class Cpu:
    def __init__(self):
        self.last = None

    def percent(self):
        f = [int(x) for x in _read("/proc/stat", "cpu 0 0 0 0 0").splitlines()[0].split()[1:]]
        idle, total = f[3] + (f[4] if len(f) > 4 else 0), sum(f)
        prev, self.last = self.last, (idle, total)
        if not prev or total == prev[1]:
            return 0.0
        return max(0.0, min(100.0, 100 * (1 - (idle - prev[0]) / (total - prev[1]))))


def temp():
    v = _read("/sys/class/thermal/thermal_zone0/temp")
    return int(v) / 1000 if v.lstrip("-").isdigit() else None


def mem():
    m = {k: int(v) for k, v in re.findall(r"^(\w+):\s+(\d+)", _read("/proc/meminfo"), re.M)}
    t, a = m.get("MemTotal", 1), m.get("MemAvailable", 0)
    return (t - a) / 1048576, t / 1048576


def disk():
    s = os.statvfs("/")
    return (s.f_blocks - s.f_bfree) * s.f_frsize / 1e9, s.f_blocks * s.f_frsize / 1e9


def uptime():
    s = int(float(_read("/proc/uptime", "0").split()[0]))
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return (f"{d}j " if d else "") + f"{h}h{m:02d}"


class Rates:
    """Débit réseau de l'interface par défaut."""

    def __init__(self):
        self.last = {}

    def get(self, dev):
        base, now = f"/sys/class/net/{dev}/statistics/", time.monotonic()
        rx, tx = (int(_read(base + n, "0") or 0) for n in ("rx_bytes", "tx_bytes"))
        p = self.last.get(dev)
        self.last[dev] = (now, rx, tx)
        if not p or now <= p[0]:
            return 0, 0
        return (rx - p[1]) / (now - p[0]), (tx - p[2]) / (now - p[0])


def human(n):
    for u in ("o/s", "Ko/s", "Mo/s"):
        if n < 1000:
            return f"{n:.0f} {u}" if u != "Mo/s" else f"{n:.1f} {u}"
        n /= 1000
    return f"{n:.1f} Go/s"


def split_nm(line):
    """Découpe une ligne `nmcli -t` en respectant les \\: échappés."""
    return [p.replace("\\:", ":").replace("\\\\", "\\") for p in re.split(r"(?<!\\):", line)]


def nm(*args, timeout=20):
    try:
        r = subprocess.run(["nmcli", "-t", *args], capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, "LC_ALL": "C.UTF-8"})
        return [split_nm(x) for x in r.stdout.splitlines() if x]
    except (OSError, subprocess.TimeoutExpired):
        return []


def network():
    """{'eth': nom|None, 'wifi': ssid|None, 'signal': int, 'ip':, 'dev':, 'state': full|portal|limited|none}"""
    out = {"eth": None, "wifi": None, "hotspot": None, "signal": 0, "ip": "", "dev": "", "state": "none"}
    for f in nm("-f", "DEVICE,TYPE,STATE,CONNECTION", "device"):
        if len(f) >= 4 and f[2].startswith("connected"):
            if f[1] == "ethernet":
                out["eth"] = f[0]
            elif f[1] == "wifi":
                out["hotspot" if f[3] in ("CyberOS-Hotspot", "CyberOS-Alerte") else "wifi"] = f[3]
    if out["wifi"]:
        for f in nm("-f", "IN-USE,SIGNAL", "device", "wifi", "list", "--rescan", "no"):
            if f[0] == "*":
                out["signal"] = int(f[1] or 0)
    c = nm("-f", "CONNECTIVITY", "general")
    if c:
        out["state"] = c[0][0]
    try:
        r = subprocess.run(["ip", "-4", "route", "get", "1.1.1.1"], capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"dev (\S+).*?src (\S+)", r)
        if m:
            out["dev"], out["ip"] = m.groups()
    except (OSError, subprocess.TimeoutExpired):
        pass
    return out


def gateway():
    try:
        r = subprocess.run(["ip", "-4", "route", "show", "default"], capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"via (\S+)", r)
        return m.group(1) if m else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def undervoltage():
    """Vrai si l'alim a été trop faible depuis le démarrage (vcgencmd)."""
    try:
        r = subprocess.run(["vcgencmd", "get_throttled"], capture_output=True, text=True, timeout=5).stdout
        return bool(int(r.strip().split("=")[1], 16) & 0x10001)
    except (OSError, subprocess.TimeoutExpired, IndexError, ValueError):
        return False
