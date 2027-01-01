#!/usr/bin/python3
"""Mode alerte : Wi-Fi sans box, messages, SOS, boussole au soleil, guides. Tout sans Internet."""
import datetime as dt
import math
import os
import re
import sys
import time
import unicodedata

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
from survie import astro, commande as C, guides, sons  # noqa: E402

ROUGE = f"""
.alerte .h1, .alerte .accent {{ color: {PINK}; }}
.alerte button.primary {{ background: {PINK}; border-color: {PINK}; color: {BG}; }}
.alerte button.primary:active {{ background: #ff7ba3; }}
.alerte button:active, .alerte button:checked {{ background: #3a0a1c; border-color: {PINK}; color: #ff9dba; }}
.alerte .side button:checked {{ border-left-color: {PINK}; background: #1d0b16; color: #ff9dba; }}
.alerte .geant {{ font-size: 26px; padding: 26px 40px; font-family: "Orbitron"; }}
.alerte .sos {{ border: 2px solid {PINK}; }}
.alerte .code {{ font-size: 26px; color: {YELLOW}; }}
.alerte .temps {{ font-family: "Orbitron"; font-size: 34px; color: {TEXT}; }}
.alerte textview, .alerte textview text {{ background: #03050a; color: {TEXT}; font-size: 16px; }}
.alerte .battement {{ background: {PINK}; border-radius: 14px; }}
.alerte .repos {{ background: {PANEL}; border-radius: 14px; }}
"""
NORD = {"Dubhe": (165.93, 61.75), "Merak": (165.46, 56.38), "Phecda": (178.46, 53.69), "Megrez": (183.86, 57.03), "Alioth": (193.51, 55.96),
        "Mizar": (200.98, 54.93), "Alkaid": (206.89, 49.31), "Caph": (2.29, 59.15), "Schedar": (10.13, 56.54), "Navi": (14.18, 60.72),
        "Ruchbah": (21.45, 60.24), "Segin": (28.60, 63.67)}
TRAITS = ["Alkaid Mizar Alioth Megrez Phecda Merak Dubhe Megrez", "Caph Schedar Navi Ruchbah Segin"]


def rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (1, 3, 5))


def simple(t):
    """Sans accents ni majuscules, pour chercher une ville."""
    return re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()).strip()


def villes():
    """[(nom, pays, lat, lon, clé)]"""
    out = []
    with open(SHARE / "alerte" / "villes.tsv", encoding="utf-8") as f:
        for li in f:
            p = li.rstrip("\n").split("\t")
            if len(p) == 4:
                out.append((p[0], p[1], float(p[2]), float(p[3]), simple(p[0])))
    return out


def cherche(liste, texte, n=6):
    q = simple(texte)
    if len(q) < 2:
        return []
    r = [v for v in liste if v[4].startswith(q)] or [v for v in liste if q in v[4]]
    return sorted(r, key=lambda v: (v[4] != q, v[1] not in ("FR", "CH", "BE", "LU"), len(v[4]), v[0]))[:n]


def qr(texte):
    """Carrés noirs du QR code : liste de lignes de booléens. Le texte passe par l'entrée standard, jamais dans la liste des programmes."""
    code, out = run(["qrencode", "-t", "ASCII", "-m", "0"], 5, texte)
    return [[li[i] == "#" for i in range(0, len(li), 2)] for li in out.splitlines() if li.strip()] if code == 0 else []


class Qr(Gtk.DrawingArea):
    def __init__(self, cote=230):
        super().__init__()
        self.m = []
        self.set_size_request(cote, cote)
        self.set_halign(Gtk.Align.CENTER)
        self.set_valign(Gtk.Align.START)
        self.connect("draw", self.dessine)

    def montre(self, texte):
        self.m = qr(texte)
        self.queue_draw()

    def dessine(self, _w, cr):
        w = min(self.get_allocated_width(), self.get_allocated_height())
        cr.set_source_rgb(1, 1, 1)
        cr.rectangle(0, 0, w, w)
        cr.fill()
        if self.m:
            k = len(self.m) + 8                 # marge blanche obligatoire : 4 carrés de chaque côté
            cr.scale(w / k, w / k)
            cr.set_antialias(1)
            cr.set_source_rgb(0, 0, 0)
            for y, li in enumerate(self.m):
                for x, on in enumerate(li):
                    if on:
                        cr.rectangle(x + 4, y + 4, 1, 1)
            cr.fill()


