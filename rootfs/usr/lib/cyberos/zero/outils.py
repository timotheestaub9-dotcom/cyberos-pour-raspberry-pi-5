"""Petites applis : horloge, codes, calculs, sons, réseau."""
import base64
import hashlib
import hmac
import random
import re
import shutil
import struct
import subprocess
import time

from . import son, store
from .core import H, W, Alerte, Attente, Confirme, Info, Menu, Page, Saisie, duree, maintenant


class Horloge(Page):
    ips = 2
    JOURS = ("lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche")
    MOIS = ("janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre")

    def dessine(self, t):
        n = maintenant()
        t.texte(56, 36, f"{n.tm_hour:02}:{n.tm_min:02}", "GRAS", ancre="c", taille=3)
        t.texte(118, 36, f"{n.tm_sec:02}", "GRAS", ancre="d")
        t.texte(64, 54, f"{self.JOURS[n.tm_wday]} {n.tm_mday} {self.MOIS[n.tm_mon - 1]} {n.tm_year}", ancre="c")


class Chrono(Page):
    """OK : départ / arrêt. Droite : tour. Gauche : remise à zéro."""
    ips = 15

    def __init__(self):
        self.base, self.dep, self.tours = 0.0, None, []

    def t0(self):
        return self.base + (time.monotonic() - self.dep if self.dep else 0)

    def touche(self, k):
        if k == "ok":
            if self.dep:
                self.base, self.dep = self.t0(), None
            else:
                self.dep = time.monotonic()
        elif k == "droite" and self.dep:
            self.tours.insert(0, self.t0())
        elif k == "gauche" and not self.dep:
            self.base, self.tours = 0.0, []
        else:
            super().touche(k)

    def toucher(self, x, y):
        self.touche("gauche" if y > 52 and x < 40 else "droite" if y > 52 and x > 88 else "ok")

    def dessine(self, t):
        s = self.t0()
        t.texte(64, 24, f"{duree(s)}.{int(s * 10) % 10}", "GRAS", ancre="c", taille=2)
        for i, v in enumerate(self.tours[:2]):
            t.texte(64, 37 + i * 10, f"Tour {len(self.tours) - i} : {duree(v)}.{int(v * 100) % 100:02}", ancre="c")
        if not self.dep:
            t.bouton("g", "Zéro")
        t.bouton("c", "Stop" if self.dep else "Départ")
        if self.dep:
            t.bouton("d", "Tour")


class Minuteur(Page):
    ips = 5

    def __init__(self):
        self.s, self.fin, self.sonne = 300, None, 0

    def reste(self):
        return max(0, self.fin - time.monotonic()) if self.fin else self.s

    def touche(self, k):
        if self.sonne:
            self.sonne = 0
            son.stop()
        elif k in ("haut", "bas", "gauche", "droite") and not self.fin:
            self.s = max(10, min(35999, self.s + {"haut": 60, "bas": -60, "droite": 10, "gauche": -10}[k]))
        elif k == "ok":
            self.fin = None if self.fin else time.monotonic() + self.s
        else:
            super().touche(k)

    def ferme(self):
        son.stop()

    def tic(self, dt):
        if self.fin and not self.reste():
            self.fin, self.sonne = None, 1
        if self.sonne:
            if self.sonne % 8 == 1:
                son.joue([(1800, .12), (0, .08)] * 4)
            self.sonne += 1

    def dessine(self, t):
        t.texte(64, 10, "C'est l'heure !" if self.sonne else "Minuteur", "GRAS", ancre="c")
        if not self.sonne or self.sonne % 4 < 2:
            r = self.reste()
            t.texte(64, 38, duree(int(r) + (r % 1 > 0)), "GRAS", ancre="c", taille=2)
        if not self.fin and not self.sonne:
            t.texte(64, 50, "haut bas : 1 min    < > : 10 s", "MINI", ancre="c")
        t.bouton("c", "Arrêter" if self.fin or self.sonne else "Départ")


