"""Modules à brancher sur les broches du Pi : bus, radio CC1101 (écoute), NFC PN532, RFID RDM6300, iButton, GPIO."""
import glob
import os
import re
import select
import subprocess
import termios
import threading
import time
from pathlib import Path

from . import store


class Absent(Exception):
    """Module pas branché : le texte dit comment faire."""


def overlay(nom, *params):
    """Active un pilote à chaud (jusqu'au redémarrage)."""
    if not _la("dtoverlay"):
        return
    l = subprocess.run(["sudo", "-n", "dtoverlay", "-l"], capture_output=True, text=True, timeout=10, check=False).stdout
    if not re.search(rf"\b{re.escape(nom)}(-pi5)?\b(?!-)", l):
        subprocess.run(["sudo", "-n", "dtoverlay", nom, *params], capture_output=True, timeout=10, check=False)
        time.sleep(.6)


def _la(prog):
    return any(os.access(os.path.join(d, prog), os.X_OK) for d in os.environ.get("PATH", "/usr/bin").split(":"))


def _param(p, module, dev):
    if not glob.glob(dev):
        for c in (["dtparam", p], ["modprobe", module]):
            if _la(c[0]) or c[0] == "modprobe":
                subprocess.run(["sudo", "-n", *c], capture_output=True, timeout=10, check=False)
        for _ in range(10):
            if glob.glob(dev):
                break
            time.sleep(.1)


# --- I2C ------------------------------------------------------------------------------------------
I2C_NOMS = {0x24: "PN532 (NFC)", 0x27: "Écran LCD", 0x3C: "Écran OLED", 0x3D: "Écran OLED", 0x40: "INA219 / SHT", 0x44: "SHT3x", 0x48: "ADS1115",
            0x50: "Mémoire EEPROM", 0x57: "MAX3010x", 0x68: "Horloge / MPU6050", 0x76: "BME280", 0x77: "BME280 / BMP180", 0x23: "BH1750 (lumière)"}


def i2c():
    _param("i2c_arm=on", "i2c-dev", "/dev/i2c-1")
    if not os.path.exists("/dev/i2c-1"):
        raise Absent("Le bus I2C ne s'est pas activé. Il se trouve sur les broches 3 (SDA) et 5 (SCL).")
    from smbus2 import SMBus
    return SMBus(1)


def i2c_scan(bus=None):
    out = []
    b = bus or i2c()
    try:
        for a in range(0x08, 0x78):
            try:
                b.read_byte(a)
                out.append(a)
            except OSError:
                pass
    finally:
        b.close()
    return out


# --- NFC : PN532 en I2C ---------------------------------------------------------------------------
NFC_AIDE = ("Il faut un module PN532, réglé sur I2C (petits interrupteurs : 1 sur ON, 2 sur OFF).\n"
            "VCC sur 3,3 V (broche 1), GND sur broche 9, SDA sur broche 3, SCL sur broche 5.")
URI = ("", "http://www.", "https://www.", "http://", "https://", "tel:", "mailto:")