class Plein:
    """Plein écran : lampe ou morse. Un doigt n'importe où l'arrête."""

    def __init__(self, suite=None, couleur=(1, 1, 1), son=None):
        gi.require_version("GtkLayerShell", "0.1")
        from gi.repository import GtkLayerShell as LS
        self.suite, self.couleur, self.son, self.i, self.on, self.p = suite, couleur, son, -1, True, None
        self.avant = C.lumiere()
        if suite or couleur == (1, 1, 1):
            C.lumiere(100)
        spawn(["cyber-screen", "veille-non"])
        kbd("hide")
        w = self.w = Gtk.Window()
        if LS.is_supported():
            LS.init_for_window(w)
            LS.set_namespace(w, "cyber-lampe")
            LS.set_layer(w, LS.Layer.OVERLAY)
            for e in (LS.Edge.TOP, LS.Edge.BOTTOM, LS.Edge.LEFT, LS.Edge.RIGHT):
                LS.set_anchor(w, e, True)
            LS.set_exclusive_zone(w, -1)
        else:
            w.fullscreen()
        self.d = Gtk.DrawingArea()
        self.d.connect("draw", self.dessine)
        ev = Gtk.EventBox()
        ev.add(self.d)
        ev.connect("button-release-event", lambda *_: w.destroy())
        w.add(ev)
        w.connect("destroy", self.fin)
        w.show_all()
        self.h = time.monotonic()
        self.t = GLib.timeout_add(50, self.suivant) if suite else 0

    def suivant(self):
        self.t = 0
        self.i = (self.i + 1) % len(self.suite)
        if self.i == 0:
            self.h = max(self.h, time.monotonic() - .2)
            if self.son:
                self.p = sons.joue(self.son)
        self.on, s = self.suite[self.i]
        self.d.queue_draw()
        self.h += s                                  # heure prévue, pas l'heure réelle : le rythme ne dérive pas
        self.t = GLib.timeout_add(max(10, int((self.h - time.monotonic()) * 1000)), self.suivant)
        return False

    def dessine(self, _w, cr):
        cr.set_source_rgb(*(self.couleur if self.on else (0, 0, 0)))
        cr.paint()
        return False

    def fin(self, *_):
        if self.t:
            GLib.source_remove(self.t)
        if self.p and self.p.poll() is None:
            self.p.terminate()
        if self.avant:
            C.lumiere(self.avant)
        spawn(["cyber-screen", "idle", *(["1"] if C.eco_active() else [])])


class Dessin(Gtk.DrawingArea):
    def __init__(self, fn, larg, haut):
        super().__init__()
        self.set_size_request(larg, haut)
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", lambda w, cr: fn(cr, w.get_allocated_width(), w.get_allocated_height()))


def ecrit(cr, x, y, t, taille, coul, gras=True):
    cr.select_font_face("JetBrains Mono", 0, 1 if gras else 0)
    cr.set_font_size(taille)
    e = cr.text_extents(t)
    cr.set_source_rgb(*rgb(coul))
    cr.move_to(x - e.width / 2 - e.x_bearing, y - e.height / 2 - e.y_bearing)
    cr.show_text(t)


