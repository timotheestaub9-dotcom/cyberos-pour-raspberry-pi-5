"""Modules de Cyber Zero avec du faux matériel (PN532, CC1101, RDM6300, ir-ctl, 1-Wire)."""
import os
import pty
import sys
import tempfile
import threading
import types
from pathlib import Path

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rootfs/usr")
sys.path.insert(0, R + "/lib/cyberos")
sys.dont_write_bytecode = True
os.environ["ZERO_DIR"] = tempfile.mkdtemp()
from zero import hw, ir, store  # noqa: E402

bons = tot = 0


def v(nom, c):
    global bons, tot
    tot += 1
    bons += bool(c)
    print("ok  " if c else "RATÉ", nom)


# --- faux PN532 : vraies trames, étiquette NTAG213 en mémoire
class Msg:
    @staticmethod
    def write(a, d):
        return ["w", a, bytes(d)]

    @staticmethod
    def read(a, n):
        return ["r", a, n]


sys.modules["smbus2"] = types.SimpleNamespace(i2c_msg=Msg)


class Bus:
    def __init__(self, carte, refuse=False):
        self.f, self.c, self.refuse = [], carte, refuse
        self.mem = bytearray(180)
        self.mem[0:9] = bytes.fromhex("04A1B2" "9F" "C3D4E5F6" "04")
        self.mem[12:16] = bytes((0xE1, 0x10, 0x12, 0))
        self.mem[16:18] = b"\x03\x00"
        self.mem[18] = 0xFE

    def i2c_rdwr(self, m):
        if m[1] != 0x24:
            raise OSError
        if m[0] == "w":
            d = m[2]
            n = d[3]
            assert d[:3] == b"\0\0\xff" and (n + d[4]) & 255 == 0 and (sum(d[5:5 + n]) + d[5 + n]) & 255 == 0
            c = d[6:5 + n]
            self.f = [b"\0\0\xff\0\xff\0", self.rep(c)]
        else:
            if not self.f:
                m[:] = [0]
                return
            m[:] = (b"\x01" + self.f.pop(0)).ljust(m[2], b"\0")

    def rep(self, c):
        r = b""
        if c[0] == 2:
            r = bytes((0x32, 1, 6, 7))
        elif c[0] == 0x4A:
            r = b"\0" if c[2] or not self.c else self.c
        elif c[0] == 0x40:
            if c[2] == 0x30:
                p = c[3] * 4
                r = b"\0" + bytes((self.mem + self.mem)[p:p + 16])
            else:
                if self.refuse:
                    r = b"\x01"
                else:
                    self.mem[c[3] * 4:c[3] * 4 + 4] = c[4:8]
                    r = b"\0"
        d = bytes((0xD5, c[0] + 1)) + r
        return bytes((0, 0, 0xFF, len(d), -len(d) & 255)) + d + bytes((-sum(d) & 255, 0))

    def close(self):
        pass


NTAG = bytes.fromhex("01 01 00 44 00 07 04 A1 B2 C3 D4 E5 F6".replace(" ", ""))
stop = threading.Event()
b = Bus(NTAG)
c = hw.nfc_lis(stop, hw.PN532(b))
v("NFC : NTAG213 lu, UID et 45 pages", c["nom"] == "NTAG213" and c["uid"].hex() == "04a1b2c3d4e5f6" and len(c["pages"]) == 180 and c["ndef"] == [])
v("NFC : écrit une adresse", hw.nfc_ecris(stop, "https://www.raspberrypi.com/a?b=1", hw.PN532(b)))
v("NFC : relit l'adresse", hw.nfc_lis(stop, hw.PN532(b))["ndef"] == ["https://www.raspberrypi.com/a?b=1"])
hw.nfc_ecris(stop, "Clé du vélo, étage 2", hw.PN532(b))
v("NFC : relit un texte accentué", hw.nfc_lis(stop, hw.PN532(b))["ndef"] == ["Clé du vélo, étage 2"])