class Metronome(Page):
    ips = 30

    def __init__(self):
        self.bpm, self.on, self.n, self.t0, self.mes = 100, False, 0, 0.0, 4

    def touche(self, k):
        if k in ("haut", "bas"):
            self.bpm = max(30, min(240, self.bpm + (5 if k == "haut" else -5)))
        elif k in ("gauche", "droite"):
            self.mes = max(1, min(8, self.mes + (1 if k == "droite" else -1)))
        elif k == "ok":
            self.on, self.n, self.t0 = not self.on, 0, time.monotonic()
        else:
            super().touche(k)

    def ferme(self):
        son.stop()

    def tic(self, dt):
        if self.on and time.monotonic() >= self.t0:
            son.joue([(1760 if self.n % self.mes == 0 else 880, .03)])
            self.n += 1
            self.t0 += 60 / self.bpm
            if self.t0 < time.monotonic() - .5:
                self.t0 = time.monotonic()

    def dessine(self, t):
        t.texte(64, 24, self.bpm, "GRAS", ancre="c", taille=2)
        t.texte(92, 24, "BPM")
        for i in range(self.mes):
            x = 64 - self.mes * 6 + i * 12 + 6
            t.cercle(x, 38, 4, plein=self.on and (self.n - 1) % self.mes == i)
        t.bouton("c", "Stop" if self.on else "Départ")


class Compteur(Page):
    def __init__(self):
        self.n = int(store.lis_json("compteur.json", {}).get("n", 0))

    def touche(self, k):
        if k in ("ok", "haut", "droite"):
            self.n += 1
        elif k in ("bas", "gauche"):
            self.n = max(0, self.n - 1)
        else:
            return super().touche(k)
        store.ecris_json("compteur.json", {"n": self.n})
        return None

    def long(self, k):
        if k == "ok":
            self.n = 0
            store.ecris_json("compteur.json", {"n": 0})
        else:
            super().long(k)

    def dessine(self, t):
        t.cadre(20, 8, 88, 36, rond=True)
        t.texte(64, 35, self.n, "GRAS", ancre="c", taille=3)
        t.texte(64, 58, "OK +1    bas -1    OK long : 0", "MINI", ancre="c")


