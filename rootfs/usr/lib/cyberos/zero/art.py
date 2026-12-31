"""Dessins originaux de Cyber Zero : le poulpe et les petites icônes 14 x 14."""
import math

ICONES = {
    "subghz": ["              ", "  #        #  ", " #  #    #  # ", " # #      # # ", " # #  ##  # # ", " # #  ##  # # ", " #  # ## #  # ",
               "  #   ##   #  ", "      ##      ", "     ####     ", "     #  #     ", "    #    #    ", "    ######    ", "              "],
    "rfid": ["              ", "    ######    ", "   #      #   ", "  #  ####  #  ", "    #    #    ", "      ##      ", "      ##      ",
             " ############ ", " #          # ", " # ###      # ", " #      ### # ", " #          # ", " ############ ", "              "],
    "nfc": ["              ", "         #    ", "     #    #   ", "  #   #   #   ", "   #  #    #  ", "   #   #   #  ", "   ##  #   #  ",
            "   ##  #   #  ", "   #   #   #  ", "   #  #    #  ", "  #   #   #   ", "     #    #   ", "         #    ", "              "],
    "ir": ["              ", "   ########   ", "   #      #   ", "   # #### #   ", "   # #### #   ", "   #      #   ", "   # #  # #   ",
           "   #      #   ", "   # #  # #   ", "   #      #   ", "   # #  # #   ", "   #      #   ", "   ########   ", "              "],
    "gpio": ["              ", "  #  #  #  #  ", "  #  #  #  #  ", " ############ ", " #          # ", " # #      # # ", " #          # ",
             " #    ##    # ", " #    ##    # ", " # #      # # ", " ############ ", "  #  #  #  #  ", "  #  #  #  #  ", "              "],
    "ibutton": ["              ", "     ####     ", "   ##    ##   ", "  #        #  ", "  #  ####  #  ", " #  #    #  # ", " #  # ## #  # ",
                " #  # ## #  # ", " #  #    #  # ", "  #  ####  #  ", "  #        #  ", "   ##    ##   ", "     ####     ", "              "],
    "archive": ["              ", " #####        ", " #    #       ", " ############ ", " #          # ", " #  ######  # ", " #          # ",
                " #  ######  # ", " #          # ", " #  ####    # ", " #          # ", " ############ ", "              ", "              "],
    "apps": ["              ", " #####  ##### ", " #   #  #   # ", " #   #  #   # ", " #   #  #   # ", " #####  ##### ", "              ",
             "              ", " #####    #   ", " #   #   ###  ", " #   #  ##### ", " #   #   ###  ", " #####    #   ", "              "],
    "jeux": ["              ", "              ", "  ##########  ", " #          # ", " #  #    #  # ", " # ###      # ", " #  #   #   # ",
             " #          # ", " #  ######  # ", " # #      # # ", "  #        #  ", "              ", "              ", "              "],
    "reglages": ["              ", "      ##      ", "  ##  ##  ##  ", "  ##########  ", "   ###  ###   ", "   #      #   ", " ###      ### ",
                 " ###      ### ", "   #      #   ", "   ###  ###   ", "  ##########  ", "  ##  ##  ##  ", "      ##      ", "              "],
}


def poulpe(t, x, y, k=0, humeur="bien", regard=0, dort=False, bras=0):
    """Poulpe d'environ 36 x 34, centré en x, posé en y. k = image d'animation."""
    b = round(math.sin(k * .5))                       # respire
    cy = y - 20 + b
    for i in range(6):                                 # tentacules
        px = x - 13 + i * 5 + (i > 2)
        for j in range(12 - b):
            d = math.sin(j * .55 + k * .5 + i * 1.3) * (1 + j / 6)
            if bras and i in (0, 5):
                s = -1 if i == 0 else 1
                xx, yy = px + s * j * .9, cy + 8 - j * .8 + math.sin(k + j * .4)
            else:
                xx, yy = px + d + (i - 2.5) * j * .22, cy + 9 + j
            t.rect(round(xx), round(yy), 3, 2)
    for j in range(-13, 11):                           # tête : contour noir, dedans clair
        w = 13 if j > 3 else int((1 - (max(0, 3 - j) / 17) ** 2) ** .5 * 13.5)
        t.rect(x - w - 1, cy + j, 2 * w + 3, 1)
        if j not in (-13, 10):
            t.rect(x - w + 1, cy + j, 2 * w - 1, 1, 0)
    t.rect(x - 8, cy - 9, 2, 1)
    t.rect(x - 9, cy - 8, 2, 2)
    for s in (-6, 6):                                  # yeux
        ex = x + s
        if dort or (k % 23 == 0 and humeur != "triste"):
            t.rect(ex - 2, cy + 1, 5, 1)
            continue
        t.rect(ex - 2, cy - 2, 5, 6)
        t.rect(ex - 1 + regard, cy - 1, 2, 2, 0)
        if humeur == "triste":
            t.ligne(ex - 3 if s > 0 else ex - 3, cy - 5 + (0 if s > 0 else 2), ex + 3, cy - 5 + (2 if s > 0 else 0))
    if dort:
        t.cercle(x, cy + 6, 1)
    elif humeur == "content":
        t.ligne(x - 3, cy + 5, x - 1, cy + 7)
        t.rect(x - 1, cy + 7, 3, 1)
        t.ligne(x + 1, cy + 7, x + 3, cy + 5)
    elif humeur == "triste":
        t.rect(x - 1, cy + 5, 3, 1)
        t.point(x - 2, cy + 6)
        t.point(x + 2, cy + 6)
    else:
        t.rect(x - 2, cy + 6, 5, 1)
