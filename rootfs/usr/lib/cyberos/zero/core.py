"""Cyber Zero — écran de 128 x 64 pixels, touches, pages, menus. Aucun lien avec GTK ici : tout se teste sans écran."""
import threading
import time

from . import fonts

W, H = 128, 64
TOUCHES = ("haut", "bas", "gauche", "droite", "ok", "retour")
_SUBST = str.maketrans({"’": "'", "…": "...", "–": "-", "—": "-", "œ": "oe", "Œ": "OE", "€": "E", "→": ">", "←": "<",
                        "\u202f": " ", "\u00a0": " ", "“": '"', "”": '"', "\t": " "})


def propre(t):
    return str(t).translate(_SUBST)


class Toile:
    """Image 1 bit : 0 = fond, 1 = encre."""

    def __init__(self):
        self.p = bytearray(W * H)

    def vide(self):
        self.p = bytearray(W * H)

    def point(self, x, y, c=1):
        if 0 <= x < W and 0 <= y < H:
            i = int(y) * W + int(x)
            self.p[i] = self.p[i] ^ 1 if c == 2 else c

    def rect(self, x, y, w, h, c=1):
        x, y, w, h = int(x), int(y), int(w), int(h)
        x2, y2, x, y = min(W, x + w), min(H, y + h), max(0, x), max(0, y)
        if x2 <= x:
            return
        for j in range(y, y2):
            i = j * W + x
            if c == 2:
                self.p[i:i + x2 - x] = bytes(v ^ 1 for v in self.p[i:i + x2 - x])
            else:
                self.p[i:i + x2 - x] = bytes([c]) * (x2 - x)

    def cadre(self, x, y, w, h, c=1, rond=False):
        r = 1 if rond else 0
        self.rect(x + r, y, w - 2 * r, 1, c)
        self.rect(x + r, y + h - 1, w - 2 * r, 1, c)
        self.rect(x, y + r, 1, h - 2 * r, c)
        self.rect(x + w - 1, y + r, 1, h - 2 * r, c)

    def pave(self, x, y, w, h, c=1):
        """Rectangle plein aux coins arrondis."""
        self.rect(x + 1, y, w - 2, 1, c)
        self.rect(x, y + 1, w, h - 2, c)
        self.rect(x + 1, y + h - 1, w - 2, 1, c)

    def ligne(self, x0, y0, x1, y1, c=1):
        x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
        dx, dy = abs(x1 - x0), -abs(y1 - y0)
        sx, sy, e = 1 if x0 < x1 else -1, 1 if y0 < y1 else -1, dx + dy
        while True:
            self.point(x0, y0, c)
            if x0 == x1 and y0 == y1:
                return
            e2 = 2 * e
            if e2 >= dy:
                e += dy
                x0 += sx
            if e2 <= dx:
                e += dx
                y0 += sy

    def cercle(self, cx, cy, r, c=1, plein=False):
        for y in range(-r, r + 1):
            for x in range(-r, r + 1):
                d = x * x + y * y
                if d <= r * r + r * .8 and (plein or d >= r * r - r * .9):
                    self.point(cx + x, cy + y, c)

    def dessin(self, x, y, lignes, c=1, fond=None):
        """Dessin en texte : '#' = encre, '.' = fond forcé, espace = transparent."""
        for j, l in enumerate(lignes):
            for i, ch in enumerate(l):
                if ch == "#":
                    self.point(x + i, y + j, c)
                elif ch == "." and fond is not None:
                    self.point(x + i, y + j, fond)

    @staticmethod
    def large(t, police="FIN", taille=1):
        f = getattr(fonts, police)
        return sum(f.get(ch, f["?"])[0] for ch in propre(t)) * taille

    def texte(self, x, y, t, police="FIN", c=1, ancre="g", taille=1):
        """y = ligne de base. ancre : g(auche), c(entre), d(roite)."""
        f, t = getattr(fonts, police), propre(t)
        if ancre != "g":
            w = self.large(t, police, taille)
            x -= w // 2 if ancre == "c" else w
        for ch in t:
            adv, dx, rows, w, haut = f.get(ch) or f["?"]
            for j, r in enumerate(rows):
                for i in range(w):
                    if r >> (w - 1 - i) & 1:
                        if taille == 1:
                            self.point(x + dx + i, y - haut + j, c)
                        else:
                            self.rect(x + (dx + i) * taille, y + (j - haut) * taille, taille, taille, c)
            x += adv * taille
        return x

    def coupe(self, t, large, police="FIN"):
        """Raccourcit un texte pour qu'il tienne."""
        t = propre(t)
        if self.large(t, police) <= large:
            return t
        while t and self.large(t + "..", police) > large:
            t = t[:-1]
        return t.rstrip() + ".."

    def plier(self, t, large=W - 6, police="FIN"):
        out = []
        for para in propre(t).split("\n"):
            ligne = ""
            for mot in para.split(" "):
                essai = f"{ligne} {mot}" if ligne else mot
                if self.large(essai, police) <= large:
                    ligne = essai
                    continue
                if ligne:
                    out.append(ligne)
                while self.large(mot, police) > large:
                    n = len(mot)
                    while self.large(mot[:n], police) > large:
                        n -= 1
                    out.append(mot[:n])
                    mot = mot[n:]
                ligne = mot
            out.append(ligne)
        return out

    def bouton(self, cote, t):
        """Étiquette du bas : g = flèche gauche, c = OK, d = flèche droite."""
        t = propre(t)
        w = self.large(t) + 13
        x = {"g": 0, "c": (W - w) // 2, "d": W - w}[cote]
        self.rect(x, H - 11, w, 11)
        self.point(x if cote != "g" else -1, H - 11, 0)
        self.point(x + w - 1 if cote != "d" else -1, H - 11, 0)
        if cote == "d":
            self.texte(x + 4, H - 2, t, c=0)
            self.dessin(x + w - 7, H - 9, FL_D, 0)
        else:
            self.dessin(x + 3, H - 9, FL_G if cote == "g" else ROND, 0)
            self.texte(x + 10, H - 2, t, c=0)

    def ascenseur(self, i, n, y=0, h=H):
        if n < 2:
            return
        for j in range(y, y + h, 2):
            self.point(W - 2, j)
        k = max(4, h // n)
        self.rect(W - 3, y + (h - k) * i // (n - 1), 3, k)

    def png(self, fichier, k=4):
        from PIL import Image
        im = Image.new("RGB", (W, H))
        im.putdata([(0, 0, 0) if v else (255, 130, 0) for v in self.p])
        im.resize((W * k, H * k), 0).save(fichier)


FL_G = ["  #", " ##", "###", "###", " ##", "  #"]
FL_D = ["#  ", "## ", "###", "###", "## ", "#  "]
ROND = [" ### ", "#####", "#####", "#####", " ### "]


class Page:
    """Une page. À redéfinir : dessine, touche, long, tic, toucher."""
    ips = 0            # images par seconde demandées (0 = seulement quand on touche)
    jeu = False        # True : OK et RETOUR réagissent à l'appui, pas au relâchement
    direct = False     # True : le doigt sur l'écran agit à l'appui (sinon au relâchement ; glisser = flèches)
    clavier = False    # True : ENTRÉE et EFFACER du vrai clavier vont à tape()
    app = None

    def ouvre(self):
        """Quand la page arrive (ou revient) à l'écran."""

    def ferme(self):
        """Quand la page est quittée pour de bon."""

    def dessine(self, t):
        pass

    def touche(self, k):
        if k == "retour":
            self.app.retour()

    def long(self, k):
        if k == "retour":
            self.app.accueil()
        else:
            self.touche(k)

    def relache(self, k):
        pass

    def tic(self, dt):
        pass

    def toucher(self, x, y):
        """Doigt sur l'écran, en pixels 128 x 64."""
        self.touche("ok")

    def tape(self, ch):
        """Vrai clavier : lettre tapée."""


class Appli:
    """Pile de pages + ce que la fenêtre doit afficher. Une seule instance."""

    def __init__(self, racine):
        self.t, self.pile, self.sale, self.verrou = Toile(), [], True, threading.RLock()
        self.apres = lambda f: f()          # remplacé par GLib.idle_add dans la fenêtre
        self.aime = lambda n=1: None         # gagne de l'expérience (animal)
        self.tenues = set()                  # touches enfoncées en ce moment
        self.va(racine)

    @property
    def page(self):
        return self.pile[-1]

    def va(self, page):
        page.app = self
        self.pile.append(page)
        page.ouvre()
        self.sale = True
        return page

    def remplace(self, page):
        self.pile.pop().ferme()
        return self.va(page)

    def retour(self, n=1):
        for _ in range(n):
            if len(self.pile) > 1:
                self.pile.pop().ferme()
        self.page.ouvre()
        self.sale = True

    def accueil(self):
        self.retour(len(self.pile) - 1)

    def rends(self):
        self.t.vide()
        self.page.dessine(self.t)
        self.sale = False
        return self.t

    def touche(self, k):
        self.page.touche(k)
        self.sale = True

    def long(self, k):
        self.page.long(k)
        self.sale = True

    def toucher(self, x, y):
        self.page.toucher(x, y)
        self.sale = True

    def tape(self, ch):
        self.page.tape(ch)
        self.sale = True

    def tic(self, dt):
        self.page.tic(dt)
        if self.page.ips:
            self.sale = True

    def fond(self, fn, fini, page=None):
        """fn() en tâche de fond, puis fini(résultat ou erreur) si la page est toujours ouverte."""
        page = page or self.page

        def travail():
            try:
                r = fn()
            except Exception as e:  # noqa: BLE001 - affiché à l'écran
                r = e

            def suite():
                if page in self.pile:
                    fini(r)
                    self.sale = True
                return False
            self.apres(suite)
        threading.Thread(target=travail, daemon=True).start()


class Menu(Page):
    """Liste : [(texte, action)] ou fonction qui la renvoie. action = page, classe de page ou fonction."""

    def __init__(self, titre, lignes, vide="Rien ici"):
        self.titre, self.src, self.vide, self.i, self.haut = titre, lignes, vide, 0, 0
        self.l = []

    def ouvre(self):
        self.l = self.src() if callable(self.src) else self.src
        self.i = min(self.i, max(0, len(self.l) - 1))

    def _dim(self):
        y0 = 14 if self.titre else 0
        return y0, (H - y0) // 12

    def dessine(self, t):
        y0, n = self._dim()
        if self.titre:
            t.texte(4, 10, t.coupe(self.titre, 118, "GRAS"), "GRAS")
        if not self.l:
            for j, l in enumerate(t.plier(self.vide, 112)):
                t.texte(64, 32 + 10 * j, l, ancre="c")
            return
        self.haut = max(min(self.haut, self.i), self.i - n + 1, 0)
        for j in range(n):
            k = self.haut + j
            if k >= len(self.l):
                break
            y = y0 + j * 12
            if k == self.i:
                t.pave(0, y, 124, 12)
            nom, *_ , droite = (*self.l[k], None) if len(self.l[k]) == 2 else self.l[k]
            droite = droite() if callable(droite) else droite
            large = 116
            if droite is not None:
                t.texte(120, y + 9, droite, c=int(k != self.i), ancre="d")
                large -= t.large(droite) + 4
            t.texte(4, y + 9, t.coupe(nom, large), c=int(k != self.i))
        t.ascenseur(self.i, len(self.l), y0, H - y0)

    def touche(self, k):
        n = len(self.l)
        if k in ("haut", "bas") and n:
            self.i = (self.i + (1 if k == "bas" else -1)) % n
        elif k in ("gauche", "droite") and n and len(self.l[self.i]) == 4:
            self.l[self.i][2](1 if k == "droite" else -1)         # réglage : (nom, ok, change, valeur)
        elif k == "ok" and n:
            l = self.l[self.i]
            l[2](1) if len(l) == 4 and l[1] is None else self.lance(l[1])
        elif k == "retour":
            self.app.retour()

    def lance(self, a):
        if isinstance(a, type):
            a = a()
        if a and not isinstance(a, Page):
            a = a()
        if isinstance(a, Page) and a not in self.app.pile:
            self.app.va(a)

    def toucher(self, x, y):
        y0, n = self._dim()
        k = self.haut + (y - y0) // 12
        if y >= y0 and k < min(len(self.l), self.haut + n):
            self.i = k
            if len(self.l[k]) == 4:
                self.touche("gauche" if x < 64 else "droite")
            else:
                self.touche("ok")


class Info(Page):
    """Texte qui défile. boutons : {'g'|'c'|'d': (texte, action)}."""

    def __init__(self, titre, texte, boutons=None, centre=False):
        self.titre, self.texte, self.b, self.centre, self.y = titre, texte, boutons or {}, centre, 0

    def _lignes(self, t):
        x = self.texte() if callable(self.texte) else self.texte
        return t.plier(x, 118)

    def dessine(self, t):
        t.texte(64 if self.centre else 3, 10, t.coupe(self.titre, 122, "GRAS"), "GRAS", ancre="c" if self.centre else "g")
        L = self._lignes(t)
        self.n = (H - 14 - (12 if self.b else 0)) // 10
        self.max = max(0, len(L) - self.n)
        self.y = min(self.y, self.max)
        for j, l in enumerate(L[self.y:self.y + self.n]):
            t.texte(62 if self.centre else 3, 22 + j * 10, l, ancre="c" if self.centre else "g")
        if self.max:
            t.ascenseur(self.y, self.max + 1, 14, self.n * 10)
        for c, (nom, _a) in self.b.items():
            t.bouton(c, nom)

    def touche(self, k):
        if k == "haut":
            self.y = max(0, self.y - 1)
        elif k == "bas":
            self.y += 1
        elif k == "retour":
            self.app.retour()
        else:
            a = self.b.get({"gauche": "g", "ok": "c", "droite": "d"}[k])
            if a:
                Menu.lance(self, a[1])

    def toucher(self, x, y):
        if y >= H - 13 and self.b:
            self.touche("gauche" if x < 42 else "ok" if x < 86 else "droite")
        elif self.b.get("c") and len(self.b) == 1:
            self.touche("ok")


class Attente(Page):
    """Travail en cours, avec une petite animation. fn() tourne derrière, fini(résultat) ensuite."""
    ips = 8

    def __init__(self, titre, texte, fn, fini):
        self.titre, self.texte, self.fn, self.fini, self.k, self.lance = titre, texte, fn, fini, 0, False
        self.stop = threading.Event()

    def ouvre(self):
        if not self.lance:
            self.lance = True
            self.app.fond(lambda: self.fn(self.stop), self.fini, self)

    def ferme(self):
        self.stop.set()

    def tic(self, dt):
        self.k += 1

    def dessine(self, t):
        t.texte(64, 11, self.titre, "GRAS", ancre="c")
        for r in range(3):
            if (self.k // 2) % 4 > r:
                for a in range(-6, 7):
                    d = (r + 1) * 6
                    x = int((d * d - min(d * d, a * a)) ** .5)
                    if abs(a) <= d * .7:
                        t.point(64 + x, 28 + a)
                        t.point(64 - x, 28 + a)
        t.cercle(64, 28, 2, plein=True)
        for j, l in enumerate(t.plier(self.texte)[:2]):
            t.texte(64, 50 + j * 10, l, ancre="c")


class Alerte(Info):
    """Petit message ; OK ou RETOUR ferme."""

    def __init__(self, titre, texte):
        super().__init__(titre, texte, {"c": ("OK", self._ok)})

    def _ok(self):
        self.app.retour()


class Confirme(Info):
    def __init__(self, titre, texte, oui, nom="Oui"):
        super().__init__(titre, texte, {"g": ("Non", lambda: self.app.retour()), "d": (nom, self._oui)})
        self.fn = oui

    def _oui(self):
        self.app.retour()
        self.fn()


class Saisie(Page):
    """Clavier à l'écran."""
    clavier = True
    CLAVIERS = (("azertyuiop", "qsdfghjklm", "wxcvbn-_. "), ("AZERTYUIOP", "QSDFGHJKLM", "WXCVBN-_. "),
                ("1234567890", "@#&()+=/:;", "!?,'\"*%$<>"))
    CHIFFRES = (("123", "456", "789", ".0-"),)

    def __init__(self, titre, fini, valeur="", maxi=40, chiffres=False):
        self.titre, self.fini, self.v, self.maxi, self.x, self.y, self.k = titre, fini, str(valeur), maxi, 0, 0, 0
        self.jeux = self.CHIFFRES if chiffres else self.CLAVIERS

    def _g(self):
        """[(x, y, largeur, touche)] de toutes les touches."""
        rangs, g = self.jeux[self.k], []
        pas, dy, y0 = (24, 9, 27) if len(rangs) == 4 else (10, 12, 28)
        for j, r in enumerate(rangs):
            for i, c in enumerate(r):
                g.append((2 + i * pas, y0 + j * dy, pas, c, i, j))
        n = len(rangs[0])
        for j, c in enumerate(("<", "ab", "OK") if len(self.jeux) > 1 else ("<", "OK")):
            g.append((104, y0 + j * 12, 23, c, n, j))
        return g

    def dessine(self, t):
        t.texte(2, 9, t.coupe(self.titre, 122, "GRAS"), "GRAS")
        t.cadre(1, 12, 126, 13, rond=True)
        v = propre(self.v)
        while t.large(v) > 116:
            v = v[1:]
        x = t.texte(4, 22, v)
        t.rect(x + 1, 14, 1, 9)
        for x, y, w, c, i, j in self._g():
            ici = (i, j) == (self.x, self.y)
            if ici:
                t.pave(x - 1, y - 1, w, 11)
            nom = {"ab": ("AB", "12", "ab")[self.k]}.get(c, "_" if c == " " else c)
            t.texte(x + w // 2 - 1, y + 7, nom, c=int(not ici), ancre="c")

    def _fais(self, c):
        if c == "<":
            self.v = self.v[:-1]
        elif c == "ab":
            self.k = (self.k + 1) % 3
        elif c == "OK":
            if self.v.strip():
                self.app.retour()
                self.fini(self.v.strip())
        elif len(self.v) < self.maxi:
            self.v += c

    def touche(self, k):
        if k == "retour":
            return self.app.retour()
        g = self._g()
        if k == "ok":
            return self._fais(next(c for *_x, c, i, j in g if (i, j) == (self.x, self.y)))
        dx, dy = {"haut": (0, -1), "bas": (0, 1), "gauche": (-1, 0), "droite": (1, 0)}[k]
        if dx:
            rang = sorted(i for *_x, i, j in g if j == self.y)
            self.x = rang[(rang.index(self.x) + dx) % len(rang)]
        else:
            col = sorted(j for *_x, i, j in g if i == self.x)
            self.y = col[(col.index(self.y) + dy) % len(col)]
        return None

    def toucher(self, x, y):
        for gx, gy, w, c, i, j in self._g():
            if gx - 1 <= x < gx + w and gy - 2 <= y < gy + 10:
                self.x, self.y = i, j
                self._fais(c)
                return

    def tape(self, ch):
        if ch == "\b":
            self._fais("<")
        elif ch == "\r":
            self._fais("OK")
        elif ch.isprintable() and (len(self.jeux) > 1 or ch in "0123456789.-") and len(self.v) < self.maxi:
            self.v += ch


def duree(s):
    s = int(s)
    return f"{s // 3600}:{s // 60 % 60:02}:{s % 60:02}" if s >= 3600 else f"{s // 60:02}:{s % 60:02}"


def maintenant():
    return time.localtime()
