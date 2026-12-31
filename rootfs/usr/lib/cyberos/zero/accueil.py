"""Bureau du poulpe, menu principal, réglages, verrou."""
import hashlib
import os
import subprocess
import time

from . import art, jeux, outils, radios, son, store
from .animal import Animal, Passeport, Scene
from .core import H, W, Alerte, Info, Menu, Page, Saisie, maintenant

COULEURS = [("Orange", "#ff8200"), ("Vert", "#7ed957"), ("Cyan", "#35e0ff"), ("Rose", "#ff7ac6"), ("Blanc", "#e8e8e8")]


class Reglages:
    def __init__(self):
        self.d = store.lis_json("reglages.json", {})
        son.actif = self.d.get("son", True)

    def __getitem__(self, k):
        return self.d.get(k)

    def __setitem__(self, k, v):
        self.d[k] = v
        try:
            store.ecris_json("reglages.json", self.d)
        except OSError:
            pass


class Bureau(Page):
    ips = 8

    def __init__(self):
        self.r, self.a, self.etat, self.quand = Reglages(), Animal(), "", 0
        self.scene = Scene(self.a)

    def tic(self, dt):
        self.scene.tic(dt)
        if time.monotonic() - self.quand > 10:
            self.quand = time.monotonic()
            self.app.fond(self.reseau, lambda r: setattr(self, "etat", r if isinstance(r, str) else ""), self)

    @staticmethod
    def reseau():
        """W = Wi-Fi, E = câble, B = Bluetooth."""
        s = ""
        try:
            for i in sorted(os.listdir("/sys/class/net")):
                try:
                    haut = open(f"/sys/class/net/{i}/operstate").read().strip() == "up"
                except OSError:
                    haut = False
                if haut and i.startswith("w") and "W" not in s:
                    s += "W"
                if haut and i.startswith("e") and "E" not in s:
                    s += "E"
            r = subprocess.run(["bluetoothctl", "show"], capture_output=True, text=True, timeout=3, check=False).stdout
            s += "B" if "Powered: yes" in r else ""
        except (OSError, subprocess.SubprocessError):
            pass
        return s

    def dessine(self, t):
        self.scene.dessine(t)
        t.rect(0, 0, W, 11)
        n = maintenant()
        t.texte(3, 9, f"{n.tm_hour:02}:{n.tm_min:02}", "GRAS", c=0)
        x = 124
        for c, nom in (("B", "BT"), ("E", "ETH"), ("W", "WIFI")):
            if c in self.etat:
                x -= t.large(nom, "MINI")
                t.texte(x, 8, nom, "MINI", c=0)
                x -= 5
        t.texte(38, 9, t.coupe(self.a.nom, x - 40), c=0)

    def touche(self, k):
        a = self.app
        if k == "ok":
            a.va(MenuPrincipal(self))
        elif k == "bas":
            a.va(radios.Archive())
        elif k == "gauche":
            a.va(outils.Horloge())
        elif k == "droite":
            a.va(Passeport(self.a))
        elif k == "haut":
            a.va(Menu("Verrou", [("Verrouiller", self.verrouille), ("Changer le code", lambda: a.va(NouveauCode(self))), ("Son : oui / non", self.muet)]))

    def long(self, k):
        self.touche(k) if k != "retour" else None

    def toucher(self, x, y):
        self.touche("ok" if 24 < x < 104 and y > 12 else "haut" if y <= 12 else "gauche" if x <= 24 else "droite")

    def muet(self):
        son.actif = not son.actif
        self.r["son"] = son.actif
        self.app.va(Alerte("Son", "Activé" if son.actif else "Coupé"))

    def verrouille(self):
        self.r["verrou"] = True
        self.app.accueil()
        self.app.va(Verrou(self))


def empreinte(code, sel):
    return hashlib.pbkdf2_hmac("sha256", code.encode(), sel.encode(), 50000).hex()


FLECHES = {"haut": ["  #  ", " ### ", "#####", "  #  ", "  #  "], "bas": ["  #  ", "  #  ", "#####", " ### ", "  #  "],
           "gauche": ["  #  ", " ##  ", "#####", " ##  ", "  #  "], "droite": ["  #  ", "  ## ", "#####", "  ## ", "  #  "]}


