#!/usr/bin/python3
"""cyber-mains — les mains et les yeux de Claude sur le deck.

ÉCRAN (les coordonnées sont celles de la photo)
  photo [FICHIER]               photo de l'écran, affiche le chemin et la taille
  touche X Y [double|long|droit]
  glisse X1 Y1 X2 Y2
  defile haut|bas [CRANS] [X Y]
  ecris "TEXTE"                 dans le champ actif
  clavier ctrl+l                touche ou raccourci : enter, tab, esc, bksp, up, pgdn, f5…
APPLIS
  ouvre APPLI                   terminal claude navigateur code reseau bluetooth commandes moniteur fichiers telephone reglages alerte
  web ADRESSE                   ouvre une page
  fenetres / devant APPLI / ferme APPLI / accueil
TÉLÉPHONE
  appeler NUMÉRO|NOM            demande l'appel et attend la réponse
  raccrocher / touches 123#     pendant un appel
  journal / contacts / contact "NOM" NUMÉRO
DECK
  etat / volume [0-100] / luminosite [5-100]
"""
import inspect
import json
import locale
import os
import shlex
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unicodedata
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from applis import APPS, SHORT  # noqa: E402

PHOTO = Path(os.environ.get("XDG_CACHE_HOME", Path.home() / ".cache")) / "cyberos" / "ecran.png"
SOCK = os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "cyber-phone.sock")
ATTENTES = {"appel": "l'appel part", "sonne": "ça sonne", "decroche": "connexion", "parle": "en ligne"}


class Refus(Exception):
    pass


def lance(*c, timeout=15, entree=None):
    try:
        r = subprocess.run(c, capture_output=True, text=True, timeout=timeout, input=entree)
        return r.returncode, r.stdout.strip() or r.stderr.strip()
    except (OSError, subprocess.TimeoutExpired) as e:
        return 1, str(e)


