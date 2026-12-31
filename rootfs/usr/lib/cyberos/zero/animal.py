"""Le poulpe : expérience, niveau, humeur. Il grandit quand on se sert de Cyber Zero."""
import math
import random
import time

from . import art, store
from .core import W, Confirme, Page, maintenant

NOMS = ("Kraki", "Bulle", "Tako", "Zigzag", "Pixel", "Nemo", "Ohm", "Octo", "Volt", "Fizz", "Mousse", "Turbo")


class Animal:
    def __init__(self):
        d = store.lis_json("poulpe.json", {})
        self.nom = d.get("nom") or random.choice(NOMS)
        self.xp, self.joie = int(d.get("xp", 0)), float(d.get("joie", 8))
        self.vu, self.jour, self.gagne = float(d.get("vu", time.time())), d.get("jour", ""), int(d.get("gagne", 0))
        self.vieillit()
        if not d.get("nom"):
            self.garde()

    def garde(self):
        try:
            store.ecris_json("poulpe.json", {"nom": self.nom, "xp": self.xp, "joie": self.joie, "vu": self.vu, "jour": self.jour, "gagne": self.gagne})
        except OSError:
            pass

    def vieillit(self):
        """L'humeur baisse d'un point toutes les 6 heures sans s'occuper de lui."""
        h = max(0, time.time() - self.vu) / 21600
        self.joie, self.vu = max(0, self.joie - h), time.time()

    def aime(self, n=1):
        """Une action utile. Au plus 60 points par jour : pas la peine d'appuyer mille fois sur le même bouton."""
        self.vieillit()
        j = time.strftime("%Y-%m-%d")
        if j != self.jour:
            self.jour, self.gagne = j, 0
        n = min(n, max(0, 60 - self.gagne))
        avant = self.niveau
        self.xp, self.gagne, self.joie = self.xp + n, self.gagne + n, min(14, self.joie + .5)
        self.garde()
        return self.niveau > avant

    @staticmethod
    def seuil(n):
        return 10 * n * (n - 1) // 2 + 10 * (n - 1)       # 0, 20, 50, 90, 140…

    @property
    def niveau(self):
        n = 1
        while n < 30 and self.xp >= self.seuil(n + 1):
            n += 1
        return n

    @property
    def humeur(self):
        return "content" if self.joie >= 9 else "bien" if self.joie >= 4 else "triste"


class Passeport(Page):
    ips = 6

    def __init__(self, a):
        self.a, self.k = a, 0

    def tic(self, dt):
        self.k += 1

    def dessine(self, t):
        a = self.a
        t.cadre(0, 0, W, 64, rond=True)
        t.rect(3, 3, 44, 58)
        t.rect(4, 4, 42, 56, 0)
        art.poulpe(t, 25, 52, self.k, a.humeur, bras=a.humeur == "content")
        t.texte(51, 12, "PASSEPORT", "GRAS")
        t.texte(51, 24, "Nom : " + a.nom)
        t.texte(51, 34, "Humeur : " + {"content": "ravi", "bien": "bien", "triste": "triste"}[a.humeur])
        t.texte(51, 44, f"Niveau : {a.niveau}")
        s0, s1 = a.seuil(a.niveau), a.seuil(a.niveau + 1)
        t.cadre(51, 50, 72, 8, rond=True)
        t.rect(53, 52, max(1, 68 * (a.xp - s0) // (s1 - s0)) if a.niveau < 30 else 68, 4)

    def touche(self, k):
        if k == "ok":
            self.app.va(Confirme("Nouveau poulpe ?", "Il repart au niveau 1, avec un autre nom.", self.neuf, "Repartir"))
        else:
            self.app.retour()

    def neuf(self):
        self.a.nom, self.a.xp, self.a.joie, self.a.gagne = random.choice([n for n in NOMS if n != self.a.nom]), 0, 8, 0
        self.a.garde()


class Scene:
    """Le fond du bureau : l'animal dans son décor, selon l'heure."""

    def __init__(self, a):
        self.a, self.k, self.x, self.dx, self.pause = a, 0, 64.0, .0, 0
        self.bulles, self.scene = [], 0

    def tic(self, dt):
        self.k += 1
        if self.pause:
            self.pause -= 1
        elif random.random() < .02:
            self.dx, self.pause = random.choice((-.6, .6, 0, 0)), 30
        if not self.nuit():
            self.x += self.dx
            if not 34 < self.x < 94:
                self.dx = -self.dx
                self.x = min(94, max(34, self.x))
        if random.random() < .12 and len(self.bulles) < 7:
            self.bulles.append([self.x + random.randint(-9, 9), 30.0, random.choice((1, 1, 2))])
        for b in self.bulles:
            b[1] -= .7
        self.bulles = [b for b in self.bulles if b[1] > 12]

    @staticmethod
    def nuit():
        return not 7 <= maintenant().tm_hour < 23

    def dessine(self, t):
        for x in range(0, W, 1):                                 # sable
            t.point(x, 62 + (x * 7 % 5 == 0))
            if x * 13 % 11 == 0:
                t.point(x, 60 + x % 2)
        for x0, n in ((8, 26), (15, 17), (113, 22), (121, 31)):    # algues
            for j in range(n):
                t.rect(x0 + round(math.sin(j * .35 + self.k * .15 + x0) * 1.6), 61 - j, 2, 1)
        for x, y, r in self.bulles:
            t.cercle(int(x), int(y), r)
        n, h = self.nuit(), self.a.humeur
        art.poulpe(t, int(self.x), 62, self.k // 2, h, regard=(self.dx > 0) - (self.dx < 0), dort=n, bras=h == "content" and not n and self.k // 40 % 3 == 0)
        if n:
            for i in range(3):
                t.texte(int(self.x) + 18 + i * 6, 36 - i * 7 + self.k // 4 % 2, "z", "MINI" if i < 1 else "FIN")
