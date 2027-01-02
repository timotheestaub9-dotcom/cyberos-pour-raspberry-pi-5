#!/usr/bin/python3
"""Téléphone : clavier d'appel, journal, contacts, réglage de la ligne. Reste en veille pour sonner."""
import datetime as dt
import fcntl
import json
import os
import re
import socket
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
RUN = os.environ.get("XDG_RUNTIME_DIR", "/tmp")
SOCK = os.path.join(RUN, "cyber-phone.sock")
_verrou = open(os.path.join(RUN, "cyber-phone.lock"), "w")      # un seul téléphone à la fois
LIGNE = os.path.expanduser("~/.config/cyberos/telephone/ligne.json")
VEILLE = "--veille" in sys.argv


def premier(attendre):
    try:
        fcntl.flock(_verrou, fcntl.LOCK_EX | (0 if attendre else fcntl.LOCK_NB))
        return True
    except OSError:
        return False


def envoyer(msg):
    for _ in range(20):
        try:
            with socket.socket(socket.AF_UNIX) as s:
                s.connect(SOCK)
                s.sendall(msg.encode())
                return
        except OSError:
            time.sleep(.2)


def demande():
    a = [x for x in sys.argv[1:] if not x.startswith("--")]
    return "numero " + a[0] if a else "montrer"


if __name__ == "__main__":
    if VEILLE:                                   # sans ligne réglée on ne charge rien du tout
        while True:
            while not os.path.exists(LIGNE):
                time.sleep(5)
            premier(True)
            if os.path.exists(LIGNE):
                break
            fcntl.flock(_verrou, fcntl.LOCK_UN)
    elif not premier(False):
        envoyer(demande())
        sys.exit()

from common import *  # noqa: E402,F403
import sip  # noqa: E402
import gi  # noqa: E402

gi.require_version("GtkLayerShell", "0.1")
from gi.repository import GtkLayerShell as LS  # noqa: E402

TOUCHES = (("1", ""), ("2", "ABC"), ("3", "DEF"), ("4", "GHI"), ("5", "JKL"), ("6", "MNO"), ("7", "PQRS"), ("8", "TUV"),
           ("9", "WXYZ"), ("*", ""), ("0", "+"), ("#", ""))

STYLE = f"""
.num {{ font-family: "Orbitron"; font-weight: 600; font-size: 30px; color: {CYAN}; }}
.touche {{ background: rgba(8,14,26,0.82); border-radius: 12px; padding: 2px; }}
.touche label.t {{ font-family: "Orbitron"; font-weight: 700; font-size: 26px; }}
.touche label.l {{ color: {DIM}; font-size: 11px; }}
button.vert {{ background: {GREEN}; border-color: {GREEN}; color: {BG}; font-weight: bold; border-radius: 12px; }}
button.vert:disabled {{ background: {PANEL}; border-color: {LINE}; color: #3d5666; }}
button.rouge {{ background: {PINK}; border-color: {PINK}; color: {BG}; font-weight: bold; border-radius: 12px; }}
.appel {{ background: {PANEL}; border: 1px solid {CYAN}; border-radius: 14px; padding: 28px; }}
"""

AIDES = {
    "box": "Pour les box qui acceptent un téléphone par le réseau (FRITZ!Box, Internet-Box de Swisscom…).\n\n"
           "FRITZ!Box : ouvre http://fritz.box, puis Téléphonie, Appareils téléphoniques, Configurer un nouvel appareil, Téléphone, "
           "LAN/WLAN (téléphone IP). Recopie ici l'identifiant et le mot de passe.\n\n"
           "Swisscom : ouvre http://internetbox, partie Téléphonie, ajoute un appareil IP, puis recopie ici tout ce qui s'affiche.",
    "boitier": "Pour toutes les autres box (Livebox, Freebox, SFR, Bbox…) : il faut un petit boîtier avec une prise LINE (FXO), "
               "par exemple le Grandstream HT813.\n\n"
               "Câbles : prise téléphone de la box vers la prise LINE du boîtier, et le réseau du boîtier vers la box.\n\n"
               "Dans la page web du boîtier :\n"
               "•  Basic Settings, Unconditional Call Forward to VOIP : User ID « {moi} », SIP Server « {ip} », Port « 5060 »\n"
               "•  FXO Port : Primary SIP Server « {ip} », SIP Registration « No », Outgoing Call without Registration « Yes »\n"
               "•  FXO Port : Number of Rings « 1 », PSTN Ring Thru FXS « No », Wait for Dial Tone « No », Stage Method « 1 »\n\n"
               "Demande à ta box de toujours donner la même adresse au deck ({ip}), sinon les appels reçus ne le trouveront plus.",
    "voip": "Une ligne achetée chez un opérateur par Internet (OVH, sipgate…). Recopie les codes SIP qu'il te donne. "
            "Ce n'est pas le numéro de ta box.",
}


