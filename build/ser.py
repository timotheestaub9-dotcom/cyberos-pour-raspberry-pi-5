#!/usr/bin/python3
"""ser.py 'commande' [secondes] : exécute dans l'émulateur par la console série."""
import re, socket, sys, time
s = socket.socket(socket.AF_UNIX); s.connect("/tmp/qt/ser"); s.settimeout(.5)
def rd(t, until=None):
    o, e = "", time.time() + t
    while time.time() < e:
        try: o += s.recv(65536).decode(errors="replace")
        except TimeoutError: pass
        if until and until in o.replace("\r", "").split("echo")[-1]: break
        if until is None and re.search(r"(login:|Password:|Mot de passe\s*:|▶|[$#]) ?\S*\s*$", o): break
    return o
s.sendall(b"\n"); o = rd(4)
if "login:" in o:
    s.sendall(b"cyber\n"); rd(25, "asse"); time.sleep(1); s.sendall(b"cyberos\n"); rd(25, "▶"); s.sendall(b"PS1='$ '; stty cols 200\n"); rd(3)
s.sendall((sys.argv[1] + "; echo FI''N\n").encode()); o = rd(float(sys.argv[2]) if len(sys.argv) > 2 else 25, "\nFIN")
print(re.sub(r"\x1b\[[0-9;?]*[a-zA-Z]|\x1b\][^\x07\x1b]*(\x07|\x1b\\)", "", o.replace("\r", "")))
