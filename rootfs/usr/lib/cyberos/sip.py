"""Téléphone, côté ligne : réglages, recherche de la box, pilotage de baresip (moteur d'appel SIP)."""
import concurrent.futures
import ipaddress
import json
import os
import re
import secrets
import socket
import subprocess
import time
import urllib.error
import urllib.parse
import urllib.request

from common import CONF_DIR, GLib
import sysinfo

DIR = CONF_DIR / "telephone"
PORT_BOITIER = 5060          # port sur lequel le boîtier nous appelle
MOI = "cyberos"              # notre nom auprès du boîtier

# --- fichiers ---------------------------------------------------------------------------


def lire(nom, defaut):
    try:
        return json.loads((DIR / f"{nom}.json").read_text())
    except (OSError, ValueError):
        return defaut


def ecrire(nom, val):
    prive(f"{nom}.json", json.dumps(val, ensure_ascii=False, indent=1))


def prive(nom, texte):
    """Écrit un fichier lisible par cyber seulement (il peut contenir le mot de passe de la ligne)."""
    DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    tmp = DIR / (nom + ".tmp")
    tmp.unlink(missing_ok=True)
    with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(texte)
    tmp.replace(DIR / nom)


# --- numéros ----------------------------------------------------------------------------


def numero(texte, pays=None):
    """« +33 6 12.34 » -> « 0033612 34 » : ce que la ligne sait composer (chiffres, * et #)."""
    t = re.sub(r"\(0\)", "", urllib.parse.unquote(texte or ""))
    t = re.sub(r"^\s*(tel|sip|callto):(//)?", "", t, flags=re.I).split("@")[0].split(";")[0]
    plus = t.strip().startswith("+")
    n = re.sub(r"[^0-9*#]", "", t)
    if plus and n:
        pays = pays or sysinfo._read("/etc/cyberos/country", "FR")
        n = ("011" if pays in ("US", "CA") else "00") + n
    return n[:40]


def joli(n):
    """0612345678 -> 06 12 34 56 78 (les autres longueurs restent telles quelles)."""
    return " ".join(re.findall("..", n)) if re.fullmatch(r"0\d{9}", n or "") else n


def meme(a, b):
    """Même correspondant, avec ou sans indicatif."""
    a, b = numero(a), numero(b)
    return bool(a) and (a == b or (min(len(a), len(b)) >= 9 and a[-9:] == b[-9:]))


def ordinaire(n):
    """Vrai pour un fixe ou un mobile du pays. Faux pour tout le reste : urgences, numéros surtaxés, étranger, codes * et #."""
    return bool(re.fullmatch(r"0(?!8|90)[1-9]\d{7,8}", n or ""))


# --- ligne ------------------------------------------------------------------------------


def verifier(c):
    """Nettoie les réglages saisis ; lève ValueError avec une phrase claire."""
    c = {k: (v.strip() if isinstance(v, str) and k != "mdp" else v) for k, v in c.items()}
    c["serveur"] = re.sub(r"^(sips?:|https?://)", "", c.get("serveur", "")).strip("/")
    if not re.fullmatch(r"[A-Za-z0-9]([A-Za-z0-9.-]*[A-Za-z0-9])?(:\d{1,5})?", c["serveur"]):
        raise ValueError("Il manque l'adresse." if not c["serveur"] else "Cette adresse n'est pas valable.")
    if c["type"] == "boitier":
        if ":" not in c["serveur"]:
            c["serveur"] += ":5062"
        return {**c, "user": MOI, "auth": "", "mdp": "", "proxy": "", "transport": "udp"}
    c["user"] = c.get("user", "").removeprefix("sip:").split("@")[0]
    if not c["user"]:
        raise ValueError("Il manque l'identifiant.")
    for k, nom in (("user", "L'identifiant"), ("auth", "Le nom d'authentification")):
        if re.search(r'[\s"<>;,@]', c.get(k, "")):
            raise ValueError(f"{nom} contient un caractère interdit.")
    if not c.get("mdp"):
        raise ValueError("Il manque le mot de passe de la ligne.")
    if re.search(r'["\x00-\x1f\x7f]', c["mdp"]):
        raise ValueError("Le mot de passe ne peut pas contenir de guillemets. Choisis-en un autre dans la box.")
    c["proxy"] = re.sub(r"^sips?:", "", c.get("proxy", ""))
    if c["proxy"] and not re.fullmatch(r"[A-Za-z0-9.-]+(:\d{1,5})?", c["proxy"]):
        raise ValueError("Le proxy n'est pas valable.")
    c["transport"] = c.get("transport") if c.get("transport") in ("udp", "tcp", "tls") else "udp"
    return c