def detache(cmd):
    """Une appli ouverte ici ne doit pas se croire à l'intérieur de Claude."""
    env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
    subprocess.Popen(cmd, start_new_session=True, env=env, cwd=Path.home(), stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def simple(t):
    return "".join(c for c in unicodedata.normalize("NFD", t.lower()) if c.isalnum())


def appli(nom):
    q = simple(nom)
    for a in APPS:
        if q and q in (a[0], simple(a[1])):
            return a
    raise Refus(f"Appli inconnue : {nom}. Choix : " + ", ".join(simple(a[1]) for a in APPS))


def nombre(t, mini, maxi):
    try:
        v = float(t)
    except ValueError:
        v = None
    if v is None or not mini <= v <= maxi:
        raise Refus(f"« {t} » doit être un nombre entre {mini} et {maxi:.0f}.")
    return v


# --- fenêtres, pointeur, clavier ------------------------------------------------------------
class Bureau:
    def __init__(self):
        from proto.virtual_keyboard_unstable_v1 import ZwpVirtualKeyboardManagerV1
        from proto.wlr_foreign_toplevel_management_unstable_v1 import ZwlrForeignToplevelManagerV1
        from proto.wlr_virtual_pointer_unstable_v1 import ZwlrVirtualPointerManagerV1
        from wl import Conn
        self.f = []
        try:
            self.c = Conn(tl=(ZwlrForeignToplevelManagerV1, 3), vp=(ZwlrVirtualPointerManagerV1, 2), vk=(ZwpVirtualKeyboardManagerV1, 1))
        except (ValueError, OSError, RuntimeError):
            raise Refus("Le bureau du deck n'est pas joignable (session SSH ?).") from None
        self.d = self.c.display
        if "tl" in self.c.globals:
            self.c.globals["tl"].dispatcher["toplevel"] = self._nouvelle
        self.d.roundtrip()
        self.d.roundtrip()

    def _nouvelle(self, _m, h):
        w = {"h": h, "titre": "", "app": "", "devant": False}
        self.f.append(w)
        h.dispatcher["title"] = lambda _h, t: w.update(titre=t)
        h.dispatcher["app_id"] = lambda _h, a: w.update(app=a)
        h.dispatcher["state"] = lambda _h, s: w.update(devant=2 in (memoryview(bytes(s)).cast("I") if isinstance(s, (bytes, bytearray)) else list(s)))
        h.dispatcher["closed"] = lambda _h: self.f.remove(w) if w in self.f else None

    def trouve(self, a):
        ids = (a[5],) if isinstance(a[5], str) else a[5]
        r = [w for w in self.f if w["app"].lower().startswith(ids)]
        return r[-1] if r else None

    def active(self, w):
        w["h"].unset_minimized()
        w["h"].activate(self.c.seat)
        self.d.roundtrip()

    def taille(self):
        o = next((o for o in json.loads(lance("wlr-randr", "--json")[1] or "[]") if o.get("enabled")), None)
        if not o:
            raise Refus("Écran introuvable.")
        m = next(m for m in o["modes"] if m.get("current"))
        w, h = m["width"] / o["scale"], m["height"] / o["scale"]
        return (round(h), round(w)) if "90" in o["transform"] or "270" in o["transform"] else (round(w), round(h))

    def permis(self):
        """Claude ne touche ni à sa propre fenêtre (il validerait ses propres demandes), ni aux demandes d'appel."""
        devant = next((w["app"] for w in self.f if w["devant"]), "")
        if devant and devant in (mon_terminal(), "cyber-code"):
            raise Refus("C'est ta propre fenêtre qui est devant. Ouvre d'abord l'appli voulue avec : cyber-mains ouvre APPLI")
        if devant == "cyber-phone":
            raise Refus("Pour téléphoner, utilise : cyber-mains appeler, raccrocher, touches, contact. La page « Ma ligne » est à remplir au doigt.")
        if devant == "cyber-settings":
            raise Refus("Les RÉGLAGES se font au doigt. Pour le son et la lumière : cyber-mains volume, luminosite. Le reste : dans le terminal.")
        if telephone("etat", vide="{}").get("attente"):
            raise Refus("Une demande d'appel est affichée : c'est à la personne de toucher l'écran.")

    # pointeur
    def souris(self):
        self.p = self.c.globals["vp"].create_virtual_pointer(self.c.seat)
        self.l, self.h = self.taille()

    def xy(self, x, y):
        x, y = nombre(x, 0, self.l - 1), nombre(y, 0, self.h - 1)
        self.p.motion_absolute(temps(), round(x * 10), round(y * 10), self.l * 10, self.h * 10)
        self.p.frame()
        self.d.roundtrip()

    def bouton(self, bas, code=0x110):
        self.p.button(temps(), code, 1 if bas else 0)
        self.p.frame()
        self.d.roundtrip()

    # clavier
    def touches(self, suite):
        import keyboard as K
        vk = self.c.globals["vk"].create_virtual_keyboard(self.c.seat)
        data = K.build_keymap().encode() + b"\0"
        with tempfile.TemporaryFile() as f:
            f.write(data)
            f.flush()
            vk.keymap(1, f.fileno(), len(data))
            self.d.roundtrip()
        for code, mods in suite(K):
            vk.modifiers(mods, 0, 0, 0)
            vk.key(temps(), code, 1)
            vk.key(temps(), code, 0)
            vk.modifiers(0, 0, 0, 0)
            self.d.roundtrip()
            time.sleep(.008)
        time.sleep(.05)


def temps():
    return int(time.monotonic() * 1000) & 0xFFFFFFFF


def mon_terminal():
    """app_id de la fenêtre de terminal où tourne cette commande, ou ''."""
    pid = os.getppid()
    while pid > 1:
        try:
            a = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace").split("\0")
            if os.path.basename(a[0]) == "foot":
                return next((x.split("=", 1)[1] for x in a if x.startswith("--app-id=")), "foot")
            pid = int(Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[1])
        except (OSError, ValueError, IndexError):
            break
    return ""


# --- téléphone ------------------------------------------------------------------------------
def telephone(ordre, vide=None):
    try:
        with socket.socket(socket.AF_UNIX) as s:
            s.settimeout(6)
            s.connect(SOCK)
            s.sendall(ordre.encode())
            r = s.recv(4000).decode(errors="replace")
    except OSError:
        if vide is None:
            raise Refus("Le téléphone n'est pas prêt : aucune ligne n'est réglée. Ça se fait au doigt, dans TÉLÉPHONE, « Ma ligne ».") from None
        r = vide
    return json.loads(r or "{}") if ordre == "etat" else r


def dit_appel(a):
    return f"{ATTENTES[a['etat']]} ({a['nom'] or a['numero'] or 'numéro masqué'})" + (f", depuis {a['secondes']} s" if a["secondes"] else "")


def appeler(*mots):
    import sip
    qui = " ".join(mots).strip()
    num = qui
    if not any(c.isdigit() for c in qui):
        r = [c for c in sip.lire("contacts-perso", []) if simple(qui) and simple(qui) in simple(c["nom"])]
        exact = [c for c in r if simple(c["nom"]) == simple(qui)]
        r = exact or r
        if len(r) != 1:
            raise Refus(f"Plusieurs contacts : {', '.join(c['nom'] for c in r)}" if r else f"Pas de contact « {qui} ». Donne le numéro, ou ajoute-le.")
        num = r[0]["num"]
    rep = telephone("claude " + num)
    if rep not in ("doigt", "seul"):
        raise Refus(rep or "Le téléphone n'a pas répondu.")
    print("La demande est à l'écran" + (", j'attends que la personne touche « Appeler »…" if rep == "doigt" else ", l'appel part dans 5 secondes…"), flush=True)
    fin = time.monotonic() + 70
    while time.monotonic() < fin:
        time.sleep(.7)
        e = telephone("etat")
        if e.get("appel"):
            return print("Oui :", dit_appel(e["appel"]) + ". C'est la personne qui parle, avec son casque.")
        if not e.get("attente"):
            return print("L'appel n'a pas eu lieu : " + (e.get("info") or "la personne a annulé, ou n'a pas répondu à temps."))
    return None


def raccrocher():
    print("Raccroché." if telephone("raccrocher") else "Pas d'appel en cours.")


def touches(t):
    print("Envoyé." if telephone("touches " + t) else "Personne n'est en ligne.")


def journal():
    import sip
    j, c = sip.lire("journal", []), sip.lire("contacts-perso", [])
    for a in j[:30]:
        nom = next((x["nom"] for x in c if sip.meme(x["num"], a["num"])), a["nom"])
        print(f"{time.strftime('%d/%m %H:%M', time.localtime(a['t']))}  {'manqué' if a['manque'] else a['sens']:<8} {sip.joli(a['num']) or 'masqué'}  {nom}")
    if not j:
        print("Aucun appel.")


def contacts():
    import sip
    c = sip.lire("contacts-perso", [])
    print("\n".join(f"{x['nom']}  {sip.joli(x['num'])}" for x in c) or "Aucun contact.")


def contact(nom, num):
    import sip
    n = sip.numero(num)
    if not n or not nom.strip():
        raise Refus("Il faut un nom et un numéro.")
    c = [x for x in sip.lire("contacts-perso", []) if simple(x["nom"]) != simple(nom)]
    sip.ecrire("contacts-perso", sorted([*c, {"nom": nom.strip()[:40], "num": n}], key=lambda x: simple(x["nom"])))
    print(f"Enregistré : {nom.strip()[:40]}  {sip.joli(n)}")


# --- écran ------------------------------------------------------------------------------------
def photo(fichier=None):
    f = Path(fichier or PHOTO).expanduser().absolute()
    f.parent.mkdir(parents=True, exist_ok=True)
    lance("wlopm", "--on", "*")
    lance("pkill", "-USR2", "-u", str(os.getuid()), "-f", "cyberos/keyboard.py")      # le clavier tactile cacherait la moitié de l'écran
    time.sleep(.6)
    code, out = lance("grim", "-s", "1", str(f))
    if code:
        raise Refus("Photo impossible : " + out)
    f.chmod(0o600)
    w, h = struct.unpack(">II", f.read_bytes()[16:24])
    print(f"{f}\n{w} x {h}. Lis cette image pour voir l'écran.")


def touche(x, y, sorte=""):
    if sorte not in ("", "double", "long", "droit"):
        raise Refus("Choix : double, long ou droit.")
    b = Bureau()
    b.permis()
    b.souris()
    b.xy(x, y)
    code = 0x111 if sorte == "droit" else 0x110
    for _ in range(2 if sorte == "double" else 1):
        b.bouton(True, code)
        time.sleep(.9 if sorte == "long" else .05)
        b.bouton(False, code)
        time.sleep(.06)
    print("Touché.")


def glisse(x1, y1, x2, y2):
    b = Bureau()
    b.permis()
    b.souris()
    b.xy(x2, y2)                    # vérifie l'arrivée avant d'appuyer
    b.xy(x1, y1)
    b.bouton(True)
    for i in range(1, 21):
        b.xy(float(x1) + (float(x2) - float(x1)) * i / 20, float(y1) + (float(y2) - float(y1)) * i / 20)
        time.sleep(.015)
    b.bouton(False)
    print("Glissé.")


def defile(sens, crans="5", x=None, y=None):
    if sens not in ("haut", "bas"):
        raise Refus("Choix : haut ou bas.")
    b = Bureau()
    b.permis()
    b.souris()
    b.xy(b.l / 2 if x is None else x, b.h / 2 if y is None else y)
    s = 1 if sens == "bas" else -1
    for _ in range(int(nombre(crans, 1, 100))):
        b.p.axis_source(0)
        b.p.axis_discrete(temps(), 0, 15.0 * s, s)
        b.p.frame()
        b.d.roundtrip()
        time.sleep(.02)
    print("Défilé.")


def ecris(*mots):
    texte = " ".join(mots)
    if not texte or len(texte) > 5000:
        raise Refus("Rien à écrire." if not texte else "5000 caractères au plus.")
    b = Bureau()
    b.permis()
    import keyboard as K
    K.build_keymap()
    if all(c in K.CHARS or c in "\n\t" for c in texte):
        b.touches(lambda K: [(28, 0) if c == "\n" else (15, 0) if c == "\t" else K.CHARS[c] for c in texte])
    else:                            # émojis, autres alphabets : par le presse-papiers
        devant = next((w["app"] for w in b.f if w["devant"]), "")
        colle = (47, K.CTRL | (K.SHIFT if devant.startswith(("foot", "cyber-")) else 0))
        for i, ligne in enumerate(texte.split("\n")):
            if i:
                b.touches(lambda K: [(28, 0)])
            if ligne:                # wl-copy reste en fond : ne pas attendre sa sortie
                subprocess.run(["wl-copy"], input=ligne, text=True, timeout=5, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=False)
                b.touches(lambda K: [colle])
                time.sleep(.3)
    print("Écrit.")


def clavier(combi):
    b = Bureau()
    b.permis()

    def suite(K):
        *mods, t = combi.split("+") if combi != "+" else ["+"]
        t = t if len(t) == 1 else t.lower()
        if any(m.lower() not in K.MODS for m in mods) or (t not in K.SPECIAL and t not in K.CHARS):
            raise Refus(f"Touche inconnue : {combi}. Exemples : enter, ctrl+l, alt+left, " + " ".join(K.SPECIAL))
        code, m = (K.SPECIAL[t], 0) if t in K.SPECIAL else K.CHARS[t]
        for x in mods:
            m |= K.MODS[x.lower()]
        return [(code, m)]
    b.touches(suite)
    print("Appuyé.")


# --- applis -------------------------------------------------------------------------------------
def fenetres():
    b = Bureau()
    for w in b.f:
        print(("▶ " if w["devant"] else "  ") + f"{SHORT.get(w['app'].lower(), w['app'])}  {w['titre'][:80]}")
    if not b.f:
        print("Aucune : l'accueil est affiché.")


def ouvre(*nom):
    a = appli(" ".join(nom))
    b = Bureau()
    w = b.trouve(a)
    if w and a[0] != "bt":
        b.active(w)
        return print(f"{a[1]} est devant.")
    detache(a[4])
    for _ in range(40):
        time.sleep(.4)
        b.d.roundtrip()
        if b.trouve(a):
            time.sleep(.8)
            return print(f"{a[1]} est ouvert.")
    return print(f"{a[1]} se lance encore. Prends une photo dans quelques secondes.")


def devant(*nom):
    b, a = Bureau(), appli(" ".join(nom))
    w = b.trouve(a)
    if not w:
        raise Refus(f"{a[1]} n'est pas ouvert.")
    b.active(w)
    print(f"{a[1]} est devant.")


def ferme(*nom):
    b, a = Bureau(), appli(" ".join(nom))
    w = b.trouve(a)
    if not w:
        return print("Déjà fermé.")
    if w["app"] == mon_terminal():
        raise Refus("C'est ta propre fenêtre.")
    w["h"].close()
    b.d.roundtrip()
    return print(f"{a[1]} : fermeture demandée.")


def accueil():
    b = Bureau()
    for w in b.f:
        w["h"].set_minimized()
    b.d.roundtrip()
    print("Accueil affiché.")


def web(adresse):
    if not adresse.startswith(("http://", "https://")):
        if ":" in adresse.split("/")[0] and not adresse.split("/")[0].split(":")[1].isdigit():
            raise Refus("Seulement des adresses http ou https.")
        adresse = "https://" + adresse
    detache(["cyber-browser", adresse])
    print("La page s'ouvre. Prends une photo dans quelques secondes.")


# --- deck ---------------------------------------------------------------------------------------
def volume(v=None):
    if v is not None:
        lance("wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", f"{nombre(v, 0, 100):.0f}%")
    print(lance("wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@")[1])


def luminosite(v=None):
    from survie import commande
    r = commande.lumiere(None if v is None else nombre(v, 5, 100))
    print("Cet écran ne se règle pas." if r is None else f"Luminosité : {r} %")


def etat():
    import sysinfo
    n, t, (u, tot), d = sysinfo.network(), sysinfo.temp(), sysinfo.mem(), sysinfo.disk()
    print(f"Heure       {time.strftime('%A %d/%m/%Y %H:%M')}\nRéseau      {'Ethernet ' if n['eth'] else ''}{n['wifi'] or ''} {n['ip'] or 'hors ligne'}\n"
          f"Processeur  {'?' if t is None else f'{t:.0f} °C'}\nMémoire     {u:.1f} / {tot:.1f} Go\nDisque      {d[0]:.0f} / {d[1]:.0f} Go")
    e = telephone("etat", vide="{}")
    print("Téléphone   " + (dit_appel(e["appel"]) if e.get("appel") else e.get("message") or "aucune ligne réglée"))


ORDRES = {f.__name__: f for f in (photo, touche, glisse, defile, ecris, clavier, ouvre, web, fenetres, devant, ferme, accueil, appeler, raccrocher, touches,
                                  journal, contacts, contact, etat, volume, luminosite)}


def main(a):
    try:
        locale.setlocale(locale.LC_TIME, "")
    except locale.Error:
        pass
    f = ORDRES.get(a[0]) if a else None
    if not f:
        print(__doc__)
        return 0 if not a or a[0] in ("aide", "-h", "--help") else 2
    try:
        inspect.signature(f).bind(*a[1:])
    except TypeError:
        print("Il manque quelque chose, ou il y a un mot en trop :", shlex.join(a), "\nAide : cyber-mains")
        return 2
    try:
        f(*a[1:])
        return 0
    except Refus as e:
        print(e)
        return 1


if __name__ == "__main__":
    code = main(sys.argv[1:])
    sys.stdout.flush()
    os._exit(code)                   # sans passer par le ménage de Python : pywayland y plante une fois sur deux
