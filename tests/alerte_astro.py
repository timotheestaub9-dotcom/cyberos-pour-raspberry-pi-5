#!/usr/bin/python3
"""Compare survie/astro.py à la bibliothèque PyEphem (pip install ephem)."""
import datetime as dt, math, random, sys
from pathlib import Path
from zoneinfo import ZoneInfo
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "rootfs/usr/lib/cyberos")); sys.dont_write_bytecode = True
import ephem
from survie import astro as A
random.seed(1); mx = {"soleil": 0, "lune": 0, "phase": 0}
for _ in range(20000):
    t = dt.datetime(2024, 1, 1, tzinfo=A.UTC) + dt.timedelta(seconds=random.uniform(0, 30 * 365 * 86400)); la, lo = random.uniform(-66, 66), random.uniform(-180, 180)
    o = ephem.Observer(); o.lat, o.lon, o.pressure, o.date = str(la), str(lo), 0, t.replace(tzinfo=None)
    for nom, f, c in (("soleil", A.soleil, ephem.Sun(o)), ("lune", A.lune, ephem.Moon(o))):
        az, al = f(t, la, lo); e = ephem.separation((math.radians(az), math.radians(al)), (c.az, c.alt)); mx[nom] = max(mx[nom], math.degrees(e))
    mx["phase"] = max(mx["phase"], abs(A.phase(t)[1] - ephem.Moon(o).phase))
print("écart maximal :", {k: round(v, 3) for k, v in mx.items()}, "(degrés, %)")
ec = []; tz = ZoneInfo("Europe/Paris"); vus = 0
for j in range(0, 3000, 7):
    jour = dt.date(2024, 1, 1) + dt.timedelta(days=j); la, lo = random.uniform(-60, 62), random.uniform(-8, 20)
    l, c = A.lever_coucher(jour, la, lo, tz)
    o = ephem.Observer(); o.lat, o.lon, o.pressure, o.horizon = str(la), str(lo), 0, "-0:34"   # PyEphem ajoute lui-même le rayon du soleil
    o.date = dt.datetime.combine(jour, dt.time(), tz).astimezone(A.UTC).replace(tzinfo=None)
    for nous, ref in ((l, o.next_rising(ephem.Sun())), (c, o.next_setting(ephem.Sun()))):
        if nous: vus += 1; ec.append(abs((nous - ref.datetime().replace(tzinfo=A.UTC)).total_seconds()))
print("lever et coucher :", vus, "comparés, écart maximal", round(max(ec)), "s")
noms = {A.PHASES[0]: ephem.next_new_moon, A.PHASES[2]: ephem.next_first_quarter_moon, A.PHASES[4]: ephem.next_full_moon, A.PHASES[6]: ephem.next_last_quarter_moon}
ok = all(A.phase(f(f"2027/{m}/1").datetime().replace(tzinfo=A.UTC))[0] == n for n, f in noms.items() for m in range(1, 13))
ld, cap = A.trajet((48.8566, 2.3522), (45.764, 4.8357)); print("Paris-Lyon", round(ld), "km, cap", round(cap))
bon = mx["soleil"] < .05 and mx["lune"] < 1 and mx["phase"] <= 2 and max(ec) < 60 and ok and 385 < ld < 400 and 148 < cap < 154 and A.nom_cap(359) == "nord"
print("RÉSULTAT", "bon" if bon else "RATÉ"); sys.exit(not bon)
