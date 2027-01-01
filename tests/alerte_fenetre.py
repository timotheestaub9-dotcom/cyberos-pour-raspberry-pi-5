#!/usr/bin/python3
"""Ouvre le mode alerte avec un faux système (xvfb-run python3 tests/alerte_fenetre.py [DOSSIER_PHOTOS]) et passe sur toutes les pages."""
import datetime as dt, json, os, stat, sys, tempfile, threading, time
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "rootfs/usr"; T = tempfile.mkdtemp(); B = Path(T, "bin"); B.mkdir()
for c in ("sudo", "nmcli", "iw", "cyber-screen", "pkill", "pw-play", "wlopm", "timedatectl"):
    (B / c).write_text(f'#!/bin/sh\necho "{c} $*" >> {T}/appels\n' + {"nmcli": 'case "$*" in *DEVICE,TYPE*) echo wlan0:wifi;; *--active*) echo CyberOS-Alerte;; esac\n', "iw": "echo 'Station aa'; echo 'Station bb'\n",
                 "timedatectl": "echo no\n"}.get(c, "")); (B / c).chmod(0o755)
os.environ.update(PATH=f"{B}:{os.environ['PATH']}", XDG_CONFIG_HOME=T, CYBEROS_SHARE=str(R / "share/cyberos"), XDG_RUNTIME_DIR=T, GDK_BACKEND="x11"); sys.dont_write_bytecode = True; sys.path.insert(0, str(R / "lib/cyberos"))
from survie import commande as C, serveur as S
import alerte as A
from gi.repository import Gdk, GLib, Gtk
C.STATUT = Path(T, "etat.json"); os.makedirs(T + "/srv"); srv = S.Serveur(("127.0.0.1", 0), S.Carnet(T + "/srv")); threading.Thread(target=srv.serve_forever, daemon=True).start(); C.STATUT.unlink(missing_ok=True)
import urllib.request as U
vrai = U.Request; U.Request = lambda u, *a, **k: vrai(u.replace("http://127.0.0.1/", f"http://127.0.0.1:{srv.server_address[1]}/"), *a, **k)
photos = sys.argv[1] if len(sys.argv) > 1 else None; n = [0, 0]
def ok(nom, v):
    n[v := bool(v)] += 1
    if not v: print("RATÉ", nom)
def attend(s=.4):
    f = time.time() + s
    while time.time() < f:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.01)
def photo(nom):
    attend(.35)
    if photos: w = f.get_window(); Gdk.pixbuf_get_from_window(w, 0, 0, w.get_width(), w.get_height()).savev(f"{photos}/{nom}.png", "png", [], [])
exc = []; sys.excepthook = lambda *a: (exc.append(a[1]), sys.__excepthook__(*a))
def textes(w):
    o = [w.get_text()] if isinstance(w, (Gtk.Label, Gtk.Entry)) else []
    return o + [t for c in (w.get_children() if isinstance(w, Gtk.Container) else []) for t in textes(c)]
def bouton(w, t):
    for c in w.get_children() if isinstance(w, Gtk.Container) else []:
        if isinstance(c, Gtk.Button) and any(x.startswith(t) for x in textes(c)): return c
        r = bouton(c, t)
        if r: return r