class PN532:
    def __init__(self, bus=None):
        try:
            self.b = bus or i2c()
        except Absent:
            raise Absent(NFC_AIDE) from None
        try:
            v = self.cmd(0x02, essais=2)
        except OSError:
            self.b.close()
            raise Absent(NFC_AIDE) from None
        self.version = f"{v[1]}.{v[2]}"
        self.cmd(0x14, 1, 0x14, 1)
        self.cmd(0x32, 5, 0xFF, 1, 2)          # ne pas chercher une carte sans fin

    def _w(self, data):
        from smbus2 import i2c_msg
        self.b.i2c_rdwr(i2c_msg.write(0x24, data))

    def _r(self, n):
        from smbus2 import i2c_msg
        m = i2c_msg.read(0x24, n)
        self.b.i2c_rdwr(m)
        return bytes(list(m))

    def _pret(self, n, delai):
        fin = time.monotonic() + delai
        while time.monotonic() < fin:
            try:
                r = self._r(n + 1)
                if r and r[0] & 1:
                    return r[1:]
            except OSError:
                if delai < .3:
                    raise
            time.sleep(.01)
        raise OSError("PN532 muet")

    def cmd(self, *c, delai=1.0, essais=1):
        d = bytes((0xD4, *c))
        trame = bytes((0, 0, 0xFF, len(d), -len(d) & 255)) + d + bytes((-sum(d) & 255, 0))
        for i in range(essais):
            try:
                self._w(trame)
                if self._pret(6, .25)[:6] != b"\0\0\xff\0\xff\0":
                    raise OSError("pas d'accord du PN532")
                r = self._pret(62, delai)
                break
            except OSError:
                if i == essais - 1:
                    raise
                time.sleep(.05)
        i = r.find(b"\0\xff")
        n = r[i + 2]
        corps = r[i + 4:i + 4 + n]
        if i < 0 or (n + r[i + 3]) & 255 or len(corps) < n or (sum(corps) + r[i + 4 + n]) & 255 or corps[:2] != bytes((0xD5, c[0] + 1)):
            raise OSError("réponse du PN532 abîmée")
        return corps[2:]

    def cherche(self):
        """-> dict de la carte posée, ou None."""
        r = self.cmd(0x4A, 1, 0)
        if r[0]:
            n = r[5]
            return {"type": "ISO14443-3A", "atqa": r[2:4], "sak": r[4], "uid": r[6:6 + n]}
        r = self.cmd(0x4A, 1, 3, 0)
        if r[0]:
            return {"type": "ISO14443-3B", "uid": r[3:7], "app": r[7:11], "proto": r[11:14]}
        return None

    def page(self, n):
        r = self.cmd(0x40, 1, 0x30, n)
        if r[0] & 0x3F or len(r) < 17:
            raise OSError(f"page {n} illisible")
        return r[1:17]

    def ecris_page(self, n, d):
        r = self.cmd(0x40, 1, 0xA2, n, *d)
        if r[0] & 0x3F:
            raise OSError("L'étiquette refuse l'écriture (verrouillée ?).")

    def ferme(self):
        self.b.close()


NTAG = {0x12: ("NTAG213", 45), 0x3E: ("NTAG215", 135), 0x6D: ("NTAG216", 231), 0x06: ("Ultralight", 16)}


def famille(c):
    """Nom lisible d'après le SAK."""
    if c["type"] != "ISO14443-3A":
        return "Carte type B"
    return {0x00: "NTAG / Ultralight", 0x08: "Mifare Classic 1K", 0x18: "Mifare Classic 4K", 0x09: "Mifare Mini",
            0x20: "Carte sécurisée (banque, transport, badge...)", 0x28: "Carte sécurisée"}.get(c["sak"], "Carte ISO14443-A")


def nfc_lis(stop, puce=None):
    """Attend une carte ; lit le contenu public des étiquettes NTAG."""
    p = puce or PN532()
    try:
        while not stop.is_set():
            c = p.cherche()
            if c:
                c["nom"] = famille(c)
                if c["type"] == "ISO14443-3A" and c["sak"] == 0:
                    try:
                        t = p.page(0)
                        c["nom"], n = NTAG.get(t[14], ("Ultralight", 16))
                        for k in range(4, n, 4):
                            t += p.page(k)
                        c["pages"] = t[:n * 4]
                        c["ndef"] = ndef_lis(c["pages"][16:])
                    except OSError:
                        c.setdefault("pages", b"")
                return c
            stop.wait(.15)
    finally:
        p.ferme()
    return None


