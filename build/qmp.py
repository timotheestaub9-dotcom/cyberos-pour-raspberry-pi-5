#!/usr/bin/python3
"""Pilote l'émulateur : qmp.py shot F.png | tap X Y ... (coordonnées de l'écran 1280x800) — vrai tactile."""
import json, socket, subprocess, sys, time
s = socket.socket(socket.AF_UNIX); s.connect("/tmp/qt/qmp"); f = s.makefile("rw")
def cmd(c, **a):
    f.write(json.dumps({"execute": c, "arguments": a}) + "\n"); f.flush()
    while True:
        r = json.loads(f.readline())
        if "return" in r or "error" in r:
            if "error" in r: print(r["error"])
            return r
f.readline(); cmd("qmp_capabilities")
def mtt(t, axis="x", v=0, tid=1): return {"type": "mtt", "data": {"type": t, "slot": 0, "tracking-id": tid, "axis": axis, "value": v}}
n = 100
def tap(x, y, hold=.12):
    global n; n += 1
    u, v = int((1 - y / 800) * 0x7fff), int(x / 1280 * 0x7fff)
    cmd("input-send-event", events=[mtt("begin", tid=n), mtt("data", "x", u, n), mtt("data", "y", v, n), {"type": "btn", "data": {"down": True, "button": "touch"}}])
    time.sleep(hold)
    cmd("input-send-event", events=[mtt("end", tid=-1), {"type": "btn", "data": {"down": False, "button": "touch"}}])
def shot(p):
    cmd("screendump", filename="/tmp/qt/s.ppm"); time.sleep(.3)
    from PIL import Image
    Image.open("/tmp/qt/s.ppm").rotate(90, expand=True).save(p)
if __name__ == "__main__":
    a = sys.argv[1:]
    if a[0] == "shot": shot(a[1])
    else:
        for i in range(1, len(a), 2): tap(float(a[i]), float(a[i + 1])); time.sleep(.25)
