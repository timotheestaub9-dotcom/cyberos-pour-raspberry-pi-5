"""Sub-GHz, RFID, NFC, Infrarouge, iButton, GPIO, Archive : les pages."""
import time

from . import hw, ir, outils, store
from .core import H, W, Alerte, Attente, Confirme, Info, Menu, Page, Saisie


def absent(e):
    """Page d'erreur : module pas branché (avec le branchement) ou panne."""
    if isinstance(e, hw.Absent):
        return Info("Module absent", str(e))
    return Alerte("Ça n'a pas marché", str(e) or type(e).__name__)


def lire(titre, texte, fn, suite, page=Attente):
    """Attend un résultat en tâche de fond, puis suite(résultat) -> page."""
    def fini(r):
        if isinstance(r, Exception):
            p.app.remplace(absent(r))
        elif r is not None:
            p.app.aime(3)
            p.app.son("ok")
            p.app.remplace(suite(r))
    p = page(titre, texte, fn, fini)
    return p


def enregistre(app, genre, nom, texte):
    """Demande un nom, écrit le fichier, puis revient au menu."""
    def fini(v):
        try:
            p = store.nom_libre(genre, v)
            store.ecris(p, texte)
        except OSError as e:
            app.va(Alerte("Pas enregistré", e.strerror or str(e)))
            return
        app.aime(2)
        app.retour()
        app.va(Alerte("Enregistré", f"{p.stem} est dans l'Archive."))
    app.va(Saisie("Nom", fini, nom, 24))


# --- fichiers -------------------------------------------------------------------------------------
def genre_de(p):
    return next((g for g, (e, _n) in store.TYPES.items() if p.suffix == e), "textes")


def favoris():
    return [p for p in (store.RACINE / x for x in store.lis_json("favoris.json", [])) if p.is_file()]


def favori(p):
    r, l = str(p.relative_to(store.RACINE)), store.lis_json("favoris.json", [])
    l.remove(r) if r in l else l.append(r)
    store.ecris_json("favoris.json", l)


def hexdump(p):
    d = p.read_bytes()[:4096]
    return "\n".join(" ".join(f"{b:02X}" for b in d[i:i + 6]) + "  " + "".join(chr(b) if 32 <= b < 127 else "." for b in d[i:i + 6]) for i in range(0, len(d), 6))


def resume(p):
    """Contenu lisible d'un fichier de l'Archive."""
    d, g = store.dico(p), genre_de(p)
    if g == "nfc":
        t = f"UID : {d.get('UID', '?')}\nType : {d.get('Device type', '?')}\nATQA : {d.get('ATQA', '-')}   SAK : {d.get('SAK', '-')}"
        pages = b"".join(store.octets(v) for k, v in store.lis_fff(p) if k.startswith("Page "))
        nd = hw.ndef_lis(pages[16:]) if len(pages) > 16 else []
        return t + "".join("\n> " + x for x in nd)
    if g == "lfrfid":
        x = store.octets(d.get("Data", ""))
        return f"Type : {d.get('Key type', '?')}\nCode : {store.hexa(x)}\nNuméro : {int.from_bytes(x[1:], 'big'):010}"
    if g == "ibutton":
        return f"Type : {d.get('Protocol', '?')}\nCode : {d.get('Rom Data', '?')}"
    if g == "infrared":
        return "\n\n".join(s.nom + "\n" + s.resume() for s in ir.lis(p)) or "Vide"
    return p.read_text(errors="replace")[:6000] or "Vide"


