"""Pages de Cyber Zero. Usage : zero_pages.py pages|jeux|hasard [dossier des photos | graine]"""
import os
import random
import sys
import tempfile
import time
from pathlib import Path

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rootfs/usr")
sys.path.insert(0, R + "/lib/cyberos")
sys.dont_write_bytecode = True
os.environ.update(ZERO_DIR=tempfile.mkdtemp(), CYBEROS_SHARE=R + "/share/cyberos")
D = tempfile.mkdtemp()                     # rien de réel n'est lancé : ni sudo, ni son, ni réseau
for n, s in {"sudo": "exit 1", "aplay": "cat > /dev/null; sleep .2", "ir-ctl": "exit 1", "rtl_433": "echo '{\"model\":\"Oregon-THN132N\",\"id\":7,\"temperature_C\":21.4}'; sleep 1",
             "bluetoothctl": "[ $1 = show ] && echo 'Powered: yes' && exit; echo '[NEW] Device AA:BB:CC:DD:EE:01 Casque'; echo '[CHG] Device AA:BB:CC:DD:EE:01 RSSI: 0xffffffc8 (-56)'; echo '[NEW] Device AA:BB:CC:DD:EE:02 AA-BB-CC-DD-EE-02'",
             "nmcli": "echo 'Maison\\: étage:82:6:WPA2:AA\\:BB\\:CC\\:DD\\:EE\\:FF'; echo ':40:11::11\\:22\\:33\\:44\\:55\\:66'",
             "dtoverlay": "exit 0", "dtparam": "exit 1"}.items():
    Path(D, n).write_text("#!/bin/sh\n" + s + "\n")
    os.chmod(f"{D}/{n}", 0o755)
os.environ["PATH"] = D + ":" + os.environ["PATH"]
from zero import accueil, core, hw, ir, jeux, outils, radios, store  # noqa: E402

PARTIE, ARG = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""
SORTIE = Path(ARG) if ARG and PARTIE != "hasard" else None
bons = tot = 0


def v(nom, c):
    global bons, tot
    tot += 1
    bons += bool(c)
    print("ok  " if c else "RATÉ", nom)


DEBORDE, _texte = {}, core.Toile.texte


