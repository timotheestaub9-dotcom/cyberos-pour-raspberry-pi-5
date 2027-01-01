"""Petits sons fabriqués sur place : bips, morse, alarme. Joués si un casque ou une enceinte est branché."""
import math
import os
import struct
import subprocess
import wave
from pathlib import Path

MORSE = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", (
    ".- -... -.-. -.. . ..-. --. .... .. .--- -.- .-.. -- -. --- .--. --.- .-. ... - ..- ...- .-- -..- -.-- --.. "
    "----- .---- ..--- ...-- ....- ..... -.... --... ---.. ----.").split()))
TAUX = 16000


def morse(texte, unite=.25, prosigne=False):
    """[(allumé, secondes)]. SOS s'envoie d'un trait, sans pause entre les lettres."""
    suite = []
    for mot in texte.upper().split():
        if suite:
            suite.append((False, 7 * unite))
        for i, c in enumerate(x for x in mot if x in MORSE):
            if i:
                suite.append((False, unite if prosigne else 3 * unite))
            for j, s in enumerate(MORSE[c]):
                if j:
                    suite.append((False, unite))
                suite.append((True, unite if s == "." else 3 * unite))
    return suite


def fichier(nom, suite, hz=880):
    """Écrit la suite (allumé, secondes) dans un .wav et renvoie son chemin."""
    f = Path(os.environ.get("XDG_RUNTIME_DIR", "/tmp")) / f"cyberos-{nom}.wav"
    b = bytearray()
    for on, s in suite:
        n = int(s * TAUX)
        for i in range(n):
            a = min(1, i / 80, (n - i) / 80) if on else 0      # bords doux : pas de claquement
            b += struct.pack("<h", int(22000 * a * math.sin(2 * math.pi * hz * i / TAUX)) if on else 0)
    with wave.open(str(f), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAUX)
        w.writeframes(bytes(b))
    return f


def joue(f):
    try:
        return subprocess.Popen(["pw-play", str(f)], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except OSError:
        return None