def erreur(fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        return type(e).__name__ + " " + str(e)
    return ""


v("NFC : texte trop long refusé", "trop long" in erreur(lambda: hw.nfc_ecris(stop, "x" * 200, hw.PN532(b))))
v("NFC : étiquette verrouillée", "refuse" in erreur(lambda: hw.nfc_ecris(stop, "abc", hw.PN532(Bus(NTAG, True)))))
BANQUE = bytes.fromhex("0101000420040A0B0C0D".replace(" ", ""))
c2 = hw.nfc_lis(stop, hw.PN532(Bus(BANQUE)))
v("NFC : carte sécurisée, numéro seulement", c2["sak"] == 0x20 and "pages" not in c2)
v("NFC : refuse d'écrire sur un badge", "n'écris pas" in erreur(lambda: hw.nfc_ecris(stop, "abc", hw.PN532(Bus(BANQUE)))))
p = store.nom_libre("nfc", "Carte / test:1")
store.ecris(p, store.fff(*hw.nfc_champs(c)))
d = store.dico(p)
v("NFC : fichier .nfc au format Flipper", d["Filetype"] == "Flipper NFC device" and d["Device type"] == "NTAG/Ultralight" and d["Pages total"] == "45" and d["Page 3"] == "E1 10 12 00" and d["ATQA"] == "00 44")


class Absente(Bus):
    def i2c_rdwr(self, m):
        raise OSError(121, "no ack")


v("NFC : module absent = message clair", erreur(lambda: hw.PN532(Absente(None))).startswith("Absent"))


# --- faux CC1101
class Spi:
    def __init__(self, version=0x14, fort=433.92):
        self.v, self.fort, self.reg, self.f = version, fort, {}, 0

    def xfer2(self, d):
        a = d[0]
        if len(d) == 2 and a & 0xC0 == 0xC0:
            if a == 0x31 | 0xC0:
                return [0, self.v]
            if a == 0x34 | 0xC0:
                return [0, 60 if abs(self.f - self.fort) < .2 else 206]
        if a == 0x4D:
            self.f = ((d[1] << 16) + (d[2] << 8) + d[3]) * 26 / 65536
        elif len(d) == 2:
            self.reg[a] = d[1]
        return [0] * len(d)

    def close(self):
        pass


v("Sub-GHz : module absent = message clair", erreur(lambda: hw.CC1101(Spi(0))).startswith("Absent"))
s = Spi()
e = hw.Ecoute(radio=hw.CC1101(s), pattes=False)
threading.Event().wait(.6)
e.ferme()
v("Sub-GHz : analyseur trouve 433,92 MHz", e.top[0] == 433.92 and e.top[1] == 60 / 2 - 74)
e = hw.Ecoute(433.92, radio=hw.CC1101(Spi()), pattes=False)
threading.Event().wait(.1)
e.enr, t = True, 10 ** 9
e.front(0, t)
for i, us in enumerate((350, 1050, 1050, 350, 350, 9000)):
    t += us * 1000
    e.front(i % 2, t)
e.ferme()
v(f"Sub-GHz : durées marque / blanc {e.d}", e.d == [350, -1050, 1050, -350, 350, -9000])
f = store.fff(*hw.sub_champs(433.92, e.d))
v("Sub-GHz : fichier .sub", "Frequency: 433920000" in f and "RAW_Data: 350 -1050" in f)

# --- RDM6300 par un vrai port série virtuel
m, sl = pty.openpty()
corps = bytes.fromhex("0100ABCDEF")
x = 0
for o in corps:
    x ^= o
trame = b"\x02" + corps.hex().upper().encode() + f"{x:02X}".encode() + b"\x03"
threading.Timer(.3, lambda: os.write(m, b"xx" + trame[:5])).start()
threading.Timer(.5, lambda: os.write(m, trame[5:])).start()
v("RFID : trame RDM6300 par le port série", hw.rfid_lis(stop, [os.ttyname(sl)]) == corps)
v("RFID : trame abîmée ignorée", hw.rdm_trame(trame.replace(b"AB", b"AC")) is None)
v("RFID : lecteur USB clavier", hw.rfid_clavier("0011259375") == bytes.fromhex("0000ABCDEF") and hw.rfid_clavier("12") is None and hw.rfid_clavier("0100ABCDEF") == corps)

# --- 1-Wire
hw.W1 = Path(tempfile.mkdtemp())
(hw.W1 / "w1_bus_master1").mkdir()
(hw.W1 / "01-0000147a2b3c").mkdir()
r = hw.ibutton_lis(stop)
v("iButton : DS1990 lu, somme juste", r["nom"] == "DS1990" and r["rom"][:7].hex() == "013c2b7a140000" and hw.crc8(r["rom"]) == 0)
v("CRC 1-Wire : exemple officiel de Maxim", hw.crc8(bytes.fromhex("02 1C B8 01 00 00 00")) == 0xA2)

# --- ir-ctl simulé
D = tempfile.mkdtemp()
Path(D, "ir-ctl").write_text("""#!/bin/bash
for a in "$@"; do case $a in -f) echo "Receive features /dev/lirc0:"; echo " - Device can receive raw IR"; echo "Send features /dev/lirc0:"; echo " - Device can send raw IR";;
 --send=*) cp "${a#--send=}" "$IRSORTIE";; --receive) [ -e "$IRSORTIE.vu" ] || { touch "$IRSORTIE.vu"; echo "+120 -80 +60 # timeout 1000"; exit; }
 echo "$IRENTREE";; esac; done""")
os.chmod(D + "/ir-ctl", 0o755)
os.environ.update(PATH=D + ":" + os.environ["PATH"], IRSORTIE=D + "/s")
_, du = ir.encode("Samsung32", 7, 2)
os.environ["IRENTREE"] = " ".join(f"{'+' if i % 2 == 0 else '-'}{x + 40}" for i, x in enumerate(du)) + " # timeout 20000"
ir.glob.glob = lambda p: ["/dev/lirc0"]
v("IR : détecte l'émetteur et le récepteur", ir.appareil("send") == "/dev/lirc0" == ir.appareil("recv"))
s = ir.recois(stop)
v("IR : ignore le bruit puis reconnaît Samsung", (s.proto, s.a, s.c) == ("Samsung32", 7, 2))
ir.envoie(ir.Signal("Power", "SIRC", 1, 21))
L = Path(D, "s").read_text().split("\n")
v("IR : Sony envoyé 3 fois à 40 kHz", L[0] == "carrier 40000" and L[1] == "pulse 2400" and sum(l == "pulse 2400" for l in L) == 3 and L[-2].startswith("pulse"))
print(f"RÉSULTAT {bons} / {tot}")
sys.exit(bons != tot)