def ouvre_fichier(p):
    """Menu d'un fichier."""
    g = genre_de(p)

    def renomme(v):
        n = store.nom_libre(g, v)
        fav = p in favoris()
        if fav:
            favori(p)
        p.rename(n)
        if fav:
            favori(n)
        m.app.retour()

    def supprime():
        if p in favoris():
            favori(p)
        p.unlink(missing_ok=True)
        m.app.retour()

    def lignes():
        l = []
        if g == "infrared":
            l.append(("Télécommande", lambda: m.app.va(Telecommande(p))))
        elif g == "music_player":
            l.append(("Écouter", lambda: m.app.va(outils.Lecteur(p))))
        elif g == "dessins":
            l.append(("Dessiner", lambda: m.app.va(outils.Dessin(p))))
        elif g == "subghz":
            l.append(("Voir le signal", lambda: m.app.va(Signal(p))))
        l.append(("Infos", lambda: m.app.va(Info(p.stem, resume(p)))))
        l.append(("Enlever des favoris" if p in favoris() else "Mettre en favori", bascule))
        return l + [("Voir en hexa", lambda: m.app.va(Info(p.name, hexdump(p)))),
                    ("Renommer", lambda: m.app.va(Saisie("Nouveau nom", renomme, p.stem, 24))),
                    ("Supprimer", lambda: m.app.va(Confirme("Supprimer ?", p.stem, supprime, "Supprimer")))]

    def bascule():
        favori(p)
        m.ouvre()
    m = Menu(p.stem, lignes)
    return m


def enregistres(genre):
    return Menu("Enregistrés", lambda: [(p.stem, lambda p=p: m_app(p)) for p in store.liste(genre)], "Rien pour l'instant")


def m_app(p):
    _APP[0].va(ouvre_fichier(p))


_APP = [None]


class Archive(Page):
    """Onglets, comme sur le Flipper : gauche / droite change d'onglet."""
    ONGLETS = ["favoris", *store.TYPES]

    def __init__(self):
        self.o, self.m = 0, None

    def ouvre(self):
        g = self.ONGLETS[self.o]
        f = favoris() if g == "favoris" else store.liste(g)
        i = self.m.i if self.m else 0
        self.m = Menu("", [(p.stem, lambda p=p: self.app.va(ouvre_fichier(p))) for p in f], "Vide")
        self.m.app, self.m.i = self.app, i
        self.m._dim = lambda: (16, 4)
        self.m.ouvre()

    def dessine(self, t):
        self.m.dessine(t)
        g = self.ONGLETS[self.o]
        t.rect(0, 0, W, 13)
        t.texte(64, 10, "Favoris" if g == "favoris" else store.TYPES[g][1], "GRAS", c=0, ancre="c")
        t.dessin(5, 3, ["  #", " ##", "###", "###", " ##", "  #"], 0)
        t.dessin(120, 3, ["#  ", "## ", "###", "###", "## ", "#  "], 0)

    def touche(self, k):
        if k in ("gauche", "droite"):
            self.o, self.m = (self.o + (1 if k == "droite" else -1)) % len(self.ONGLETS), None
            self.ouvre()
        elif k == "retour":
            self.app.retour()
        else:
            self.m.touche(k)

    def toucher(self, x, y):
        if y < 14:
            self.touche("gauche" if x < 64 else "droite")
        else:
            self.m.toucher(x, y)


# --- infrarouge -----------------------------------------------------------------------------------
NOMS = {"Power": "Marche", "Mute": "Muet", "Vol_up": "Son +", "Vol_dn": "Son -", "Ch_next": "Chaîne +", "Ch_prev": "Chaîne -", "Play": "Lecture",
        "Pause": "Pause", "Next": "Suivant", "Prev": "Précédent", "Off": "Éteindre", "Dh": "Sécher", "Cool_hi": "Froid fort", "Cool_lo": "Froid doux",
        "Heat_hi": "Chaud fort", "Heat_lo": "Chaud doux"}