class Alerte(AppWindow):
    def __init__(self):
        super().__init__("cyber-alerte", "ALERTE")
        p = Gtk.CssProvider()
        p.load_from_data(ROUGE.encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        cls(self, "alerte")
        self.c, self.rev, self.vus, self.messages, self.occupe = C.lis(), 0, None, [], False
        self.villes, self.minuteurs, self.rythme = [], [], 0
        # la colonne d'onglets peut défiler : il y en a plus que dans les autres applis
        root = self.side.get_parent()
        root.remove(self.side)
        self.cote = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        self.cote.add(self.side)
        root.pack_start(self.cote, False, False, 0)
        root.reorder_child(self.cote, 0)
        for nom, titre, ui, maj in (
                ("etat", "État", self.etat_ui, self.etat_maj), ("messages", "Messages", self.messages_ui, None), ("signaux", "Signaux", self.signaux_ui, None),
                ("guides", "Guides", self.guides_ui, None), ("boussole", "Boussole", self.boussole_ui, self.boussole_maj),
                ("ciel", "Soleil et lune", self.ciel_ui, self.ciel_maj), ("minuteurs", "Minuteurs", self.minuteurs_ui, None),
                ("sac", "Mon sac", self.sac_ui, None), ("fiche", "Ma fiche", self.fiche_ui, None), ("carnet", "Carnet", self.carnet_ui, None),
                ("energie", "Énergie, heure", self.energie_ui, self.energie_maj)):
            self.page(nom, titre, ui(), maj)
        depart = self.depart_ui()
        depart.set_property("margin", 30)
        self.stack.add_named(scroll(depart), "depart")
        bg(villes, lambda v: isinstance(v, list) and self.villes.extend(v))
        GLib.timeout_add(2500, self.tour)
        GLib.timeout_add_seconds(20, lambda: (self.boussole_maj(), self.ciel_maj(), True)[2])
        self.connect("destroy", lambda *_: self.sauve_carnet())
        self.connect("size-allocate", lambda _w, r: GLib.idle_add(self.sens, r.width < 1000))

    def sens(self, etroit):
        """Écran en portrait : les consignes passent sous le cadran."""
        o = Gtk.Orientation.VERTICAL if etroit else Gtk.Orientation.HORIZONTAL
        if self.b_corps.get_orientation() != o:
            self.b_corps.set_orientation(o)
        return False

    # --- marche / arrêt ---------------------------------------------------------------
    def depart_ui(self):
        self.d_msg = label("", "warn", wrap=True, x=.5)
        self.d_b = button("ACTIVER LE MODE ALERTE", self.active, "primary", "geant")
        self.d_b.set_halign(Gtk.Align.CENTER)
        b = box(True, 18, image("alerte", 90), label("Mode alerte", "h1", x=.5),
                label("Pour quand il n'y a plus de réseau. Le deck crée son propre Wi-Fi, sans box. Les appareils autour (10 à 30 mètres) peuvent s'y "
                      "connecter pour s'écrire, envoyer un SOS et lire les guides.", wrap=True, x=.5),
                label("Ce Wi-Fi ne donne pas Internet. Le deck quitte celui de ta box tant que le mode alerte est allumé.", "dim", wrap=True, x=.5),
                self.d_b, self.d_msg)
        for x in b.get_children():
            if isinstance(x, Gtk.Label):
                x.set_justify(Gtk.Justification.CENTER)
        b.set_valign(Gtk.Align.CENTER)
        return b

    def montre(self, actif):
        self.cote.set_visible(actif)
        if not actif:
            self.stack.set_visible_child_name("depart")

    def aller(self, nom):
        ch = self.stack.get_child_by_name(nom)
        if ch and hasattr(ch.get_child().get_child(), "_tab"):
            t = ch.get_child().get_child()._tab
            self.stack.set_visible_child_name(nom) if t.get_active() else t.set_active(True)

    def active(self, suite="etat"):
        if self.occupe:
            return
        self.occupe = True
        self.d_b.set_sensitive(False)
        self.d_msg.set_text("Démarrage… (jusqu'à 30 secondes)")

        def fini(r):
            self.occupe = False
            self.d_b.set_sensitive(True)
            ok, msg = r if isinstance(r, tuple) else (False, str(r))
            self.d_msg.set_text("" if ok else msg)
            if C.statut() is not None:
                self.rev = 0
                self.montre(True)
                self.aller(suite)
                self.etat_maj(msg)
        bg(C.demarre, fini)

    def quitte(self):
        if self.occupe:
            return
        self.occupe = True
        self.sauve_carnet()
        self.e_msg.set_text("Arrêt…")

        def fini(_):
            self.occupe = False
            self.e_msg.set_text("")
            self.x_sw.set_active(False)
            self.montre(False)
        bg(C.arrete, fini)

    # --- état ---------------------------------------------------------------------------
    def etat_ui(self):
        self.e_nom, self.e_mdp, self.e_app = label("", "code", select=True), label("", "code", select=True), label("…", "dim")
        self.e_msg, self.e_qr = label("", "warn", wrap=True), Qr()
        self.e_ouvert = Gtk.Switch(active=bool(self.c.get("ouvert")), valign=Gtk.Align.CENTER)
        self.e_ouvert.connect("state-set", self.ouvre)
        g = box(True, 8, label("Nom du Wi-Fi", "dim"), self.e_nom, label("Mot de passe", "dim"), self.e_mdp, self.e_app)
        carte = cls(box(False, 24, self.e_qr), "card")
        carte.pack_start(g, True, True, 0)
        o = box(True, 2, label("Ouvert à tous, sans mot de passe"),
                label("Pratique pour aider des inconnus. Mais n'importe qui autour peut alors lire les messages.", "dim", wrap=True))
        lo = box(False, 14, self.e_ouvert)
        lo.pack_start(o, True, True, 0)
        return box(True, 14, label("Mode alerte activé", "h1"), carte,
                   label("Scanne le code avec un téléphone ou une tablette, ou tape le nom et le mot de passe. Une page s'ouvre toute seule. "
                         "Sinon, tape http://10.43.0.1 dans un navigateur.", wrap=True), lo, self.e_msg,
                   box(False, 10, button("Relancer le Wi-Fi", self.relance), button("Quitter le mode alerte", self.quitte, "danger")))

    def etat_maj(self, msg=None):
        if C.statut() is None:
            return
        self.e_nom.set_text(C.ssid(self.c))
        self.e_mdp.set_text("aucun" if self.c.get("ouvert") else self.c["mdp"])
        self.e_qr.montre(C.qr_wifi(self.c))
        if msg is not None:
            self.e_msg.set_text(msg)
        self.compte()

    def compte(self):
        def fini(r):
            if isinstance(r, tuple):
                marche, n = r
                self.e_app.set_text("Le Wi-Fi est coupé. Touche « Relancer le Wi-Fi »." if not marche else
                                    "En attente d'un appareil" if not n else f"{n} appareil{'s' if n > 1 else ''} connecté{'s' if n > 1 else ''}")
        bg(lambda: (C.wifi_en_marche(), C.appareils()), fini)

    def relance(self):
        if self.occupe:
            return
        self.occupe = True
        self.e_msg.set_text("Démarrage du Wi-Fi…")

        def fini(r):
            self.occupe = False
            self.etat_maj(r[1] if isinstance(r, tuple) else str(r))
        bg(C.wifi_allume, fini)

    def ouvre(self, _s, on):
        if on != bool(self.c.get("ouvert")):
            self.c = C.note(ouvert=on)
            self.relance()
        return False

    # --- messages -------------------------------------------------------------------------
    def messages_ui(self):
        self.m_liste, self.m_msg = box(True, 10), label("", "warn", wrap=True)
        self.m_e = watch_entry(Gtk.Entry(placeholder_text="Écrire à tout le monde", max_length=500))
        self.m_e.connect("activate", lambda *_: self.ecrire())
        li = box(False, 10)
        li.pack_start(self.m_e, True, True, 0)
        li.pack_start(button("Envoyer", self.ecrire, "primary"), False, False, 0)
        self.m_vu = button("SOS vu, prévenir", lambda: self.poste("/vu", {"id": "tous"}), "primary")
        self.m_vu.set_no_show_all(True)
        self.m_vu.get_child().show()
        self.m_sur = button("Tout effacer", self.effacer, "danger")
        tete = box(False, 10, label("Messages", "h1"))
        tete.pack_end(self.m_sur, False, False, 0)
        tete.pack_end(self.m_vu, False, False, 0)
        return box(True, 14, tete, li, self.m_msg, self.m_liste)

    def poste(self, chemin, corps, fait=None):
        def fini(r):
            self.m_msg.set_text(str(r) if isinstance(r, Exception) else "")
            if not isinstance(r, Exception):
                if fait:
                    fait()
                self.lit()
        bg(lambda: C.api(chemin, corps), fini)

    def ecrire(self):
        t = self.m_e.get_text().strip()
        if t:
            self.poste("/message", {"nom": "Deck", "texte": t, "sos": False}, lambda: self.m_e.set_text(""))

    def effacer(self):
        """Deux appuis : le premier demande confirmation."""
        lab = self.m_sur.get_child()
        if lab.get_text() == "Tout effacer":
            lab.set_text("Sûr ? Touche encore")
            GLib.timeout_add_seconds(4, lambda: (lab.set_text("Tout effacer"), False)[1])
        else:
            lab.set_text("Tout effacer")
            self.poste("/efface", {})

    def lit(self):
        bg(lambda: C.api(f"/etat?rev={self.rev}"), self.recu)

    def recu(self, r):
        if not isinstance(r, dict) or "messages" not in r:
            return
        self.rev, self.messages = r["rev"], r["messages"]
        attente = [m for m in self.messages if m["sos"] and not m["vu"]]
        nouveaux = {m["id"] for m in attente} - (self.vus or set())
        self.vus = {m["id"] for m in attente}
        for ch in self.m_liste.get_children():
            ch.destroy()
        if not self.messages:
            self.m_liste.add(label("Pas encore de message. Ils restent sur la carte, même si le courant coupe.", "dim", wrap=True))
        for m in reversed(self.messages[-100:]):
            s = max(0, r["maintenant"] - m["quand"])
            q = "à l'instant" if s < 60 else f"il y a {s // 60} min" if s < 3600 else f"{dt.datetime.fromtimestamp(m['quand']):%d/%m à %H:%M}"
            haut = box(False, 10, label(("SOS · " if m["sos"] else "") + m["nom"], "accent" if m["sos"] else "h2"), label(q, "dim"))
            if m["sos"] and m["vu"]:
                haut.add(label("✓ vu", "ok"))
            t = label(m["texte"], wrap=True, select=True)
            t.set_line_wrap_mode(2)
            self.m_liste.add(cls(box(True, 4, haut, t), "card", *(["sos"] if m["sos"] else [])))
        self.m_liste.show_all()
        self.m_vu.set_visible(bool(attente))
        if nouveaux:
            self.aller("messages")
            self.alarme()

    def alarme(self):
        def son():
            sons.joue(sons.fichier("alarme", [(True, .25), (False, .12)] * 6, 1050))
        bg(son)

    def tour(self):
        actif = C.statut() is not None
        if not self.occupe and actif != self.cote.get_visible():
            self.montre(actif)
            if actif:
                self.aller("etat")
        if actif:
            self.lit()
            if self.stack.get_visible_child_name() == "etat":
                self.compte()
        return True

    # --- signaux --------------------------------------------------------------------------
    def signaux_ui(self):
        self.s_son = Gtk.CheckButton(label="Avec le son (casque ou enceinte)")
        self.s_e = watch_entry(Gtk.Entry(placeholder_text="Ton texte en morse", max_length=40))
        self.s_msg = label("", "warn")

        def envoi(texte, pro):
            suite = sons.morse(texte, prosigne=pro)
            if not suite:
                return self.s_msg.set_text("Écris des lettres ou des chiffres, sans accents.")
            self.s_msg.set_text("")
            suite += [(False, 2)]
            if self.s_son.get_active():
                return bg(lambda: sons.fichier("morse", suite), lambda f: Plein(suite, son=None if isinstance(f, Exception) else f))
            return Plein(suite)
        sos = button("SOS LUMINEUX", lambda: envoi("SOS", True), "primary", "geant")
        li = box(False, 10)
        li.pack_start(self.s_e, True, True, 0)
        li.pack_start(button("Envoyer", lambda: envoi(simple(self.s_e.get_text()), False)), False, False, 0)
        lampes = box(False, 10, button("Lampe blanche", lambda: Plein()), button("Lumière rouge", lambda: Plein(couleur=(.55, 0, 0))))
        return box(True, 14, label("Signaux", "h1"), label("L'écran clignote en entier. Touche-le pour arrêter.", "dim"), sos,
                   label("Attention : l'écran clignote. Évite de le fixer, surtout en cas d'épilepsie.", "warn", wrap=True), self.s_son,
                   label("Morse", "h2"), li, self.s_msg, label("Lampe", "h2"), lampes,
                   label("La lumière rouge garde tes yeux habitués au noir et use moins la batterie.", "dim", wrap=True))

    # --- guides ---------------------------------------------------------------------------
    def guides_ui(self):
        self.g = box(True, 10)
        self.guides_liste()
        return self.g

    def vide(self, b):
        for ch in b.get_children():
            ch.destroy()

    def guides_liste(self):
        self.vide(self.g)
        self.g.add(label("Guides", "h1"))
        self.g.add(label(guides.AVERTISSEMENT, "dim", wrap=True))
        fl = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=2, max_children_per_line=2, column_spacing=10, row_spacing=10)
        for g in guides.GUIDES["guides"]:
            b = button(g["titre"], lambda g=g: self.guide(g))
            b.get_child().set_line_wrap(True)
            b.set_size_request(-1, 58)
            fl.add(b)
        self.g.add(fl)
        self.g.show_all()

    def guide(self, g):
        self.vide(self.g)
        self.g.add(box(False, 0, button("‹ Tous les guides", self.guides_liste)))
        self.g.add(label(g["titre"], "h1", wrap=True))
        for p in g["parties"]:
            c = cls(box(True, 8, label(p["titre"], "h2", wrap=True)), "card")
            for x in p["lignes"]:
                li = box(False, 10, label("›", "accent", x=0))
                li.get_children()[0].set_yalign(0)
                li.pack_start(label(x, wrap=True), True, True, 0)
                c.add(li)
            self.g.add(c)
        self.g.show_all()
        self.stack.get_child_by_name("guides").get_vadjustment().set_value(0)

    # --- boussole -------------------------------------------------------------------------
    def choix_ville(self, cle, invite):
        """Champ de recherche ; range la ville choisie dans les réglages."""
        e, res = watch_entry(Gtk.Entry(placeholder_text=invite)), box(True, 6)
        v = self.c.get(cle)
        if v:
            e.set_text(v[0])

        def tape(_w):
            self.vide(res)
            if (self.c.get(cle) or [None])[0] != e.get_text():
                for n, p, la, lo, _k in cherche(self.villes, e.get_text()):
                    res.add(button(f"{n}  ({p})", lambda x=(n, la, lo): prend(x)))
            res.show_all()

        def prend(x):
            self.c = C.note(**{cle: list(x)})
            e.set_text(x[0])
            self.vide(res)
            kbd("hide")
            self.boussole_maj()
            self.ciel_maj()
        e.connect("changed", tape)
        return box(True, 6, e, res)

    def boussole_ui(self):
        self.b_cap = None
        self.b_astre, self.b_info, self.b_vers = None, label("", wrap=True), label("", "ok", wrap=True)
        self.b_aide, self.b_h = label("", wrap=True), label("", "warn", wrap=True)
        self.b_dessin = Dessin(self.cadran, 400, 400)
        rech = box(True, 8, label("Ta ville, ou la plus proche", "dim"), self.choix_ville("ville", "Tape le début du nom"),
                   label("Où veux-tu aller ? (facultatif)", "dim"), self.choix_ville("but", "Une autre ville"), self.b_h,
                   box(False, 0, button("Régler l'heure", lambda: self.aller("energie"))))
        gauche = box(True, 10, self.b_dessin)
        corps = self.b_corps = box(False, 24, gauche)
        corps.pack_start(box(True, 12, self.b_aide, self.b_info, self.b_vers, rech), True, True, 0)
        return box(True, 12, label("Boussole sans capteur", "h1"), corps)

    def ici(self):
        v = self.c.get("ville")
        return (v[1], v[2]) if isinstance(v, list) and len(v) == 3 else None

    def boussole_maj(self):
        p = self.ici()
        self.b_astre = None
        self.b_h.set_text("")
        self.b_vers.set_text("")
        if not p:
            self.b_info.set_text("")
            self.b_aide.set_text("Choisis ta ville : le deck calcule alors où est le soleil, et donc le nord.")
            return self.b_dessin.queue_draw()
        t = dt.datetime.now(dt.timezone.utc)
        s, lu = astro.soleil(t, *p), astro.lune(t, *p)
        if s[1] > 3:
            self.b_astre = ("soleil", *s)
            self.b_aide.set_text("1. Pose le deck à plat.\n2. Tiens un crayon debout au centre du cadran.\n3. Tourne le deck jusqu'à ce que l'ombre tombe sur la ligne "
                                 "pointillée, en bas.\nLe N montre le nord. Ne regarde jamais le soleil en face.")
        elif lu[1] > 8 and astro.phase(t)[1] > 15:
            self.b_astre = ("lune", *lu)
            self.b_aide.set_text("Le soleil est couché, mais la lune est là.\nPose le deck à plat et tourne-le pour que le haut du cadran pointe vers la lune.\nLe N montre le nord.")
        elif p[0] > 10:
            self.b_aide.set_text("Pas de soleil ni de lune : utilise les étoiles. Le dessin montre le ciel du nord maintenant.\nPrends les deux étoiles du bout de la Grande Ourse "
                                 "et continue 5 fois leur écart : tu tombes sur l'étoile polaire. Le nord est juste en dessous.")
        else:
            self.b_aide.set_text("Pas de soleil ni de lune assez hauts. Réessaie plus tard.")
        if self.b_astre:
            n, az, h = self.b_astre
            self.b_info.set_text(f"{'Soleil' if n == 'soleil' else 'Lune'} : {az:.0f}° ({astro.nom_cap(az)}), hauteur {h:.0f}°"
                                 + ("\nIl est très haut : l'ombre est courte, le résultat est moins précis." if h > 65 else ""))
        else:
            self.b_info.set_text("")
        but = self.c.get("but")
        if isinstance(but, list) and len(but) == 3:
            km, cap = astro.trajet(p, but[1:])
            self.b_cap = cap if km > 1 else None
            if km > 1:
                self.b_vers.set_text(f"{but[0]} : {km:.0f} km à vol d'oiseau, cap {cap:.0f}° ({astro.nom_cap(cap)})")
        else:
            self.b_cap = None

        def heure(r):
            if r is False:
                self.b_h.set_text(f"Vérifie l'heure : le deck dit {dt.datetime.now():%H:%M}. Une heure d'écart fausse le nord de 15° ou plus.")
        bg(C.heure_sure, heure)
        return self.b_dessin.queue_draw()

    def cadran(self, cr, w, h):
        cx, cy, r = w / 2, h / 2, min(w, h) / 2 - 8
        cr.set_source_rgb(*rgb(PANEL))
        cr.arc(cx, cy, r, 0, 2 * math.pi)
        cr.fill_preserve()
        cr.set_source_rgb(*rgb(LINE))
        cr.set_line_width(2)
        cr.stroke()
        if not self.b_astre:
            if not self.ici():
                return ecrit(cr, cx, cy, "Choisis ta ville", 20, DIM)
            return self.etoiles(cr, cx, cy, r) if self.ici() and self.ici()[0] > 10 else None
        nom, az, _h = self.b_astre

        def pt(angle, d):
            a = math.radians(angle - az)            # le haut du cadran est la direction du soleil
            return cx + d * math.sin(a), cy - d * math.cos(a)
        for g in range(0, 360, 10):
            cr.set_source_rgb(*rgb(TEXT if g % 90 == 0 else DIM))
            cr.set_line_width(3 if g % 90 == 0 else 1.5)
            cr.move_to(*pt(g, r - 4))
            cr.line_to(*pt(g, r - (18 if g % 30 == 0 else 11)))
            cr.stroke()
        for g, c in ((90, "E"), (180, "S"), (270, "O")):
            ecrit(cr, *pt(g, r - 62), c, 24, TEXT)
        cr.set_source_rgb(*rgb(PINK))
        cr.move_to(*pt(0, r - 24))
        cr.line_to(*pt(8, r * .42))
        cr.line_to(*pt(-8, r * .42))
        cr.close_path()
        cr.fill()
        ecrit(cr, *pt(0, r * .28), "N", 30, PINK)
        if self.b_cap is not None:
            cr.set_source_rgb(*rgb(GREEN))
            cr.set_line_width(4)
            cr.move_to(*pt(self.b_cap, r * .2))
            cr.line_to(*pt(self.b_cap, r - 24))
            cr.stroke()
            cr.arc(*pt(self.b_cap, r - 24), 7, 0, 2 * math.pi)
            cr.fill()
        # en haut : le soleil ou la lune ; en bas : la ligne où l'ombre doit tomber
        cr.set_source_rgb(*rgb(YELLOW if nom == "soleil" else TEXT))
        cr.arc(cx, cy - r + 36, 13, 0, 2 * math.pi)
        cr.fill()
        if nom == "soleil":
            cr.set_line_width(3)
            cr.set_dash([8, 7])
            cr.move_to(cx, cy + 8)
            cr.line_to(cx, cy + r - 20)
            cr.stroke()
            cr.set_dash([])
        cr.set_source_rgb(*rgb(TEXT))
        cr.arc(cx, cy, 6, 0, 2 * math.pi)
        return cr.fill()

    def etoiles(self, cr, cx, cy, r):
        """Le ciel quand on regarde vers le nord, maintenant. La polaire est au centre."""
        d = (dt.datetime.now(dt.timezone.utc) - dt.datetime(2000, 1, 1, 12, tzinfo=dt.timezone.utc)).total_seconds() / 86400
        sid = 280.46061837 + 360.98564736629 * d + self.ici()[1]

        def pt(n):
            ra, dec = NORD[n]
            a, k = math.radians(sid - ra), (90 - dec) / 46 * r
            return cx - math.sin(a) * k, cy - math.cos(a) * k
        cr.set_line_width(1.5)
        cr.set_source_rgb(*rgb(DIM))
        for tr in TRAITS:
            for i, n in enumerate(tr.split()):
                (cr.line_to if i else cr.move_to)(*pt(n))
            cr.stroke()
        cr.set_source_rgb(*rgb(YELLOW))
        cr.set_dash([6, 6])
        cr.move_to(*pt("Merak"))
        cr.line_to(cx, cy)
        cr.stroke()
        cr.set_dash([])
        cr.set_source_rgb(*rgb(TEXT))
        for n in NORD:
            cr.arc(*pt(n), 4, 0, 2 * math.pi)
            cr.fill()
        cr.set_source_rgb(*rgb(PINK))
        cr.arc(cx, cy, 7, 0, 2 * math.pi)
        cr.fill()
        ecrit(cr, cx, cy + 22, "Polaire", 14, PINK)
        for nom, a, b in (("Grande Ourse", "Megrez", "Phecda"), ("Cassiopée", "Navi", "Ruchbah")):
            (x, y), (u, v) = pt(a), pt(b)
            k = .62
            ecrit(cr, cx + ((x + u) / 2 - cx) * k, cy + ((y + v) / 2 - cy) * k, nom, 13, DIM, False)
        ecrit(cr, cx, cy + r - 14, "horizon nord ↓", 13, DIM, False)

    # --- soleil et lune ---------------------------------------------------------------------
    def ciel_ui(self):
        self.c_txt, self.c_sous = label("", wrap=True), label("", "dim", wrap=True)
        return box(True, 14, label("Soleil et lune", "h1"), cls(box(True, 8, self.c_txt), "card"), self.c_sous)

    def ciel_maj(self):
        p = self.ici()
        if not p:
            self.c_sous.set_text("Choisis d'abord ta ville dans l'onglet Boussole.")
            return
        now = dt.datetime.now().astimezone()

        def calc():
            tz = now.tzinfo
            return (astro.lever_coucher(now.date(), *p, tz), astro.lever_coucher(now.date(), *p, tz, -6), astro.lever_coucher(now.date(), *p, tz, .125, astro.lune),
                    astro.phase(now), astro.soleil(now, *p))

        def fini(r):
            if isinstance(r, Exception):
                return
            (l1, c1), (l2, c2), (l3, c3), (nom, pc, _a), s = r

            def h(x):
                return f"{x:%H:%M}" if x else "—"
            reste = ""
            if c1 and now < c1 and (not l1 or now > l1):
                m = int((c1 - now).total_seconds() // 60)
                reste = f"\nIl reste {m // 60} h {m % 60:02d} de soleil aujourd'hui."
            elif l1 and now < l1:
                m = int((l1 - now).total_seconds() // 60)
                reste = f"\nLe soleil se lève dans {m // 60} h {m % 60:02d}."
            self.c_txt.set_text(f"Il commence à faire jour   {h(l2)}\nLever du soleil            {h(l1)}\nCoucher du soleil          {h(c1)}\n"
                                f"Il fait nuit               {h(c2)}\n\n{nom}, éclairée à {pc} %\nLever de la lune           {h(l3)}\nCoucher de la lune         {h(c3)}{reste}")
            self.c_sous.set_text(f"Calculé pour {self.c['ville'][0]}, à l'heure du deck ({now:%H:%M}). En montagne, le soleil disparaît plus tôt.")
        bg(calc, fini)

    # --- minuteurs --------------------------------------------------------------------------
    def minuteurs_ui(self):
        self.r_voyant = cls(Gtk.EventBox(), "repos")
        self.r_txt = label("110 par minute", "temps", x=.5)
        self.r_voyant.add(self.r_txt)
        self.r_voyant.set_size_request(-1, 110)
        self.r_b = button("Démarrer le rythme du massage cardiaque", self.cadence, "primary")
        fl = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=2, max_children_per_line=4, column_spacing=10, row_spacing=10)
        for nom, s in (("Eau qui bout : 1 min", 60), ("Masseur suivant : 2 min", 120), ("Brûlure : 20 min", 1200), ("Javel : 30 min", 1800)):
            fl.add(button(nom, lambda n=nom, s=s: self.minuteur(n.split(" :")[0], s)))
        fl2 = box(False, 10, label("Autre", "dim"), *(button(f"{m} min", lambda m=m: self.minuteur(f"{m} minutes", m * 60)) for m in (5, 10, 15, 60)),
                  button("Chronomètre", lambda: self.minuteur("Chrono", 0)))
        self.r_liste = box(True, 10)
        return box(True, 14, label("Minuteurs", "h1"), self.r_voyant, self.r_b, label("Minuteurs", "h2"), fl, fl2, self.r_liste)

    def cadence(self):
        lab = self.r_b.get_child()
        if self.rythme:
            GLib.source_remove(self.rythme)
            self.rythme = 0
            spawn(["cyber-screen", "idle", *(["1"] if C.eco_active() else [])])
            self.r_txt.set_text("110 par minute")
            return lab.set_text("Démarrer le rythme du massage cardiaque")
        lab.set_text("Arrêter")
        spawn(["cyber-screen", "veille-non"])
        debut, n = time.monotonic(), [0]

        def bat():
            k = int((time.monotonic() - debut) / (30 / 110))           # deux temps par appui : appuie, relâche
            if k != n[0]:
                n[0] = k
                c = self.r_voyant.get_style_context()
                c.remove_class("repos" if k % 2 else "battement")
                c.add_class("battement" if k % 2 else "repos")
                if k % 2:
                    self.r_txt.set_text(str(k // 2 % 30 + 1))
            return True
        self.rythme = GLib.timeout_add(20, bat)
        return None

    def minuteur(self, nom, duree):
        t0, temps = time.monotonic(), label("", "temps")
        li = cls(box(False, 16, temps, label(nom)), "card")
        etat = {"fini": False}

        def tic():
            if etat["fini"]:
                return False
            s = time.monotonic() - t0
            x = int(s) if not duree else max(0, math.ceil(duree - s))
            temps.set_text(f"{x // 3600}:{x // 60 % 60:02d}:{x % 60:02d}" if x >= 3600 else f"{x // 60:02d}:{x % 60:02d}")
            if duree and s >= duree:
                temps.set_text("FINI")
                cls(temps, "ok")
                spawn(["wlopm", "--on", "*"])
                self.alarme()
                return False
            return True

        def ote():
            etat["fini"] = True
            li.destroy()
        li.pack_end(button("✕", ote), False, False, 0)
        self.r_liste.pack_start(li, False, False, 0)
        li.show_all()
        tic()
        GLib.timeout_add(250, tic)

    # --- sac, fiche, carnet -------------------------------------------------------------------
    def sac_ui(self):
        fait = set(self.c.get("sac") or [])
        cpt = label("", "ok")
        g = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, min_children_per_line=1, max_children_per_line=2, column_spacing=16, row_spacing=4)

        def maj():
            cpt.set_text(f"{len(fait & set(guides.SAC))} sur {len(guides.SAC)}")

        def coche(b, x):
            (fait.add if b.get_active() else fait.discard)(x)
            self.c = C.note(sac=sorted(fait))
            maj()
        for x in guides.SAC:
            b = Gtk.CheckButton(label=x, active=x in fait)
            b.set_can_focus(False)
            b.connect("toggled", coche, x)
            g.add(b)
        maj()
        return box(True, 14, box(False, 16, label("Mon sac", "h1"), cpt), label("De quoi tenir 3 jours. Prépare-le à l'avance, avec ce que tu as déjà.", "dim", wrap=True), g)

    def fiche_ui(self):
        champs = (("nom", "Nom et prénom"), ("naissance", "Date de naissance"), ("sang", "Groupe sanguin"), ("allergies", "Allergies"),
                  ("maladies", "Maladies, opérations"), ("medicaments", "Médicaments"), ("contact", "Qui prévenir (nom et téléphone)"))
        f, entrees, msg = self.c.get("fiche") or {}, {}, label("", "ok")
        g = Gtk.Grid(row_spacing=10, column_spacing=14)
        for i, (k, t) in enumerate(champs):
            e = entrees[k] = watch_entry(Gtk.Entry(text=str(f.get(k, "")), hexpand=True, max_length=200))
            g.attach(label(t, "dim"), 0, i, 1, 1)
            g.attach(e, 1, i, 1, 1)

        def garde():
            self.c = C.note(fiche={k: e.get_text().strip() for k, e in entrees.items() if e.get_text().strip()})
            msg.set_text("Enregistré.")
            kbd("hide")
        return box(True, 14, label("Ma fiche pour les secours", "h1"),
                   label("Elle reste sur ce deck et n'est jamais envoyée sur le Wi-Fi. Mais toute personne qui a le deck allumé en main peut la lire.", "dim", wrap=True),
                   g, box(False, 14, button("Enregistrer", garde, "primary"), msg))

    def carnet_ui(self):
        self.n_f = C.CONF.with_name("alerte-carnet.txt")
        try:
            t = self.n_f.read_text()
        except (OSError, ValueError):
            t = ""
        self.n_v = Gtk.TextView(wrap_mode=Gtk.WrapMode.WORD_CHAR, left_margin=14, right_margin=14, top_margin=12, bottom_margin=12)
        self.n_v.set_size_request(-1, 380)
        self.n_v.get_buffer().set_text(t)
        watch_entry(self.n_v)
        self.n_t = 0

        def change(_b):
            if self.n_t:
                GLib.source_remove(self.n_t)
            self.n_t = GLib.timeout_add(1500, self.sauve_carnet)
        self.n_v.get_buffer().connect("changed", change)

        def heure():
            b = self.n_v.get_buffer()
            deb = "" if b.get_end_iter().starts_line() else "\n"
            b.insert(b.get_end_iter(), f"{deb}{dt.datetime.now():%d/%m %H:%M}  ")
            b.place_cursor(b.get_end_iter())
            self.n_v.grab_focus()
            kbd("show")
        return box(True, 14, label("Carnet", "h1"), label("Heures, lieux, blessés, décisions. S'enregistre tout seul.", "dim"),
                   box(False, 0, button("Ajouter l'heure", heure, "primary")), self.n_v)

    def sauve_carnet(self):
        if not self.n_t:
            return False
        self.n_t = 0
        b = self.n_v.get_buffer()
        try:
            self.n_f.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.n_f.with_suffix(".tmp")
            tmp.write_text(b.get_text(b.get_start_iter(), b.get_end_iter(), True))
            tmp.chmod(0o600)
            tmp.replace(self.n_f)
        except OSError as e:
            print("carnet:", e, flush=True)
        return False

    # --- énergie et heure ---------------------------------------------------------------------
    def energie_ui(self):
        self.x_sw = Gtk.Switch(active=C.eco_active(), valign=Gtk.Align.CENTER)
        self.x_sw.connect("state-set", lambda _s, on: (on != C.eco_active() and bg(lambda: C.eco(on)), False)[1])
        ligne = box(False, 14, self.x_sw)
        ligne.pack_start(label("Économie : écran sombre, processeur au minimum, veille après 1 minute", wrap=True), True, True, 0)
        res = label("", "ok", wrap=True)
        mah = Gtk.SpinButton.new_with_range(1000, 100000, 1000)
        mah.set_value(10000)
        mah.set_can_focus(False)           # + et − suffisent : pas de clavier par-dessus
        mah.set_halign(Gtk.Align.START)

        def calc(*_):
            v = mah.get_value()
            res.set_text(f"Pleine : environ {C.autonomie(v, False):.0f} h en normal, {C.autonomie(v, True):.0f} h en économie.")
        mah.connect("value-changed", calc)
        calc()
        self.x_h = [Gtk.SpinButton.new_with_range(a, b, 1) for a, b in ((1, 31), (1, 12), (2026, 2099), (0, 23), (0, 59))]
        self.x_m = label("", "dim", wrap=True)
        rang = box(False, 8)
        for s, t in zip(self.x_h, ("Jour", "Mois", "Année", "Heure", "Minute")):
            s.set_orientation(Gtk.Orientation.VERTICAL)
            s.set_wrap(True)
            s.set_can_focus(False)
            s.set_width_chars(4)
            s.set_alignment(.5)
            rang.add(box(True, 4, label(t, "dim", x=.5), s))
        return box(True, 14, label("Énergie", "h1"), ligne, label("Combien de temps avec ta batterie externe ? (mAh, écrit dessus)", "dim"), mah, res,
                   label("C'est une estimation, pas une mesure. Avec l'écran éteint, ça dure plus longtemps.", "dim", wrap=True),
                   label("Heure", "h1"), label("Sans Internet, le Raspberry Pi peut se tromper d'heure après une coupure. La boussole en a besoin.", "dim", wrap=True),
                   rang, box(False, 14, button("Mettre à cette heure", self.met_heure, "primary"), self.x_m))

    def energie_maj(self):
        n = dt.datetime.now()
        for s, v in zip(self.x_h, (n.day, n.month, n.year, n.hour, n.minute)):
            s.set_value(v)
        self.x_m.set_text("")

        def fini(r):
            self.x_m.set_text("L'heure vient d'Internet : elle est bonne." if r is True else "Heure pas vérifiée : compare avec une montre.")
        bg(C.heure_sure, fini)

    def met_heure(self):
        j, mo, a, h, mi = (int(s.get_value()) for s in self.x_h)
        try:
            t = dt.datetime(a, mo, j, h, mi)
        except ValueError:
            return self.x_m.set_text("Cette date n'existe pas.")

        def fini(r):
            self.x_m.set_text("C'est fait." if r == (True, "") else str(r[1] if isinstance(r, tuple) else r))
            self.boussole_maj()
            self.ciel_maj()
        return bg(lambda: C.lance("sudo", "-n", "cyber-admin", "heure", f"{t:%Y-%m-%d %H:%M}"), fini)

    def open(self, name=None):
        self.show_all()
        actif = C.statut() is not None
        self.montre(actif)
        if actif:
            self.aller(name or "etat")
        self.set_focus(None)
        Gtk.main()


if __name__ == "__main__":
    Alerte().open(sys.argv[1] if len(sys.argv) > 1 else None)
