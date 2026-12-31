"""Infrarouge : protocoles (mêmes noms et mêmes champs que le Flipper), fichiers .ir, envoi et réception par ir-ctl."""
import glob
import re
import subprocess
import tempfile

from . import store
from .hw import Absent, overlay

# nom : (porteuse, (début marque, début blanc), bit 0, bit 1, blanc après, envois minimum)
_NEC = ((9000, 4500), (560, 560), (560, 1690))
TRAMES = {
    "NEC": (38000, *_NEC, 32), "NECext": (38000, *_NEC, 32), "NEC42": (38000, *_NEC, 42), "NEC42ext": (38000, *_NEC, 42),
    "Samsung32": (38000, (4500, 4500), (550, 550), (550, 1650), 32),
    "SIRC": (40000, (2400, 600), (600, 600), (1200, 600), 12), "SIRC15": (40000, (2400, 600), (600, 600), (1200, 600), 15),
    "SIRC20": (40000, (2400, 600), (600, 600), (1200, 600), 20),
    "Kaseikyo": (38000, (3456, 1728), (432, 432), (432, 1296), 48),
    "RCA": (38000, (4000, 4000), (500, 1000), (500, 2000), 24),
    "Pioneer": (40000, (8500, 4225), (500, 500), (500, 1500), 33),
}
_bascule = [0]


def _inv(v, n):
    return int(f"{v & ((1 << n) - 1):0{n}b}"[::-1], 2)


def _bits(proto, a, c):
    """Les données de la trame, bit de poids faible envoyé en premier."""
    if proto in ("NEC", "Pioneer"):
        return a & 255 | (~a & 255) << 8 | (c & 255) << 16 | (~c & 255) << 24
    if proto == "NECext":
        return a & 0xFFFF | (c & 0xFFFF) << 16
    if proto == "NEC42":
        return a & 0x1FFF | (~a & 0x1FFF) << 13 | (c & 255) << 26 | (~c & 255) << 34
    if proto == "NEC42ext":
        return a & 0x3FFFFFF | (c & 0xFFFF) << 26
    if proto == "Samsung32":
        return a & 255 | (a & 255) << 8 | (c & 255) << 16 | (~c & 255) << 24
    if proto.startswith("SIRC"):
        return c & 0x7F | (a & {"SIRC": 0x1F, "SIRC15": 0xFF, "SIRC20": 0x1FFF}[proto]) << 7
    if proto == "RCA":
        return a & 15 | (c & 255) << 4 | (~a & 15) << 12 | (~c & 255) << 16
    if proto == "Kaseikyo":
        d = [a >> 8 & 255, a >> 16 & 255]
        p = d[0] ^ d[1]
        d.append((p & 15) ^ (p >> 4) | (a >> 4 & 15) << 4)
        d.append(a & 15 | (c & 15) << 4)
        d.append((a >> 24 & 3) << 6 | c >> 4 & 0x3F)
        d.append(d[2] ^ d[3] ^ d[4])
        return int.from_bytes(bytes(d), "little")
    raise ValueError(proto)


def _colle(moities, unite):
    """[(niveau, nb d'unités)] -> durées alternées marque/blanc, en commençant par une marque."""
    out, niv = [], 0
    for n, d in moities:
        if out and n == niv:
            out[-1] += d * unite
        elif out or n:
            out.append(d * unite)
            niv = n
    return out if len(out) % 2 else out[:-1]


def encode(proto, a, c):
    """-> (porteuse, durées en µs : marque, blanc, marque… finit par une marque)."""
    if proto in ("RC5", "RC5X"):
        _bascule[0] ^= 1
        b = [1, int(proto == "RC5"), _bascule[0]] + [a >> i & 1 for i in (4, 3, 2, 1, 0)] + [c >> i & 1 for i in (5, 4, 3, 2, 1, 0)]
        return 36000, _colle([x for v in b for x in ((1 - v, 1), (v, 1))], 889)
    if proto == "RC6":
        _bascule[0] ^= 1
        m = [(1, 6), (0, 2)] + [(1, 1), (0, 1)] + [(0, 1), (1, 1)] * 3
        m += [(1, 2), (0, 2)] if _bascule[0] else [(0, 2), (1, 2)]
        for v in (a, c):
            for i in range(7, -1, -1):
                b = v >> i & 1
                m += [(b, 1), (1 - b, 1)]
        return 36000, _colle(m, 444)
    if proto not in TRAMES:
        raise ValueError(f"Protocole {proto} inconnu")
    f, debut, b0, b1, n = TRAMES[proto]
    v, out = _bits(proto, a, c), list(debut)
    for i in range(n):
        out += b1 if v >> i & 1 else b0
    if proto.startswith("SIRC"):
        return f, out[:-1]                 # Sony : l'information est dans la marque
    return f, out + [b0[0]]


def _pres(v, ref, tol):
    return abs(v - ref) <= tol


