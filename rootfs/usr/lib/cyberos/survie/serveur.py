#!/usr/bin/python3
"""Serveur du mode alerte : messages et SOS entre les appareils reliés au Wi-Fi du deck. Sans Internet.

Lancé par cyberos-alerte.service, sous l'utilisateur cyber. Seuls le deck lui-même et son réseau 10.43.0.0/24 sont servis.
Ce que les téléphones envoient n'est jamais exécuté ni interprété : du texte court, affiché tel quel."""
import http.server
import ipaddress
import json
import os
import secrets
import socket
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from survie import guides, page  # noqa: E402

ADRESSE = "10.43.0.1"
RESEAU = ipaddress.ip_network("10.43.0.0/24")
MAX_CORPS, MAX_TEXTE, MAX_NOM, GARDES, PAR_MINUTE = 8192, 500, 30, 500, 20


def propre(t, n):
    """Texte court, sans caractères de contrôle ni d'inversion du sens de lecture."""
    t = "".join(c for c in str(t) if c in "\n" or (c.isprintable() and c not in "\u202a\u202b\u202d\u202e\u2066\u2067\u2068"))
    return t.strip()[:n]


class Carnet:
    """Messages gardés sur la carte : ils survivent à une coupure de courant."""

    def __init__(self, dossier, statut=None):
        self.f, self.statut = Path(dossier) / "messages.json", Path(statut) if statut else None
        self.v, self.lire, self.passages = threading.Lock(), [], {}
        try:
            self.lire = [m for m in json.loads(self.f.read_text()) if isinstance(m, dict) and {"id", "nom", "texte", "sos", "vu", "quand"} <= m.keys()]
        except (OSError, ValueError):
            pass
        self.n = max((m["id"] for m in self.lire), default=0)
        self.rev = secrets.randbelow(10 ** 9) + 1      # différent à chaque démarrage : les pages ouvertes se remettent à jour
        self.ecris()

    def ecris(self):
        tmp = self.f.with_suffix(".tmp")
        with open(tmp, "w") as f:
            json.dump(self.lire, f, ensure_ascii=False)
            f.flush()
            os.fsync(f.fileno())
        tmp.replace(self.f)
        if self.statut:
            s = self.statut.with_suffix(".tmp")
            s.write_text(json.dumps({"sos": sum(m["sos"] and not m["vu"] for m in self.lire), "dernier": self.n}))
            s.replace(self.statut)

    def trop(self, ip):
        now = time.monotonic()
        with self.v:
            p = self.passages[ip] = [t for t in self.passages.get(ip, []) if now - t < 60]
            if len(p) >= PAR_MINUTE:
                return True
            p.append(now)
            return False

    def ajoute(self, nom, texte, sos):
        with self.v:
            self.n += 1
            self.rev += 1
            m = {"id": self.n, "nom": nom, "texte": texte, "sos": sos, "vu": False, "quand": int(time.time())}
            self.lire.append(m)
            while len(self.lire) > GARDES:      # un SOS pas encore vu ne s'efface jamais avant un message normal
                self.lire.remove(next((x for x in self.lire if not x["sos"] or x["vu"]), self.lire[0]))
            self.ecris()
            return m

    def vu(self, ident):
        with self.v:
            for m in self.lire:
                if m["id"] == ident or ident == "tous":
                    m["vu"] = True
            self.rev += 1
            self.ecris()

    def efface(self):
        with self.v:
            self.lire = []
            self.rev += 1
            self.ecris()

    def etat(self, rev):
        with self.v:
            return {"rev": self.rev, "maintenant": int(time.time()), **({} if rev == self.rev else {"messages": [dict(m) for m in self.lire]})}