def _t(c):
    return "" if c["transport"] == "udp" else ";transport=" + c["transport"]


def compte(c):
    """Description de la ligne pour baresip."""
    if c["type"] == "boitier":
        return f'"CyberOS" <sip:{c["user"]}@{c["serveur"]}>;regint=0'
    ligne = (f'<sip:{c["user"]}@{c["serveur"]}{_t(c)}>;auth_user={c.get("auth") or c["user"]}'
             f';auth_pass="{c["mdp"]}";regint=300')
    if c.get("proxy"):
        ligne += f';outbound="sip:{c["proxy"]}{_t(c)}"'
    return ligne


def config(c, port):
    ecoute = PORT_BOITIER if c["type"] == "boitier" else 0
    son = os.environ.get("CYBEROS_SON", "alsa,default")
    entree = os.environ.get("CYBEROS_MICRO", son)
    mods = {"alsa.so"} | {x.split(",")[0] + ".so" for x in (son, entree)}
    return "\n".join([
        "poll_method epoll", f"sip_listen 0.0.0.0:{ecoute}", "sip_cafile /etc/ssl/certs/ca-certificates.crt",
        "sip_verify_server yes", "call_local_timeout 120", "call_max_calls 1", "audio_path /usr/share/baresip",
        f"audio_player {son}", f"audio_source {entree}", f"audio_alert {son}", "ausrc_srate 48000", "auplay_srate 48000",
        "ausrc_channels 1", "auplay_channels 1", "rtp_tos 184", "rtcp_mux no", "jitter_buffer_delay 5-10", "rtp_stats no",
        "module_path /usr/lib/baresip/modules", "module g722.so", "module g711.so", *(f"module {m}" for m in sorted(mods)),
        "module_tmp account.so", "module_app menu.so", "module_app ctrl_tcp.so", f"ctrl_tcp_listen 127.0.0.1:{port}", ""])


ERREURS = (
    (r"^(401|403|407)", "La box refuse l'identifiant ou le mot de passe."),
    (r"^404", "La box ne connaît pas cet identifiant."),
    (r"^(5\d\d|6\d\d)", "La box répond, mais sa ligne ne marche pas ({p})."),
    (r"timed? ?out|unreachable|refused|no route|host", "La box ne répond pas à cette adresse."),
)
FINS = (
    (r"^(486|600|603)", "Occupé."), (r"^(404|484|604|410)", "Numéro non attribué."), (r"^(480|408|487)|timed? ?out", "Pas de réponse."),
    (r"^(401|403|407)", "Appel refusé par la box."), (r"^(4|5|6)\d\d", "La ligne n'a pas pu passer l'appel ({p})."),
    (r"unreachable|refused|no route|host", "La box ou le boîtier ne répond pas."),
)


def traduire(table, p):
    return next((t.format(p=p) for r, t in table if re.search(r, p or "", re.I)), None)