class Verrou(Page):
    """Sans code : 3 fois RETOUR. Avec code : la suite de flèches."""
    ips, jeu = 8, True

    def __init__(self, b):
        self.b, self.n, self.s, self.rate, self.jusque, self.t0 = b, 0, "", 0, 0.0, 0.0

    def ouvre(self):
        self.n, self.s = 0, ""

    def touche(self, k):
        code = self.b.r["code"]
        if time.monotonic() < self.jusque:
            return
        self.t0 = time.monotonic()
        if not code:
            self.n = self.n + 1 if k == "retour" else 0
            if self.n >= 3:
                self.libere()
        elif k == "retour":
            self.s = ""
        elif k == "ok":
            if empreinte(self.s, code["sel"]) == code["h"]:
                self.libere()
            else:
                self.rate, self.s = self.rate + 1, ""
                self.jusque = time.monotonic() + (0 if self.rate < 3 else min(300, 15 * 2 ** (self.rate - 3)))
                self.app.son("non")
        elif len(self.s) < 10:
            self.s += k[0]

    def long(self, k):
        pass

    def toucher(self, x, y):
        self.t0 = time.monotonic()

    def libere(self):
        self.b.r["verrou"] = False
        self.app.retour()

    def dessine(self, t):
        self.b.scene.tic(0)
        self.b.scene.dessine(t)
        n, r = maintenant(), self.jusque - time.monotonic()
        t.rect(0, 0, W, 27, 0)
        t.texte(64, 21, f"{n.tm_hour:02}:{n.tm_min:02}", "GRAS", ancre="c", taille=2)
        t.dessin(4, 5, [" ### ", "#   #", "#   #", "#####", "## ##", "## ##", "#####"])
        if r > 0 or self.s or time.monotonic() - self.t0 < 2.5:
            t.pave(14, 32, 100, 22)
            t.pave(15, 33, 98, 20, 0)
            if r > 0:
                t.texte(64, 46, f"Attends {int(r) + 1} s", ancre="c")
            elif self.b.r["code"]:
                t.texte(64, 41, "Code puis OK" if not self.s else "* " * len(self.s), ancre="c")
                t.texte(64, 50, "RETOUR : effacer", "MINI", ancre="c")
            else:
                t.texte(64, 46, f"RETOUR encore {3 - self.n} fois", ancre="c")


class NouveauCode(Page):
    def __init__(self, b):
        self.b, self.s, self.un = b, [], None

    def touche(self, k):
        if k == "retour":
            if self.s:
                self.s = []
            else:
                self.app.retour()
        elif k != "ok":
            if len(self.s) < 8:
                self.s.append(k)
        elif not self.s and not self.un:
            self.b.r["code"] = None
            self.app.remplace(Alerte("Verrou", "Plus de code : 3 fois RETOUR pour déverrouiller."))
        elif len(self.s) >= 4:
            if self.un is None:
                self.un, self.s = self.s, []
            elif self.un == self.s:
                sel = os.urandom(8).hex()
                self.b.r["code"] = {"sel": sel, "h": empreinte("".join(x[0] for x in self.s), sel)}
                self.app.remplace(Alerte("Code enregistré", "Il ferme Zero, pas tout CyberOS."))
            else:
                self.un, self.s = None, []
                self.app.va(Alerte("Différent", "Les deux codes ne sont pas pareils."))

    def toucher(self, x, y):
        if y > 52:
            self.touche("ok")

    def dessine(self, t):
        t.texte(64, 11, "Encore une fois" if self.un else "Nouveau code", "GRAS", ancre="c")
        t.texte(64, 23, "4 à 8 flèches", ancre="c")
        for i in range(8):
            x = 12 + i * 13
            t.cadre(x, 28, 12, 12, rond=True)
            if i < len(self.s):
                t.dessin(x + 4, 32, FLECHES[self.s[i]])
        t.bouton("c", "Valider" if self.s or self.un else "Sans code")