def quand(t):
    d, n = dt.datetime.fromtimestamp(t), dt.datetime.now()
    j = (n.date() - d.date()).days
    return f"{d:%H:%M}" if j == 0 else f"hier {d:%H:%M}" if j == 1 else f"{d:%d/%m %H:%M}"


def duree(s):
    return f"{s // 3600}:{s % 3600 // 60:02d}:{s % 60:02d}" if s >= 3600 else f"{s // 60}:{s % 60:02d}"


class Phone(AppWindow):
    def __init__(self):
        super().__init__("cyber-phone", "TÉLÉPHONE")
        p = Gtk.CssProvider()
        p.load_from_data(STYLE.encode())
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), p, Gtk.STYLE_PROVIDER_PRIORITY_USER + 1)
        self.num, self.muet, self.volet, self.occupe = "", False, None, False
        self.page("appel", "Appeler", self.appel_ui())
        self.page("journal", "Journal", self.journal_ui(), self.journal_load)
        self.page("contacts", "Contacts", self.contacts_ui(), self.contacts_load)
        self.page("ligne", "Ma ligne", self.ligne_ui(), self.ligne_load)
        for ch in self.stack.get_children():
            ch.show_all()
        self.connect("delete-event", self.fermer)
        self.connect("key-press-event", self.clavier)
        self.ligne = None
        self.ligne = sip.Ligne(self.change)
        self.change("ligne")
        GLib.timeout_add(500, self.tic)

    # --- fenêtre ------------------------------------------------------------------------
    def montrer(self, page=None):
        if self.get_visible():
            self.hide()                          # Wayland : une fenêtre rouverte passe devant les autres
        self.show_all()
        self.set_focus(None)
        self.aller(page or ("appel" if self.ligne.c else "ligne"))
        self.audio()

    def aller(self, page):
        self.stack.get_child_by_name(page).get_child().get_child()._tab.set_active(True)

    def fermer(self, *_):
        kbd("hide")
        if self.ligne.appel:
            self.ligne.raccrocher()
        if self.ligne.c:
            self.hide()                          # reste là pour sonner
            return True
        Gtk.main_quit()
        return False

    def recevoir(self, msg):
        ordre, _, arg = msg.partition(" ")
        if ordre == "numero":
            if not self.ligne.appel:             # jamais d'appel automatique : il faut toucher « Appeler »
                self.num = sip.numero(arg)
            self.montrer()
            self.maj()
        elif ordre == "montrer":
            self.montrer()
        # le reste vient de « cyber-mains » (Claude) et attend une réponse
        elif ordre == "etat":
            a = self.ligne.appel
            return json.dumps({"ligne": self.ligne.etat, "message": self.ligne.msg, "attente": bool(self.volet), "info": self.info, "appel": a and {
                "sens": a["sens"], "numero": a["num"], "nom": self.nom(a["num"], a["nom"]), "etat": a["etat"],
                "secondes": int(time.monotonic() - a["debut"]) if a["debut"] else 0}}, ensure_ascii=False)
        elif ordre == "claude":
            return self.claude(arg)
        elif ordre == "raccrocher" and self.ligne.appel:
            self.fermer_volet()
            self.ligne.raccrocher()
            return "ok"
        elif ordre == "touches" and self.occupe:
            for c in re.sub(r"[^0-9*#]", "", arg):
                self.touche(c)
            return "ok"
        return ""

    def claude(self, num):
        """Claude demande un appel : il s'affiche, et le doigt décide. Sans doigt (réglage) : 5 s pour annuler."""
        n = sip.numero(num)
        if self.ligne.etat != "ok" or self.ligne.appel or self.volet or not n:
            return self.ligne.msg or "Aucune ligne réglée." if self.ligne.etat != "ok" else "Numéro illisible." if not n else "Un appel est déjà en cours ou affiché."
        seul = load_settings()["claude_appelle"] and sip.ordinaire(n)
        reste = [5 if seul else 60]
        nom, temps = self.nom(n), label("", "dim", x=0.5)

        def oui():
            self.fermer_volet()
            self.montrer("appel")
            self.appeler(n)
        self._volet(label("Claude veut appeler", "dim", x=0.5), label(nom or sip.joli(n), "num", x=0.5), label(sip.joli(n) if nom else "", "dim", x=0.5), temps,
                    self._boutons(button("Annuler", self.fermer_volet, "rouge"), button("Appeler", oui, "vert", icon="appel")))
        v = self.volet

        def tic():
            if self.volet is not v:
                return False
            temps.set_text(f"Appel dans {reste[0]} s" if seul else "")
            if reste[0] <= 0:
                oui() if seul else self.fermer_volet()
                return False
            reste[0] -= 1
            return True
        if tic():
            GLib.timeout_add_seconds(1, tic)
        return "seul" if seul else "doigt"

    # --- page d'appel -------------------------------------------------------------------
    def appel_ui(self):
        self.a_num = label("", "num", x=0.5)
        self.a_num.set_ellipsize(1)
        self.a_nom = label("", "dim", x=0.5)
        g = Gtk.Grid(row_spacing=10, column_spacing=10, row_homogeneous=True, column_homogeneous=True)
        for i, (t, l) in enumerate(TOUCHES):
            b = Gtk.Button()
            b.set_can_focus(False)
            inner = box(True, 0, label(t, "t", x=0.5), label(l, "l", x=0.5))
            inner.set_valign(Gtk.Align.CENTER)
            b.add(inner)
            b.set_size_request(120, 78)
            b.connect("clicked", lambda _b, t=t: self.touche(t))
            if t == "0":
                self._appui_long(b)
            g.attach(cls(b, "touche"), i % 3, i // 3, 1, 1)
        self.b_app = button("Appeler", self.appeler, "vert", icon="appel")
        self.b_fin = button("Raccrocher", lambda: self.ligne.raccrocher(), "rouge", icon="appel")
        self.b_eff = button("⌫", self.effacer)
        for b in (self.b_app, self.b_fin):
            b.set_size_request(-1, 66)
        bas = box(False, 10)
        bas.pack_start(self.b_app, True, True, 0)
        bas.pack_start(self.b_fin, True, True, 0)
        bas.pack_start(self.b_eff, False, False, 0)
        gauche = box(True, 12, box(True, 2, self.a_num, self.a_nom), g, bas)
        self.a_num.set_size_request(380, 42)
        self.a_etat = label("", "h2", wrap=True)
        self.a_temps = label("", "num")
        self.b_mic = button("Couper mon micro", self.micro)
        self.a_son = label("", "warn", wrap=True)
        self.a_ligne = label("", "dim", wrap=True)
        self.b_regler = button("Régler ma ligne", lambda: self.aller("ligne"), "primary")
        for w in (self.a_etat, self.a_son, self.a_ligne):
            w.set_max_width_chars(36)
        droite = cls(box(True, 14, self.a_ligne, self.b_regler, self.a_etat, self.a_temps, self.b_mic, self.a_son), "card")
        droite.set_valign(Gtk.Align.START)
        r = box(False, 28)
        r.pack_start(gauche, False, False, 0)
        r.pack_start(droite, True, True, 0)
        for w in (self.b_fin, self.b_mic, self.b_regler, self.a_etat, self.a_temps, self.a_son):
            w.set_no_show_all(True)
            for c in (w.get_children() if isinstance(w, Gtk.Button) else ()):
                c.show_all()
        return r

    def _appui_long(self, b):
        """Appui long sur 0 : + (numéro international)."""
        geste = self._geste = Gtk.GestureLongPress.new(b)

        def plus(*_):
            if not self.ligne.appel and not self.num:
                self.num = "+"
                self.long = True
                self.maj()
        geste.set_propagation_phase(Gtk.PropagationPhase.CAPTURE)
        geste.connect("pressed", plus)

    def touche(self, t):
        if getattr(self, "long", False):
            self.long = False
            return
        if self.ligne.appel:
            if self.ligne.appel["etat"] == "parle":
                self.ligne.touche(t)
                self.a_nom.set_text((self.a_nom.get_text() + t)[-24:])
        elif len(self.num) < 32:
            self.num += t
            self.maj()

    def effacer(self):
        self.num = self.num[:-1]
        self.maj()

    def clavier(self, _w, e):
        if isinstance(self.get_focus(), Gtk.Entry) or self.stack.get_visible_child_name() != "appel":
            return False
        c, k = chr(Gdk.keyval_to_unicode(e.keyval) or 0), Gdk.keyval_name(e.keyval)
        if c in "0123456789*#" and c != "\0":
            self.touche(c)
        elif c == "+" and not self.num:
            self.num = "+"
            self.maj()
        elif k == "BackSpace":
            self.effacer()
        elif k in ("Return", "KP_Enter"):
            self.appeler()
        else:
            return False
        return True

    def nom(self, num, nom=""):
        return next((c["nom"] for c in sip.lire("contacts-perso", []) if sip.meme(c["num"], num)), nom)

    def appeler(self, num=None):
        if num:
            self.num = num
            self.aller("appel")
        if self.ligne.appel or not self.num:
            return
        if not self.ligne.c:
            return self.aller("ligne")
        self.info = ""
        self.ligne.appeler(self.num)
        self.maj()

    def micro(self):
        self.muet = not self.muet
        self.ligne.micro()
        self.maj()

    info, n = "", 0

    def maj(self):
        """Remet la page d'appel en accord avec l'état de la ligne."""
        a, c = self.ligne.appel, self.ligne.c
        n = a["num"] if a else self.num
        self.a_num.set_text(sip.joli(n) or ("Numéro masqué" if a else ""))
        if not a or a["etat"] != "parle" or not self.occupe:
            self.a_nom.set_text(self.nom(n, a["nom"] if a else "") if n else "")
        self.occupe = bool(a and a["etat"] == "parle")
        self.b_app.set_visible(not a)
        self.b_app.set_sensitive(bool(self.num) and self.ligne.etat == "ok")
        self.b_eff.set_visible(not a)
        self.b_fin.set_visible(bool(a))
        self.b_mic.set_visible(self.occupe)
        self.b_mic.get_child().set_text("Rallumer mon micro" if self.muet else "Couper mon micro")
        self.a_temps.set_visible(self.occupe)
        etats = {"appel": "Appel en cours…", "sonne": "Ça sonne…" if a and a["sens"] == "sortant" else "Appel entrant",
                 "decroche": "Connexion…", "parle": "En ligne"}
        t = etats[a["etat"]] if a else self.info
        self.a_etat.set_text(t)
        self.a_etat.set_visible(bool(t))
        self.b_regler.set_visible(not c)
        self.a_ligne.set_text(self.ligne.msg if c else "Aucune ligne pour l'instant. Branche le deck à ta box, puis règle ta ligne une seule fois.")
        for k in ("ok", "bad", "dim"):
            self.a_ligne.get_style_context().remove_class(k)
        cls(self.a_ligne, {"ok": "ok", "erreur": "bad"}.get(self.ligne.etat, "dim"))

    def tic(self):
        a = self.ligne.appel
        if a and a["debut"]:
            self.a_temps.set_text(duree(int(time.monotonic() - a["debut"])))
        self.n = (self.n + 1) % 12
        if self.n == 0 and self.get_visible():     # le casque a pu être branché entre-temps
            self.audio()
        return True

    def audio(self):
        """Prévient s'il manque un micro ou un haut-parleur (le Pi 5 n'en a pas)."""
        def work():
            manque = []
            for cible, sorte, nom in (("@DEFAULT_AUDIO_SOURCE@", "Source", "micro"), ("@DEFAULT_AUDIO_SINK@", "Sink", "haut-parleur")):
                out = run(["wpctl", "inspect", cible], 5)[1]        # sans micro, PipeWire répond avec la sortie son
                if not re.search(rf'media.class = "Audio/({sorte}|Duplex)', out) or re.search(r'node.name = "(auto_null|cyberos-sans-micro)', out):
                    manque.append(nom)
            return manque

        def done(m):
            m = m if isinstance(m, list) else []
            self.a_son.set_text(f"Pas de {' ni de '.join(m)} : branche un casque USB ou Bluetooth avec micro." if m else "")
            self.a_son.set_visible(bool(m))
        bg(work, done)

    # --- événements de la ligne ---------------------------------------------------------
    def change(self, quoi):
        if not self.ligne:
            return
        if quoi == "entrant":
            self.audio()
            self.sonner()
        elif quoi == "appel" and self.ligne.appel["etat"] == "parle":
            self.muet = False
            self.fermer_volet()
        elif quoi == "fin":
            a = self.ligne.dernier
            self.info, self.muet = a["fin"] or ("Appel terminé." + (f" ({duree(a['duree'])})" if a["duree"] else "")), False
            if a["sens"] == "sortant" and not a["fin"]:
                self.num = ""
            self.fermer_volet()
            if a["manque"]:
                self.info = ""
                self.manque(a)
            self.journal_load()
        self.maj()
        if quoi == "ligne":
            self.ligne_etat()

    # --- appel entrant, par-dessus tout ----------------------------------------------------
    def fermer_volet(self):
        if self.volet:
            self.volet.destroy()
            self.volet = None

    def _volet(self, *enfants):
        self.fermer_volet()
        spawn(["wlopm", "--on", "*"])             # rallume l'écran s'il dormait
        w = self.volet = cls(Gtk.Window(), "clear")
        LS.init_for_window(w)
        LS.set_namespace(w, "cyber-phone")
        LS.set_layer(w, LS.Layer.OVERLAY)
        LS.set_anchor(w, LS.Edge.TOP, True)
        LS.set_margin(w, LS.Edge.TOP, 70)
        b = cls(box(True, 14, *enfants), "appel")
        b.set_size_request(560, -1)
        w.add(b)
        w.show_all()

    def _boutons(self, *bs):
        r = box(False, 16)
        for b in bs:
            b.set_size_request(-1, 72)
            r.pack_start(b, True, True, 0)
        return r

    def sonner(self):
        a = self.ligne.appel
        nom, n = self.nom(a["num"], a["nom"]), sip.joli(a["num"])

        def oui():
            self.fermer_volet()
            self.montrer("appel")
            self.ligne.decrocher()
            self.maj()
        self._volet(label("Appel entrant", "dim", x=0.5), label(nom or n or "Numéro masqué", "num", x=0.5),
                    label(n if nom else "", "dim", x=0.5),
                    self._boutons(button("Refuser", lambda: (self.fermer_volet(), self.ligne.raccrocher()), "rouge", icon="appel"),
                                  button("Répondre", oui, "vert", icon="appel")))

    def manque(self, a):
        nom, n = self.nom(a["num"], a["nom"]), sip.joli(a["num"])

        def rappeler():
            self.fermer_volet()
            self.montrer("appel")
            self.appeler(a["num"])
        self._volet(label(f"Appel manqué à {quand(a['t'])}", "warn", x=0.5), label(nom or n or "Numéro masqué", "num", x=0.5),
                    label(n if nom else "", "dim", x=0.5),
                    self._boutons(button("Fermer", self.fermer_volet), *([button("Rappeler", rappeler, "vert", icon="appel")] if a["num"] else [])))

    # --- journal ------------------------------------------------------------------------
    def journal_ui(self):
        self.j_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.j_msg = label("", "dim")
        head = box(False, 14, label("Journal", "h1"))
        head.pack_end(button("Tout effacer", lambda: (sip.ecrire("journal", []), self.journal_load())), False, False, 0)
        return box(True, 14, head, self.j_msg, self.j_list)

    def journal_load(self):
        for c in self.j_list.get_children():
            c.destroy()
        j = sip.lire("journal", [])
        self.j_msg.set_text("" if j else "Aucun appel pour l'instant.")
        for a in j[:60]:
            fl = "✕" if a["manque"] else "←" if a["sens"] == "entrant" else "→"
            r = box(False, 14, label(fl, "bad" if a["manque"] else "ok" if a["sens"] == "entrant" else "accent"))
            n = sip.joli(a["num"])
            nom = self.nom(a["num"], a["nom"])
            t = box(True, 0, label(nom or n or "Numéro masqué"), label((n + "   " if nom else "") + quand(a["t"]) + (
                "   " + duree(a["duree"]) if a["duree"] else "   manqué" if a["manque"] else ""), "dim"))
            r.pack_start(t, True, True, 0)
            if a["num"]:
                if not nom or nom == a["nom"]:
                    r.pack_start(button("+ Contact", lambda a=a: self.nouveau(a["num"], a["nom"])), False, False, 0)
                r.pack_start(button("", lambda a=a: self.appeler(a["num"]), icon="phone"), False, False, 0)
            self.j_list.add(r)
        self.j_list.show_all()

    # --- contacts -----------------------------------------------------------------------
    def contacts_ui(self):
        self.c_nom = watch_entry(Gtk.Entry(placeholder_text="Nom"))
        self.c_num = watch_entry(Gtk.Entry(placeholder_text="Numéro", input_purpose=Gtk.InputPurpose.PHONE))
        self.c_num.connect("activate", lambda *_: self.ajouter())
        self.c_msg = label("", "bad")
        self.c_list = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        r = box(False, 10)
        r.pack_start(self.c_nom, True, True, 0)
        r.pack_start(self.c_num, True, True, 0)
        r.pack_start(button("Ajouter", self.ajouter, "primary"), False, False, 0)
        return box(True, 14, label("Contacts", "h1"), r, self.c_msg, self.c_list)

    def nouveau(self, num, nom=""):
        self.aller("contacts")
        self.c_num.set_text(sip.joli(num))
        self.c_nom.set_text(nom)
        self.c_nom.grab_focus()
        kbd("show")

    def ajouter(self):
        nom, num = self.c_nom.get_text().strip(), self.c_num.get_text().strip()
        if not nom or not sip.numero(num):
            return self.c_msg.set_text("Il faut un nom et un numéro.")
        l = [c for c in sip.lire("contacts-perso", []) if not sip.meme(c["num"], num)] + [{"nom": nom[:60], "num": num[:40]}]
        sip.ecrire("contacts-perso", sorted(l, key=lambda c: c["nom"].lower()))
        self.c_nom.set_text("")
        self.c_num.set_text("")
        self.c_msg.set_text("")
        self.set_focus(None)
        kbd("hide")
        return self.contacts_load()

    def contacts_load(self):
        for c in self.c_list.get_children():
            c.destroy()
        for c in sip.lire("contacts-perso", []):
            r = box(False, 12)
            r.pack_start(box(True, 0, label(c["nom"]), label(sip.joli(c["num"]), "dim")), True, True, 0)
            r.pack_start(button("Supprimer", lambda c=c: self.supprimer(c), "danger"), False, False, 0)
            r.pack_start(button("Appeler", lambda c=c: self.appeler(sip.numero(c["num"])), "vert", icon="appel"), False, False, 0)
            self.c_list.add(r)
        self.c_list.show_all()

    def supprimer(self, c):
        sip.ecrire("contacts-perso", [x for x in sip.lire("contacts-perso", []) if x != c])
        self.contacts_load()

    # --- ma ligne -----------------------------------------------------------------------
    def ligne_ui(self):
        self.l_etat = label("", "dim", wrap=True)
        self.l_trouve = label("", wrap=True)
        self.b_cherche = button("Chercher ma box", self.chercher)
        self.l_type, grp, row = {}, None, box(False, 8)
        for k, t in (("box", "Direct sur la box"), ("boitier", "Boîtier téléphone"), ("voip", "Autre opérateur")):
            rb = Gtk.RadioButton.new_with_label_from_widget(grp, t)
            grp = grp or rb
            rb.set_mode(False)
            rb.set_can_focus(False)
            rb.connect("toggled", lambda b: b.get_active() and self.ligne_champs())
            self.l_type[k] = rb
            row.add(rb)
        g = Gtk.Grid(row_spacing=10, column_spacing=14)
        self.l_f, self.l_lab = {}, {}
        for i, (k, nom, ph) in enumerate((("serveur", "Adresse", ""), ("user", "Identifiant", "ex. 620 ou ton numéro"), ("mdp", "Mot de passe", "celui de la ligne, pas du Wi-Fi"),
                                          ("auth", "Nom d'authentification", "vide = l'identifiant"), ("proxy", "Proxy", "vide = aucun"))):
            e = watch_entry(Gtk.Entry(placeholder_text=ph, hexpand=True, visibility=k != "mdp"))
            if k == "mdp":
                e.set_input_purpose(Gtk.InputPurpose.PASSWORD)
            e.connect("activate", lambda *_: self.enregistrer())
            self.l_f[k], self.l_lab[k] = e, label(nom, "dim")
            g.attach(self.l_lab[k], 0, i, 1, 1)
            g.attach(e, 1, i, 1, 1)
        self.l_tr = Gtk.ComboBoxText()
        for k in ("udp", "tcp", "tls"):
            self.l_tr.append(k, k.upper())
        self.l_tr.set_halign(Gtk.Align.START)
        self.l_lab["transport"] = label("Transport", "dim")
        g.attach(self.l_lab["transport"], 0, 5, 1, 1)
        g.attach(self.l_tr, 1, 5, 1, 1)
        self.l_aide = label("", "dim", wrap=True)
        self.l_aide.set_max_width_chars(90)
        self.l_msg = label("", "bad", wrap=True)
        self.b_oublie = button("Supprimer la ligne", self.oublier, "danger")
        head = box(False, 14, label("Ma ligne", "h1"))
        head.pack_end(self.b_cherche, False, False, 0)
        for w in [*self.l_f.values(), *self.l_lab.values(), self.l_tr, self.b_oublie]:
            w.set_no_show_all(True)
        self.b_oublie.get_child().show()
        return box(True, 12, head, self.l_etat, self.l_trouve, row, g,
                   box(False, 10, button("Enregistrer", self.enregistrer, "primary"), self.b_oublie), self.l_msg, self.l_aide,
                   label("Garde un mobile sous la main pour les urgences : sans courant ou sans Internet, le deck ne peut pas appeler.", "dim", wrap=True))

    def _type(self):
        return next(k for k, b in self.l_type.items() if b.get_active())

    def ligne_champs(self):
        if not hasattr(self, "b_oublie"):
            return
        t = self._type()
        for k in ("user", "mdp", "auth", "proxy", "transport"):
            v = t != "boitier" and (t == "voip" or k in ("user", "mdp", "proxy"))
            (self.l_tr if k == "transport" else self.l_f[k]).set_visible(v)
            self.l_lab[k].set_visible(v)
        for w in (self.l_f["serveur"], self.l_lab["serveur"]):
            w.show()
        self.l_lab["serveur"].set_text({"box": "Adresse de la box", "boitier": "Adresse du boîtier", "voip": "Serveur SIP"}[t])
        self.l_f["serveur"].set_placeholder_text({"box": "ex. fritz.box ou 192.168.1.1", "boitier": "ex. 192.168.1.50", "voip": "ex. sip.exemple.fr"}[t])
        self.l_aide.set_text(AIDES[t].format(moi=sip.MOI, ip=sip.mon_ip() or "adresse du deck") if t == "boitier" else AIDES[t])

    def ligne_load(self):
        c = self.ligne.c or {}
        self.l_type[c.get("type", self._type())].set_active(True)
        for k, e in self.l_f.items():
            if c or not e.get_text():
                e.set_text(c.get(k, ""))
        self.l_tr.set_active_id(c.get("transport", "udp"))
        self.ligne_champs()
        self.ligne_etat()
        if not c and not self.l_trouve.get_text():
            self.chercher()

    def ligne_etat(self):
        li = self.ligne
        for k in ("ok", "bad", "dim"):
            self.l_etat.get_style_context().remove_class(k)
        cls(self.l_etat, {"ok": "ok", "erreur": "bad"}.get(li.etat, "dim"))
        self.l_etat.set_text(li.msg or "Aucune ligne enregistrée.")
        self.b_oublie.set_visible(bool(li.c))

    def chercher(self):
        self.b_cherche.set_sensitive(False)
        self.l_trouve.set_text("Je cherche ta box et un éventuel boîtier…")

        def done(r):
            self.b_cherche.set_sensitive(True)
            if isinstance(r, Exception) or not r["ip"]:
                return self.l_trouve.set_text("Pas de réseau : branche le câble Ethernet à la box, puis cherche encore.")
            nom = sip.NOMS.get(r["marque"], "ta box")
            if r["boitier"]:
                t = f"Boîtier téléphone trouvé ({r['boitier'].split(':')[0]}). Touche Enregistrer pour l'utiliser."
                typ, srv = "boitier", r["boitier"]
            elif r["box"] or r["marque"] in ("fritz", "swisscom"):
                t = f"{nom[0].upper() + nom[1:]} accepte les téléphones par le réseau. Crée un téléphone dans ses réglages, puis recopie ses codes ici."
                typ, srv = "box", r["box"] or r["gw"]
            else:
                t = (f"{nom[0].upper() + nom[1:]} ne propose pas sa ligne par le réseau. Il faut un petit boîtier "
                     "branché sur sa prise téléphone, voir plus bas.")
                typ, srv = "boitier", ""
            if r["autres"] and not r["boitier"]:
                t += "\nAutres téléphones ou boîtiers vus : " + ", ".join(f"{a} {n}".strip() for a, n in r["autres"][:4])
            self.l_trouve.set_text(t)
            if not self.ligne.c:                 # ne touche pas à une ligne qui marche
                self.l_type[typ].set_active(True)
                self.l_f["serveur"].set_text(srv or "")
                self.ligne_champs()
            return None
        bg(sip.chercher, done)

    def enregistrer(self):
        c = {"type": self._type(), "transport": self.l_tr.get_active_id() if self._type() == "voip" else "udp"}
        c.update({k: e.get_text() for k, e in self.l_f.items() if e.get_visible()})
        try:
            c = sip.verifier(c)
        except ValueError as e:
            return self.l_msg.set_text(str(e))
        self.l_msg.set_text("")
        self.set_focus(None)
        kbd("hide")
        sip.ecrire("ligne", c)
        self.ligne.recharger()
        return self.ligne_load()

    def oublier(self):
        (sip.DIR / "ligne.json").unlink(missing_ok=True)
        for e in self.l_f.values():
            e.set_text("")
        self.ligne.recharger()
        self.ligne_load()


def ecouter(app):
    """Reçoit les demandes des autres programmes (tuile, liens « tel: », terminal)."""
    if os.path.exists(SOCK):
        os.unlink(SOCK)
    s = socket.socket(socket.AF_UNIX)
    s.bind(SOCK)
    os.chmod(SOCK, 0o600)
    s.listen()

    def lu(*_):
        c, _a = s.accept()
        with c:
            c.settimeout(1)
            try:
                c.sendall((app.recevoir(c.recv(200).decode(errors="replace")) or "").encode())
            except OSError:
                pass
        return True
    GLib.io_add_watch(s.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN, lu)
    return s


if __name__ == "__main__":
    app = Phone()
    garde = ecouter(app)
    if not VEILLE:
        app.recevoir(demande())
    Gtk.main()
    app.ligne.arreter(True)
