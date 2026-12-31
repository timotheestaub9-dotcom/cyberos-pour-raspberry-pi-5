"""Convertit les polices BDF en module Python : polices-zero.py helvB08.bdf helvR08.bdf 4x6.bdf > zero/fonts.py"""
import sys

print('"""Polices pixel, produites par build/polices-zero.py.\n')
print("helvB08 et helvR08 : Copyright 1984-1989, 1994 Adobe Systems Incorporated. Copyright 1988, 1994 Digital Equipment Corporation.")
print("""Permission to use, copy, modify, distribute and sell this software and its documentation for any purpose and without fee is
hereby granted, provided that the above copyright notices appear in all copies and that both those copyright notices and this
permission notice appear in supporting documentation, and that the names of Adobe Systems and Digital Equipment Corporation not be
used in advertising or publicity pertaining to distribution of the software without specific, written prior permission.
4x6 : public domain font.""")
print('"""\n# lettre : (avance, x, lignes du haut vers le bas en bits, hauteur du haut au-dessus de la ligne de base)')
for nom, f in zip(("GRAS", "FIN", "MINI"), sys.argv[1:]):
    print(f"{nom} = {{")
    cp = None
    for l in open(f, encoding="latin1"):
        p = l.split()
        if not p:
            continue
        if p[0] == "ENCODING":
            cp = int(p[1])
        elif p[0] == "DWIDTH":
            adv = int(p[1])
        elif p[0] == "BBX":
            w, h, x, y = map(int, p[1:5])
        elif p[0] == "BITMAP":
            rows = []
        elif p[0] == "ENDCHAR":
            if 32 <= cp < 256 and not 127 <= cp < 160:
                n = max(1, (w + 7) // 8) * 8
                print(f"    {chr(cp)!r}: ({adv}, {x}, {tuple(int(r, 16) >> (n - w) for r in rows)}, {w}, {y + h}),")
            cp = None
        elif cp is not None and l.strip() and all(c in "0123456789abcdefABCDEF" for c in l.strip()):
            try:
                rows.append(l.strip())
            except NameError:
                pass
    print("}")