def decode(d):
    """Durées reçues -> (protocole, adresse, commande) ou None."""
    d = list(d)
    if len(d) < 11:
        return None
    for proto, (_f, (m0, s0), b0, b1, n) in TRAMES.items():
        if not (_pres(d[0], m0, m0 * .2) and _pres(d[1], s0, s0 * .25)):
            continue
        sony = proto.startswith("SIRC")
        corps, v, ok = d[2:], 0, len(d) - 2 >= 2 * n - int(sony)
        for i in range(n if ok else 0):
            x, y0, y1 = (corps[2 * i], b0[0], b1[0]) if sony else (corps[2 * i + 1], b0[1], b1[1])
            if not sony and not _pres(corps[2 * i], b0[0], 260):
                ok = False
                break
            un = abs(x - y1) < abs(x - y0)
            if not _pres(x, y1 if un else y0, max(260, (y1 if un else y0) * .3)):
                ok = False
                break
            v |= un << i
        if not ok:
            continue
        reste = len(corps) - (2 * n + 1 - 2 * int(sony))         # trame plus longue = autre protocole de la famille
        if reste > 1 and corps[2 * n + 1 - 2 * int(sony)] < 4000:
            continue
        r = _lis(proto, v)
        if r and r[0] == "NEC" and d[0] < 8760 and d[1] < 4370:        # même trame, début un peu plus court
            return ("Pioneer", *r[1:])
        if r:
            return r
    return _biphase(d)


def _lis(proto, v):
    if proto == "NEC":
        a, na, c, nc = (v >> i & 255 for i in (0, 8, 16, 24))
        return ("NEC", a, c) if a ^ na == 255 and c ^ nc == 255 else ("NECext", v & 0xFFFF, v >> 16)
    if proto == "NEC42":
        a, na, c, nc = v & 0x1FFF, v >> 13 & 0x1FFF, v >> 26 & 255, v >> 34 & 255
        return ("NEC42", a, c) if a ^ na == 0x1FFF and c ^ nc == 255 else ("NEC42ext", v & 0x3FFFFFF, v >> 26)
    if proto == "Samsung32":
        a, a2, c, nc = (v >> i & 255 for i in (0, 8, 16, 24))
        return (proto, a, c) if a == a2 and c ^ nc == 255 else None
    if proto == "Pioneer":
        a, na, c, nc = (v >> i & 255 for i in (0, 8, 16, 24))
        return (proto, a, c) if a ^ na == 255 and c ^ nc == 255 else None
    if proto.startswith("SIRC"):
        return proto, v >> 7, v & 0x7F
    if proto == "RCA":
        a, c, na, nc = v & 15, v >> 4 & 255, v >> 12 & 15, v >> 16 & 255
        return (proto, a, c) if a ^ na == 15 and c ^ nc == 255 else None
    if proto == "Kaseikyo":
        d = v.to_bytes(6, "little")
        a = (d[4] >> 6) << 24 | d[1] << 16 | d[0] << 8 | (d[2] >> 4) << 4 | d[3] & 15
        c = d[3] >> 4 | (d[4] & 0x3F) << 4
        return (proto, a, c) if _bits(proto, a, c) == v else None
    return None


def _moities(d, unite):
    out, niv = [], 1
    for x in d:
        n = round(x / unite)
        if not 1 <= n <= 6 or abs(x - n * unite) > 230:
            return out
        out += [niv] * n
        niv ^= 1
    return out


def _biphase(d):
    if _pres(d[0], 2666, 450) and _pres(d[1], 889, 250):                       # RC6
        m = _moities(d[2:], 444) + [0]
        if len(m) >= 44 and m[:2] == [1, 0]:
            bits, i = [], 8
            if m[2:8] != [0, 1] * 3 or m[8] == m[10]:
                return None
            i = 12
            for _ in range(16):
                p = m[i:i + 2]
                if len(p) < 2 or p[0] == p[1]:
                    return None
                bits.append(p[0])
                i += 2
            v = int("".join(map(str, bits)), 2)
            return "RC6", v >> 8, v & 255
        return None
    m = [0] + _moities(d, 889)                                                 # RC5 : 14 bits, blanc puis marque = 1
    if len(m) % 2:
        m.append(0)
    if len(m) == 28:
        bits = []
        for i in range(0, 28, 2):
            if m[i] == m[i + 1]:
                return None
            bits.append(m[i + 1])
        v = int("".join(map(str, bits)), 2)
        return "RC5" if bits[1] else "RC5X", v >> 6 & 31, v & 63
    return None


