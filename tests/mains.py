#!/usr/bin/python3
"""Mains de Claude et demandes d'appel, sans bureau ni vraie ligne (xvfb-run -a python3 tests/mains.py)."""
import contextlib, io, json, os, re, sys, tempfile, threading, time
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "rootfs/usr"; T = tempfile.mkdtemp()
B = Path(T, "bin"); B.mkdir()
for c in ("wlopm", "wpctl", "cyber-screen", "nmcli", "pkill"): (B / c).write_text("#!/bin/sh\necho 0\n"); (B / c).chmod(0o755)
os.environ.update(PATH=f"{B}:{os.environ['PATH']}", HOME=T, CYBEROS_SHARE=str(R / "share/cyberos"), XDG_CONFIG_HOME=T, XDG_RUNTIME_DIR=T, XDG_CACHE_HOME=T, GDK_BACKEND="x11"); sys.dont_write_bytecode = True
sys.argv = ["phone.py"]; sys.path.insert(0, str(R / "lib/cyberos"))
import keyboard as K, mains as M, phone as P, settings as SE, sip
from gi.repository import GLib, Gtk
n = [0, 0]
def ok(nom, v):
    n[bool(v)] += 1
    if not v: print("RATÉ", nom)
def attend(s=.3):
    f = time.time() + s
    while time.time() < f:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.01)
def mains(*a):
    """Comme Claude : la commande tourne à côté pendant que le téléphone vit."""
    o, r = io.StringIO(), []
    def va():
        with contextlib.redirect_stdout(o): r.append(M.main(list(a)))
    t = threading.Thread(target=va); t.start(); return t, o, r
def fini(x, s=8):
    f = time.time() + s
    while x[0].is_alive() and time.time() < f: attend(.05)
    return x[2][0] if x[2] else None, x[1].getvalue()
# --- numéros : lesquels peuvent partir sans doigt
for x in ("0612345678", "0145678901", "0791234567", "0212345678", "0987654321", "041234567"): ok("ordinaire " + x, sip.ordinaire(x))
for x in ("15", "112", "18", "117", "144", "3615", "118218", "0899123456", "0812345678", "0900123456", "0901123456", "0041791234567", "*21*0612345678#", "#31#0612345678", "", None): ok(f"au doigt {x}", not sip.ordinaire(x))
# --- téléphone
class Ligne:
    c = {"type": "box"}; etat, msg, appel = "ok", "Ligne prête.", None
    def __init__(self, change): self.change, self.composes, self.codes = change, [], []
    def appeler(self, num): self.composes.append(num); self.appel = {"sens": "sortant", "num": num, "nom": "", "id": 1, "etat": "sonne", "t": time.time(), "debut": None}; self.change("appel")
    def touche(self, c): self.codes.append(c)
    def raccrocher(self):
        a, self.appel = self.appel, None; self.dernier = {**a, "fin": "", "duree": 0, "manque": False}; self.change("fin")
    def recharger(self): pass