class MenuPrincipal(Page):
    """Trois lignes avec icônes, celle du milieu est choisie."""

    def __init__(self, b):
        self.b, self.i = b, 0
        self.l = [("Sub-GHz", "subghz", radios.menu_subghz), ("RFID 125 kHz", "rfid", radios.menu_rfid), ("NFC", "nfc", radios.menu_nfc),
                  ("Infrarouge", "ir", radios.menu_ir), ("GPIO", "gpio", radios.menu_gpio), ("iButton", "ibutton", radios.menu_ibutton),
                  ("Archive", "archive", radios.Archive), ("Jeux", "jeux", lambda: Menu("Jeux", jeux.LISTE)),
                  ("Applis", "apps", self.applis), ("Réglages", "reglages", self.reglages)]

    @staticmethod
    def applis():
        return Menu("Applis", sorted([*outils.LISTE, ("Musique", radios.musiques), ("Notes", radios.textes)], key=lambda v: v[0].replace("É", "E").lower()))

    def reglages(self):
        b, a = self.b, self.app

        def couleur(n):
            i = next((k for k, c in enumerate(COULEURS) if c[1] == b.r["couleur"]), 0)
            b.r["couleur"] = COULEURS[(i + n) % len(COULEURS)][1]

        def bruit(_n=0):
            son.actif = not son.actif
            b.r["son"] = son.actif

        def gaucher(_n=0):
            b.r["gaucher"] = not b.r["gaucher"]

        def nom(v):
            b.a.nom = v
            b.a.garde()
        return Menu("Réglages", [
            ("Couleur", None, couleur, lambda: "< " + next((n for n, c in COULEURS if c == b.r["couleur"]), "Orange") + " >"),
            ("Son", None, bruit, lambda: "< oui >" if son.actif else "< non >"),
            ("Main gauche", None, gaucher, lambda: "< oui >" if b.r["gaucher"] else "< non >"),
            ("Nom du poulpe", lambda: a.va(Saisie("Son nom", nom, b.a.nom, 12))),
            ("Code du verrou", lambda: a.va(NouveauCode(b))),
            ("À propos", Info("Cyber Zero", "Un petit couteau suisse pour CyberOS, inspiré du Flipper Zero, sans lien avec Flipper Devices.\n"
                              "Les fichiers .ir .nfc .rfid .ibtn .sub .fmf vont dans le dossier Zero.\n"
                              "Radio : écoute seulement. Badges : lecture seulement.\n"
                              "Codes des télécommandes universelles : projet flipperzero-firmware, licence GPL-3.0."))])

    def touche(self, k):
        if k in ("haut", "bas"):
            self.i = (self.i + (1 if k == "bas" else -1)) % len(self.l)
        elif k == "ok":
            Menu.lance(self, self.l[self.i][2]())
        elif k == "retour":
            self.app.retour()

    def toucher(self, x, y):
        d = (y > 42) - (y < 21)
        if d:
            self.i = (self.i + d) % len(self.l)
        self.touche("ok")

    def dessine(self, t):
        n = len(self.l)
        for d in (-1, 0, 1):
            nom, ic, _f = self.l[(self.i + d) % n]
            y = 25 + d * 22
            t.dessin(5, y, art.ICONES[ic])
            t.texte(26, y + 11, nom, "GRAS" if d == 0 else "FIN")
        t.cadre(0, 21, 123, 22, rond=True)
        t.rect(2, 43, 121, 1)
        t.rect(123, 23, 1, 20)
        t.ascenseur(self.i, n)


def sons(nom):
    """Petits bruits des applis."""
    n = {"ok": [(1318, .07), (1760, .1)], "non": [(220, .18)], "clic": [(1500, .02)],
         "haut": [(660, .22)], "droite": [(554, .22)], "bas": [(330, .22)], "gauche": [(440, .22)]}[nom]
    son.joue(n)


def demarre():
    """-> (appli, bureau). Point d'entrée de la fenêtre et des tests."""
    from .core import Appli
    b = Bureau()
    a = Appli(b)
    a.son, a.aime = sons, b.a.aime
    radios._APP[0] = a
    if b.r["verrou"]:
        a.va(Verrou(b))
    return a, b