page = lambda p: f.stack.get_child_by_name(p)
f = A.Alerte(); f.resize(1280, 752); f.show_all(); f.montre(False); attend(1.2)
ok("éteint au départ", f.stack.get_visible_child_name() == "depart" and not f.cote.get_visible()); photo("00-depart")
ok("rien lancé avant d'appuyer", "systemctl" not in Path(T, "appels").read_text() if Path(T, "appels").exists() else True)
C.STATUT.write_text('{"sos":0,"dernier":0}'); f.d_b.clicked(); attend(1.5); L = Path(T, "appels").read_text()
ok("activé", f.cote.get_visible() and f.stack.get_visible_child_name() == "etat"); ok("messagerie et Wi-Fi lancés", "restart cyberos-alerte.service" in L and "802-11-wireless.mode ap" in L and "wpa-psk" in L)
ok("2 appareils", "2 appareils connectés" in f.e_app.get_text()); ok("code QR", len(f.e_qr.m) >= 25); photo("01-etat")
ok("réglages privés", stat.S_IMODE(C.CONF.stat().st_mode) == 0o600 and len(f.c["mdp"]) == 10)
ok("liste des villes", len(f.villes) > 19000)
for q, v in (("geneve", "Genève"), ("LYON", "Lyon"), ("saint etienne", "Saint-Étienne"), ("bruxel", "Bruxelles"), ("lausanne", "Lausanne")): r = A.cherche(f.villes, q); ok(f"ville {q} {r[:1]}", r and r[0][0] == v)
ok("ville inconnue", A.cherche(f.villes, "zzzz") == [] and A.cherche(f.villes, "é") == [])
f.aller("boussole"); attend(); ok("sans ville", "Choisis" in f.b_aide.get_text())
e = [w for w in page("boussole").get_child().get_child().get_children()[1].get_children()[1].get_children()[3].get_children() if isinstance(w, Gtk.Box)][0]; e.get_children()[0].set_text("lausa"); attend(); bouton(e, "Lausanne").clicked(); attend()
ok("ville gardée", C.lis()["ville"][0] == "Lausanne"); f.c = C.note(but=["Lyon", 45.75, 4.85])
class Faux(dt.datetime):
    h = None
    @classmethod
    def now(cls, tz=None): return cls.h.astimezone(tz) if tz else cls.h.astimezone().replace(tzinfo=None)
A.dt = type("dt", (), {**{k: getattr(dt, k) for k in dir(dt) if not k.startswith("_")}, "datetime": Faux}); U3 = dt.timezone.utc
for nom, h, x in (("jour", (2027, 6, 21, 9, 0), "soleil"), ("lune", (2027, 1, 21, 20, 0), "lune"), ("etoiles", (2027, 1, 8, 22, 0), None)):
    Faux.h = Faux(*h, tzinfo=U3); f.boussole_maj(); attend(); ok(f"boussole {nom} {f.b_astre}", (f.b_astre or [None])[0] == x); photo("02-boussole-" + nom)
