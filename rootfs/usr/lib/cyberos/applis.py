"""Les applis du deck : une seule liste, pour l'accueil et pour « cyber-mains »."""

BROWSER = ["cyber-browser"]
# id, nom, sous-titre, icône, commande, app_id attendu (None = toujours une nouvelle fenêtre)
APPS = [
    ("term", "TERMINAL", "bash + 40 commandes", "terminal", ["foot", "--app-id=cyber-term"], "cyber-term"),
    ("claude", "CLAUDE", "claude.ai, ton compte", "claude", ["cyber-browser", "--claude"], "chrome-claude.ai"),
    ("web", "NAVIGATEUR", "Chromium", "web", BROWSER, ("chromium", "google-chrome")),
    ("code", "CLAUDE CODE", "il pilote ton deck", "code", ["foot", "--app-id=cyber-code", "-e", "cyber", "code"], "cyber-code"),
    ("net", "RÉSEAU", "Wi-Fi, Ethernet, partage", "network", ["cyber-net"], "cyber-net"),
    ("bt", "BLUETOOTH", "clavier, casque, manette", "bluetooth", ["cyber-net", "bluetooth"], "cyber-net"),
    ("deck", "COMMANDES", "un doigt, une commande", "deck", ["cyber-deck"], "cyber-deck"),
    ("sys", "MONITEUR", "CPU, RAM, process", "monitor", ["foot", "--app-id=cyber-sys", "-e", "btop"], "cyber-sys"),
    ("files", "FICHIERS", "tes documents", "files", ["env", "GTK_THEME=Adwaita:dark", "pcmanfm"], "pcmanfm"),
    ("phone", "TÉLÉPHONE", "appelle avec ta box", "phone", ["cyber-phone"], "cyber-phone"),
    ("set", "RÉGLAGES", "écran, clavier, son", "settings", ["cyber-settings"], "cyber-settings"),
    ("alerte", "ALERTE", "survie, Wi-Fi sans box", "alerte", ["cyber-alerte"], "cyber-alerte"),
]
SHORT = {"cyber-term": "TERMINAL", "cyber-net": "RÉSEAU", "cyber-deck": "COMMANDES", "cyber-settings": "RÉGLAGES", "cyber-phone": "TÉLÉPHONE", "cyber-alerte": "ALERTE",
         "cyber-code": "CLAUDE CODE", "cyber-sys": "MONITEUR", "chromium": "WEB", "google-chrome": "WEB", "pcmanfm": "FICHIERS"}