def ndef_lis(m):
    """Mémoire NDEF -> liste de textes lisibles."""
    out, i = [], 0
    while i < len(m) - 1:
        t = m[i]
        if t == 0xFE:
            break
        if t == 0:
            i += 1
            continue
        n, i = (int.from_bytes(m[i + 2:i + 4], "big"), i + 4) if m[i + 1] == 0xFF else (m[i + 1], i + 2)
        if t == 3:
            d, k = m[i:i + n], 0
            while k + 3 <= len(d):
                e = d[k]
                court = e & 0x10
                nt, k2 = d[k + 1], k + 3 if court else k + 6
                np = d[k + 2] if court else int.from_bytes(d[k + 2:k + 6], "big")
                ni = 0
                if e & 8:
                    ni, k2 = d[k2] if k2 < len(d) else 0, k2 + 1
                typ, pl = d[k2:k2 + nt], d[k2 + nt + ni:k2 + nt + ni + np]
                if typ == b"U" and pl:
                    out.append((URI[pl[0]] if pl[0] < len(URI) else "") + pl[1:].decode("utf-8", "replace"))
                elif typ == b"T" and pl:
                    out.append(pl[1 + (pl[0] & 63):].decode("utf-16" if pl[0] & 128 else "utf-8", "replace"))
                elif np:
                    out.append(f"[{typ.decode('latin1')}, {np} octets]")
                k = k2 + nt + ni + np
                if e & 0x40:
                    break
        i += n
    return out


def ndef_fais(texte):
    """Adresse web ou texte -> octets à écrire."""
    if re.match(r"(https?://|tel:|mailto:)", texte):
        k = max((k for k, u in enumerate(URI) if u and texte.startswith(u)), key=lambda k: len(URI[k]))
        typ, pl = b"U", bytes((k,)) + texte[len(URI[k]):].encode()
    else:
        typ, pl = b"T", b"\x02fr" + texte.encode()
    if len(pl) > 240:
        raise ValueError("Texte trop long pour une étiquette.")
    m = bytes((0xD1, 1, len(pl))) + typ + pl
    m = (bytes((3, len(m))) if len(m) < 255 else b"\x03\xff" + len(m).to_bytes(2, "big")) + m + b"\xfe"
    return m + bytes(-len(m) % 4)