class Ligne:
    """Lance baresip, garde la ligne enregistrée et suit l'appel en cours."""

    def __init__(self, change):
        self.change = change          # change(quoi) : "ligne", "appel", "entrant" ou "fin"
        self.c = self.proc = self.s = self.appel = None
        self.etat, self.msg = "vide", ""      # vide | attente | ok | erreur
        self.buf, self.ip, self.essai = b"", "", 0
        self.recharger()
        GLib.timeout_add_seconds(10, self.surveiller)

    # réglages ---------------------------------------------------------------------------
    def recharger(self):
        self.c = lire("ligne", None)
        self.arreter()
        if self.c:
            self.demarrer()
        else:
            self.dire("vide", "")

    def dire(self, etat, msg):
        if (etat, msg) != (self.etat, self.msg):
            self.etat, self.msg = etat, msg
            self.change("ligne")

    # processus --------------------------------------------------------------------------
    def demarrer(self):
        self.ip = mon_ip(self.c["serveur"])
        if not self.ip:
            return self.dire("erreur", "Pas de réseau : branche le câble Ethernet ou connecte le Wi-Fi.")
        self.dire("attente", "Connexion à la ligne…")
        with socket.socket() as t:
            t.bind(("127.0.0.1", 0))
            port = t.getsockname()[1]
        prive("config", config(self.c, port))
        prive("accounts", "# la ligne est créée à la connexion, voir sip.py\n")
        try:
            self.proc = p = subprocess.Popen(["setpriv", "--pdeathsig", "TERM", "baresip", "-4", "-f", str(DIR)], stdin=subprocess.DEVNULL,
                                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        except OSError as e:
            return self.dire("erreur", f"Moteur d'appel introuvable : {e}")
        GLib.child_watch_add(GLib.PRIORITY_DEFAULT, p.pid, self._mort, p)
        GLib.timeout_add(250, self._joindre, p, port, time.monotonic() + 20)
        return None

    def arreter(self, quitter=False):
        if self.s:
            self.s.close()
        p, self.s, self.proc, self.buf = self.proc, None, None, b""
        if p:
            p.terminate()                     # le moteur prévient la box puis s'arrête ; sinon on force

            def forcer():
                if p.poll() is None:
                    p.kill()
                return False
            if quitter:
                fin = time.monotonic() + 2
                while p.poll() is None and time.monotonic() < fin:
                    time.sleep(.05)
                forcer()
            else:
                GLib.timeout_add(2500, forcer)
        if self.appel:
            self._fin("")

    def _mort(self, _pid, _st, p):
        if p is self.proc:                    # pas voulu : on relance
            self.arreter()
            self.dire("erreur", "Le moteur d'appel s'est arrêté, je le relance.")
            self.essai = time.monotonic() + 5

    def _joindre(self, p, port, limite):
        if p is not self.proc:
            return False
        try:
            s = socket.create_connection(("127.0.0.1", port), 1)
        except OSError:
            if time.monotonic() < limite:
                return True
            self.arreter()
            self.essai = time.monotonic() + 5
            self.dire("erreur", "Le moteur d'appel ne démarre pas.")
            return False
        s.setblocking(False)
        self.s = s
        GLib.io_add_watch(s.fileno(), GLib.PRIORITY_DEFAULT, GLib.IO_IN | GLib.IO_HUP | GLib.IO_ERR, self._lire, s)
        self.cmd("uanew", compte(self.c))
        if self.c["type"] == "boitier":
            self._joindre_boitier()
        return False

    def surveiller(self):
        """Toutes les 10 s : suit les changements de réseau et la présence du boîtier."""
        if not self.c or self.appel:
            return True
        ip = mon_ip(self.c["serveur"])
        if ip != self.ip or (self.proc is None and time.monotonic() > self.essai):
            self.arreter()
            self.demarrer()
        elif self.s and self.c["type"] == "boitier":
            self._joindre_boitier()
        return True

    def _joindre_boitier(self):
        from common import bg
        c, (h, _, p) = self.c, self.c["serveur"].partition(":")

        def fini(r):
            if c is self.c and self.s:
                self.dire(*(("ok", "Ligne prête, par le boîtier.") if r and not isinstance(r, Exception) else
                            ("erreur", "Le boîtier ne répond pas à cette adresse.")))
        bg(lambda: sonder([h], [int(p)], 2.5), fini)

    # dialogue JSON (format « netstring ») -------------------------------------------------
    def cmd(self, commande, params=None):
        if not self.s:
            return
        b = json.dumps({"command": commande, "token": commande, **({"params": params} if params else {})}, ensure_ascii=False).encode()
        try:
            self.s.sendall(b"%d:%s," % (len(b), b))
        except OSError:
            pass

    def _lire(self, _fd, cond, s):
        if s is not self.s:
            return False
        try:
            d = s.recv(65536)
        except BlockingIOError:
            return True
        except OSError:
            d = b""
        if not d:
            return False                      # baresip s'arrête : _mort s'en occupe
        self.buf += d
        while s is self.s and b":" in self.buf:
            n, reste = self.buf.split(b":", 1)
            if not n.isdigit():
                self.buf = b""
                break
            if len(reste) <= int(n):
                break
            self.buf = reste[int(n) + 1:]
            try:
                self._message(json.loads(reste[:int(n)].decode(errors="replace")))
            except ValueError:
                pass
        return s is self.s

    def _message(self, m):
        t, p = m.get("type", ""), m.get("param", "")
        if m.get("response") and m.get("token") == "dial" and not m.get("ok") and self.appel:
            return self._fin("La ligne n'a pas pu passer l'appel.")
        if t == "REGISTER_OK":
            self.dire("ok", "Ligne prête.")
        elif t == "REGISTER_FAIL":
            self.dire("erreur", traduire(ERREURS, p) or f"La box ne répond pas ({p}).")
        elif t == "CALL_INCOMING" and not self.appel:
            num = urllib.parse.unquote(m.get("peeruri", "").split(":", 1)[-1].split("@")[0])
            nom = m.get("peerdisplayname", "")
            if "anonym" in num.lower() or num == MOI:
                num = ""
            self.appel = {"sens": "entrant", "num": num, "nom": "" if meme(nom, num) or "anonym" in nom.lower() else nom,
                          "id": m.get("id"), "etat": "sonne", "t": time.time(), "debut": None}
            self.change("entrant")
        elif self.appel and self.appel["id"] in (None, m.get("id")):
            a = self.appel
            if t == "CALL_RINGING" or t == "CALL_PROGRESS":
                a.update(id=m.get("id"), etat="sonne")
                self.change("appel")
            elif t == "CALL_ESTABLISHED":
                a.update(id=m.get("id"), etat="parle", debut=time.monotonic())
                self.change("appel")
            elif t == "CALL_CLOSED":
                self._fin(p)
        return None

    # appels -------------------------------------------------------------------------------
    def appeler(self, num):
        n = numero(num)
        if not n or self.appel or self.etat != "ok":
            return False
        self.appel = {"sens": "sortant", "num": n, "nom": "", "id": None, "etat": "appel", "t": time.time(), "debut": None}
        self.cmd("dial", f"sip:{urllib.parse.quote(n, safe='*')}@{self.c['serveur']}{_t(self.c)}")
        self.change("appel")
        return True

    def decrocher(self):
        if self.appel and self.appel["etat"] == "sonne" and self.appel["sens"] == "entrant":
            self.appel["etat"] = "decroche"
            self.cmd("accept")

    def raccrocher(self):
        if self.appel:
            self.appel["voulu"] = True
            self.cmd("hangup")
            a = self.appel                    # pas de confirmation : le moteur est bloqué, on le relance
            GLib.timeout_add(3000, lambda: (a is self.appel and self.recharger(), False)[1])

    def touche(self, c):
        self.cmd("sndcode", c)

    def micro(self):
        self.cmd("mute")

    def _fin(self, p):
        a, self.appel = self.appel, None
        a["duree"] = int(time.monotonic() - a["debut"]) if a["debut"] else 0
        a["manque"] = a["sens"] == "entrant" and not a["debut"] and not a.get("voulu")
        a["fin"] = "" if a.get("voulu") or a["debut"] or a["sens"] == "entrant" else (traduire(FINS, p) or p or "Appel terminé.")
        j = lire("journal", [])
        j.insert(0, {k: a[k] for k in ("sens", "num", "nom", "t", "duree", "manque")})
        ecrire("journal", j[:200])
        self.dernier = a
        self.change("fin")


# --- recherche de la box et du boîtier -----------------------------------------------------


def mon_ip(serveur=""):
    """Notre adresse sur le réseau qui mène à ce serveur ("" si pas de réseau)."""
    h = serveur.partition(":")[0]
    try:
        ipaddress.ip_address(h)
    except ValueError:
        h = sysinfo.gateway() or "1.1.1.1"
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect((h, 9))
            return s.getsockname()[0]
        except OSError:
            return ""


def presents(ip):
    """Appareils allumés sur notre réseau (le système note leur adresse matérielle dès qu'on leur écrit)."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setblocking(False)
        for i, h in enumerate(ipaddress.ip_network(f"{ip}/24", strict=False).hosts()):
            try:
                s.sendto(b"", (str(h), 9))
            except OSError:
                pass
            if i % 64 == 63:
                time.sleep(.15)
    time.sleep(1.2)
    r = subprocess.run(["ip", "-4", "neigh"], capture_output=True, text=True, timeout=5).stdout
    return [x.split()[0] for x in r.splitlines() if " lladdr " in x and x.split()[0] != ip][:254]


def sonder(ips, ports, attente=2.0):
    """Envoie « tu parles SIP ? » (OPTIONS) et renvoie [(ip, port, nom de l'appareil)]."""
    vus = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.bind(("0.0.0.0", 0))
        lp = s.getsockname()[1]
        moi = mon_ip(ips[0])                  # tous les appareils cherchés sont du même côté
        for _tour in range(2):
            for ip in ips:
                for port in ports:
                    if (ip, port) in vus or not moi:
                        continue
                    r = secrets.token_hex(6)
                    m = (f"OPTIONS sip:{ip}:{port} SIP/2.0\r\nVia: SIP/2.0/UDP {moi}:{lp};branch=z9hG4bK{r};rport\r\nMax-Forwards: 70\r\n"
                         f"From: <sip:{MOI}@{moi}>;tag={r}\r\nTo: <sip:{ip}:{port}>\r\nCall-ID: {r}@{moi}\r\nCSeq: 1 OPTIONS\r\n"
                         f"Contact: <sip:{MOI}@{moi}:{lp}>\r\nAccept: application/sdp\r\nContent-Length: 0\r\n\r\n")
                    try:
                        s.sendto(m.encode(), (ip, port))
                    except OSError:
                        pass
            fin = time.monotonic() + attente / 2
            while (reste := fin - time.monotonic()) > 0:
                s.settimeout(reste)
                try:
                    d, (ip, port) = s.recvfrom(4096)
                except OSError:
                    break
                if d.startswith(b"SIP/2.0"):
                    a = re.search(rb"^(?:Server|User-Agent):\s*([^\r\n]+)", d, re.M | re.I)
                    vus[(ip, port)] = a.group(1).decode(errors="replace")[:60] if a else ""
            if len(vus) == len(ips) * len(ports):
                break
    return [(ip, port, nom) for (ip, port), nom in sorted(vus.items())]


MARQUES = (("fritz", r"fritz"), ("swisscom", r"swisscom|internet-?box"), ("free", r"freebox"), ("orange", r"livebox|\borange\b"),
           ("sfr", r"\bsfr\b|neufbox|\bred by"), ("bouygues", r"bbox|bouygues"))
NOMS = {"fritz": "FRITZ!Box", "swisscom": "Internet-Box Swisscom", "free": "Freebox", "orange": "Livebox", "sfr": "box SFR", "bouygues": "Bbox"}


def marque(gw):
    """Reconnaît la box à sa page d'accueil. None si inconnue."""
    class Pas(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, *_a):      # la redirection donne souvent le nom de la box
            return None
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}), Pas)

    def page(chemin):
        try:
            with op.open(f"http://{gw}{chemin}", timeout=3) as r:
                return str(r.headers) + r.read(40000).decode(errors="replace")
        except urllib.error.HTTPError as e:
            return str(e.headers)
        except (OSError, ValueError):
            return ""
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        t = "\n".join(ex.map(page, ("/", "/api_version")))
    return next((k for k, r in MARQUES if re.search(r, t, re.I)), None)