def surveille(self, x, y, t, police="FIN", c=1, ancre="g", taille=1):
    w = self.large(t, police, taille)
    x0 = x - (w // 2 if ancre == "c" else w if ancre == "d" else 0)
    if x0 < 0 or x0 + w > core.W + 1 or y > core.H:
        DEBORDE[sys._getframe(1).f_code.co_qualname] = (str(t), x0, x0 + w, y)
    return _texte(self, x, y, t, police, c, ancre, taille)


core.Toile.texte = surveille


def photo(a, nom):
    a.rends()
    if SORTIE:
        a.t.png(SORTIE / f"{nom}.png", 4)


a, b = accueil.demarre()
hw._puce = lambda: (_ for _ in ()).throw(hw.Absent("Le connecteur GPIO n'a pas été trouvé."))
for i in range(60):
    a.tic(.12)
b.etat = "WEB"


def pages():
    photo(a, "00-bureau")
    a.touche("ok")
    for i in range(10):
        photo(a, f"01-menu{i}")
        a.touche("bas")
    v("menu principal : 10 entrées, boucle", a.page.i == 0)

    # chaque menu, chaque entrée
    vus, ouv, notes = 0, 0, {}
    for i in range(10):
        a.page.i = i
        a.touche("ok")
        m = a.page
        photo(a, f"02-{i}")
        if isinstance(m, core.Menu):
            for j in range(len(m.l)):
                m.i = j
                nom = m.l[j][0]
                if len(m.l[j]) == 4:
                    continue
                a.touche("ok")
                for _ in range(8):
                    time.sleep(.02)
                    a.tic(.1)
                photo(a, f"03-{i}-{j:02}")
                notes[nom] = type(a.page).__name__
                vus, ouv = vus + 1, ouv + (a.page is not m)
                while a.page is not m:
                    a.retour()
        while a.page is not a.pile[1]:
            a.retour()
    v(f"toutes les entrées ouvrent une page ({ouv} / {vus})", vus == ouv)

    # modules absents : message avec branchement
    a.accueil()
    for nom, p in (("NFC", radios.nfc_lire), ("Sub-GHz", radios.Analyseur), ("iButton", radios.ibutton_lire), ("IR", radios.apprendre), ("I2C", radios.scan_i2c)):
        a.va(p())
        fin = time.time() + 5
        while type(a.page).__name__ in ("Attente", "Analyseur") and time.time() < fin:
            time.sleep(.05)
        v(f"{nom} sans module : explique", getattr(a.page, "titre", "") == "Module absent")
        photo(a, f"04-absent-{nom}")
        a.accueil()

    # parcours complet : badge USB, enregistrement, archive, favori, renommage, suppression
    a.va(radios.menu_rfid())
    a.touche("ok")
    for c in "0011259375\r":
        a.tape(c)
    v("badge par lecteur USB", a.page.titre == "Badge EM4100" and "11259375" in a.page.texte)
    photo(a, "05-badge")
    a.touche("droite")
    photo(a, "05-saisie")
    a.page.v = ""
    for c in "Garage<\r":
        a.tape(c)
    v("badge enregistré", a.page.titre == "Enregistré" and [p.name for p in store.liste("lfrfid")] == ["Garage_.rfid"])
    a.touche("ok")
    v("retour au menu RFID", a.page.titre == "RFID 125 kHz")
    a.accueil()
    a.touche("bas")
    for _ in range(3):
        a.touche("droite")
    v("archive : onglet RFID", a.page.ONGLETS[a.page.o] == "lfrfid" and len(a.page.m.l) == 1)
    photo(a, "06-archive")
    a.touche("ok")
    photo(a, "06-fichier")
    a.page.i = 1
    a.touche("ok")
    v("favori ajouté", len(radios.favoris()) == 1 and a.page.l[1][0] == "Enlever des favoris")
    a.page.i = 3
    a.touche("ok")
    a.page.v = "Portail"
    a.tape("\r")
    v("renommé, toujours favori", radios.favoris()[0].name == "Portail.rfid" and isinstance(a.page, radios.Archive))
    a.touche("ok")
    a.page.i = 4
    a.touche("ok")
    photo(a, "06-supprimer")
    a.touche("droite")
    v("supprimé, favori enlevé", not store.liste("lfrfid") and not radios.favoris() and isinstance(a.page, radios.Archive))
    a.accueil()

    # écran d'une télécommande, d'un signal radio, d'une carte
    ir.garde(store.nom_libre("infrared", "Salon"), [ir.Signal("Marche", "NEC", 4, 8), ir.Signal("Son +", "Samsung32", 7, 7)])
    a.va(radios.Telecommande(store.liste("infrared")[0]))
    photo(a, "07-telecommande")
    a.long("ok")
    photo(a, "07-bouton")
    a.touche("ok")
    a.page.v = "Power"
    a.tape("\r")
    v("bouton renommé", [s.nom for s in ir.lis(store.liste("infrared")[0])] == ["Power", "Son +"] and isinstance(a.page, radios.Telecommande))
    a.accueil()
    d = [350, -1050, 1050, -350] * 40
    a.va(radios.Signal(None, d, 433.92))
    photo(a, "08-signal")
    a.touche("ok")
    a.tape("\r")
    v("signal enregistré et relu", radios.Signal(store.liste("subghz")[0]).d == d and radios.Signal(store.liste("subghz")[0]).mhz == 433.92)
    a.accueil()
    F = type("F", (), {"niveau": -52.0, "top": (433.92, -48), "d": d, "seuil": -75, "mhz": 433.92, "enr": False, "err": None, "ferme": lambda s: None})
    for i, C in enumerate((radios.Analyseur, radios.LireRadio)):
        p = C()
        p.fabrique = F
        a.va(p)
        time.sleep(.05)
        for k in range(90):
            p.e.niveau = -90 + 40 * (k % 30 > 18) + random.random() * 4
            a.tic(.1)
        photo(a, f"09-radio{i}")
        if i:
            a.touche("ok")
            a.touche("ok")
            p.e.d = d
            v("rien entendu : le dit", a.page is p or "Rien" in a.page.titre)
        a.accueil()


    # universelle avec un émetteur simulé
    class E(list):
        pass


    ir.appareil, envois, vrai = lambda m: "/dev/x", E(), ir.envoie
    ir.envoie = lambda s, dev=None, fois=1: envois.append(s.nom)
    u = radios.Universelle("tv.ir", "Télé")
    u_n = len(u.s["Mute"])
    a.va(u)
    photo(a, "10-universelle")
    u.i = u.noms.index("Mute")
    a.touche("ok")
    time.sleep(.3)
    photo(a, "10-envoi")
    while u.en:
        time.sleep(.05)
    v(f"universelle : {u_n} signaux « muet » envoyés", len(envois) == u_n and set(envois) == {"Mute"})
    a.accueil()
    v("noms officiels : tout est traduit", all(n in radios.NOMS for f in ("tv.ir", "audio.ir", "projector.ir", "ac.ir") for n in radios.Universelle(f, "").s) or print({n for f in ("tv.ir", "audio.ir", "projector.ir", "ac.ir") for n in radios.Universelle(f, "").s} - set(radios.NOMS)))

    # outils
    v("TOTP : exemples officiels RFC 6238", [outils.totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", t, 8) for t in (59, 1111111109, 20000000000)] == ["94287082", "07081804", "65353130"])
    C = outils.Calculatrice.calcule
    v("calculatrice", [C("2+3*4"), C("(2+3)*4"), C("-5/2"), C("0.1+0.2"), C("2*-3")] == ["14", "20", "-2.5", "0.3", "-6"])
    v("EAN-13 : clé et longueur", outils.ean13("400638133393")[0] == "4006381333931" and len(outils.ean13("400638133393")[1]) == 95)
    v("morse", outils.MORSE["S"] == "..." and outils.MORSE["Q"] == "--.-" and outils.MORSE["0"] == "-----" and len(outils.MORSE) == 41)
    v("QR", len(outils.qr("https://www.raspberrypi.com")) == 25)
    store.ecris_json("codes.json", [{"nom": "Exemple", "cle": "JBSWY3DPEHPK3PXP"}])
    v("codes secrets lisibles par toi seul", oct((store.RACINE / "codes.json").stat().st_mode)[-3:] == "600")
    for nom, p in (("codes", outils.Codes()), ("qr", outils.Image1(outils.qr("https://www.raspberrypi.com"), "https://www.raspberrypi.com")), ("barres", outils.Barres(*outils.ean13("400638133393"))),
                   ("barres2", outils.Barres(*outils.code128("CyberOS"))), ("lecteur", outils.Lecteur(Path(R) / "share/cyberos/zero/musique/Frère Jacques.fmf"))):
        a.va(p)
        photo(a, "11-" + nom)
        a.accueil()
    v("musiques : toutes les notes comprises", all(len(outils.son.partition(store.lis_fff(p))) == store.dico(p)["Notes"].count(",") + 1 for p in (store.PARTAGE / "musique").glob("*.fmf")))
    p = outils.Dessin()
    a.va(p)
    p.glisse(10, 10, 100, 50)
    p.garde()
    v("dessin gardé et relu", outils.Dessin(store.liste("dessins")[0]).g == p.g)
    a.accueil()

    # verrou
    a.touche("haut")
    a.touche("ok")
    v("verrouillé", isinstance(a.page, accueil.Verrou) and store.lis_json("reglages.json", {})["verrou"])
    for _ in range(3):
        a.touche("retour")
    v("3 fois RETOUR ouvre", a.page is b)
    a.va(accueil.NouveauCode(b))
    for _ in range(2):
        for k in ("haut", "bas", "gauche", "droite"):
            a.touche(k)
        photo(a, "12-code")
        a.touche("ok")
    v("code enregistré", b.r["code"] and "hbgd" not in (store.RACINE / "reglages.json").read_text())
    a.accueil()
    b.verrouille()
    for k in ("haut", "haut", "haut", "haut", "ok"):
        a.touche(k)
    v("mauvais code refusé", isinstance(a.page, accueil.Verrou))
    photo(a, "12-verrou")
    a2, _b2 = accueil.demarre()
    v("toujours verrouillé si on relance", isinstance(a2.page, accueil.Verrou))
    radios._APP[0] = a
    for k in ("haut", "bas", "gauche", "droite", "ok"):
        a.touche(k)
    v("bon code ouvre", a.page is b)


def jouer():
    # jeux : joués au hasard jusqu'à la fin
    for nom, C in jeux.LISTE:
        random.seed(4)
        g = C()
        a.va(g)
        fins = 0
        for i in range(9000):
            if random.random() < .35:
                k = random.choice(core.TOUCHES[:5])
                a.tenues = {k}
                a.touche(k)
            a.tic(1 / (g.ips or 20))
            if i == 90:
                photo(a, "13-" + nom)
            if i % 40 == 0:
                a.rends()
            if g.fini:
                fins += 1
                photo(a, "14-" + nom)
                if fins > 4:
                    break
                a.touche("ok")
        a.tenues = set()
        v(f"jeu {nom} : {fins} parties finies, record {g.record}", fins)
        a.touche("retour") if g.fini else (a.touche("retour"), a.touche("retour"))
        v(f"jeu {nom} : on peut quitter", a.page is b)


def hasard():
    # appuis au hasard partout
    random.seed(int(ARG or 7))
    N = 12000
    types, file = set(), []
    a.apres = file.append                       # comme GLib.idle_add : une seule file
    ir.garde(store.nom_libre("infrared", "Salon"), [ir.Signal("Marche", "NEC", 4, 8)])
    store.ecris(store.nom_libre("subghz", "S"), store.fff(*hw.sub_champs(433.92, [350, -1050] * 90)))
    depart = [f for _n, f in jeux.LISTE + outils.LISTE] + [radios.Broches, radios.musiques, radios.menu_ir, lambda: accueil.NouveauCode(b)]
    depart += [lambda: radios.Telecommande(store.liste("infrared")[0]) if store.liste("infrared") else radios.menu_ir(),
               lambda: radios.Signal(store.liste("subghz")[0]) if store.liste("subghz") else radios.menu_ir(), lambda: accueil.MenuPrincipal(b)]
    for i in range(N):
        r = random.random()
        if i % 90 == 0:                       # on repart d'une page au hasard
            a.accueil()
            x = random.choice(depart)
            a.va(x() if callable(x) else x)
        if r < .86:
            a.touche(random.choice(core.TOUCHES + ("ok", "bas", "ok")))
        elif r < .9:
            a.long(random.choice(("ok", "retour", "haut")))
        elif r < .95:
            a.toucher(random.randrange(128), random.randrange(64))
        else:
            a.tape(random.choice("abz019 \b\r-(é"))
        if random.random() < .3:
            a.tic(.05)
            a.rends()
        while file:
            file.pop(0)()
        types.add(type(a.page).__name__)
        if isinstance(a.page, accueil.Verrou):
            b.r["code"] = None
            a.page.jusque = 0
            a.page.libere()
        if len(a.pile) > 12:
            a.accueil()
    v(f"{N} appuis au hasard sans plantage, {len(types)} sortes de pages", len(types) > 30)
    print("jamais vues au hasard :", sorted({c.__name__ for m in (core, radios, outils, accueil, jeux) for c in vars(m).values() if isinstance(c, type) and issubclass(c, core.Page)} - types))


{"pages": pages, "jeux": jouer, "hasard": hasard}[PARTIE]()
v("aucun texte ne sort de l'écran", not DEBORDE or print(DEBORDE))
print(f"RÉSULTAT {bons} / {tot}")
os._exit(bons != tot)