ok("vers Lyon", "sud-ouest" in f.b_vers.get_text() and " km" in f.b_vers.get_text()); ok("heure à vérifier", "Vérifie" in f.b_h.get_text())
Faux.h = Faux(2027, 6, 21, 9, 0, tzinfo=U3); f.aller("ciel"); f.ciel_maj(); attend(); ok("soleil et lune", "Lever du soleil" in f.c_txt.get_text()); print(f.c_txt.get_text()); photo("03-ciel")
import types; A.dt = dt
f.aller("messages"); f.m_e.set_text("Tout le monde va bien ?"); f.ecrire(); attend(.8); ok("message du deck", any("va bien" in t for t in textes(f.m_liste)) and f.m_e.get_text() == "")
f.aller("etat"); attend(); srv.carnet.ajoute("Léa", "Coincée au 3e étage, jambe cassée, " + "x" * 300, True); f.lit(); attend(.8)
ok("SOS passe devant", f.stack.get_visible_child_name() == "messages" and f.m_vu.get_visible()); photo("04-messages"); ok("alarme", Path(T, "cyberos-alarme.wav").exists())
f.m_vu.clicked(); attend(.8); ok("SOS vu", not f.m_vu.get_visible() and srv.carnet.lire[-1]["vu"])
f.m_sur.clicked(); attend(.3); ok("effacer demande", len(srv.carnet.lire) == 2); f.m_sur.clicked(); attend(.6); ok("effacé", srv.carnet.lire == [])
f.aller("signaux"); photo("05-signaux"); S0 = A.sons.morse("SOS", prosigne=True)
ok("SOS juste", [round(s / .25) for on, s in S0 if on] == [1, 1, 1, 3, 3, 3, 1, 1, 1] and all(s == .25 for on, s in S0 if not on)); ok("morse AB C", [round(s / .25) for on, s in A.sons.morse("AB C") if not on] == [1, 3, 1, 1, 1, 7, 1, 1, 1])
p = A.Plein(S0 + [(False, 2)]); attend(.9); ok("clignote", p.i >= 2); p.w.destroy(); attend(.2); i = p.i; attend(.5); ok("s'arrête", p.i == i)
p = A.Plein(); attend(.3); p.w.destroy(); ok("veille remise", Path(T, "appels").read_text().strip().splitlines()[-1].startswith("cyber-screen") or attend(.3) is None)
f.aller("guides"); photo("06-guides")
for g in A.guides.GUIDES["guides"]: f.guide(g); attend(.05); ok("guide " + g["id"], g["titre"] in textes(f.g)); photo("07-" + g["id"]) if g["id"] in ("coeur", "eau", "numeros") else None
f.guides_liste(); f.aller("minuteurs"); f.cadence(); t0 = time.time(); attend(2.3); ok(f"rythme {f.r_txt.get_text()}", f.r_txt.get_text() in ("4", "5")); f.minuteur("Essai", 1); f.minuteur("Chrono", 0); photo("08-minuteurs"); attend(1.2); ok("minuteur fini", "FINI" in textes(f.r_liste)); f.cadence()
f.aller("sac"); bouton(page("sac"), A.guides.SAC[0]).set_active(True); attend(); ok("sac gardé", C.lis()["sac"] == [A.guides.SAC[0]]); photo("09-sac")
f.aller("fiche"); bouton(page("fiche"), "Enregistrer").clicked(); attend(); ok("fiche", "Enregistré." in textes(page("fiche"))); photo("10-fiche")
f.aller("carnet"); f.n_v.get_buffer().set_text("14 h : tout va bien"); photo("11-carnet"); attend(1.8); ok("carnet gardé", "tout va bien" in f.n_f.read_text() and stat.S_IMODE(f.n_f.stat().st_mode) == 0o600)
f.aller("energie"); attend(); photo("12-energie"); ok("date impossible", (f.x_h[0].set_value(31), f.x_h[1].set_value(2), f.met_heure(), "existe pas" in f.x_m.get_text())[3])
f.x_sw.set_active(True); attend(.6); ok("économie", C.eco_active() and "cyber-admin eco on" in Path(T, "appels").read_text())
f.ouvre(None, True); attend(.8); ok("ouvert à tous", C.lis()["ouvert"] and "T:nopass" in C.qr_wifi(f.c) and "OUVERT" in f.e_nom.get_text())
for w, h, nom in ((1024, 592, "petit"), (800, 1232, "portrait")):
    f.resize(w, h); attend(.5); f.resize(w, h); attend(.3)
    for p in ("etat", "boussole", "minuteurs", "energie", "messages"): f.aller(p); photo(f"13-{nom}-{p}")
    large = {c.get_child().get_child()._tab.get_child().get_text(): c.get_preferred_width()[0] for c in f.stack.get_children() if hasattr(c.get_child().get_child(), "_tab")}
    ok(f"tient en {nom} {f.get_size()} {[x for x in large.items() if x[1] + f.cote.get_preferred_width()[0] > w]}", f.get_size()[0] <= w and f.get_size()[1] <= h)
C.STATUT.unlink(); f.quitte(); attend(1.2); ok("quitté", f.stack.get_visible_child_name() == "depart" and not C.eco_active() and "stop cyberos-alerte.service" in Path(T, "appels").read_text())
ok(f"aucune erreur {exc}", not exc); print("RÉSULTAT", n[1], "/", sum(n)); os._exit(n[0] > 0)
