#!/usr/bin/python3
"""Filme l'émulateur : garde chaque image qui change et note les appuis.
   filmer.py serve DOSSIER            (en arrière-plan)
   filmer.py "tap X Y" "wait 3" "shot nom" "drag X Y ms" ...   (coordonnées 1280x800)"""
import json, os, socket, sys, threading, time, zlib
CMD = "/tmp/qt/film"
if sys.argv[1] != "serve":
    s = socket.socket(socket.AF_UNIX); s.connect(CMD); f = s.makefile("rw")
    for a in sys.argv[1:]:
        f.write(a + "\n"); f.flush(); print(a, "->", f.readline().strip())
    sys.exit()
from PIL import Image
D = sys.argv[2]; os.makedirs(D + "/frames", exist_ok=True)
q = socket.socket(socket.AF_UNIX); q.connect("/tmp/qt/qmp"); qf = q.makefile("rw"); lock = threading.Lock()
def cmd(c, **a):
    with lock:
        qf.write(json.dumps({"execute": c, "arguments": a}) + "\n"); qf.flush()
        while True:
            r = json.loads(qf.readline())
            if "return" in r or "error" in r: return r
qf.readline(); cmd("qmp_capabilities")
log = open(D + "/log.jsonl", "a"); last = None; n = len(os.listdir(D + "/frames")); rec = threading.Event(); rec.set(); glock = threading.Lock()
def grab():
    with glock:
        cmd("screendump", filename="/tmp/qt/f.ppm"); return Image.open("/tmp/qt/f.ppm").copy()
def note(**k): log.write(json.dumps(k) + "\n"); log.flush()
def loop():
    global last, n, cur_im
    while True:
        rec.wait(); t = time.time(); im = grab(); cur_im = im; h = zlib.crc32(im.tobytes())
        if h != last:
            last = h; p = f"{D}/frames/{n:06d}.jpg"; im.rotate(90, expand=True).save(p, quality=92); note(t=t, frame=p); n += 1
        time.sleep(max(.25, .4 - (time.time() - t)))
threading.Thread(target=loop, daemon=True).start()
tid = 1000
def mtt(t, axis="x", v=0, i=1): return {"type": "mtt", "data": {"type": t, "slot": 0, "tracking-id": i, "axis": axis, "value": v}}
def touch(x, y, hold):
    global tid; tid += 1; u, v = int((1 - y / 800) * 0x7fff), int(x / 1280 * 0x7fff); note(t=time.time(), tap=[x, y], hold=hold)
    cmd("input-send-event", events=[mtt("begin", i=tid), mtt("data", "x", u, tid), mtt("data", "y", v, tid), {"type": "btn", "data": {"down": True, "button": "touch"}}])
    time.sleep(hold)
    cmd("input-send-event", events=[mtt("end", i=-1), {"type": "btn", "data": {"down": False, "button": "touch"}}])
cur_im = None
def zone(home):
    im = cur_im.rotate(90, expand=True); return zlib.crc32(im.crop((330 if home else 0, 76, 1920, 1200)).tobytes())
def settle(before, mx, home, calme=2.2):
    """attend que la page (hors barre du haut) change, puis reste stable"""
    end = time.time() + mx; cur = before; since = None
    while time.time() < end:
        h = zone(home)
        if h != cur: cur, since = h, time.time()
        elif since and time.time() - since > calme: return "ok"
        time.sleep(.2)
    return "pas de changement" if since is None else "bouge encore"
K = {c: (165 + 101.5 * i, 512) for i, c in enumerate("1234567890")}      # touches du clavier AZERTY à l'écran
K.update({c: (182 + 101.4 * i, 572) for i, c in enumerate("azertyuiop")}); K.update({c: (182 + 101.4 * i, 636) for i, c in enumerate("qsdfghjklm")})
K.update({c: (173 + 96 * i, 700) for i, c in enumerate("wxcvbn',.-/")}); K.update({" ": (605, 765), "\n": (1212, 636), "<": (1201, 512)})
srv = socket.socket(socket.AF_UNIX); os.path.exists(CMD) and os.unlink(CMD); srv.bind(CMD); srv.listen()
while True:
    c, _ = srv.accept(); f = c.makefile("rw")
    for l in f:
        a = l.split(); rep = "ok"
        try:
            if a[0] == "tap": touch(float(a[1]), float(a[2]), .12); time.sleep(.3)
            elif a[0] in ("go", "accueil"):  # appui, puis attente de la nouvelle page : go X Y [max]
                home = a[0] == "accueil"; b = zone(home); touch(float(a[1]), float(a[2]), .15); rep = settle(b, float(a[3]) if len(a) > 3 else 12, home)
            elif a[0] == "lance":  # ouvre une appli depuis l'accueil : attend que tout l'écran ait changé
                m = lambda: cur_im.convert("L").resize((60, 96)).tobytes(); b = m(); touch(float(a[1]), float(a[2]), .15); end = time.time() + 30
                while time.time() < end and sum(abs(x - y) > 12 for x, y in zip(b, m())) < 1100: time.sleep(.2)
                rep = settle(0, float(a[3]) if len(a) > 3 else 15, False) if time.time() < end else "pas ouvert"
            elif a[0] == "tape":  # tape au doigt sur le clavier à l'écran ; | = entrée
                for c in l.rstrip("\n")[5:].replace("|", "\n"): touch(*K[c], .03); time.sleep(.8)
            elif a[0] == "hold": touch(float(a[1]), float(a[2]), float(a[3]))
            elif a[0] == "holdshot":  # appui long, photo prise doigt posé : holdshot X Y nom
                threading.Thread(target=touch, args=(float(a[1]), float(a[2]), 4.5)).start(); time.sleep(3.2)
                grab().rotate(90, expand=True).save(f"{D}/{a[3]}.png"); note(t=time.time(), shot=a[3]); time.sleep(2)
            elif a[0] == "wait": time.sleep(float(a[1]))
            elif a[0] == "shot": grab().rotate(90, expand=True).save(f"{D}/{a[1]}.png"); note(t=time.time(), shot=a[1])
            elif a[0] == "titre": note(t=time.time(), titre=" ".join(a[1:]))
            elif a[0] == "rec": rec.set() if a[1] == "on" else rec.clear()
            f.write(rep + "\n")
        except Exception as e: f.write(f"ERREUR {e}\n")
        f.flush()