# --- fichiers .ir ---------------------------------------------------------------------------------
class Signal:
    def __init__(self, nom, proto=None, a=0, c=0, f=38000, data=None):
        self.nom, self.proto, self.a, self.c, self.f, self.data = nom, proto, a, c, f, data

    def durees(self):
        return encode(self.proto, self.a, self.c) if self.proto else (self.f, self.data)

    def resume(self):
        return f"{self.proto}\nAdresse : {self.a:X}\nCommande : {self.c:X}" if self.proto else f"Signal brut\n{len(self.data)} durées, {self.f // 1000} kHz"

    def champs(self):
        if self.proto:
            return [("#", ""), ("name", self.nom), ("type", "parsed"), ("protocol", self.proto),
                    ("address", store.hexa(self.a.to_bytes(4, "little"))), ("command", store.hexa(self.c.to_bytes(4, "little")))]
        return [("#", ""), ("name", self.nom), ("type", "raw"), ("frequency", self.f), ("duty_cycle", "0.330000"),
                ("data", " ".join(map(str, self.data)))]


def lis(p):
    out, cur = [], {}

    def fin():
        try:
            if cur.get("type") == "parsed":
                out.append(Signal(cur["name"], cur["protocol"], *(int.from_bytes(store.octets(cur[k]), "little") for k in ("address", "command"))))
            elif cur.get("type") == "raw":
                data = [int(x) for x in cur["data"].split()]
                out.append(Signal(cur["name"], f=int(cur.get("frequency", 38000)), data=data if len(data) % 2 else data[:-1]))
        except (KeyError, ValueError):
            pass
    for k, v in store.lis_fff(p):
        if k == "name":
            fin()
            cur = {}
        cur[k] = v
    fin()
    return out


def garde(p, signaux):
    store.ecris(p, store.fff(("Filetype", "IR signals file"), ("Version", 1), *[c for s in signaux for c in s.champs()]))


# --- matériel -------------------------------------------------------------------------------------
BRANCHEMENT = ("Il faut un récepteur (TSOP38238 ou VS1838B) et une LED infrarouge.\n"
               "Récepteur : signal sur GPIO 17 (broche 11), + sur 3,3 V (broche 1), - sur GND (broche 9).\n"
               "LED : GPIO 18 (broche 12) vers un module émetteur ou un transistor, jamais la LED seule sans résistance.\n"
               "Une clé USB infrarouge qui sait envoyer marche aussi.")


def _lirc(mode):
    for d in sorted(glob.glob("/dev/lirc*")):
        r = subprocess.run(["ir-ctl", "-d", d, "-f"], capture_output=True, text=True, timeout=5, check=False).stdout.lower()
        if mode == "send" and re.search(r"can send raw|device can send$", r, re.M) or mode == "recv" and "receive raw" in r:
            return d
    return None


def appareil(mode):
    d = _lirc(mode)
    if not d:
        overlay("gpio-ir", "gpio_pin=17", "rc-map-name=rc-empty") if mode == "recv" else overlay("gpio-ir-tx", "gpio_pin=18")
        d = _lirc(mode)
    if not d:
        raise Absent(BRANCHEMENT)
    return d


def envoie(signal, fois=1, dev=None):
    dev = dev or appareil("send")
    f, d = signal.durees()
    if signal.proto and signal.proto.startswith("SIRC"):
        fois = max(3, fois)
    elif signal.proto == "Pioneer":
        fois = max(2, fois)
    tout = []
    for i in range(fois):
        tout += ([max(10000, 45000 - sum(d)) if signal.proto else 40000] if i else []) + list(d)
    with tempfile.NamedTemporaryFile("w", suffix=".ir") as t:
        t.write(f"carrier {f}\n" + "".join(f"{'space' if i % 2 else 'pulse'} {max(1, x)}\n" for i, x in enumerate(tout[:1023])))
        t.flush()
        r = subprocess.run(["ir-ctl", "-d", dev, "--send=" + t.name], capture_output=True, text=True, timeout=10, check=False)
    if r.returncode:
        raise RuntimeError("L'envoi a échoué : " + (r.stderr.strip().splitlines() or ["?"])[-1][-90:])


def recois(stop, dev=None):
    """Attend un signal. -> Signal, ou None si arrêté."""
    dev = dev or appareil("recv")
    while not stop.is_set():
        p = subprocess.Popen(["ir-ctl", "-d", dev, "--one-shot", "--receive"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        while p.poll() is None:
            if stop.wait(.08):
                p.terminate()
                p.wait()
                return None
        s = analyse(p.stdout.read())
        if s:
            return s
        if p.returncode:
            raise RuntimeError("Le récepteur ne répond pas.")
    return None


def analyse(texte):
    """Sortie d'ir-ctl (« +9000 -4500 … ») -> Signal ou None si c'est du bruit."""
    d = [abs(int(x)) for x in re.findall(r"(?<!\w)[+-]\d+", texte)]
    m = re.search(r"[+-]\d+", texte)
    if m and m.group()[0] == "-":
        d = d[1:]
    d = d[:1023]
    d = d if len(d) % 2 else d[:-1]
    if len(d) < 11:
        return None
    r = decode(d)
    return Signal("", *r) if r else Signal("", data=d)
