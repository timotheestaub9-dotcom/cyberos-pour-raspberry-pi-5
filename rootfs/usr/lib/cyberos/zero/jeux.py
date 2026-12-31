"""Jeux de Cyber Zero. Tous se jouent à la croix, à OK, ou au clavier."""
import math
import random

from . import store
from .core import H, W, Page


class Jeu(Page):
    ips, jeu, cle = 20, True, ""

    def ouvre(self):
        if not hasattr(self, "fini"):
            self.neuf()

    def neuf(self):
        self.score, self.fini, self.pause = 0, False, False
        self.record = int(store.lis_json("records.json", {}).get(self.cle, 0))
        self.debut()

    def perdu(self):
        self.fini = True
        if self.score > self.record:
            self.record = self.score
            r = store.lis_json("records.json", {})
            r[self.cle] = self.score
            try:
                store.ecris_json("records.json", r)
            except OSError:
                pass
            self.app.aime(2)

    def touche(self, k):
        if k == "retour":
            if self.fini or self.pause:
                self.app.retour()
            else:
                self.pause = True
        elif self.pause:
            self.pause = False
        elif self.fini:
            if k == "ok":
                self.neuf()
        else:
            self.joue(k)

    def long(self, k):
        if k == "retour":
            self.app.accueil()

    def tic(self, dt):
        if not (self.fini or self.pause):
            self.avance(dt)

    def toucher(self, x, y):
        self.touche("ok")

    def dessine(self, t):
        self.peint(t)
        if self.fini or self.pause:
            t.pave(17, 16, 94, 33)
            t.pave(18, 17, 92, 31, 0)
            t.texte(64, 28, self.message() if self.fini else "PAUSE", "GRAS", ancre="c")
            t.texte(64, 37, f"{self.score}  (record {self.record})", ancre="c", police="MINI")
            t.texte(64, 45, "OK : rejouer" if self.fini else "Retour : quitter", ancre="c", police="MINI")

    def message(self):
        return "PERDU"

    def joue(self, k):
        pass

    def avance(self, dt):
        pass


DIR = {"haut": (0, -1), "bas": (0, 1), "gauche": (-1, 0), "droite": (1, 0)}


class Serpent(Jeu):
    cle, ips = "serpent", 12
    CW, CH = 31, 15

    def debut(self):
        self.s, self.d, self.file, self.t = [(8 - i, 7) for i in range(4)], (1, 0), [], 0
        self.pomme()

    def pomme(self):
        libres = [(x, y) for x in range(self.CW) for y in range(self.CH) if (x, y) not in self.s]
        if not libres:
            return self.perdu()
        self.p = random.choice(libres)
        return None

    def joue(self, k):
        if k in DIR and len(self.file) < 2:
            d, der = DIR[k], self.file[-1] if self.file else self.d
            if (d[0] + der[0], d[1] + der[1]) != (0, 0) and d != der:
                self.file.append(d)

    def avance(self, dt):
        self.t += dt
        if self.t < max(.07, .16 - len(self.s) * .002):
            return
        self.t = 0
        if self.file:
            self.d = self.file.pop(0)
        n = (self.s[0][0] + self.d[0], self.s[0][1] + self.d[1])
        mange = n == self.p
        corps = self.s if mange else self.s[:-1]
        if n in corps or not (0 <= n[0] < self.CW and 0 <= n[1] < self.CH):
            return self.perdu()
        self.s = [n] + corps
        if mange:
            self.score += 1
            self.pomme()
        return None

    def peint(self, t):
        t.cadre(0, 0, W, H)
        for i, (x, y) in enumerate(self.s):
            t.rect(2 + x * 4, 2 + y * 4, 4 if i == 0 else 3, 4 if i == 0 else 3)
        t.cercle(3 + self.p[0] * 4, 3 + self.p[1] * 4, 1)


PIECES = [[(0, 1), (1, 1), (2, 1), (3, 1)], [(0, 0), (0, 1), (1, 1), (2, 1)], [(2, 0), (0, 1), (1, 1), (2, 1)], [(1, 0), (2, 0), (1, 1), (2, 1)],
          [(1, 0), (2, 0), (0, 1), (1, 1)], [(1, 0), (0, 1), (1, 1), (2, 1)], [(0, 0), (1, 0), (1, 1), (2, 1)]]


