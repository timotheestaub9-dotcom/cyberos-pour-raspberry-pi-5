#!/usr/bin/python3
"""L'accueil et sa barre démarrent et réagissent au mode alerte (xvfb-run -a python3 tests/accueil.py)."""
import json, os, sys, tempfile, time, traceback
from pathlib import Path
R = Path(__file__).resolve().parents[1] / "rootfs/usr"; T = tempfile.mkdtemp()
os.environ.update(CYBEROS_SHARE=str(R / "share/cyberos"), XDG_CONFIG_HOME=T, XDG_RUNTIME_DIR=T, GDK_BACKEND="x11"); sys.dont_write_bytecode = True; sys.path.insert(0, str(R / "lib/cyberos"))
import shell
from gi.repository import Gtk
err, lances = [], []; sys.excepthook = lambda *a: (err.append(a[1]), traceback.print_exception(*a))
class Fenetres:                       # pas de bureau Wayland ici
    def __init__(self, *_): pass
    def __getattr__(self, _n): return lambda *a, **k: []
    def __iter__(self): return iter([])
shell.Windows = Fenetres; shell.alerte.STATUT = Path(T, "etat.json"); shell.spawn = lambda c, *a, **k: lances.append(c)
s = shell.Shell(); s.launch = lances.append; n = [0, 0]
def ok(nom, v):
    n[bool(v)] += 1
    if not v: print("RATÉ", nom)
def attend(x=.3):
    f = time.time() + x
    while time.time() < f:
        while Gtk.events_pending(): Gtk.main_iteration_do(False)
        time.sleep(.01)
attend(); ok("rappel caché", not s.abtn.get_visible())
shell.alerte.STATUT.write_text('{"sos":0,"dernier":3}'); s.tick(); attend(); ok("rappel ALERTE", s.abtn.get_visible() and "ALERTE" in s.alab.get_text()); ok("rien d'ouvert", "alerte" not in lances)
shell.alerte.STATUT.write_text('{"sos":2,"dernier":5}'); s.tick(); s.tick(); ok("SOS ouvre une fois", lances.count("alerte") == 1 and "2 SOS" in s.alab.get_text() and ["wlopm", "--on", "*"] in lances)
shell.alerte.STATUT.write_text('{"sos":0,"dernier":5}'); s.tick(); ok("vu", "SOS" not in s.alab.get_text())
shell.alerte.STATUT.write_text("{"); s.tick(); shell.alerte.STATUT.unlink(); s.tick(); ok("éteint", not s.abtn.get_visible())
ok("12 tuiles", len(shell.APPS) == 12 and all((R / "share/cyberos/icons" / f"{a[3]}.svg").exists() for a in shell.APPS)); ok(f"aucune erreur {err}", not err)
print("RÉSULTAT", n[1], "/", sum(n)); os._exit(n[0] > 0)