class Universelle(Page):
    """Essaie tous les signaux connus d'un bouton, l'un après l'autre."""
    ips = 6

    def __init__(self, fichier, titre):
        self.titre, self.s = titre, {}
        for s in ir.lis(store.PARTAGE / "infrarouge" / fichier):
            self.s.setdefault(s.nom, []).append(s)
        self.noms = [n for n in NOMS if n in self.s] + [n for n in self.s if n not in NOMS]
        self.i, self.en, self.k = 0, None, 0

    def envoi(self, nom):
        import threading
        self.stop, self.en, self.k = threading.Event(), nom, 0

        def fais():
            dev = ir.appareil("send")
            for s in self.s[nom]:
                if self.stop.is_set():
                    return False
                ir.envoie(s, dev=dev)
                self.k += 1
                self.stop.wait(.06)
            return True

        def fini(r):
            self.en = None
            if isinstance(r, Exception):
                self.app.va(absent(r))
            else:
                self.app.aime(1)
        self.app.fond(fais, fini, self)

    def ferme(self):
        if self.en:
            self.stop.set()

    def touche(self, k):
        if self.en:
            self.stop.set()
            return
        n = len(self.noms)
        if k in ("haut", "bas"):
            self.i = (self.i + (2 if k == "bas" else -2)) % n if n > 2 else self.i
        elif k in ("gauche", "droite"):
            self.i = (self.i + (1 if k == "droite" else -1)) % n
        elif k == "ok":
            self.envoi(self.noms[self.i])
        else:
            self.app.retour()

    def toucher(self, x, y):
        if self.en:
            return self.touche("ok")
        i = (y - 14) // 12 * 2 + (x >= 64)
        if y >= 14 and i < len(self.noms):
            self.i = i
            self.touche("ok")
        return None

    def dessine(self, t):
        t.texte(3, 10, self.titre, "GRAS")
        if self.en:
            n = len(self.s[self.en])
            t.texte(64, 28, NOMS.get(self.en, self.en), ancre="c")
            t.cadre(10, 33, 108, 8, rond=True)
            t.rect(12, 35, 104 * self.k // n, 4)
            t.texte(125, 10, f"{self.k}/{n}", ancre="d")
            t.texte(64, 54, "Une touche pour arrêter", ancre="c", police="MINI")
            return
        for i, n in enumerate(self.noms):
            x, y, ici = i % 2 * 64, 14 + i // 2 * 12, i == self.i
            (t.pave if ici else lambda *a: t.cadre(*a, rond=True))(x, y, 62, 11)
            t.texte(x + 31, y + 9, NOMS.get(n, n), c=int(not ici), ancre="c")


class Telecommande(Menu):
    """Boutons d'une télécommande apprise. OK envoie, OK long modifie."""

    def __init__(self, p):
        self.p = p
        super().__init__(p.stem, self.boutons, "Vide")

    def boutons(self):
        self.s = ir.lis(self.p)
        return [(s.nom, lambda s=s: self.emet(s)) for s in self.s] + [("+ Ajouter un bouton", lambda: self.app.va(apprendre(self.p)))]

    def emet(self, s):
        self.app.fond(lambda: ir.envoie(s), lambda r: self.app.va(absent(r)) if isinstance(r, Exception) else self.app.son("clic"), self)

    def long(self, k):
        if k == "ok" and self.i < len(self.s):
            s = self.s[self.i]

            def garde():
                ir.garde(self.p, self.s)

            def renomme(v):
                s.nom = v
                garde()
                self.app.retour()

            def enleve():
                self.s.remove(s)
                garde()
                self.app.retour()
            self.app.va(Menu(s.nom, [("Renommer", lambda: self.app.va(Saisie("Nom du bouton", renomme, s.nom, 20))),
                                     ("Infos", Info(s.nom, s.resume())),
                                     ("Supprimer", lambda: self.app.va(Confirme("Supprimer ?", s.nom, enleve, "Supprimer")))]))
        else:
            super().long(k)


def apprendre(p=None):
    """Reçoit un signal, puis l'enregistre dans une télécommande (nouvelle ou existante)."""
    def suite(s):
        def bouton(nom):
            s.nom = nom
            if p:
                ir.garde(p, ir.lis(p) + [s])
                _APP[0].aime(2)
                _APP[0].retour()
            else:
                enregistre(_APP[0], "infrared", "Télécommande", store.fff(("Filetype", "IR signals file"), ("Version", 1), *s.champs()))

        def essai():
            _APP[0].fond(lambda: ir.envoie(s), lambda r: _APP[0].va(absent(r)) if isinstance(r, Exception) else None)
        return Info("Signal reçu !", s.resume(), {"g": ("Refaire", lambda: _APP[0].remplace(apprendre(p))), "c": ("Test", essai),
                                                  "d": ("Garder", lambda: _APP[0].va(Saisie("Nom du bouton", bouton, "Marche", 20)))})
    return lire("Infrarouge", "Vise le récepteur et appuie sur la télécommande.", ir.recois, suite)


def menu_ir():
    return Menu("Infrarouge", [
        ("Universelles", lambda: _APP[0].va(Menu("Universelles", [
            ("Télé", lambda: _APP[0].va(Universelle("tv.ir", "Télé"))), ("Son / chaîne hi-fi", lambda: _APP[0].va(Universelle("audio.ir", "Son"))),
            ("Vidéoprojecteur", lambda: _APP[0].va(Universelle("projector.ir", "Projecteur"))),
            ("Climatisation", lambda: _APP[0].va(Universelle("ac.ir", "Clim")))]))),
        ("Apprendre une touche", apprendre),
        ("Mes télécommandes", lambda: _APP[0].va(enregistres("infrared"))),
        ("Branchement", Info("Branchement", ir.BRANCHEMENT))])


# --- NFC, RFID, iButton ---------------------------------------------------------------------------
def nfc_lire():
    def suite(c):
        t = f"UID : {store.hexa(c['uid'])}"
        if "sak" in c:
            t += f"\nATQA : {store.hexa(c['atqa'])}   SAK : {c['sak']:02X}"
        t += "".join("\n> " + x for x in c.get("ndef", []))
        if c.get("sak") in (0x20, 0x28):
            t += "\nLe reste de la carte est protégé : je ne lis que son numéro."
        return Info(c["nom"], t, {"g": ("Refaire", lambda: _APP[0].remplace(nfc_lire())),
                                  "d": ("Garder", lambda: enregistre(_APP[0], "nfc", c["nom"].split("(")[0].replace("/", "-").strip(), store.fff(*hw.nfc_champs(c))))})
    return lire("NFC", "Pose la carte ou l'étiquette sur le module.", hw.nfc_lis, suite)


def nfc_ecrire():
    def fini(v):
        _APP[0].va(lire("Écrire", "Pose une étiquette NTAG et ne bouge plus.", lambda stop: hw.nfc_ecris(stop, v),
                        lambda r: Alerte("C'est écrit !", "Un téléphone peut lire l'étiquette.")))
    return Saisie("Adresse ou texte", fini, "https://", 120)


def menu_nfc():
    return Menu("NFC", [("Lire", nfc_lire), ("Écrire une étiquette", nfc_ecrire), ("Enregistrés", lambda: _APP[0].va(enregistres("nfc"))),
                        ("Branchement", Info("Branchement", hw.NFC_AIDE))])


class AttenteBadge(Attente):
    """Accepte aussi les lecteurs USB, qui tapent le numéro comme un clavier."""
    clavier, tampon = True, ""

    def tape(self, ch):
        if ch == "\r":
            r, self.tampon = hw.rfid_clavier(self.tampon), ""
            if r:
                self.stop.set()
                self.fini(r)
        elif ch.isalnum():
            self.tampon = (self.tampon + ch)[-12:]


def rfid_lire():
    def suite(d):
        def garde():
            enregistre(_APP[0], "lfrfid", "Badge", store.fff(("Filetype", "Flipper RFID key"), ("Version", 1), ("Key type", "EM4100"), ("Data", store.hexa(d))))
        return Info("Badge EM4100", f"Code : {store.hexa(d)}\nNuméro : {int.from_bytes(d[1:], 'big'):010}\nSite {d[2]}, carte {int.from_bytes(d[3:], 'big')}",
                    {"g": ("Refaire", lambda: _APP[0].remplace(rfid_lire())), "d": ("Garder", garde)})
    return lire("RFID 125 kHz", "Passe le badge devant le lecteur.", hw.rfid_lis, suite, AttenteBadge)


def menu_rfid():
    return Menu("RFID 125 kHz", [("Lire", rfid_lire), ("Enregistrés", lambda: _APP[0].va(enregistres("lfrfid"))), ("Branchement", Info("Branchement", hw.RFID_AIDE))])


def ibutton_lire():
    def suite(r):
        def garde():
            enregistre(_APP[0], "ibutton", "Clé", store.fff(("Filetype", "Flipper iButton key"), ("Version", 2), ("Protocol", r["nom"]), ("Rom Data", store.hexa(r["rom"]))))
        t = f"Code : {store.hexa(r['rom'])}" + (f"\nTempérature : {r['temp']:.1f} °C" if "temp" in r else "")
        return Info(r["nom"], t, {"g": ("Refaire", lambda: _APP[0].remplace(ibutton_lire())), "d": ("Garder", garde)})
    return lire("iButton", "Pose la clé sur le lecteur.", hw.ibutton_lis, suite)


def menu_ibutton():
    return Menu("iButton", [("Lire", ibutton_lire), ("Enregistrés", lambda: _APP[0].va(enregistres("ibutton"))), ("Branchement", Info("Branchement", hw.IB_AIDE))])


# --- Sub-GHz --------------------------------------------------------------------------------------
class PageRadio(Page):
    """Base : ouvre le CC1101 en tâche de fond."""
    ips, mhz = 12, None

    def __init__(self):
        self.e, self.hist, self.lance, self.fermee = None, [], False, False

    def fabrique(self):
        return hw.Ecoute(self.mhz, pattes=self.mhz is not None)

    def ouvre(self):
        if not self.lance:
            self.lance = True
            self.app.fond(self._cree, self._pret, self)

    def _cree(self):
        e = self.fabrique()
        if self.fermee:                      # page quittée entre-temps : on rend la radio
            e.ferme()
        return e

    def _pret(self, r):
        if isinstance(r, Exception):
            self.app.remplace(absent(r))
        else:
            self.e = r

    def ferme(self):
        self.fermee = True
        if self.e:
            self.e.ferme()

    def tic(self, dt):
        if self.e:
            if self.e.err:
                e, self.e.err = self.e.err, None
                self.app.va(absent(e))
            self.hist = (self.hist + [self.e.niveau])[-W:]

    def graphe(self, t, y0, h):
        for x, v in enumerate(self.hist[-122:]):
            k = max(0, min(h, int((v + 100) * h / 65)))
            t.rect(3 + x, y0 + h - k, 1, k)


class Analyseur(PageRadio):
    def dessine(self, t):
        t.texte(3, 10, "Analyseur", "GRAS")
        if not self.e:
            t.texte(64, 34, "Démarrage...", ancre="c")
            return
        f, v = self.e.top
        t.texte(64, 32, f"{f:.2f}" if f else "---.--", "GRAS", ancre="c", taille=2)
        t.texte(126, 32, "MHz", ancre="d")
        t.texte(126, 10, f"{v:.0f} dBm" if f else "", ancre="d")
        self.graphe(t, 38, 14)
        t.texte(64, 62, "Appuie sur ta télécommande", "MINI", ancre="c")


class LireRadio(PageRadio):
    mhz = 433.92

    def __init__(self):
        super().__init__()
        self.f = hw.FREQS.index(self.mhz)

    def touche(self, k):
        if k == "retour" or not self.e:
            return super().touche(k)
        if k in ("gauche", "droite") and not self.e.enr:
            self.f = (self.f + (1 if k == "droite" else -1)) % len(hw.FREQS)
            self.e.mhz = hw.FREQS[self.f]
        elif k in ("haut", "bas"):
            self.e.seuil = max(-95, min(-40, self.e.seuil + (5 if k == "haut" else -5)))
        elif k == "ok":
            if not self.e.enr:
                self.e.d, self.e.enr = [], True
            else:
                self.e.enr = False
                d = list(self.e.d)
                if len(d) < 10:
                    self.app.va(Alerte("Rien entendu", "Rapproche la télécommande, ou baisse le seuil (bas)."))
                else:
                    self.app.va(Signal(None, d, self.e.mhz))
        return None

    def toucher(self, x, y):
        self.touche("gauche" if y < 14 and x < 64 else "droite" if y < 14 else "ok")

    def dessine(self, t):
        if not self.e:
            t.texte(64, 34, "Démarrage...", ancre="c")
            return
        t.texte(3, 10, f"< {self.e.mhz:.2f} MHz >", "GRAS")
        t.texte(126, 10, f"{self.e.niveau:.0f} dBm", ancre="d")
        t.cadre(1, 13, 126, 36)
        self.graphe(t, 15, 33)
        s = 48 - int((self.e.seuil + 100) * 33 / 65)
        for x in range(2, 126, 4):
            t.rect(x, s, 2, 1, 2)
        t.texte(3, 60, str(len(self.e.d)) if self.e.enr else f"{self.e.seuil} dB", ancre="g")
        t.bouton("c", "Stop" if self.e.enr else "Enreg.")


class Signal(Page):
    """Un signal enregistré : dessin des impulsions, zoom et défilement."""

    def __init__(self, p=None, d=None, mhz=0):
        self.p, self.d, self.mhz, self.z, self.x = p, d, mhz, 200, 0
        if p:
            c = store.lis_fff(p)
            self.d = [int(v) for k, s in c if k == "RAW_Data" for v in s.split()]
            self.mhz = int(dict(c).get("Frequency", 0)) / 1e6

    def touche(self, k):
        tot = sum(map(abs, self.d))
        if k in ("haut", "bas"):
            self.z = max(20, min(3200, self.z // 2 if k == "haut" else self.z * 2))
        elif k in ("gauche", "droite"):
            self.x += self.z * 40 * (1 if k == "droite" else -1)
        elif k == "ok" and not self.p:
            enregistre(self.app, "subghz", f"Signal {self.mhz:.2f}", store.fff(*hw.sub_champs(self.mhz, self.d)))
        elif k == "retour":
            self.app.retour()
        self.x = max(0, min(self.x, max(0, tot - self.z * 100)))

    def dessine(self, t):
        t.texte(3, 10, f"{self.mhz:.2f} MHz", "GRAS")
        t.texte(126, 10, f"{len(self.d)} durées", ancre="d")
        q, avant = 0, None
        for v in self.d:
            a, b = (q - self.x) / self.z, (q + abs(v) - self.x) / self.z
            q += abs(v)
            if b < 0:
                continue
            if a > W:
                break
            y = 20 if v > 0 else 42
            t.rect(int(max(a, 0)), y, max(1, int(b) - int(max(a, 0)) + 1), 1)
            if avant is not None and avant != y and a >= 0:
                t.rect(int(a), 20, 1, 23)
            avant = y
        if self.p:
            t.texte(64, 60, f"Zoom {self.z} us   Écoute seulement", "MINI", ancre="c")
        else:
            t.bouton("c", "Garder")


def menu_subghz():
    return Menu("Sub-GHz (écoute)", [("Analyseur de fréquence", Analyseur), ("Lire un signal", LireRadio), ("Capteurs météo", outils.Capteurs),
                                     ("Enregistrés", lambda: _APP[0].va(enregistres("subghz"))), ("Branchement", Info("Branchement", hw.SUB_AIDE))])


# --- GPIO -----------------------------------------------------------------------------------------
class Broches(Page):
    """Les 40 broches : état, et sorties 3,3 V à commander avec OK."""
    ips = 4

    def __init__(self):
        self.b, self.g, self.v = 1, None, {}

    def ouvre(self):
        if self.g is None:
            try:
                self.g = hw.Gpio()
            except (hw.Absent, ImportError, OSError) as e:
                self.g = False
                self.err = str(e)

    def ferme(self):
        if self.g:
            self.g.ferme()

    def touche(self, k):
        if k in ("gauche", "droite"):
            self.b = (self.b - 1 + (2 if k == "droite" else -2)) % 40 + 1
        elif k in ("haut", "bas"):
            self.b += 1 if self.b % 2 else -1
        elif k == "ok":
            n = hw.BROCHES.get(self.b)
            if n in hw.LIBRES and self.g:
                try:
                    self.g.sortie(n, 1 - self.g.etat.get(n, 0))
                except Exception:  # noqa: BLE001 - lgpio.error : broche prise
                    self.app.va(Alerte("Broche occupée", "Un module l'utilise déjà."))
        else:
            self.app.retour()

    def toucher(self, x, y):
        if 12 <= y < 28:
            b = min(19, max(0, (x - 4) // 6)) * 2 + (1 if y >= 20 else 2)
            self.b, avant = b, self.b
            if b == avant:
                self.touche("ok")
        else:
            self.touche("ok")

    def dessine(self, t):
        n = hw.BROCHES.get(self.b)
        t.texte(3, 9, f"Broche {self.b}", "GRAS")
        t.texte(125, 9, f"GPIO {n}" if n is not None else hw.ALIM[self.b], "GRAS", ancre="d")
        for b in range(1, 41):
            x, y = 4 + (b - 1) // 2 * 6, 21 if b % 2 else 14
            g = hw.BROCHES.get(b)
            if g is None:
                t.rect(x + 1, y + 1, 3, 3)
            elif self.g and self.g.etat.get(g):
                t.rect(x, y, 5, 5)
            else:
                t.cadre(x, y, 5, 5)
            if b == self.b:
                t.cadre(x - 1, y - 1, 7, 7, 2)
        if not self.g:
            l = ["Connecteur muet"]
        elif n is None:
            l = ["Prise par l'écran tactile" if self.b in (2, 6) else "Masse" if hw.ALIM[self.b] == "GND" else "Alimentation " + hw.ALIM[self.b]]
        elif n in self.g.etat:
            l = ["Sortie : " + ("allumée (3,3 V)" if self.g.etat[n] else "éteinte (0 V)")]
        else:
            v = self.g.lis(n)
            l = ["Entrée : " + ("?" if v is None else "3,3 V" if v else "0 V")]
        t.texte(64, 41, l[0], ancre="c")
        t.texte(64, 50, "3,3 V max ! LED : résistance", "MINI", ancre="c")
        if n in hw.LIBRES and self.g:
            t.bouton("c", "Éteindre" if self.g.etat.get(n) else "Allumer")


def scan_i2c():
    def suite(r):
        return Menu(f"I2C ({len(r)})", [(hw.I2C_NOMS.get(a, "Inconnu"), None, f"0x{a:02X}") for a in r], "Aucun module trouvé")
    return lire("I2C", "Je cherche les modules...", lambda stop: hw.i2c_scan(), suite)


def menu_gpio():
    return Menu("GPIO", [("Les 40 broches", Broches), ("Modules I2C", scan_i2c), ("Sonde de température", ibutton_lire)])


def musiques():
    def l():
        return [(p.stem, lambda p=p: _APP[0].va(outils.Lecteur(p))) for p in (*sorted((store.PARTAGE / "musique").glob("*.fmf")), *store.liste("music_player"))]
    return Menu("Musique", l, "Rien ici")


def textes():
    def l():
        return [("+ Nouvelle note", lambda: _APP[0].va(Saisie("Note", note, "", 200)))] + [(p.stem, lambda p=p: m_app(p)) for p in store.liste("textes")]

    def note(v):
        store.ecris(store.nom_libre("textes", v[:20]), v + "\n")
        m.ouvre()
    m = Menu("Notes", l)
    return m