class Requete(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version, sys_version = "CyberOS", ""
    timeout = 15

    def log_message(self, *_):
        pass

    def locale(self):
        return ipaddress.ip_address(self.client_address[0]).is_loopback

    def permis(self):
        ip = ipaddress.ip_address(self.client_address[0])
        return ip.is_loopback or ip in RESEAU

    def rends(self, code, corps=b"", genre="application/json", **entetes):
        if not isinstance(corps, bytes):
            corps = json.dumps(corps, ensure_ascii=False).encode()
        self.send_response(code)
        self.send_header("Content-Type", genre + "; charset=utf-8")
        self.send_header("Content-Length", str(len(corps)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'self'; connect-src 'self'; "
                                                    "base-uri 'none'; form-action 'none'; frame-ancestors 'none'")
        for k, v in entetes.items():
            self.send_header(k, v)
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(corps)

    def refuse(self, code, texte):
        self.close_connection = True
        self.rends(code, {"erreur": texte})

    def chez_nous(self):
        h = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return h in (ADRESSE, "127.0.0.1", "localhost")

    def do_GET(self):
        if not self.permis():
            return self.refuse(403, "Réservé au Wi-Fi du deck.")
        if not self.chez_nous():
            # les téléphones testent Internet en entrant sur un Wi-Fi : cette réponse leur fait ouvrir la page toute seule
            return self.rends(302, b"", "text/html", Location=f"http://{ADRESSE}/")
        chemin, _, q = self.path.partition("?")
        if chemin == "/":
            return self.rends(200, page.HTML.encode(), "text/html")
        if chemin == "/page.js":
            return self.rends(200, page.JS.encode(), "text/javascript")
        if chemin == "/guides.json":
            return self.rends(200, guides.GUIDES)
        if chemin == "/etat":
            rev = q[4:] if q.startswith("rev=") else ""
            return self.rends(200, self.server.carnet.etat(int(rev) if rev.isascii() and rev.isdigit() and len(rev) < 12 else 0))
        return self.refuse(404, "Page inconnue.")

    do_HEAD = do_GET

    def do_POST(self):
        c = self.server.carnet
        if not self.permis() or not self.chez_nous():
            return self.refuse(403, "Réservé au Wi-Fi du deck.")
        if (self.headers.get("Content-Type") or "").split(";")[0].strip() != "application/json":
            return self.refuse(415, "Format refusé.")      # un autre site ouvert sur le téléphone ne peut pas écrire à sa place
        n = self.headers.get("Content-Length") or ""
        if not (n.isascii() and n.isdigit()) or len(n) > 6 or int(n) > MAX_CORPS:
            return self.refuse(413, "Message trop long.")
        try:
            d = json.loads(self.rfile.read(int(n)))
            assert isinstance(d, dict)
        except (ValueError, AssertionError, RecursionError):
            return self.refuse(400, "Message illisible.")
        if self.path == "/message":
            if not self.locale() and c.trop(self.client_address[0]):
                return self.refuse(429, "Doucement : attends une minute.")
            sos = d.get("sos") is True
            nom, texte = propre(d.get("nom", ""), MAX_NOM).replace("\n", " ") or "Anonyme", propre(d.get("texte", ""), MAX_TEXTE)
            if not texte and not sos:
                return self.refuse(400, "Écris quelque chose.")
            return self.rends(200, c.ajoute(nom, texte or "J'ai besoin d'aide !", sos))
        if self.path in ("/vu", "/efface"):       # seulement depuis le deck
            if not self.locale():
                return self.refuse(403, "Seulement depuis le deck.")
            c.efface() if self.path == "/efface" else c.vu(d.get("id"))
            return self.rends(200, {"ok": True})
        return self.refuse(404, "Page inconnue.")


class Serveur(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True
    request_queue_size = 64

    def __init__(self, adresse, carnet):
        self.carnet, self.places = carnet, threading.BoundedSemaphore(80)
        super().__init__(adresse, Requete)

    def process_request(self, request, client_address):
        if not self.places.acquire(blocking=False):       # trop de monde d'un coup : on ferme plutôt que de saturer le deck
            return self.shutdown_request(request)
        try:
            return super().process_request(request, client_address)
        except BaseException:
            self.places.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self.places.release()

    def handle_error(self, *_):       # un téléphone qui part en cours de route n'est pas une panne
        if not isinstance(sys.exc_info()[1], (OSError, socket.timeout)):
            super().handle_error(*_)


if __name__ == "__main__":
    etat = os.environ.get("STATE_DIRECTORY", "/tmp")
    run = os.environ.get("RUNTIME_DIRECTORY")
    s = Serveur(("0.0.0.0", int(os.environ.get("PORT", 80))), Carnet(etat, run and run + "/etat.json"))
    s.serve_forever()
