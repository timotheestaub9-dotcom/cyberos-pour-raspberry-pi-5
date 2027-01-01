"""Allume et éteint le mode alerte : le Wi-Fi du deck, la messagerie, l'économie d'énergie. Sans GTK."""
import glob
import json
import os
import re
import secrets
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

PROFIL, ADRESSE = "CyberOS-Alerte", "10.43.0.1"
STATUT = Path("/run/cyberos-alerte/etat.json")
CONF = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "cyberos" / "alerte.json"
ECO = CONF.with_name("eco.json")       # sur la carte : après une coupure, l'accueil remet l'écran comme avant


def lance(*cmd, timeout=40, entree=None):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout, input=entree, env={**os.environ, "LC_ALL": "C.UTF-8"})
        return r.returncode == 0, (r.stdout + r.stderr).strip()
    except subprocess.TimeoutExpired:
        return False, "Délai dépassé"
    except OSError as e:
        return False, str(e)


# --- réglages -------------------------------------------------------------------------
def lis():
    try:
        c = json.loads(CONF.read_text())
        assert isinstance(c, dict)
    except (OSError, ValueError, AssertionError):
        c = {}
    if not re.fullmatch(r"[a-z2-9]{10}", str(c.get("mdp", ""))):
        # facile à dicter : ni l, ni o, ni 0, ni 1
        c["mdp"] = "".join(secrets.choice("abcdefghijkmnpqrstuvwxyz23456789") for _ in range(10))
        ecris(c)
    return c


def ecris(c):
    """Fichier lisible par l'utilisateur seul : il contient la fiche médicale."""
    CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = CONF.with_suffix(".tmp")
    tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        json.dump(c, f, ensure_ascii=False, indent=1)
        f.flush()
        os.fsync(f.fileno())
    tmp.replace(CONF)


def note(**k):
    c = lis()
    c.update(k)
    ecris(c)
    return c


def ssid(c=None):
    return "SOS-CYBEROS-OUVERT" if (c or lis()).get("ouvert") else "SOS-CYBEROS"


def qr_wifi(c):
    return f"WIFI:T:nopass;S:{ssid(c)};;" if c.get("ouvert") else f"WIFI:T:WPA;S:{ssid(c)};P:{c['mdp']};;"


# --- marche / arrêt ---------------------------------------------------------------------
def statut():
    """None si le mode alerte est éteint, sinon {'sos': n, 'dernier': id}."""
    try:
        return json.loads(STATUT.read_text())
    except (OSError, ValueError):
        return None


def carte_wifi():
    ok, out = lance("nmcli", "-t", "-f", "DEVICE,TYPE", "device")
    return next((x.split(":")[0] for x in out.splitlines() if x.endswith(":wifi")), None) if ok else None


def wifi_allume():
    """Crée le Wi-Fi du deck. (ok, message)"""
    c = lis()
    lance("sudo", "-n", "rfkill", "unblock", "wifi")
    lance("nmcli", "radio", "wifi", "on")
    dev = carte_wifi()
    if not dev:
        return False, "Pas de carte Wi-Fi trouvée. Le reste du mode alerte marche quand même."
    lance("nmcli", "connection", "delete", PROFIL)
    secu = [] if c.get("ouvert") else ["wifi-sec.key-mgmt", "wpa-psk", "wifi-sec.proto", "rsn", "wifi-sec.pairwise", "ccmp", "wifi-sec.psk", c["mdp"]]
    ok, out = lance("nmcli", "connection", "add", "type", "wifi", "ifname", dev, "con-name", PROFIL, "autoconnect", "no", "ssid", ssid(c),
                    "802-11-wireless.mode", "ap", "802-11-wireless.band", "bg", "802-11-wireless.channel", "6", "ipv4.method", "manual",
                    "ipv4.addresses", ADRESSE + "/24", "ipv4.never-default", "yes", "ipv6.method", "disabled", *secu)
    if ok:
        ok, out = lance("nmcli", "connection", "up", PROFIL, timeout=60)
    return ok, "" if ok else "Le Wi-Fi n'a pas démarré : " + re.sub(r"^(Error|Erreur)\s*:\s*", "", out)[:200]


def wifi_en_marche():
    return PROFIL in lance("nmcli", "-t", "-f", "NAME", "connection", "show", "--active")[1].splitlines()


def appareils():
    """Nombre d'appareils reliés en ce moment."""
    dev = carte_wifi()
    return lance("iw", "dev", dev, "station", "dump")[1].count("Station ") if dev else 0


def demarre():
    ok, out = lance("sudo", "-n", "systemctl", "restart", "cyberos-alerte.service")
    if not ok:
        return False, "La messagerie n'a pas démarré : " + out[:200]
    return wifi_allume()


def arrete():
    eco(False)
    lance("sudo", "-n", "systemctl", "stop", "cyberos-alerte.service")
    dev = carte_wifi()
    lance("nmcli", "connection", "down", PROFIL)
    lance("nmcli", "connection", "delete", PROFIL)
    if dev:
        lance("nmcli", "device", "set", dev, "autoconnect", "yes")      # le deck retrouve son Wi-Fi habituel tout seul


def api(chemin, corps=None):
    """Parle à la messagerie, depuis le deck. Lève ValueError avec un message clair."""
    d = None if corps is None else json.dumps(corps).encode()
    q = urllib.request.Request("http://127.0.0.1" + chemin, d, {"Content-Type": "application/json"} if d else {})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(q, timeout=5) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise ValueError(json.loads(e.read() or b"{}").get("erreur", "Refusé.")) from None
    except OSError:
        raise ValueError("La messagerie ne répond pas.") from None


# --- énergie et heure -------------------------------------------------------------------
def lumiere(pct=None):
    """Lit ou règle la luminosité en %. None si l'écran ne se règle pas."""
    d = sorted(glob.glob("/sys/class/backlight/*"))
    if not d:
        return None
    try:
        mx = int(Path(d[0], "max_brightness").read_text())
        if pct is not None:
            Path(d[0], "brightness").write_text(str(max(1, round(mx * pct / 100))))
        return round(100 * int(Path(d[0], "brightness").read_text()) / mx)
    except (OSError, ValueError):
        return None


def eco(on):
    """Économie : écran sombre, processeur au minimum, veille après 1 minute. Tout revient comme avant ensuite."""
    if on and not ECO.exists():
        ECO.parent.mkdir(parents=True, exist_ok=True)
        ECO.write_text(json.dumps({"lumiere": lumiere()}))
        lumiere(15)
        lance("sudo", "-n", "cyber-admin", "eco", "on")
        lance("cyber-screen", "idle", "1")
    elif not on and ECO.exists():
        try:
            avant = json.loads(ECO.read_text()).get("lumiere")
        except (OSError, ValueError):
            avant = 60
        ECO.unlink(missing_ok=True)
        if avant:
            lumiere(avant)
        lance("sudo", "-n", "cyber-admin", "eco", "off")
        lance("cyber-screen", "idle")


def eco_active():
    return ECO.exists()


def autonomie(mah, economie):
    """Heures restantes, à peu près, avec une batterie externe de mah (notée en 3,7 V). Perte de conversion : 15 %."""
    return mah / 1000 * 3.7 * .85 / (6 if economie else 9)


def heure_sure():
    """Vrai si l'heure vient d'Internet."""
    return lance("timedatectl", "show", "-p", "NTPSynchronized", "--value")[1] == "yes"
