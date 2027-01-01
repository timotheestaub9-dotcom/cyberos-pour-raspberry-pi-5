"""Soleil, lune et directions, par le calcul (formules courtes de Meeus). Azimut : 0 = nord, 90 = est."""
import datetime as dt
import math

UTC = dt.timezone.utc
R = math.radians


def _jours(t):
    """Jours depuis J2000, plus la correction de l'heure astronomique (environ 70 s)."""
    return (t - dt.datetime(2000, 1, 1, 12, tzinfo=UTC)).total_seconds() / 86400


def _horizon(ra, dec, d, lat, lon, parallaxe=0.0):
    sid = (280.46061837 + 360.98564736629 * d + lon) % 360
    h = R(sid - ra)
    la, de = R(lat), R(dec)
    alt = math.asin(math.sin(la) * math.sin(de) + math.cos(la) * math.cos(de) * math.cos(h))
    az = math.atan2(-math.cos(de) * math.sin(h), math.sin(de) * math.cos(la) - math.cos(de) * math.cos(h) * math.sin(la))
    alt = math.degrees(alt) - parallaxe * math.cos(alt)
    return math.degrees(az) % 360, alt


def _equateur(lon, lat, d):
    e = R(23.4393 - 3.563e-7 * d)
    lo, la = R(lon), R(lat)
    ra = math.atan2(math.sin(lo) * math.cos(e) - math.tan(la) * math.sin(e), math.cos(lo))
    dec = math.asin(math.sin(la) * math.cos(e) + math.cos(la) * math.sin(e) * math.sin(lo))
    return math.degrees(ra) % 360, math.degrees(dec)


def _lon_soleil(d):
    g = R(357.52911 + 0.98560028 * d)
    return (280.46646 + 0.98564736 * d + 1.914602 * math.sin(g) + 0.019993 * math.sin(2 * g) + 0.000289 * math.sin(3 * g) - 0.00569) % 360


def _lune(d):
    """Longitude, latitude (degrés) et distance (km) de la lune."""
    lp, m, ms, f, el = (218.3164477 + 13.17639648 * d, 134.9633964 + 13.06499295 * d, 357.5291092 + 0.98560028 * d,
                        93.2720950 + 13.22935024 * d, 297.8501921 + 12.19074912 * d)
    s, c = (lambda x: math.sin(R(x))), (lambda x: math.cos(R(x)))
    lon = (lp + 6.289 * s(m) + 1.274 * s(2 * el - m) + 0.658 * s(2 * el) + 0.214 * s(2 * m) - 0.186 * s(ms) - 0.114 * s(2 * f)
           + 0.059 * s(2 * el - 2 * m) + 0.057 * s(2 * el - ms - m) + 0.053 * s(2 * el + m) + 0.046 * s(2 * el - ms) - 0.041 * s(ms - m)
           - 0.035 * s(el) - 0.030 * s(ms + m))
    lat = (5.128 * s(f) + 0.281 * s(m + f) + 0.278 * s(m - f) + 0.173 * s(2 * el - f) + 0.055 * s(2 * el - m + f)
           + 0.046 * s(2 * el - m - f) + 0.033 * s(2 * el + f))
    dist = 385001 - 20905 * c(m) - 3699 * c(2 * el - m) - 2956 * c(2 * el) - 570 * c(2 * m)
    return lon % 360, lat, dist


def soleil(t, lat, lon):
    """(azimut, hauteur) du soleil en degrés."""
    d = _jours(t)
    ra, dec = _equateur(_lon_soleil(d + 0.0008), 0, d)
    return _horizon(ra, dec, d, lat, lon)


def lune(t, lat, lon):
    d = _jours(t)
    lo, la, dist = _lune(d + 0.0008)
    ra, dec = _equateur(lo, la, d)
    return _horizon(ra, dec, d, lat, lon, math.degrees(math.asin(6378.14 / dist)))


PHASES = ["Nouvelle lune", "Premier croissant", "Premier quartier", "Lune gibbeuse croissante", "Pleine lune", "Lune gibbeuse décroissante",
          "Dernier quartier", "Dernier croissant"]


def phase(t):
    """(nom, part éclairée en %, angle 0-360)."""
    d = _jours(t)
    a = (_lune(d)[0] - _lon_soleil(d)) % 360
    # les quatre phases exactes durent un peu plus d'un jour de chaque côté ; entre elles, croissant ou gibbeuse
    n = next((2 * i for i in range(5) if abs(a - 90 * i) < 9), None)
    return PHASES[n % 8 if n is not None else 2 * int(a // 90) + 1], round(50 * (1 - math.cos(R(a)))), a


def lever_coucher(jour, lat, lon, tz, hauteur=-0.833, astre=soleil):
    """(lever, coucher) ce jour-là, à l'heure locale. None si l'astre ne passe pas l'horizon."""
    debut = dt.datetime.combine(jour, dt.time(), tz).astimezone(UTC)
    fin = dt.datetime.combine(jour + dt.timedelta(days=1), dt.time(), tz).astimezone(UTC)

    def h(t):
        return astre(t, lat, lon)[1] - hauteur
    lever = coucher = None
    pas = dt.timedelta(minutes=10)
    t, a = debut, h(debut)
    while t < fin:
        u = min(t + pas, fin)
        b = h(u)
        if (a < 0) != (b < 0):
            x, y = t, u
            for _ in range(12):
                m = x + (y - x) / 2
                if (h(m) < 0) == (a < 0):
                    x = m
                else:
                    y = m
            if b >= 0 and lever is None:
                lever = y.astimezone(tz)
            elif b < 0 and coucher is None:
                coucher = y.astimezone(tz)
        t, a = u, b
    return lever, coucher


def trajet(a, b):
    """(distance km, cap de départ) entre deux points (lat, lon)."""
    la, lo, lb, mo = R(a[0]), R(a[1]), R(b[0]), R(b[1])
    h = math.sin((lb - la) / 2) ** 2 + math.cos(la) * math.cos(lb) * math.sin((mo - lo) / 2) ** 2
    cap = math.atan2(math.sin(mo - lo) * math.cos(lb), math.cos(la) * math.sin(lb) - math.sin(la) * math.cos(lb) * math.cos(mo - lo))
    return 12742 * math.asin(min(1, math.sqrt(h))), math.degrees(cap) % 360


def nom_cap(az):
    return ["nord", "nord-est", "est", "sud-est", "sud", "sud-ouest", "ouest", "nord-ouest"][int((az + 22.5) // 45) % 8]