ok("sans ligne", fini(mains("appeler", "0612345678"))[0] == 1)
P.sip.Ligne = Ligne; P.LS.init_for_window = P.LS.set_namespace = P.LS.set_layer = P.LS.set_anchor = P.LS.set_margin = lambda *_: None
app = P.Phone(); g = P.ecouter(app); attend()
def boutons(w): return [w] if isinstance(w, Gtk.Button) else [b for c in (w.get_children() if isinstance(w, Gtk.Container) else []) for b in boutons(c)]
def texte(w): return w.get_text() if isinstance(w, Gtk.Label) else " ".join(texte(c) for c in w.get_children()) if isinstance(w, Gtk.Container) else ""
def appuie(t): next(b for b in boutons(app.volet) if texte(b).strip() == t).clicked()
ok("contact", fini(mains("contact", "Maman", "06 12 34 56 78"))[0] == 0 and sip.lire("contacts-perso", [])[0]["num"] == "0612345678"); mains_ = mains("contact", "Mamie", "+33 1 45 67 89 01"); fini(mains_)
x = mains("appeler", "maman"); attend(1.2); ok("le panneau attend", app.volet and "Maman" in texte(app.volet) and "06 12" in texte(app.volet) and not app.ligne.composes and x[0].is_alive())
ok("une seule demande", "déjà" in fini(mains("appeler", "0611111111"))[1])
appuie("Appeler"); r = fini(x); ok(f"appelé {r}", app.ligne.composes == ["0612345678"] and "Oui" in r[1] and "Maman" in r[1])
ok("état", app.recevoir("etat") and json.loads(app.recevoir("etat"))["appel"]["nom"] == "Maman"); ok("déjà en ligne", "déjà" in fini(mains("appeler", "0611111111"))[1])
ok("pas encore de touches", "Personne" in fini(mains("touches", "12"))[1]); app.ligne.appel["etat"] = "parle"; app.ligne.appel["debut"] = time.monotonic(); app.change("appel"); fini(mains("touches", "1a2#")); ok("touches", app.ligne.codes == ["1", "2", "#"])
ok("raccroche", "Raccroché" in fini(mains("raccrocher"))[1] and not app.ligne.appel); ok("rien à raccrocher", "Pas d'appel" in fini(mains("raccrocher"))[1])
x = mains("appeler", "0622222222"); attend(1); appuie("Annuler"); r = fini(x); ok(f"annulé {r}", "pas eu lieu" in r[1] and len(app.ligne.composes) == 1)
ok("nom inconnu", "Pas de contact" in fini(mains("appeler", "papa"))[1]); ok("deux noms", "Plusieurs" in fini(mains("appeler", "mam"))[1])
P.save_settings(claude_appelle=True); x = mains("appeler", "0633333333"); attend(2); ok("compte à rebours", "Appel dans" in texte(app.volet) and len(app.ligne.composes) == 1); r = fini(x, 9); ok("parti seul", app.ligne.composes[-1] == "0633333333" and "Oui" in r[1]); app.ligne.raccrocher()
x = mains("appeler", "0644444444"); attend(1.5); appuie("Annuler"); attend(6); ok("annulé reste annulé", app.ligne.composes[-1] == "0633333333"); fini(x)
x = mains("appeler", "0899123456"); attend(6.5); ok("surtaxé attend le doigt", app.volet and app.ligne.composes[-1] == "0633333333"); appuie("Annuler"); fini(x)
app.recevoir("numero 0655555555"); attend(); ok("lien tel: ne compose pas", app.ligne.composes[-1] == "0633333333" and app.num == "0655555555")
app.ligne.etat, app.ligne.msg = "erreur", "La box ne répond pas."; ok("ligne coupée", "box ne répond" in fini(mains("appeler", "0612345678"))[1])
# --- garde-fous de l'écran
class F:
    def __init__(self, app): self.f = [{"app": app, "devant": True}]
    permis = M.Bureau.permis
def refuse(app):
    try: F(app).permis(); return ""
    except M.Refus as e: return str(e)
ok("journal vide", "Aucun" in fini(mains("journal"))[1]); sip.ecrire("journal", [{"sens": "sortant", "num": x, "nom": "", "t": 0, "duree": 3, "manque": False} for x in ("0612345678", "0633333333", "")])
j = fini(mains("journal"))[1]; ok("journal avec noms", "Maman" in j and "06 33 33 33 33" in j and "masqué" in j)
M.telephone = lambda *_a, **_k: {}; M.mon_terminal = lambda: "cyber-term"
ok("sa fenêtre", "propre" in refuse("cyber-code") and "propre" in refuse("cyber-term")); ok("téléphone", refuse("cyber-phone")); ok("réglages", refuse("cyber-settings")); ok("navigateur permis", refuse("chromium") == "" and refuse("") == "")
M.telephone = lambda *_a, **_k: {"attente": True}; ok("demande d'appel affichée", "toucher" in refuse("chromium"))
# --- commandes
for a, c in (([], 0), (["aide"], 0), (["rien"], 2), (["touche", "1"], 2), (["photo", "a", "b"], 2), (["ouvre", "zzz"], 1), (["web", "file:///etc/passwd"], 1), (["web", "javascript:alert(1)"], 1), (["volume", "300"], 1), (["volume", "nan"], 1), (["main"], 2), (["luminosite", "1"], 1)):
    r = fini(mains(*a)); ok(f"{a} {r}", r[0] == c and r[1])
ok("applis", all(M.appli(x) for x in "terminal claude navigateur code reseau bluetooth commandes moniteur fichiers telephone reglages alerte RÉSEAU".split()))
K.build_keymap(); ok("accents au clavier", all(c in K.CHARS for c in "Ça marche, voilà : 100 % été œuf « ok » ?")); ok("aide complète", all(re.search(rf"\b{o}\b", M.__doc__) for o in M.ORDRES))
s = SE.Settings(); ok("page Claude", "Claude Code" in texte(s.stack.get_child_by_name("claude")) and s.s["claude_appelle"])
json.load(open(R.parent / "etc/claude-code/managed-settings.json")); doc = open(R.parent / "etc/claude-code/CLAUDE.md").read()
ok("consignes justes", all(m in M.ORDRES for m in re.findall(r"`cyber-mains (\w+)", doc)))
print("RÉSULTAT", n[1], "/", sum(n)); os._exit(n[0] > 0)
