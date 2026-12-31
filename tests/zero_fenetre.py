"""La fenêtre de Cyber Zero, pilotée sous Xvfb : xvfb-run -a python3 tests/zero_fenetre.py [dossier des photos]"""
import os
import sys
import tempfile

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rootfs/usr")
sys.path.insert(0, R + "/lib/cyberos")
sys.dont_write_bytecode = True
os.environ.update(ZERO_DIR=tempfile.mkdtemp(), CYBEROS_SHARE=R + "/share/cyberos", GDK_BACKEND="x11")
import cairo  # noqa: E402
import zeroapp as Z  # noqa: E402
from gi.repository import Gdk, GLib, Gtk  # noqa: E402
from zero import jeux, outils, radios  # noqa: E402

D = sys.argv[1] if len(sys.argv) > 1 else None
bons = tot = 0


def v(nom, c):
    global bons, tot
    tot += 1
    bons += bool(c)
    print("ok  " if c else "RATÉ", nom)


def attends(ms):
    fin = []
    GLib.timeout_add(ms, lambda: fin.append(1))
    while not fin:
        Gtk.main_iteration()


def photo(nom, w=1280, h=740):
    if D:
        z.a.rends()
        s = cairo.ImageSurface(cairo.FORMAT_RGB24, w, h)
        z.dessine(z.d, cairo.Context(s))
        s.write_to_png(f"{D}/{nom}.png")


def centre(k):
    p = z.geo()[1][k]
    return p[0], p[1]


def tape(k, ms=60, doigt="1"):
    z.pose(doigt, *centre(k))
    attends(ms)
    z.leve(doigt)
    attends(20)


def ecran(x, y):
    k, x0, y0 = z.geo()[0]
    return x0 + x * k + 2, y0 + y * k + 2


def touche_clavier(nom, t=Gdk.EventType.KEY_PRESS):
    e = Gdk.Event.new(t)
    e.window, e.keyval, e.hardware_keycode, e.time = z.get_window(), Gdk.keyval_from_name(nom), hash(nom) % 200, 0
    Gtk.main_do_event(e)


z = Z.Zero()
z.is_active = lambda: True
z.show_all()
attends(300)
v("taille", z.d.get_allocated_width() == 1280 and z.geo()[0][0] == 7)
pad = z.geo()[1]
v("les touches tiennent dans la fenêtre", all(a - c >= 0 and a + c <= 1280 and b - d >= 0 and b + d <= z.d.get_allocated_height() for a, b, c, d in pad.values()) and min(a - c for a, b, c, d in pad.values()) > 24 + 896 + 14 or print(pad))
photo("20-bureau")
tape("ok")
v("OK ouvre le menu", type(z.a.page).__name__ == "MenuPrincipal")
tape("bas")
v("bas : un cran", z.a.page.i == 1)
z.pose("1", *centre("bas"))
attends(800)
photo("21-appui")
z.leve("1")
i = z.a.page.i
attends(200)
v(f"bas maintenu : ça défile ({i}) puis s'arrête", 4 <= i <= 7 and z.a.page.i == i)
tape("ok")
tape("retour", 700)
v("RETOUR long : accueil", z.a.page is z.b)
tape("ok")
n = z.a.page.i
z.pose("1", *ecran(60, 55))
z.leve("1")
v("doigt sur la ligne du bas : l'ouvre", z.a.page.titre == "RFID 125 kHz" and n == 0)
z.a.accueil()

m = radios.menu_ir()
z.a.va(m)
z.pose("1", *ecran(60, 60))
for y in range(60, 20, -2):
    z.bouge("1", *ecran(60, y))
z.leve("1")
v("glisser dans une liste la fait défiler sans rien ouvrir", m.i == 3 and z.a.page is m)
z.a.accueil()

# deux doigts : avancer et tourner en même temps
g = jeux.Labyrinthe()
z.a.va(g)
z.pose("1", *centre("haut"))
z.pose("2", *centre("droite"))
v("deux doigts en même temps", z.a.tenues == {"haut", "droite"})
z.leve("1")
v("un doigt levé, l'autre reste", z.a.tenues == {"droite"})
z.pause()
v("fenêtre derrière : touches relâchées, jeu en pause", not z.a.tenues and g.pause)
photo("22-laby")
z.leve("2")
z.a.accueil()

d = jeux.Demineur()
z.a.va(d)
z.pose("1", *centre("ok"))
attends(650)
z.leve("1")
v("démineur : OK long pose un drapeau sans ouvrir", len(d.dr) == 1 and not d.vu)
z.a.accueil()

b = jeux.Briques()
z.a.va(b)
z.pose("1", *ecran(30, 40))
z.bouge("1", *ecran(100, 40))
v("casse-briques : la raquette suit le doigt", abs(b.x - 90) <= 1 and not b.colle)
z.leve("1")
z.a.accueil()
t = outils.Dessin()
z.a.va(t)
z.pose("1", *ecran(20, 20))
z.bouge("1", *ecran(60, 40))
z.leve("1")
v("dessin au doigt", sum(t.g) >= 40)
photo("23-dessin")
z.a.accueil()

for nom in ("Return", "Down", "Down"):
    touche_clavier(nom)
    attends(30)
    touche_clavier(nom, Gdk.EventType.KEY_RELEASE)
    attends(30)
v("vrai clavier : Entrée, flèches", type(z.a.page).__name__ == "MenuPrincipal" and z.a.page.i == 2)
s = radios.Saisie("Nom", lambda x: rec.append(x), "", 20)
rec = []
z.a.va(s)
for nom in ("A", "b", "eacute", "x", "BackSpace", "space", "1", "Return"):
    touche_clavier(nom)
    touche_clavier(nom, Gdk.EventType.KEY_RELEASE)
v(f"vrai clavier : texte {rec}", rec == ["Abé 1"])
touche_clavier("Escape")
attends(20)
touche_clavier("Escape", Gdk.EventType.KEY_RELEASE)
z.a.accueil()
z.b.r["gaucher"], z.b.r["couleur"] = True, "#35e0ff"
photo("24-gaucher")
z.b.r["gaucher"] = False
z.resize(800, 1240)
attends(300)
if z.d.get_allocated_width() == 800:
    pad = z.geo()[1]
    v("en hauteur : tout tient", all(a - c >= 0 and a + c <= 800 and b - d >= 0 and b + d <= 1240 for a, b, c, d in pad.values()) or print(pad))
    photo("25-portrait", 800, 1240)
z.destroy()
print(f"RÉSULTAT {bons} / {tot}")