class Blocs(Jeu):
    cle = "blocs"
    CW, CH = 10, 20

    def debut(self):
        self.g, self.lignes, self.t, self.sac = [[0] * self.CW for _ in range(self.CH)], 0, 0, []
        self.suiv = self.tire()
        self.pose()

    def tire(self):
        if not self.sac:
            self.sac = random.sample(range(7), 7)
        return self.sac.pop()

    def pose(self):
        self.n, self.suiv = self.suiv, self.tire()
        self.p, self.x, self.y = list(PIECES[self.n]), 3, 0
        if not self.va(self.p, self.x, self.y):
            self.perdu()

    def va(self, p, x, y):
        return all(0 <= a + x < self.CW and b + y < self.CH and (b + y < 0 or not self.g[b + y][a + x]) for a, b in p)

    def tourne(self):
        if self.n == 3:
            return
        c = 3 if self.n == 0 else 2
        q = [(c - b, a) for a, b in self.p]
        for dx in (0, -1, 1, -2, 2):
            if self.va(q, self.x + dx, self.y):
                self.p, self.x = q, self.x + dx
                return

    def descend(self):
        if self.va(self.p, self.x, self.y + 1):
            self.y += 1
            return True
        for a, b in self.p:
            if b + self.y >= 0:
                self.g[b + self.y][a + self.x] = 1
        reste = [r for r in self.g if not all(r)]
        n = self.CH - len(reste)
        self.g = [[0] * self.CW for _ in range(n)] + reste
        self.lignes += n
        self.score += (0, 40, 100, 300, 1200)[n] * (1 + self.lignes // 10)
        self.pose()
        return False

    def joue(self, k):
        if k in ("gauche", "droite"):
            dx = DIR[k][0]
            if self.va(self.p, self.x + dx, self.y):
                self.x += dx
        elif k == "haut":
            self.tourne()
        elif k == "bas":
            self.t = 0
            self.descend()
        elif k == "ok":
            while self.descend():
                pass

    def toucher(self, x, y):
        self.touche("ok" if self.fini or self.pause else "haut")          # un doigt : tourne ; glisser : déplace

    def avance(self, dt):
        self.t += dt
        if self.t > max(.08, .7 - self.lignes // 10 * .07):
            self.t = 0
            self.descend()

    def peint(self, t):
        ox = 44
        t.cadre(ox - 2, 0, self.CW * 3 + 4, 63)
        for j, r in enumerate(self.g):
            for i, v in enumerate(r):
                if v:
                    t.rect(ox + i * 3, 1 + j * 3, 3, 3)
                    t.point(ox + i * 3 + 1, 2 + j * 3, 0)
        if not self.fini:
            for a, b in self.p:
                if b + self.y >= 0:
                    t.rect(ox + (a + self.x) * 3, 1 + (b + self.y) * 3, 3, 3)
        t.texte(2, 10, "Score")
        t.texte(2, 20, self.score, "GRAS")
        t.texte(2, 36, "Lignes")
        t.texte(2, 46, self.lignes, "GRAS")
        t.texte(84, 10, "Suivant")
        for a, b in PIECES[self.suiv]:
            t.rect(88 + a * 5, 16 + b * 5, 4, 4)


class Deux048(Jeu):
    cle, ips = "2048", 0

    def debut(self):
        self.g = [[0] * 4 for _ in range(4)]
        self.ajoute()
        self.ajoute()

    def ajoute(self):
        v = [(x, y) for y in range(4) for x in range(4) if not self.g[y][x]]
        x, y = random.choice(v)
        self.g[y][x] = 4 if random.random() < .1 else 2

    @staticmethod
    def serre(r):
        r, out, pts = [v for v in r if v], [], 0
        while r:
            if len(r) > 1 and r[0] == r[1]:
                out.append(r[0] * 2)
                pts += r[0] * 2
                r = r[2:]
            else:
                out.append(r.pop(0))
        return out + [0] * (4 - len(out)), pts

    def bouge(self, k):
        g, pts = [list(r) for r in self.g], 0
        if k in ("haut", "bas"):
            g = [list(c) for c in zip(*g)]
        for i in range(4):
            r = g[i][::-1] if k in ("droite", "bas") else g[i]
            r, p = self.serre(r)
            pts += p
            g[i] = r[::-1] if k in ("droite", "bas") else r
        if k in ("haut", "bas"):
            g = [list(c) for c in zip(*g)]
        return g, pts

    def joue(self, k):
        if k not in DIR:
            return
        g, pts = self.bouge(k)
        if g == self.g:
            return
        self.g, self.score = g, self.score + pts
        self.ajoute()
        if all(self.bouge(d)[0] == self.g for d in DIR):
            self.perdu()

    def peint(self, t):
        for y in range(4):
            for x in range(4):
                v = self.g[y][x]
                px, py = x * 21, y * 16
                (t.pave if v >= 8 else lambda *a: t.cadre(*a, rond=True))(px, py, 20, 15)
                if v:
                    t.texte(px + 10, py + (11 if v < 1000 else 10), v, "GRAS" if v < 100 else "FIN" if v < 1000 else "MINI", c=int(v < 8), ancre="c")
        t.texte(106, 12, "Score", ancre="c")
        t.texte(106, 23, self.score, "GRAS", ancre="c")
        t.texte(106, 41, "Record", ancre="c")
        t.texte(106, 52, max(self.record, self.score), "GRAS", ancre="c")


class Oiseau(Jeu):
    cle, ips, direct = "oiseau", 30, True

    def debut(self):
        self.y, self.v, self.tub, self.parti = 28.0, 0.0, [[128.0, 26], [178.0, 34]], False

    def joue(self, k):
        if k in ("ok", "haut"):
            self.v, self.parti = -62.0, True

    def avance(self, dt):
        if not self.parti:
            return
        dt = min(dt, .06)
        self.v += 190 * dt
        self.y += self.v * dt
        for p in self.tub:
            avant = p[0]
            p[0] -= 38 * dt
            if avant + 12 >= 24 > p[0] + 12:
                self.score += 1
            if p[0] < -14:
                p[0], p[1] = max(q[0] for q in self.tub) + 50, random.randint(16, 46)
            if p[0] < 33 and p[0] + 12 > 24 and not p[1] - 12 < self.y < p[1] + 5:
                return self.perdu()
        if not -4 < self.y < 57:
            return self.perdu()
        return None

    def peint(self, t):
        for x, y in self.tub:
            x = int(x)
            for a, b in ((0, y - 12), (y + 12, H - y - 12)):
                t.rect(x, a, 12, b)
                t.rect(x + 2, a, 3, b, 0)
            t.rect(x - 1, y - 16, 14, 4)
            t.rect(x - 1, y + 12, 14, 4)
        y = int(self.y)
        t.pave(24, y, 10, 7)
        t.rect(25, y + 1, 7, 5, 0)
        t.rect(30, y + 1, 2, 2)
        t.rect(33, y + 3, 3, 2)
        t.rect(25, y + (3 if self.v > 0 else 1), 4, 2)
        t.rect(114, 0, 14, 11, 0)
        t.texte(126, 9, self.score, "GRAS", ancre="d")
        if not self.parti:
            t.texte(64, 60, "OK pour voler", ancre="c")


class Briques(Jeu):
    cle, ips, direct = "briques", 30, True

    def debut(self):
        self.x, self.vies, self.niv = 54.0, 3, 0
        self.tableau()

    def tableau(self):
        self.niv += 1
        self.br = {(x, y) for y in range(3 + min(self.niv, 3)) for x in range(8)}
        self.balle()

    def balle(self):
        self.bx, self.by, self.vx, self.vy, self.colle = self.x + 10, 55.0, 24.0, -38.0 - 4 * self.niv, True

    def joue(self, k):
        if k == "ok":
            self.colle = False

    def toucher(self, x, y):
        if not (self.fini or self.pause):
            self.x = min(W - 20, max(0, x - 10))
        self.touche("ok")

    def glisse(self, _x0, _y0, x, _y):
        if not (self.fini or self.pause):
            self.x = min(W - 20, max(0, x - 10))

    def avance(self, dt):
        dt = min(dt, .05)
        sens = ("droite" in self.app.tenues) - ("gauche" in self.app.tenues)
        self.x = min(W - 20, max(0, self.x + sens * 85 * dt))
        if self.colle:
            self.bx = self.x + 10
            return
        for _ in range(3):
            self.bx += self.vx * dt / 3
            self.by += self.vy * dt / 3
            if self.bx < 1 or self.bx > W - 3:
                self.vx = abs(self.vx) if self.bx < 1 else -abs(self.vx)
            if self.by < 1:
                self.vy = abs(self.vy)
            c = (int(self.bx) // 16, (int(self.by) - 8) // 5)
            if c in self.br:
                self.br.discard(c)
                self.vy = -self.vy
                self.score += 1
                if not self.br:
                    return self.tableau()
            if self.vy > 0 and 57 <= self.by <= 61 and self.x - 2 <= self.bx <= self.x + 21:
                self.vy, self.vx = -abs(self.vy), (self.bx - self.x - 10) * 5
            if self.by > H:
                self.vies -= 1
                return self.balle() if self.vies else self.perdu()
        return None

    def peint(self, t):
        for x, y in self.br:
            t.pave(x * 16, 8 + y * 5, 15, 4)
        t.pave(int(self.x), 59, 20, 3)
        t.rect(int(self.bx), int(self.by), 2, 2)
        t.texte(0, 6, f"NIVEAU {self.niv}", "MINI")
        t.texte(64, 6, self.score, "MINI", ancre="c")
        t.texte(127, 6, "VIES " + str(self.vies), "MINI", ancre="d")


class Demineur(Jeu):
    cle, ips, jeu = "demineur", 0, False      # OK long = drapeau, donc OK compte au relâchement
    CW, CH, MINES = 16, 7, 14

    def debut(self):
        self.x, self.y, self.vu, self.dr, self.m, self.gagne = 8, 3, set(), set(), None, False

    def autour(self, x, y):
        return [(x + a, y + b) for a in (-1, 0, 1) for b in (-1, 0, 1) if (a or b) and 0 <= x + a < self.CW and 0 <= y + b < self.CH]

    def ouvre_case(self, c):
        if self.m is None:
            libres = [(x, y) for x in range(self.CW) for y in range(self.CH) if (x, y) != c and (x, y) not in self.autour(*c)]
            self.m = set(random.sample(libres, self.MINES))
        if c in self.dr or c in self.vu:
            return
        if c in self.m:
            self.vu |= self.m
            self.perdu()
            return
        pile = [c]
        while pile:
            c = pile.pop()
            if c in self.vu:
                continue
            self.vu.add(c)
            self.dr.discard(c)
            if not sum(v in self.m for v in self.autour(*c)):
                pile += self.autour(*c)
        self.score = len(self.vu)
        if len(self.vu) == self.CW * self.CH - self.MINES:
            self.gagne = True
            self.perdu()

    def message(self):
        return "GAGNÉ !" if self.gagne else "BOUM !"

    def joue(self, k):
        if k in DIR:
            self.x, self.y = (self.x + DIR[k][0]) % self.CW, (self.y + DIR[k][1]) % self.CH
        elif k == "ok":
            self.ouvre_case((self.x, self.y))

    def long(self, k):
        if k == "ok" and not self.fini and not self.pause:
            self.dr ^= {(self.x, self.y)} - self.vu
        else:
            super().long(k)

    def toucher(self, x, y):
        if self.fini or self.pause:
            return self.touche("ok")
        if y >= 8:
            c = (min(self.CW - 1, x // 8), min(self.CH - 1, (y - 8) // 8))
            if c == (self.x, self.y):
                self.ouvre_case(c)
            self.x, self.y = c
        return None

    def peint(self, t):
        t.texte(1, 6, "OK LONG : DRAPEAU", "MINI")
        t.texte(127, 6, f"MINES {self.MINES - len(self.dr)}", "MINI", ancre="d")
        for y in range(self.CH):
            for x in range(self.CW):
                px, py, c = x * 8, 8 + y * 8, (x, y)
                if c in self.vu:
                    if c in self.m:
                        t.cercle(px + 3, py + 3, 2, plein=True)
                    else:
                        n = sum(v in self.m for v in self.autour(x, y))
                        if n:
                            t.texte(px + 2, py + 6, n, "MINI")
                else:
                    t.cadre(px, py, 7, 7)
                    if c in self.dr:
                        t.rect(px + 2, py + 1, 1, 5)
                        t.rect(px + 3, py + 1, 3, 3)
        t.rect(self.x * 8, 8 + self.y * 8, 7, 7, 2)


class Morpion(Jeu):
    cle, ips = "morpion", 0
    LIGNES = [(0, 1, 2), (3, 4, 5), (6, 7, 8), (0, 3, 6), (1, 4, 7), (2, 5, 8), (0, 4, 8), (2, 4, 6)]

    def debut(self):
        self.g, self.c, self.msg = [""] * 9, 4, ""

    def gagnant(self, g):
        return next((g[a] for a, b, c in self.LIGNES if g[a] and g[a] == g[b] == g[c]), None)

    def note(self, g, j):
        w = self.gagnant(g)
        if w or all(g):
            return {"O": 1, "X": -1, None: 0}[w], None
        best = None
        for i in range(9):
            if not g[i]:
                g[i] = j
                n = self.note(g, "X" if j == "O" else "O")[0]
                g[i] = ""
                if best is None or (n > best[0] if j == "O" else n < best[0]):
                    best = (n, i)
        return best

    def joue(self, k):
        if k in DIR:
            x, y = (self.c % 3 + DIR[k][0]) % 3, (self.c // 3 + DIR[k][1]) % 3
            self.c = y * 3 + x
        elif k == "ok" and not self.g[self.c]:
            self.g[self.c] = "X"
            if not self.termine():
                libres = [i for i in range(9) if not self.g[i]]
                i = random.choice(libres) if random.random() < .25 else self.note(self.g, "O")[1]     # il se trompe parfois
                self.g[i] = "O"
                self.termine()

    def termine(self):
        w = self.gagnant(self.g)
        if w or all(self.g):
            self.msg, self.score = {"X": "GAGNÉ !", "O": "PERDU", None: "ÉGALITÉ"}[w], int(w == "X")
            self.perdu()
            return True
        return False

    def message(self):
        return self.msg

    def toucher(self, x, y):
        if not (self.fini or self.pause) and 34 <= x < 94:
            self.c = min(2, (x - 34) // 20) + 3 * min(2, y // 21)
        self.touche("ok")

    def peint(self, t):
        for i in (1, 2):
            t.rect(34 + i * 20, 2, 1, 60)
            t.rect(35, i * 21, 58, 1)
        for i, v in enumerate(self.g):
            cx, cy = 44 + i % 3 * 20, 10 + i // 3 * 21
            if v == "X":
                for d in (0, 1):
                    t.ligne(cx - 5 + d, cy - 5, cx + 5 + d, cy + 5)
                    t.ligne(cx - 5 + d, cy + 5, cx + 5 + d, cy - 5)
            elif v:
                t.cercle(cx, cy, 6)
            if i == self.c and not self.fini:
                t.cadre(cx - 8, cy - 8, 17, 17, 2)
        t.texte(16, 34, "Toi : X", ancre="c", police="MINI")


class Simon(Jeu):
    cle, direct = "simon", True
    ORDRE = ("haut", "droite", "bas", "gauche")

    def debut(self):
        self.suite, self.i, self.montre, self.t, self.on = [], 0, True, 0, None
        self.ajoute()

    def ajoute(self):
        self.suite.append(random.choice(self.ORDRE))
        self.i, self.montre, self.t, self.on = 0, True, -.6, None

    def avance(self, dt):
        self.t += dt
        if self.montre:
            pas = max(.28, .55 - len(self.suite) * .02)
            k, r = divmod(max(0, self.t), pas)
            if self.t >= 0 and k >= len(self.suite):
                self.montre, self.on = False, None
            else:
                nouv = self.suite[int(k)] if self.t >= 0 and r < pas * .7 else None
                if nouv and nouv != self.on:
                    self.app.son(nouv)
                self.on = nouv
        elif self.on and self.t > .2:
            self.on = None
            if self.i == len(self.suite):
                self.score = len(self.suite)
                self.ajoute()

    def joue(self, k):
        if self.montre or k not in DIR or self.i >= len(self.suite):
            return
        self.on, self.t = k, 0
        if k != self.suite[self.i]:
            self.perdu()
            return
        self.app.son(k)
        self.i += 1

    def toucher(self, x, y):
        dx, dy = x - 64, y - 32
        self.touche("ok" if self.fini or self.pause else ("droite" if dx > 0 else "gauche") if abs(dx) > abs(dy) else ("bas" if dy > 0 else "haut"))

    def peint(self, t):
        for k, (dx, dy) in DIR.items():
            x, y = 64 + dx * 26 - 12, 32 + dy * 21 - 9
            (t.pave if self.on == k else lambda *a: t.cadre(*a, rond=True))(x, y, 24, 18)
        t.texte(64, 36, "Regarde" if self.montre else "À toi", ancre="c", police="MINI")
        t.texte(2, 9, len(self.suite), "GRAS")


class Labyrinthe(Jeu):
    """Labyrinthe en 3D, à la première personne."""
    cle, ips = "labyrinthe", 15
    N = 13

    def debut(self):
        self.niv = 0
        self.etage()

    def etage(self):
        n = self.N
        self.m = [[1] * n for _ in range(n)]
        pile = [(1, 1)]
        self.m[1][1] = 0
        while pile:
            x, y = pile[-1]
            v = [(x + 2 * a, y + 2 * b, x + a, y + b) for a, b in DIR.values() if 0 < x + 2 * a < n and 0 < y + 2 * b < n and self.m[y + 2 * b][x + 2 * a]]
            if not v:
                pile.pop()
                continue
            a, b, c, d = random.choice(v)
            self.m[b][a] = self.m[d][c] = 0
            pile.append((a, b))
        self.x, self.y, self.a, self.temps = 1.5, 1.5, 0.0 if not self.m[1][2] else math.pi / 2, 60.0
        self.sortie = (n - 2, n - 2)
        self.niv += 1

    def avance(self, dt):
        k = self.app.tenues
        self.temps -= dt
        if self.temps <= 0:
            return self.perdu()
        self.a += (("droite" in k) - ("gauche" in k)) * 2.4 * dt
        v = (("haut" in k) - ("bas" in k)) * 2.2 * dt
        dx, dy = math.cos(self.a) * v, math.sin(self.a) * v
        if not self.m[int(self.y)][int(self.x + dx + (.2 if dx > 0 else -.2))]:
            self.x += dx
        if not self.m[int(self.y + dy + (.2 if dy > 0 else -.2))][int(self.x)]:
            self.y += dy
        if (int(self.x), int(self.y)) == self.sortie:
            self.score += 1 + int(self.temps) // 10
            self.etage()
        return None

    def message(self):
        return "TROP TARD"

    def peint(self, t):
        for c in range(0, W, 2):
            an = self.a + (c / W - .5) * 1.1
            dx, dy = math.cos(an) or 1e-6, math.sin(an) or 1e-6
            mx, my = int(self.x), int(self.y)
            sx, sy = (1 if dx > 0 else -1), (1 if dy > 0 else -1)
            ax, ay = abs(1 / dx), abs(1 / dy)
            tx, ty = ((mx + (dx > 0)) - self.x) / dx, ((my + (dy > 0)) - self.y) / dy
            but = None
            while True:
                if tx < ty:
                    d, mx, tx, cote = tx, mx + sx, tx + ax, 0
                else:
                    d, my, ty, cote = ty, my + sy, ty + ay, 1
                if self.m[my][mx]:
                    break
                if (mx, my) == self.sortie:
                    but = but or d
            d *= math.cos(an - self.a)
            h = min(56, int(44 / max(d, .3)))
            y0 = 32 - h // 2
            pas = 1 if d < 1.3 else 2 if d < 2.6 else 3 if d < 4.5 else 4
            for y in range(y0, y0 + h):
                if not cote and (y + c // 2) % pas == 0 or cote and (y + c) % (pas + 2) == 0 or y in (y0, y0 + h - 1):
                    t.rect(c, y, 2, 1)
            if but and (c // 2) % 2:
                hh = min(40, int(30 / max(but, .4)))
                t.rect(c, 32 - hh // 2, 1, hh, 2)
        t.rect(0, 0, W, 7, 0)
        t.texte(1, 6, f"ETAGE {self.niv}", "MINI")
        t.texte(64, 6, f"SCORE {self.score}", "MINI", ancre="c")
        t.texte(127, 6, f"{int(self.temps)} s", "MINI", ancre="d")
        cx, cy = int(self.sortie[0] + .5 - self.x), int(self.sortie[1] + .5 - self.y)
        a = math.atan2(cy, cx) - self.a                              # boussole vers la sortie
        t.rect(118, 53, 11, 11, 0)
        t.cercle(122, 58, 5)
        t.ligne(122, 58, 122 + round(math.sin(a) * 4), 58 - round(math.cos(a) * 4))


LISTE = [("Serpent", Serpent), ("Blocs", Blocs), ("2048", Deux048), ("Oiseau", Oiseau), ("Casse-briques", Briques),
         ("Démineur", Demineur), ("Morpion", Morpion), ("Simon", Simon), ("Labyrinthe 3D", Labyrinthe)]
