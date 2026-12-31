"""Petits sons carrés, comme un buzzer."""
import array
import math
import re
import subprocess

TAUX = 22050
actif = True
_en_cours = []


def onde(f, s, forme="carre", vol=.22):
    n = int(TAUX * s)
    if not f:
        return array.array("h", bytes(2 * n))
    a, fin = 32767 * vol, min(200, n // 2)
    w = 2 * math.pi * f / TAUX
    out = array.array("h", bytes(2 * n))
    for i in range(n):
        x = math.sin(w * i)
        x = (1 if x >= 0 else -1) if forme == "carre" else x * 1.4 if forme == "sinus" else math.asin(x) * 2 / math.pi * 1.2
        e = min(1, i / fin, (n - i) / fin) if fin else 1
        out[i] = int(max(-1, min(1, x)) * a * e)
    return out


def joue(notes, forme="carre"):
    """notes = [(fréquence, secondes)] ; coupe le son précédent."""
    stop()
    if not actif:
        return None
    d = array.array("h")
    for f, s in notes:
        d += onde(f, s, forme)
    try:
        p = subprocess.Popen(["aplay", "-q", "-t", "raw", "-f", "S16_LE", "-c", "1", "-r", str(TAUX), "-"],
                             stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None

    def ecrit():
        try:
            p.stdin.write(d.tobytes())
            p.stdin.close()
        except (OSError, ValueError):
            pass
    import threading
    threading.Thread(target=ecrit, daemon=True).start()
    _en_cours.append(p)
    return p


def stop():
    while _en_cours:
        p = _en_cours.pop()
        if p.poll() is None:
            p.kill()
        p.wait()


NOTES = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def freq(n, octave):
    return 440 * 2 ** ((n - 9) / 12 + octave - 4)


def partition(champs):
    """Fichier .fmf du Flipper -> [(fréquence, secondes)]."""
    d = dict(champs)
    bpm, dur, octv = int(d.get("BPM", 120)), int(d.get("Duration", 4)), int(d.get("Octave", 5))
    out = []
    for x in d.get("Notes", "").split(","):
        m = re.fullmatch(r"(\d*)([A-GP])([#_]?)(\d?)(\.*)", x.strip().upper())
        if not m:
            continue
        s = 240 / bpm / int(m[1] or dur) * (2 - .5 ** len(m[5]))
        out.append((0 if m[2] == "P" else freq(NOTES[m[2]] + (m[3] in "#_" and m[3] != ""), int(m[4] or octv)), s))
    return out
