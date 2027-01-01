#!/usr/bin/python3
"""Messagerie du mode alerte : usage normal, puis téléphones malveillants ou maladroits."""
import http.client, ipaddress, json, sys, tempfile, threading, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rootfs/usr/lib/cyberos")); sys.dont_write_bytecode = True
from survie import guides, serveur as S
d = tempfile.mkdtemp(); st = d + "/etat.json"; n = [0, 0]
def ok(nom, v):
    n[v := bool(v)] += 1
    if not v: print("RATÉ", nom)
def lance(): s = S.Serveur(("127.0.0.1", 0), S.Carnet(d, st)); threading.Thread(target=s.serve_forever, daemon=True).start(); return s
s = lance(); P = s.server_address[1]; C = s.carnet
def req(m, p, corps=None, src="127.0.0.1", **h):
    c = http.client.HTTPConnection("127.0.0.1", P, timeout=5, source_address=(src, 0))
    b = corps if isinstance(corps, (bytes, type(None))) else json.dumps(corps).encode()
    c.request(m, p, b, {"Host": "10.43.0.1", **({"Content-Type": "application/json"} if b is not None else {}), **{k.replace("_", "-"): v for k, v in h.items()}})
    r = c.getresponse(); x = r.read(); c.close(); return r, x
j = lambda t: json.loads(t[1])
ok("page", req("GET", "/")[0].status == 200 and b"<script src" in req("GET", "/")[1])
ok("rien d'extérieur", b"http" not in req("GET", "/")[1] and b"http" not in req("GET", "/page.js")[1])
ok("guides", j(req("GET", "/guides.json"))["guides"][0]["id"] == "numeros")
for h in ("captive.apple.com", "connectivitycheck.gstatic.com", "www.msftconnecttest.com"):
    r = req("GET", "/generate_204", Host=h)[0]; ok("page ouverte toute seule " + h, r.status == 302 and r.getheader("Location") == "http://10.43.0.1/")
ok("vide", j(req("GET", "/etat"))["messages"] == [])
m = j(req("POST", "/message", {"nom": "Léa", "texte": "Salut <b>toi</b>", "sos": False})); ok("message", m["id"] == 1 and m["texte"] == "Salut <b>toi</b>")
m = j(req("POST", "/message", {"nom": "", "texte": "", "sos": True})); ok("sos vide accepté", m["sos"] and m["nom"] == "Anonyme" and "aide" in m["texte"])
ok("statut", json.load(open(st)) == {"sos": 1, "dernier": 2})
e = j(req("GET", "/etat")); ok("rien de neuf", "messages" not in j(req("GET", f"/etat?rev={e['rev']}")))
ok("sos non booléen", j(req("POST", "/message", {"nom": "x", "texte": "y", "sos": "oui"}))["sos"] is False)
ok("vu", req("POST", "/vu", {"id": "tous"})[0].status == 200 and json.load(open(st))["sos"] == 0)
# mauvais usages
ok("vide refusé", req("POST", "/message", {"nom": "x", "texte": "  "})[0].status == 400)
for b in (b"{", b"[]", b"3", b"\xff\xfe", b"[" * 8000): ok("json cassé", req("POST", "/message", b)[0].status == 400)
ok("trop gros", req("POST", "/message", b"x" * 9000)[0].status == 413)
ok("autre format", req("POST", "/message", b"{}", Content_Type="text/plain")[0].status == 415)
ok("autre site", req("POST", "/message", {"texte": "a"}, Host="mechant.example")[0].status == 403)
m = j(req("POST", "/message", {"nom": "N" * 99, "texte": "a\x00b\u202ec" + "z" * 900})); ok("nettoyé", len(m["nom"]) == 30 and len(m["texte"]) == 500 and m["texte"].startswith("abcz"))
ok("types bizarres", req("POST", "/message", {"nom": {"a": 1}, "texte": [1, 2]})[0].status == 200)
for p in ("/../../etc/passwd", "/messages.json", "/%2e%2e/etc/shadow"): ok("chemin " + p, req("GET", p)[0].status == 404)
for q in ("?rev=abc", "?rev=-1", "?rev=" + "9" * 50, "?rev=²", "?x"): ok("rev " + q, "messages" in j(req("GET", "/etat" + q.replace("²", "%C2%B2"))))
# un téléphone (adresse du réseau d'alerte), puis quelqu'un d'ailleurs
vrai = S.ipaddress.ip_address; qui = ["10.43.0.20"]
S.ipaddress.ip_address = lambda x: vrai(qui[0])
ok("téléphone lit", req("GET", "/etat")[0].status == 200)
ok("téléphone n'efface pas", req("POST", "/efface", {})[0].status == 403 and req("POST", "/vu", {"id": "tous"})[0].status == 403)
codes = [req("POST", "/message", {"nom": "spam", "texte": str(i)})[0].status for i in range(25)]; ok("inondation freinée", codes.count(200) == 20 and codes[-1] == 429)
qui[0] = "192.168.1.5"; ok("autre réseau refusé", req("GET", "/")[0].status == 403 and req("POST", "/message", {"texte": "a"})[0].status == 403)
S.ipaddress.ip_address = vrai
# beaucoup de monde à la fois, et gardes
err = []
def foule(i):
    try:
        assert req("GET", "/etat")[0].status == 200 and req("POST", "/message", {"nom": f"p{i}", "texte": "coucou"})[0].status == 200
    except Exception as x: err.append(repr(x))
T = [threading.Thread(target=foule, args=(i,)) for i in range(60)]; [t.start() for t in T]; [t.join() for t in T]; ok(f"60 appareils ensemble {err[:2]}", not err)
ids = [m["id"] for m in C.lire]; ok("numéros uniques", len(ids) == len(set(ids)))
C.ajoute("Paul", "au secours", True); [C.ajoute("x", str(i), False) for i in range(520)]
ok("500 gardés, SOS jamais perdu", len(C.lire) == 500 and any(m["texte"] == "au secours" for m in C.lire))
s.shutdown(); s2 = S.Carnet(d, st); ok("après coupure", len(s2.lire) == 500 and s2.n == C.n and json.load(open(st))["sos"] == 1)
Path(d, "messages.json").write_text('{"cass'); ok("fichier abîmé", S.Carnet(d, st).lire == [])
Path(d, "messages.json").write_text('[1,{"id":1}]'); ok("fichier bizarre", S.Carnet(d, st).lire == [])
ids = [g["id"] for g in guides.GUIDES["guides"]]; ok("guides uniques", len(ids) == len(set(ids)) and all(p["lignes"] for g in guides.GUIDES["guides"] for p in g["parties"]))
print("RÉSULTAT", n[1], "/", sum(n)); sys.exit(n[0] > 0)
