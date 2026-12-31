"""Infrarouge de Cyber Zero. Usage : python3 tests/zero_ir.py [dossier des .irtest officiels du Flipper]"""
import glob
import os
import random
import sys

R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "rootfs/usr")
sys.path.insert(0, R + "/lib/cyberos")
sys.dont_write_bytecode = True
from zero import ir, store  # noqa: E402

random.seed(1)
n = ok = 0
for f in sorted(glob.glob(R + "/share/cyberos/zero/infrarouge/*.ir")):
    S = ir.lis(f)
    attendu = open(f).read().count("\nname:")
    raw = sum(1 for s in S if not s.proto)
    mauvais = []
    for s in S:
        if not s.proto:
            continue
        for bruit in (0, 90):
            d = [x + random.randint(-bruit, bruit) for x in s.durees()[1]]
            n += 1
            r = ir.decode(d)
            # NECext / NEC42ext dont les octets sont inversés deux à deux sont des NEC : même signal
            if r and ir._bits(*r) == ir._bits(s.proto, s.a, s.c) if s.proto in ir.TRAMES and r and r[0] in ir.TRAMES else r == (s.proto, s.a, s.c):
                ok += 1
            else:
                mauvais.append((s.proto, hex(s.a), hex(s.c), r))
    print(f"{os.path.basename(f):14} {len(S)}/{attendu} signaux lus, {raw} bruts, erreurs : {len(mauvais)}", mauvais[:3])
    assert len(S) == attendu
print("aller-retour", ok, "/", n)

for f in sorted(glob.glob((sys.argv[1] if len(sys.argv) > 1 else "/nulle") + "/*.irtest")):
    cur, blocs = {}, {}
    for k, v in store.lis_fff(f):
        if k == "name":
            cur = blocs.setdefault(v, {"m": []})
        elif k == "data":
            cur["data"] = [int(x) for x in v.split()]
        elif k == "protocol":
            cur["m"].append([v])
        elif k in ("address", "command"):
            cur["m"][-1].append(int.from_bytes(store.octets(v), "little"))
        elif k == "repeat":
            cur["m"][-1].append(v == "true")
    bon = tot = 0
    for nom, b in blocs.items():
        if nom.startswith("decoder_input") and "data" in b:
            d, trames, t = b["data"], [], []
            for i, x in enumerate(d[1:] if d[0] > 9500 else d):       # le premier blanc est une pause
                if i % 2 and x > 9500:
                    trames.append(t)
                    t = []
                else:
                    t.append(x)
            trames.append(t)
            vus = [r for r in (ir.decode(t) for t in trames) if r]
            att = [tuple(m[:3]) for m in blocs[nom.replace("input", "expected")]["m"] if not m[3]]
            tot += len(att)
            bon += sum(1 for a in att if a in vus)
            if any(a not in vus for a in att):
                print("  manque", nom, [a for a in att if a not in vus][:2], "vu", vus[:2])
    print(f"{os.path.basename(f):18} messages officiels reconnus : {bon}/{tot}")