def chercher():
    """{'gw', 'ip', 'marque', 'box': adresse SIP de la box|None, 'boitier': adresse|None, 'autres': [...]}"""
    gw = sysinfo.gateway()
    ip = mon_ip(gw or "1.1.1.1")
    r = {"gw": gw, "ip": ip, "marque": None, "box": None, "boitier": None, "autres": []}
    if not ip:
        return r
    with concurrent.futures.ThreadPoolExecutor(2) as ex:
        fm = ex.submit(marque, gw) if gw else None
        voisins = presents(ip)
        vus = sonder(voisins + ([gw] if gw and gw not in voisins else []), [5060, 5061, 5062]) if voisins or gw else []
        r["marque"] = fm.result() if fm else None
    for h, port, nom in vus:
        if h == gw:
            r["marque"] = r["marque"] or next((k for k, e in MARQUES if re.search(e, nom, re.I)), None)
            r["box"] = r["box"] or (h if port == 5060 else f"{h}:{port}")
        elif re.search(r"grandstream|HT-?8|handytone", nom, re.I):
            r["boitier"] = f"{h}:5062"        # port de la prise « ligne »
        elif re.search(r"SPA3102|SPA-?232|linksys|sipura|obihai", nom, re.I):
            r["boitier"] = f"{h}:5061"
        else:
            r["autres"].append((f"{h}:{port}", nom))
    return r