class Calculatrice(Page):
    clavier = True
    RANGS = ("789/C", "456*<", "123-(", "0.=+)")

    def __init__(self):
        self.e, self.x, self.y, self.res = "", 0, 0, False

    @staticmethod
    def calcule(e):
        """Analyse descendante : + - * / ( ) et moins unaire. Pas d'eval."""
        j = re.findall(r"\d+\.?\d*|\.\d+|[-+*/()]", e)
        if "".join(j) != e or not j:
            raise ValueError

        def facteur():
            if not j:
                raise ValueError
            x = j.pop(0)
            if x == "-":
                return -facteur()
            if x == "(":
                v = somme()
                if not j or j.pop(0) != ")":
                    raise ValueError
                return v
            return float(x)

        def produit():
            v = facteur()
            while j and j[0] in "*/":
                v = v * facteur() if j.pop(0) == "*" else v / facteur()
            return v

        def somme():
            v = produit()
            while j and j[0] in "+-":
                v = v + produit() if j.pop(0) == "+" else v - produit()
            return v
        v = somme()
        if j:
            raise ValueError
        return f"{v:.10g}"

    def fais(self, c):
        if c == "C":
            self.e = ""
        elif c == "<":
            self.e = self.e[:-1]
        elif c == "=":
            try:
                self.e = self.calcule(self.e)
            except ZeroDivisionError:
                self.e = "Division par 0"
            except (ValueError, IndexError, OverflowError):
                self.e = "Erreur"
            self.res = True
            return
        else:
            if not re.fullmatch(r"[-0-9.]*", self.e) and self.res or self.res and c in "0123456789.(":
                self.e = ""
            if len(self.e) < 40:
                self.e += c
        self.res = False

    def touche(self, k):
        if k == "ok":
            self.fais(self.RANGS[self.y][self.x])
        elif k == "retour":
            super().touche(k)
        else:
            self.x = (self.x + (k == "droite") - (k == "gauche")) % 5
            self.y = (self.y + (k == "bas") - (k == "haut")) % 4

    def toucher(self, x, y):
        if y >= 18:
            self.x, self.y = min(4, x * 5 // W), min(3, (y - 18) // 12)
            self.touche("ok")

    def tape(self, ch):
        ch = {"\r": "=", "\b": "<", ",": "."}.get(ch, ch)
        if ch in "0123456789.+-*/()=<" and ch:
            self.fais(ch)

    def dessine(self, t):
        t.cadre(0, 0, W, 15, rond=True)
        e = self.e
        while t.large(e, "GRAS") > 120:
            e = e[1:]
        t.texte(124, 11, e or "0", "GRAS", ancre="d")
        for j, r in enumerate(self.RANGS):
            for i, c in enumerate(r):
                ici = (i, j) == (self.x, self.y)
                x, y = i * 26 - (0 if i < 4 else 2), 17 + j * 12
                (t.pave if ici else lambda *a: t.cadre(*a, rond=True))(x, y, 24, 11)
                t.texte(x + 12, y + 9, {"*": "x", "/": ":"}.get(c, c), c=int(not ici), ancre="c")


class Des(Page):
    ips = 15
    FACES = {1: [4], 2: [0, 8], 3: [0, 4, 8], 4: [0, 2, 6, 8], 5: [0, 2, 4, 6, 8], 6: [0, 2, 3, 5, 6, 8]}

    def __init__(self):
        self.n, self.v, self.r = 2, [6, 6, 6, 6], 0

    def touche(self, k):
        if k == "ok":
            self.r = 9
        elif k in ("gauche", "droite"):
            self.n = max(1, min(4, self.n + (1 if k == "droite" else -1)))
        else:
            super().touche(k)

    def tic(self, dt):
        if self.r:
            self.r -= 1
            self.v = [random.SystemRandom().randint(1, 6) for _ in range(4)]

    def dessine(self, t):
        for i in range(self.n):
            x = 64 - self.n * 15 + i * 30 + 2 + (random.randint(-1, 1) if self.r else 0)
            t.cadre(x, 8, 26, 26, rond=True)
            for p in self.FACES[self.v[i]]:
                t.cercle(x + 6 + p % 3 * 7, 14 + p // 3 * 7, 2, plein=True)
        t.texte(64, 48, f"Total : {sum(self.v[:self.n])}" if not self.r else "...", "GRAS", ancre="c")
        t.texte(64, 60, "OK : lancer    < > : combien", "MINI", ancre="c")


# --- codes ----------------------------------------------------------------------------------------
class Image1(Page):
    """Montre une grille de modules noirs (QR)."""

    def __init__(self, g, nom):
        self.g, self.nom = g, nom

    def dessine(self, t):
        k = max(1, (H - 2) // len(self.g))
        n = len(self.g) * k
        x0, y0 = 4 if n < 62 else 1, (H - n) // 2
        for j, r in enumerate(self.g):
            for i, v in enumerate(r):
                if v:
                    t.rect(x0 + i * k, y0 + j * k, k, k)
        for j, l in enumerate(t.plier(self.nom, 117 - n)[:6]):
            t.texte(n + 9, 12 + j * 10, l)


def qr(texte):
    r = subprocess.run(["qrencode", "-t", "ASCII", "-m", "0", "-l", "L", "--", texte], capture_output=True, text=True, timeout=5, check=False)
    if r.returncode:
        raise ValueError("Texte trop long pour un code QR.")
    return [[l[i] == "#" for i in range(0, len(l), 2)] for l in r.stdout.splitlines() if l]


def page_qr():
    def fini(v, app=None):
        try:
            g = qr(v)
            p.app.va(Image1(g, v) if len(g) <= 62 else Alerte("Trop long", "Raccourcis le texte."))
        except (ValueError, OSError) as e:
            p.app.va(Alerte("Impossible", str(e)))
    p = Saisie("Adresse ou texte", fini, "https://", 90)
    return p


C128 = ("212222 222122 222221 121223 121322 131222 122213 122312 132212 221213 221312 231212 112232 122132 122231 113222 123122 123221 223211 221132 "
        "221231 213212 223112 312131 311222 321122 321221 312212 322112 322211 212123 212321 232121 111323 131123 131321 112313 132113 132311 211313 "
        "231113 231311 112133 112331 132131 113123 113321 133121 313121 211331 231131 213113 213311 213131 311123 311321 331121 312113 312311 332111 "
        "314111 221411 431111 111224 111422 121124 121421 141122 141221 112214 112412 122114 122411 142112 142211 241211 221114 413111 241112 134111 "
        "111242 121142 121241 114212 124112 124211 411212 421112 421211 212141 214121 412121 111143 111341 131141 114113 114311 411113 411311 113141 "
        "114131 311141 411131 211412 211214 211232 2331112").split()
EAN_L = ("0001101", "0011001", "0010011", "0111101", "0100011", "0110001", "0101111", "0111011", "0110111", "0001011")
EAN_P = ("LLLLLL", "LLGLGG", "LLGGLG", "LLGGGL", "LGLLGG", "LGGLLG", "LGGGLL", "LGLGLG", "LGLGGL", "LGGLGL")


def ean13(s):
    """12 ou 13 chiffres -> (chiffres complets, barres)."""
    if not re.fullmatch(r"\d{12,13}", s):
        raise ValueError
    c = str(-sum(int(x) * (3 if i % 2 else 1) for i, x in enumerate(s[:12])) % 10)
    if len(s) == 13 and s[12] != c:
        raise ValueError("Le dernier chiffre devrait être " + c)
    s = s[:12] + c
    b = "101"
    for x, m in zip(s[1:7], EAN_P[int(s[0])]):
        l = EAN_L[int(x)]
        b += l if m == "L" else "".join("10"[int(v)] for v in l)[::-1]
    return s, b + "01010" + "".join("".join("10"[int(v)] for v in EAN_L[int(x)]) for x in s[7:]) + "101"


def code128(s):
    v = [104] + [ord(c) - 32 for c in s]
    if any(not 0 <= x < 95 for x in v[1:]):
        raise ValueError("Lettres sans accent seulement.")
    v += [(v[0] + sum(i * x for i, x in enumerate(v))) % 103, 106]
    return s, "".join("10"[i % 2] * int(n) for x in v for i, n in enumerate(C128[x]))


class Barres(Page):
    def __init__(self, s, b):
        self.s, self.b = s, b

    def dessine(self, t):
        x0 = (W - len(self.b)) // 2
        for i, v in enumerate(self.b):
            if v == "1":
                t.rect(x0 + i, 4, 1, 46)
        t.texte(64, 61, self.s, ancre="c")


def page_barres():
    def fini(v):
        try:
            s, b = ean13(v) if re.fullmatch(r"\d{12,13}", v) else code128(v)
            if len(b) > 124:
                raise ValueError("8 lettres au maximum, ou 13 chiffres.")
            p.app.va(Barres(s, b))
        except ValueError as e:
            p.app.va(Alerte("Impossible", str(e) or "Code non valable."))
    p = Saisie("Chiffres ou lettres", fini, "", 13)
    return p


# --- codes à 6 chiffres ---------------------------------------------------------------------------
def totp(cle, t=None, n=6, pas=30, algo=hashlib.sha1):
    c = re.sub(r"[\s-]", "", cle).upper().rstrip("=")
    k = base64.b32decode(c + "=" * (-len(c) % 8))
    h = hmac.new(k, struct.pack(">Q", int(time.time() if t is None else t) // pas), algo).digest()
    o = h[-1] & 15
    return f"{(int.from_bytes(h[o:o + 4], 'big') & 0x7FFFFFFF) % 10 ** n:0{n}}"


class Codes(Page):
    """Codes à 6 chiffres (double authentification)."""
    ips = 4

    def ouvre(self):
        self.l = store.lis_json("codes.json", [])
        self.i = min(getattr(self, "i", 0), max(0, len(self.l) - 1))

    def touche(self, k):
        if k in ("gauche", "droite") and self.l:
            self.i = (self.i + (1 if k == "droite" else -1)) % len(self.l)
        elif k == "bas" and self.l:
            nom = self.l[self.i]["nom"]
            self.app.va(Confirme("Supprimer ?", f"{nom} : sans ce code tu peux perdre l'accès au compte.", self.oublie, "Supprimer"))
        elif k == "ok":
            self.app.va(Saisie("Nom du compte", lambda nom: self.app.va(Saisie("Clé secrète", lambda c: self.ajoute(nom, c), "", 80)), "", 20))
        elif k == "retour":
            self.app.retour()

    def oublie(self):
        del self.l[self.i]
        store.ecris_json("codes.json", self.l)
        self.ouvre()

    def ajoute(self, nom, cle):
        try:
            totp(cle)
        except (ValueError, TypeError):
            return self.app.va(Alerte("Clé non valable", "Elle contient des lettres A à Z et des chiffres 2 à 7."))
        self.l.append({"nom": nom, "cle": cle})
        store.ecris_json("codes.json", self.l)
        self.i = len(self.l) - 1
        return None

    def dessine(self, t):
        if not self.l:
            t.texte(64, 12, "Codes de connexion", "GRAS", ancre="c")
            for j, l in enumerate(t.plier("Codes à 6 chiffres qui changent toutes les 30 secondes.", 112)):
                t.texte(64, 27 + j * 10, l, ancre="c")
            t.bouton("c", "Ajouter")
            return
        c = self.l[self.i]
        code = totp(c["cle"])
        t.texte(64, 11, t.coupe(c["nom"], 100, "GRAS"), "GRAS", ancre="c")
        t.texte(64, 34, code[:3] + " " + code[3:], "GRAS", ancre="c", taille=2)
        r = 30 - time.time() % 30
        t.cadre(14, 40, 100, 5)
        t.rect(16, 42, int(96 * r / 30), 1)
        t.texte(64, 60, f"{self.i + 1}/{len(self.l)}  OK : ajouter  bas : oter", "MINI", ancre="c")


# --- morse, sons, musique -------------------------------------------------------------------------
MORSE = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789.,?/=",
                 (".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. "
                  "----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----. .-.-.- --..-- ..--.. -..-. -...-").split()))


def morse_sons(s, pas=.08):
    out = []
    for c in s.upper():
        if c == " ":
            out.append((0, pas * 4))
        for x in MORSE.get(c, ""):
            out += [(700, pas * (3 if x == "-" else 1)), (0, pas)]
        out.append((0, pas * 2))
    return out


class Morse(Page):
    """Appui court = point, long = trait ; la lettre se valide après une pause."""
    ips, jeu, direct = 15, True, True
    INV = {v: k for k, v in MORSE.items()}

    def __init__(self):
        self.s, self.c, self.dep, self.t0 = "", "", None, 0.0

    def touche(self, k):
        if k == "ok":
            self.dep = time.monotonic()
            son.joue([(700, 3)])
        elif k == "gauche":
            self.s = self.s[:-1]
        elif k == "droite" and self.s:
            son.joue(morse_sons(self.s))
        elif k == "haut":
            self.app.va(Saisie("Texte à jouer", self.lis, "SOS", 40))
        elif k == "retour":
            self.app.retour()

    def lis(self, v):
        self.s = v.upper()
        son.joue(morse_sons(v))

    def long(self, k):
        if k == "retour":
            self.app.accueil()

    def relache(self, k):
        if k == "ok" and self.dep:
            son.stop()
            self.c += "." if time.monotonic() - self.dep < .22 else "-"
            self.dep, self.t0 = None, time.monotonic()

    def toucher(self, x, y):
        self.touche("ok")
        self.dep = time.monotonic()
        self.relache("ok")

    def tic(self, dt):
        if not self.dep and self.t0:
            d = time.monotonic() - self.t0
            if self.c and d > .7:
                self.s, self.c = self.s + self.INV.get(self.c, "?"), ""
            elif d > 1.8 and self.s and self.s[-1] != " ":
                self.s, self.t0 = self.s + " ", 0

    def ferme(self):
        son.stop()

    def dessine(self, t):
        t.texte(2, 9, "Morse", "GRAS")
        t.texte(126, 9, self.c + ("_" if self.dep else ""), "GRAS", ancre="d")
        t.cadre(0, 12, W, 30, rond=True)
        for j, l in enumerate(t.plier(self.s or "Tape avec OK : court = point, long = trait.", 120)[-3:]):
            t.texte(4, 21 + j * 9, l)
        t.texte(64, 50, "haut : écrire un texte", "MINI", ancre="c")
        t.texte(64, 60, "< effacer         écouter >", "MINI", ancre="c")


class Generateur(Page):
    FORMES = (("carre", "carré"), ("sinus", "sinus"), ("triangle", "triangle"))

    def __init__(self):
        self.f, self.k, self.on = 440, 0, False

    def touche(self, k):
        if k in ("haut", "bas"):
            d = 10 if self.f < 1000 else 100
            self.f = max(30, min(10000, self.f + (d if k == "haut" else -d)))
        elif k in ("gauche", "droite"):
            self.k = (self.k + (1 if k == "droite" else -1)) % 3
        elif k == "ok":
            self.on = not self.on
        else:
            return super().touche(k)
        son.joue([(self.f, 20)], self.FORMES[self.k][0]) if self.on else son.stop()
        return None

    def ferme(self):
        son.stop()

    def dessine(self, t):
        t.texte(64, 24, f"{self.f} Hz", "GRAS", ancre="c", taille=2)
        t.texte(64, 38, "Forme : " + self.FORMES[self.k][1], ancre="c")
        t.texte(64, 49, "haut / bas : fréquence", "MINI", ancre="c")
        t.bouton("c", "Couper" if self.on else "Jouer")


class Lecteur(Page):
    """Joue un fichier .fmf."""
    ips = 10

    def __init__(self, p):
        self.p, self.notes = p, son.partition(store.lis_fff(p))
        self.tot, self.t0, self.proc = sum(s for _f, s in self.notes), 0.0, None

    def touche(self, k):
        if k == "ok":
            if self.proc and self.proc.poll() is None:
                son.stop()
                self.proc = None
            else:
                self.proc, self.t0 = son.joue(self.notes), time.monotonic()
        elif k == "retour":
            self.app.retour()

    def ferme(self):
        son.stop()

    def dessine(self, t):
        joue = self.proc and self.proc.poll() is None
        s = min(self.tot, time.monotonic() - self.t0) if joue else 0
        t.texte(64, 11, t.coupe(self.p.stem, 120, "GRAS"), "GRAS", ancre="c")
        x = 0.0
        for f, d in self.notes:                           # partition qui défile
            px = int(20 + (x - s) * 30)
            if f and -40 < px < W:
                t.rect(px, max(14, min(38, 60 - int(f ** .5))), max(2, int(d * 30) - 1), 2)
            x += d
        t.rect(20, 14, 1, 27, 2)
        t.cadre(4, 45, 120, 4)
        t.rect(5, 46, int(118 * s / self.tot) if self.tot else 0, 2)
        t.bouton("c", "Stop" if joue else "Jouer")


class Dessin(Page):
    direct = True

    def __init__(self, p=None):
        self.p, self.x, self.y, self.g = p, 64, 32, bytearray(W * H)
        if p:
            v = p.read_text(errors="replace").split()
            bits = "".join(v[3:])
            if v[:3] == ["P1", str(W), str(H)] and len(bits) == W * H and set(bits) <= {"0", "1"}:
                self.g = bytearray(int(b) for b in bits)

    def touche(self, k):
        if k == "ok":
            self.g[self.y * W + self.x] ^= 1
        elif k == "retour":
            self.app.va(Menu("Dessin", [("Continuer", lambda: self.app.retour()), ("Garder", self.garde),
                                        ("Tout effacer", self.efface), ("Quitter", lambda: self.app.retour(2))]))
        else:
            if "ok" in self.app.tenues:
                self.g[self.y * W + self.x] = 1
            self.x = max(0, min(W - 1, self.x + (k == "droite") - (k == "gauche")))
            self.y = max(0, min(H - 1, self.y + (k == "bas") - (k == "haut")))

    def long(self, k):
        if k == "retour":
            self.touche(k)

    def garde(self):
        self.p = self.p or store.nom_libre("dessins", time.strftime("dessin %d-%m %Hh%M"))
        store.ecris(self.p, f"P1\n{W} {H}\n" + "\n".join("".join(map(str, self.g[j * W + i:j * W + i + 64])) for j in range(H) for i in (0, 64)) + "\n")
        self.app.retour()
        self.app.va(Alerte("Gardé", "Dans Archive, Dessins."))

    def efface(self):
        self.g = bytearray(W * H)
        self.app.retour()

    def toucher(self, x, y):
        self.glisse(x, y, x, y)

    def glisse(self, x0, y0, x, y):
        """Trait au doigt."""
        n = max(abs(x - x0), abs(y - y0), 1)
        for i in range(n + 1):
            a, b = round(x0 + (x - x0) * i / n), round(y0 + (y - y0) * i / n)
            if 0 <= a < W and 0 <= b < H:
                self.g[b * W + a] = 1
        self.x, self.y = max(0, min(W - 1, x)), max(0, min(H - 1, y))

    def dessine(self, t):
        t.p[:] = self.g
        for a, b in ((-2, 0), (2, 0), (0, -2), (0, 2)):
            t.point(self.x + a, self.y + b, 2)


# --- réseau ---------------------------------------------------------------------------------------
def nm_champs(l):
    return [x.replace("\\:", ":").replace("\\\\", "\\") for x in re.split(r"(?<!\\):", l)]


def wifi(_stop=None):
    r = subprocess.run(["nmcli", "-t", "-f", "SSID,SIGNAL,CHAN,SECURITY,BSSID", "dev", "wifi", "list", "--rescan", "yes"],
                       capture_output=True, text=True, timeout=30, check=False)
    out = []
    for l in r.stdout.splitlines():
        c = nm_champs(l)
        if len(c) == 5 and c[1].isdigit():
            out.append({"nom": c[0] or "(caché)", "force": int(c[1]), "canal": c[2], "secu": c[3] or "ouvert", "mac": c[4]})
    if not out and r.returncode:
        raise RuntimeError("Le Wi-Fi est éteint ou absent.")
    return sorted(out, key=lambda n: -n["force"])


def bluetooth(stop):
    p = subprocess.Popen(["bluetoothctl", "--timeout", "8", "scan", "on"], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    while p.poll() is None and not stop.wait(.1):
        pass
    if p.poll() is None:
        p.terminate()
    s = p.communicate()[0]
    if "No default controller" in s:
        raise RuntimeError("Le Bluetooth est éteint ou absent.")
    d = {}
    for m in re.finditer(r"Device ((?:[0-9A-F]{2}:){5}[0-9A-F]{2}) (.*)", re.sub(r"\x1b\[[0-9;]*m|[\x01\x02]", "", s)):
        x = d.setdefault(m[1], {"nom": "", "mac": m[1], "rssi": None})
        r = re.match(r"RSSI: (?:0x\w+ \()?(-?\d+)", m[2])
        if r:
            x["rssi"] = int(r[1])
        elif m[2].startswith("Name: "):
            x["nom"] = m[2][6:]
        elif ": " not in m[2] and m[2].replace("-", ":") != m[1]:
            x["nom"] = m[2]
    return sorted(d.values(), key=lambda v: -(v["rssi"] or -200))


def _balaye(titre, texte, fn, lignes):
    def fini(r):
        a = p.app
        if isinstance(r, Exception):
            a.remplace(Alerte("Impossible", str(r)))
        else:
            a.aime(1)
            a.remplace(Menu(f"{titre} ({len(r)})", lignes(r), "Rien trouvé."))
    p = Attente(titre, texte, fn, fini)
    return p


def page_wifi():
    return _balaye("Wi-Fi", "Je cherche les réseaux...", wifi, lambda r: [
        (n["nom"], Info(n["nom"], f"Force : {n['force']} %\nCanal : {n['canal']}\nSécurité : {n['secu']}\nAdresse : {n['mac']}"), f"{n['force']}%") for n in r])


def page_bluetooth():
    return _balaye("Bluetooth", "J'écoute 8 secondes...", bluetooth, lambda r: [
        (n["nom"] or n["mac"], Info(n["nom"] or "Sans nom", f"Adresse : {n['mac']}\nForce : {n['rssi'] if n['rssi'] is not None else '?'} dBm"), str(n["rssi"] or "")) for n in r])


# --- capteurs radio par clé USB -------------------------------------------------------------------
class Capteurs(Page):
    """rtl_433 avec une clé RTL-SDR : stations météo, sondes, pneus…"""
    ips = 3

    def __init__(self):
        self.d, self.p, self.err, self.i = {}, None, "", 0

    def ouvre(self):
        if self.p:
            return
        if not shutil.which("rtl_433"):
            self.err = "rtl_433 n'est pas installé."
            return
        self.p = subprocess.Popen(["rtl_433", "-F", "json", "-M", "level"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        self.app.fond(self.lis, lambda r: None, self)

    def lis(self):
        for l in self.p.stdout:
            self.ajoute(l)
        self.err = "Branche une clé USB RTL-SDR avec son antenne, puis rouvre cette page."

    def ajoute(self, l):
        import json
        try:
            j = json.loads(l)
        except ValueError:
            return
        if "model" not in j:
            return
        k = f"{j['model']} {j.get('id', j.get('channel', ''))}".strip()
        infos = []
        for c, f in (("temperature_C", "{:.1f} °C"), ("temperature_F", "{:.1f} °F"), ("humidity", "{} %"), ("wind_avg_km_h", "vent {} km/h"),
                     ("rain_mm", "pluie {} mm"), ("pressure_kPa", "{} kPa"), ("pressure_hPa", "{} hPa")):
            if c in j:
                try:
                    infos.append(f.format(j[c]))
                except (ValueError, TypeError):
                    pass
        self.d.pop(k, None)
        self.d[k] = (" ".join(infos) or "signal reçu", time.time())

    def ferme(self):
        if self.p and self.p.poll() is None:
            self.p.terminate()

    def touche(self, k):
        if k in ("haut", "bas"):
            self.i = max(0, self.i + (1 if k == "bas" else -1))
        elif k == "retour":
            self.app.retour()

    def dessine(self, t):
        t.texte(3, 10, "Capteurs 433 MHz", "GRAS")
        L = list(reversed(self.d.items()))
        if self.err and not L:
            for j, l in enumerate(t.plier(self.err)):
                t.texte(3, 24 + j * 10, l)
            return
        if not L:
            t.texte(64, 34, "J'écoute" + "." * (int(time.time()) % 4), ancre="c")
            t.texte(64, 46, "Une sonde parle chaque minute", ancre="c", police="MINI")
        self.i = min(self.i, max(0, len(L) - 2))
        for j, (k, (v, q)) in enumerate(L[self.i:self.i + 2]):
            t.texte(3, 23 + j * 24, t.coupe(k, 92))
            t.texte(125, 23 + j * 24, f"{int(time.time() - q)} s", ancre="d", police="MINI")
            t.texte(3, 34 + j * 24, t.coupe(v, 122, "GRAS"), "GRAS")


LISTE = [("Codes de connexion", Codes), ("Chronomètre", Chrono), ("Minuteur", Minuteur), ("Horloge", Horloge), ("Calculatrice", Calculatrice),
         ("Code QR", page_qr), ("Code-barres", page_barres), ("Dés", Des), ("Compteur", Compteur), ("Métronome", Metronome), ("Morse", Morse),
         ("Générateur de son", Generateur), ("Dessin", Dessin), ("Réseaux Wi-Fi", page_wifi), ("Appareils Bluetooth", page_bluetooth), ("Capteurs météo radio", Capteurs)]