def nfc_ecris(stop, texte, puce=None):
    """Écrit une adresse ou un texte sur une étiquette NTAG vierge ou déjà au format NDEF."""
    d = ndef_fais(texte)
    p = puce or PN532()
    try:
        while not stop.is_set():
            c = p.cherche()
            if c:
                if c.get("sak") != 0 or c["type"] != "ISO14443-3A":
                    raise ValueError("Ce n'est pas une étiquette NTAG. Je n'écris pas sur les badges ni les cartes.")
                cc = p.page(3)[:4]
                if cc[0] != 0xE1:
                    raise ValueError("Cette étiquette n'est pas prévue pour du texte.")
                if len(d) > cc[2] * 8:
                    raise ValueError("Texte trop long pour cette étiquette.")
                for i in range(0, len(d), 4):
                    p.ecris_page(4 + i // 4, d[i:i + 4])
                lu = b"".join(p.page(4 + k) for k in range(0, (len(d) + 3) // 4, 4))[:len(d)]
                if lu != d:
                    raise OSError("La relecture est différente. Recommence sans bouger l'étiquette.")
                return True
            stop.wait(.15)
    finally:
        p.ferme()
    return None


def nfc_champs(c):
    typ = "NTAG/Ultralight" if c.get("pages") else c["type"]
    f = [("Filetype", "Flipper NFC device"), ("Version", 4), ("#", "Device type can be ISO14443-3A, ISO14443-3B, ISO14443-4A, NTAG/Ultralight"),
         ("Device type", typ), ("#", "UID is common for all formats"), ("UID", store.hexa(c["uid"]))]
    if c["type"] == "ISO14443-3B":
        return f + [("Application data", store.hexa(c["app"])), ("Protocol info", store.hexa(c["proto"]))]
    f += [("ATQA", store.hexa(c["atqa"])), ("SAK", f"{c['sak']:02X}")]
    if c.get("pages"):
        n = len(c["pages"]) // 4
        f += [("Data format version", 2), ("NTAG/Ultralight type", c["nom"]), ("Pages total", n), ("Pages read", n)]
        f += [(f"Page {i}", store.hexa(c["pages"][4 * i:4 * i + 4])) for i in range(n)]
    return f


# --- RFID 125 kHz ---------------------------------------------------------------------------------
RFID_AIDE = ("Le plus simple : un lecteur USB 125 kHz (EM4100). Branche-le, puis passe le badge.\n"
             "Ou un module RDM6300 : TX sur GPIO 15 (broche 10) par un pont de résistances (il sort du 5 V, le Pi ne supporte que 3,3 V), "
             "+ sur 5 V (broche 4), - sur GND (broche 14).")


def rdm_trame(b):
    """Trame RDM6300 -> 5 octets ou None."""
    m = re.search(rb"\x02([0-9A-Fa-f]{10})([0-9A-Fa-f]{2})\r?\n?\x03", b)
    if not m:
        return None
    d, x = bytes.fromhex(m[1].decode()), 0
    for v in d:
        x ^= v
    return d if x == int(m[2], 16) else None


def rfid_clavier(s):
    """Un lecteur USB « tape » 10 chiffres (les 4 derniers octets) ou 10 caractères hexa (les 5)."""
    s = s.strip()
    if re.fullmatch(r"\d{8,10}", s) and int(s) < 1 << 32:
        return b"\0" + int(s).to_bytes(4, "big")
    if re.fullmatch(r"[0-9A-Fa-f]{10}", s):
        return bytes.fromhex(s)
    return None


def rfid_ports():
    if not glob.glob("/dev/ttyUSB*") and not os.path.exists("/dev/ttyAMA0"):
        overlay("uart0")
    return [d for d in (*sorted(glob.glob("/dev/ttyUSB*")), "/dev/ttyAMA0") if os.path.exists(d)]


def rfid_lis(stop, ports=None):
    fds = {}
    for d in rfid_ports() if ports is None else ports:
        try:
            fd = os.open(d, os.O_RDONLY | os.O_NOCTTY | os.O_NONBLOCK)
            a = termios.tcgetattr(fd)
            a[0] = a[1] = a[3] = 0
            a[2] = termios.CS8 | termios.CREAD | termios.CLOCAL
            a[4] = a[5] = termios.B9600
            termios.tcsetattr(fd, termios.TCSANOW, a)
            fds[fd] = b""
        except (OSError, termios.error):
            pass
    try:
        while not stop.is_set():
            if not fds:
                stop.wait(.2)
                continue
            for fd in select.select(list(fds), [], [], .2)[0]:
                fds[fd] = (fds[fd] + os.read(fd, 64))[-64:]
                r = rdm_trame(fds[fd])
                if r:
                    return r
    finally:
        for fd in fds:
            os.close(fd)
    return None


# --- iButton / 1-Wire -----------------------------------------------------------------------------
IB_AIDE = "Lecteur iButton (ou sonde DS18B20) : le fil de données sur GPIO 4 (broche 7), la masse sur broche 9, et une résistance de 4,7 k entre GPIO 4 et 3,3 V (broche 1)."
IB_FAM = {0x01: "DS1990", 0x08: "DS1992", 0x0C: "DS1996", 0x14: "DS1971", 0x28: "DS18B20", 0x10: "DS18S20", 0x22: "DS1822"}
W1 = Path("/sys/bus/w1/devices")


def crc8(d):
    c = 0
    for v in d:
        for _ in range(8):
            c, v = (c >> 1) ^ (0x8C if (c ^ v) & 1 else 0), v >> 1
    return c


def ibutton_lis(stop):
    if not list(W1.glob("w1_bus_master*")):
        subprocess.run(["sudo", "-n", "modprobe", "wire", "timeout=1"], capture_output=True, check=False)
        overlay("w1-gpio")
        if not list(W1.glob("w1_bus_master*")):
            raise Absent(IB_AIDE)
    while not stop.is_set():
        for p in W1.glob("[0-9a-f][0-9a-f]-*"):
            f, s = int(p.name[:2], 16), bytes.fromhex(p.name[3:])
            if f == 0:
                continue
            rom = bytes((f,)) + s[::-1]
            rom += bytes((crc8(rom),))
            r = {"nom": IB_FAM.get(f, "DSGeneric"), "rom": rom}
            try:
                r["temp"] = int((p / "temperature").read_text()) / 1000
            except (OSError, ValueError):
                pass
            return r
        stop.wait(.3)
    return None


# --- Sub-GHz : CC1101 en écoute -------------------------------------------------------------------
SUB_AIDE = ("Il faut un module CC1101 (3,3 V seulement).\nVCC sur 3,3 V (broche 17), GND sur broche 20, MOSI sur broche 19, MISO sur 21, "
            "SCK sur 23, CSN sur 24, GDO0 sur GPIO 25 (broche 22).")
FREQS = (300.00, 303.88, 304.25, 310.00, 315.00, 318.00, 390.00, 418.00, 433.08, 433.42, 433.92, 434.42, 434.78, 438.90, 868.35, 868.95, 869.85, 915.00, 925.00)


class CC1101:
    # OOK, bande de 270 kHz, sortie directe sur GDO0
    REG = {0x02: 0x0D, 0x03: 0x47, 0x08: 0x32, 0x0B: 0x06, 0x14: 0, 0x13: 0, 0x12: 0x30, 0x11: 0x32, 0x10: 0x67, 0x18: 0x18, 0x19: 0x18,
           0x1D: 0x40, 0x1C: 0, 0x1B: 0x03, 0x20: 0xFB, 0x22: 0x11, 0x21: 0xB6}

    def __init__(self, spi=None):
        if spi is None:
            _param("spi=on", "spidev", "/dev/spidev0.0")
            if not os.path.exists("/dev/spidev0.0"):
                raise Absent(SUB_AIDE)
            import spidev
            spi = spidev.SpiDev()
            spi.open(0, 0)
            spi.max_speed_hz, spi.mode = 4000000, 0
        self.s, self.f = spi, 0
        self.s.xfer2([0x30])
        time.sleep(.002)
        if self.etat(0x31) in (0, 0xFF):
            self.s.close()
            raise Absent(SUB_AIDE)
        for r, v in self.REG.items():
            self.s.xfer2([r, v])

    def etat(self, r):
        return self.s.xfer2([r | 0xC0, 0])[1]

    def frequence(self, mhz):
        self.f = mhz
        v = round(mhz * 65536 / 26)
        self.s.xfer2([0x36])
        self.s.xfer2([0x0D | 0x40, v >> 16 & 255, v >> 8 & 255, v & 255])
        self.s.xfer2([0x34])

    def rssi(self):
        r = self.etat(0x34)
        return (r - 256 if r > 127 else r) / 2 - 74

    def ferme(self):
        self.s.xfer2([0x36])
        self.s.close()


class Ecoute:
    """Fil d'écoute : force du signal, et durées marque/blanc quand ça dépasse le seuil."""

    def __init__(self, mhz=None, seuil=-75, radio=None, pattes=True):
        self.r, self.seuil, self.mhz = radio or CC1101(), seuil, mhz
        self.niveau, self.top, self.d, self.stop, self.err = -100.0, (0, -100.0), [], threading.Event(), None
        self.enr, self._t, self._ouvert, self._lg = False, None, 0.0, None
        if pattes:
            import lgpio
            self._lg, self._h = lgpio, _puce()
            lgpio.gpio_claim_alert(self._h, 25, lgpio.BOTH_EDGES)
            self._cb = lgpio.callback(self._h, 25, lgpio.BOTH_EDGES, lambda _c, _g, n, t: self.front(n, t))
        self.fil = threading.Thread(target=self._boucle, daemon=True)
        self.fil.start()

    def front(self, niv, ns):
        """Un changement sur GDO0 : l'état précédent a duré ns - t."""
        if self.enr and self._t and time.monotonic() < self._ouvert and len(self.d) < 20000:
            us = (ns - self._t) // 1000
            us = min(us, 100000)
            if self.d or not niv:
                if not self.d or (self.d[-1] > 0) == bool(niv):        # niv = nouvel état ; on sort de l'inverse
                    self.d.append(us if not niv else -us)
        self._t = ns

    def _boucle(self):
        try:
            if self.mhz:
                self.r.frequence(self.mhz)
            while not self.stop.is_set():
                if self.mhz:
                    if self.r.f != self.mhz:
                        self.r.frequence(self.mhz)
                    self.niveau = self.r.rssi()
                    if self.niveau > self.seuil:
                        self._ouvert = time.monotonic() + .08
                    self.stop.wait(.01)
                else:                                                # analyseur : balaye les fréquences connues
                    m = (0, -200.0)
                    for f in FREQS:
                        self.r.frequence(f)
                        time.sleep(.0025)
                        m = max(m, (f, self.r.rssi()), key=lambda v: v[1])
                    self.niveau = m[1]
                    if m[1] > self.seuil:
                        self.top = m
        except OSError as e:
            self.err = e

    def ferme(self):
        self.stop.set()
        self.fil.join(1)
        if self._lg:
            self._cb.cancel()
            self._lg.gpiochip_close(self._h)
        try:
            self.r.ferme()
        except OSError:
            pass


def sub_champs(mhz, d):
    f = [("Filetype", "Flipper SubGhz RAW File"), ("Version", 1), ("Frequency", round(mhz * 1e6)), ("Preset", "FuriHalSubGhzPresetOok270Async"), ("Protocol", "RAW")]
    return f + [("RAW_Data", " ".join(map(str, d[i:i + 512]))) for i in range(0, len(d), 512)]


# --- GPIO -----------------------------------------------------------------------------------------
# broche -> GPIO (None : alimentation ou masse), sur le connecteur à 40 broches
BROCHES = {3: 2, 5: 3, 7: 4, 8: 14, 10: 15, 11: 17, 12: 18, 13: 27, 15: 22, 16: 23, 18: 24, 19: 10, 21: 9, 22: 25, 23: 11, 24: 8, 26: 7,
           27: 0, 28: 1, 29: 5, 31: 6, 32: 12, 33: 13, 35: 19, 36: 16, 37: 26, 38: 20, 40: 21}
ALIM = {1: "3,3 V", 17: "3,3 V", 2: "5 V", 4: "5 V", **{b: "GND" for b in (6, 9, 14, 20, 25, 30, 34, 39)}}
LIBRES = (4, 5, 6, 12, 13, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27)


def _puce():
    """Ouvre la puce GPIO du connecteur (son numéro change selon le noyau)."""
    import lgpio
    for n in range(16):
        try:
            h = lgpio.gpiochip_open(n)
        except lgpio.error:
            continue
        r = lgpio.gpio_get_chip_info(h)
        if "rp1" in str(r[3]) or "bcm2" in str(r[3]):
            return h
        lgpio.gpiochip_close(h)
    raise Absent("Le connecteur GPIO n'a pas été trouvé.")


class Gpio:
    def __init__(self):
        import lgpio
        self.l, self.h, self.etat = lgpio, _puce(), {}

    def sortie(self, g, v):
        self.l.gpio_claim_output(self.h, g, v) if g not in self.etat else self.l.gpio_write(self.h, g, v)
        self.etat[g] = v

    def lis(self, g):
        if g in self.etat:
            return self.etat[g]
        try:
            self.l.gpio_claim_input(self.h, g)
            v = self.l.gpio_read(self.h, g)
            self.l.gpio_free(self.h, g)
            return v
        except self.l.error:
            return None                       # broche prise par un pilote

    def ferme(self):
        for g in list(self.etat):
            try:
                self.l.gpio_write(self.h, g, 0)
                self.l.gpio_free(self.h, g)
            except self.l.error:
                pass
        self.l.gpiochip_close(self.h)
