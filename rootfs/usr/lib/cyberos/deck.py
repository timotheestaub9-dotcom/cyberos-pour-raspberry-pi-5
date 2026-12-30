#!/usr/bin/python3
"""Commandes : une grille de boutons, on touche, ça tourne dans le terminal."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import *  # noqa: E402,F403
import commands_db as db  # noqa: E402


class Deck(AppWindow):
    def __init__(self):
        super().__init__("cyber-deck", "COMMANDES")
        cats = {}
        for c in db.load():
            cats.setdefault(c.cat, []).append(c)
        for cat, items in cats.items():
            self.page(cat, cat, self.grid(items))
        self.page("+", "＋ Ajouter", self.form())

    def grid(self, items):
        f = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, homogeneous=True, column_spacing=10, row_spacing=10,
                        min_children_per_line=2, max_children_per_line=3, valign=Gtk.Align.START)
        for c in items:
            b = Gtk.Button()
            b.set_can_focus(False)
            d = label(c.desc, "dim")
            d.set_ellipsize(3)
            b.add(box(True, 4, label(c.name, "accent"), d))
            b.connect("clicked", lambda _b, i=c.id: spawn(["cyber-run", i]))
            b.set_size_request(230, 74)
            f.add(b)
            if c.cat == "Perso":
                b.connect("button-press-event", self.maybe_delete, c)
        for ch in f.get_children():
            ch.set_can_focus(False)
        if items and items[0].cat == "Perso":
            return box(True, 12, f, label("Pour en supprimer une : cyber rm ID dans le terminal (cyber list pour les ID).", "dim"))
        return f

    def maybe_delete(self, _b, e, c):
        if e.button == 3:
            db.remove(c.id)
            _b.set_sensitive(False)
        return False

    def form(self):
        name, cmd = watch_entry(Gtk.Entry(placeholder_text="Nom du bouton")), watch_entry(
            Gtk.Entry(placeholder_text="Commande, ex. : ping {Adresse=1.1.1.1}"))
        msg = label("", "ok")

        def save():
            if name.get_text().strip() and cmd.get_text().strip():
                ident = db.add(name.get_text(), cmd.get_text())
                msg.set_text(f"Enregistrée. Elle est dans l'onglet Perso à la prochaine ouverture (cyber run {ident}).")
                name.set_text("")
                cmd.set_text("")
        return box(True, 14, label("Nouvelle commande", "h1"), name, cmd,
                   box(False, 10, button("Enregistrer", save, "primary")), msg,
                   label("{Question} ou {Question=défaut} : la valeur te sera demandée au lancement.", "dim", wrap=True))


if __name__ == "__main__":
    Deck().open(sys.argv[1] if len(sys.argv) > 1 else None)
