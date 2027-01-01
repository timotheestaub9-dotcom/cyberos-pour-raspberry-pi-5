"""Guides du mode alerte. Textes courts, lisibles en pleine panique. Même contenu sur le deck et sur la page des téléphones.

Chiffres recoupés en janvier 2027 : réanimation et étouffement (ERC, MSD, Croix-Rouge), brûlures (NHS, British Burn Association), garrot (fiches des
sapeurs-pompiers), eau (CDC, EPA, Eawag), CO (Santé publique France), signal alpin (Club alpin suisse), signaux au sol (FAA), sirènes (France, Suisse)."""

AVERTISSEMENT = "Aide-mémoire : il ne remplace ni les secours, ni une formation. Dès qu'un réseau marche, appelle le 112."

# (id, titre, [(sous-titre, [lignes])])
_G = [
    ("numeros", "Numéros d'urgence", [
        ("D'abord", ["112 : marche dans toute l'Europe, même sans crédit, et souvent sur le réseau d'un autre opérateur.",
                     "Un téléphone sans barres de réseau peut parfois quand même appeler le 112 : essaie dehors, en hauteur.",
                     "Un SMS passe parfois quand un appel ne passe pas."]),
        ("France", ["15 SAMU · 18 pompiers · 17 police · 196 secours en mer", "114 par SMS si tu ne peux pas parler ou entendre"]),
        ("Suisse", ["144 ambulance · 118 pompiers · 117 police · 1414 Rega · 145 intoxication"]),
        ("Belgique et Luxembourg", ["Belgique : 112 ambulance et pompiers · 101 police", "Luxembourg : 112 secours · 113 police"]),
        ("Canada et États-Unis", ["911"]),
        ("Ce qu'il faut dire", ["Où tu es, le plus précisément possible.", "Ce qui s'est passé, combien de blessés, dans quel état.",
                                "Ne raccroche pas le premier."])]),
    ("coeur", "Il ne respire plus : massage cardiaque", [
        ("Vérifie", ["Il ne répond pas et ne bouge pas.", "Tête un peu en arrière : regarde 10 secondes si le ventre ou la poitrine se soulève.",
                     "Pas de respiration, ou des râles bizarres : commence tout de suite."]),
        ("Masse", ["Fais appeler le 112 et chercher un défibrillateur.", "Allonge-le sur le dos, sur du dur.",
                   "Deux mains au milieu de la poitrine, bras tendus.", "Enfonce de 5 à 6 cm, 100 à 120 fois par minute, et laisse remonter à chaque fois.",
                   "Si tu sais faire : 30 appuis, puis 2 insufflations. Sinon, masse sans t'arrêter.", "Changez de personne toutes les 2 minutes."]),
        ("Défibrillateur", ["Allume-le et fais ce qu'il dit. Il ne choque que si c'est utile."]),
        ("Enfant", ["Appuie d'un tiers de l'épaisseur de la poitrine. Une seule main, ou deux doigts pour un bébé.",
                    "Si tu sais faire : commence par 5 insufflations."]),
        ("Aide", ["Onglet Minuteurs : le métronome donne le bon rythme."])]),
    ("sang", "Ça saigne beaucoup", [
        ("Tout de suite", ["Appuie fort sur la plaie, avec un tissu propre ou la main (protège-la si tu peux).", "Allonge la personne et appelle le 112.",
                           "N'arrête pas d'appuyer. Si ça traverse, ajoute du tissu par-dessus."]),
        ("Garrot : seulement si appuyer ne suffit pas", ["Uniquement sur un bras ou une jambe.",
                                                       "Une bande large (3 cm ou plus), 5 à 7 cm au-dessus de la plaie, jamais sur le coude ou le genou.",
                                                       "Serre jusqu'à ce que ça s'arrête de couler. Ça fait mal, c'est normal.",
                                                       "Note l'heure de pose. Ne le desserre pas et ne le cache pas."]),
        ("Objet planté", ["Ne l'enlève jamais. Appuie autour et cale-le."])]),
    ("etouffe", "Il s'étouffe", [
        ("Il tousse ou parle", ["Encourage-le à tousser. Ne tape pas."]),
        ("Il ne peut plus parler ni respirer", ["Penche-le en avant : jusqu'à 5 claques fortes entre les omoplates.",
                                               "Ça ne sort pas : place-toi derrière, un poing au-dessus du nombril, et tire jusqu'à 5 fois vers toi et vers le haut.",
                                               "Recommence 5 et 5."]),
        ("Femme enceinte ou personne très forte", ["Appuie au milieu de la poitrine, pas sur le ventre."]),
        ("Bébé de moins d'un an", ["À plat ventre sur ton avant-bras, tête plus bas : 5 claques.",
                                    "Puis sur le dos : 5 appuis avec deux doigts au milieu de la poitrine. Jamais sur le ventre."]),
        ("Il perd connaissance", ["Appelle le 112 et commence le massage cardiaque."])]),
    ("inconscient", "Inconscient, mais il respire", [
        ("À faire", ["Tourne-le sur le côté, d'un bloc, bouche vers le sol pour qu'il ne s'étouffe pas.", "Genou du dessus plié devant, pour le caler.",
                     "Appelle le 112, couvre-le, et regarde sans arrêt s'il respire."]),
        ("Après une chute ou un choc", ["S'il est conscient : ne le bouge pas et tiens-lui la tête droite.",
                                        "Déplace-le seulement si rester est mortel (feu, eau, circulation)."])]),
    ("brulure", "Brûlure", [
        ("À faire", ["Eau fraîche du robinet qui coule doucement, pendant 20 minutes, le plus vite possible.",
                     "Enlève bagues et vêtements autour, sauf ce qui colle à la peau.", "Couvre avec un film alimentaire ou un tissu propre."]),
        ("À ne pas faire", ["Pas de glace, pas de beurre, pas de crème. Ne perce pas les cloques."]),
        ("Appelle le 112 si", ["La brûlure est plus grande que la moitié de sa paume, ou au visage, aux mains, près d'une articulation.",
                               "Elle est blanche, noire, ou ne fait pas mal.", "Elle est électrique ou chimique (rince longtemps à l'eau)."]),
        ("Attention au froid", ["Grande brûlure, enfant ou personne âgée : garde le reste du corps au chaud. Arrête si la personne grelotte."])]),
    ("avc", "AVC, malaise, allergie", [
        ("AVC : un seul signe suffit", ["La bouche tombe d'un côté.", "Un bras ou une jambe ne répond plus.", "Il parle mal ou ne comprend plus.",
                                         "Appelle le 15 ou le 112 et note l'heure du début. Ne donne ni à manger ni à boire."]),
        ("Douleur dans la poitrine", ["Elle serre et dure : 112 tout de suite. Installe-le demi-assis, sans effort."]),
        ("Allergie grave", ["Visage gonflé, mal à respirer : stylo d'adrénaline s'il en a un, dans la cuisse, et 112."])]),
    ("co", "Monoxyde de carbone : le gaz invisible", [
        ("Le piège des coupures de courant", ["Jamais de barbecue, réchaud, brasero ou groupe électrogène à l'intérieur, même fenêtre ouverte.",
                                             "Jamais de moteur de voiture dans un garage.", "Ce gaz ne se voit pas et ne sent rien."]),
        ("Les signes", ["Mal à la tête, nausées, fatigue, vertiges. Surtout si plusieurs personnes ou les animaux en ont en même temps."]),
        ("À faire", ["Ouvre tout.", "Éteins les appareils, si c'est rapide.", "Sortez tous.", "Appelle le 112, et n'y retourne pas."])]),
    ("eau", "Rendre l'eau buvable", [
        ("Combien", ["Environ 2 litres à boire par personne et par jour, plus s'il fait chaud.", "Pense au chauffe-eau et aux glaçons : c'est de l'eau potable."]),
        ("1. Filtre si elle est trouble", ["Laisse reposer, puis passe-la dans un tissu propre ou un filtre à café. Ça ne suffit pas à la rendre buvable."]),
        ("2. Fais bouillir : le plus sûr", ["Gros bouillons pendant 1 minute. 3 minutes au-dessus de 2000 m.", "Laisse refroidir couvert."]),
        ("Ou Javel", ["Seulement de la Javel nature : sans parfum, sans détergent, pas périmée.", "À 2,6 % : 4 gouttes par litre. À 5 ou 6 % : 2 gouttes par litre.",
                      "Eau trouble ou très froide : double la dose.", "Mélange, attends 30 minutes. Ça doit sentir un tout petit peu le chlore."]),
        ("Ou soleil", ["Bouteille en plastique transparent (PET) de 2 litres maximum, eau claire, couchée en plein soleil.",
                       "6 heures s'il fait beau, 2 jours si c'est nuageux. Ne marche pas sous la pluie."]),
        ("Attention", ["Rien de tout ça n'enlève l'essence, les pesticides ou les métaux.", "Ne bois jamais d'eau de mer."])]),
    ("froid", "Avoir trop froid", [
        ("Se protéger", ["Une seule pièce, tout le monde ensemble. Bouche le bas des portes.", "Plusieurs couches sèches, un bonnet, et du carton ou un matelas entre toi et le sol.",
                         "Bouge un peu, mange et bois."]),
        ("Hypothermie : les signes", ["Il tremble fort, parle mal, devient maladroit. S'il arrête de trembler et s'endort, c'est très grave."]),
        ("À faire", ["Mets-le à l'abri, doucement, sans gestes brusques.", "Enlève le mouillé, sèche, enveloppe tout, isole du sol.",
                     "S'il est bien réveillé : boisson chaude.", "Appelle le 112."]),
        ("À ne pas faire", ["Pas d'alcool, pas de frictions, pas de bain très chaud."])]),
    ("chaud", "Avoir trop chaud", [
        ("Se protéger", ["Volets et fenêtres fermés le jour, ouverts la nuit.", "Bois souvent, mouille ta peau, évite l'effort entre midi et 17 h."]),
        ("Coup de chaleur : les signes", ["Corps brûlant (39 °C ou plus), propos bizarres, vertiges, nausées, perte de connaissance."]),
        ("À faire", ["112 tout de suite.", "À l'ombre, déshabille-le, mouille tout le corps et fais de l'air.", "S'il est bien réveillé : petites gorgées d'eau.",
                     "Pas de médicament contre la fièvre."])]),
    ("feu", "Faire un feu", [
        ("Où", ["Dehors, sur de la terre nue, loin des arbres et de la tente, avec de l'eau à côté.", "Jamais par grand vent ou en période de sécheresse."]),
        ("Comment", ["Prépare trois tas avant d'allumer : allume-feu (herbe sèche, écorce de bouleau, papier), brindilles comme des allumettes, puis bois gros comme un pouce.",
                     "Le bois mort encore accroché aux arbres est plus sec que celui du sol.", "Monte un petit tipi, allume en bas du côté du vent.",
                     "Ajoute du bois petit à petit, laisse passer l'air."]),
        ("Sans briquet", ["Lunettes de loupe ou loupe au soleil.", "Pile et laine d'acier fine : ça s'enflamme tout de suite, attention aux doigts."]),
        ("Éteindre", ["Noie-le, remue, noie encore. La cendre doit être froide à la main."])]),
    ("abri", "S'abriter dehors", [
        ("Choisir l'endroit", ["À l'abri du vent, sur un point un peu haut.", "Pas dans un creux, un lit de rivière, sous une branche morte ou au pied d'une falaise."]),
        ("Le plus simple", ["Une corde entre deux arbres, une bâche par-dessus, des pierres sur les bords.", "Le dos contre le vent. Petit, ça garde la chaleur."]),
        ("Sans bâche", ["Une grande branche posée sur un tronc, des branches de chaque côté, puis beaucoup de feuilles : 50 cm ou plus.",
                        "Le sol te refroidit plus que l'air : fais un matelas épais de feuilles sèches."]),
        ("Orage", ["Pas sous un arbre seul, pas sur une crête. Accroupi, pieds serrés, loin des autres et du métal."])]),
    ("signaux", "Se faire repérer", [
        ("Reste où tu es", ["Si tu es perdu et à l'abri, ne bouge plus : on te trouvera plus vite."]),
        ("Montagne", ["6 signaux par minute (sifflet, cri, lampe), puis 1 minute de pause, et recommence.", "On te répond par 3 signaux par minute."]),
        ("SOS en morse", ["3 courts, 3 longs, 3 courts. Onglet Signaux : l'écran le fait pour toi."]),
        ("Hélicoptère", ["Bras levés en Y : oui, j'ai besoin d'aide.", "Un bras en haut, un bras en bas, comme un N : non, tout va bien.", "Attache tout ce qui peut s'envoler. N'approche pas sans qu'on te le dise."]),
        ("Écrire au sol, en très grand", ["V : besoin d'aide. X : blessé. Flèche : on est partis par là.", "Traits de 6 mètres ou plus, qui se voient bien (branches, tissu, neige tassée)."])]),
    ("catastrophe", "Séisme, inondation, tempête", [
        ("Dans tous les cas", ["Écoute une radio à piles ou celle d'une voiture.", "Ne va pas chercher les enfants à l'école : ils y sont protégés.",
                               "Téléphone seulement pour une urgence, pour laisser le réseau libre."]),
        ("Séisme", ["Dedans : sous une table solide, loin des fenêtres, et tiens-toi.", "Dehors : loin des murs et des fils.",
                    "Après : coupe le gaz et l'électricité, sors par l'escalier, attends-toi à d'autres secousses."]),
        ("Inondation", ["Monte à l'étage à pied. Ne descends jamais à la cave.", "Ne traverse pas l'eau, ni à pied ni en voiture : 30 cm suffisent à emporter une voiture.",
                        "Coupe l'électricité si tu peux le faire les pieds au sec."]),
        ("Tempête", ["Enferme-toi, loin des fenêtres. Ne touche pas aux fils tombés."]),
        ("Incendie", ["Sors et ferme les portes. Fumée : baisse-toi.", "Bloqué : ferme la porte, tissu mouillé en bas, montre-toi à la fenêtre."])]),
    ("sirene", "La sirène sonne", [
        ("France", ["Alerte : un son qui monte et descend, 1 minute 41, trois fois de suite.", "Fin : un son continu de 30 secondes.",
                    "Un seul cycle à midi, le premier mercredi du mois : c'est un essai."]),
        ("Suisse", ["Alarme générale : un son qui monte et descend pendant 1 minute, répété un peu plus tard.",
                    "Alarme-eau, sous un barrage : 12 sons graves de 20 secondes. Quitte la zone tout de suite, vers le haut.", "Essai : premier mercredi de février."]),
        ("À faire", ["Entre dans un bâtiment. Une voiture ne protège pas.", "Ferme portes et fenêtres, bouche les aérations, éloigne-toi des vitres.",
                     "Coupe la ventilation. Écoute la radio et attends la fin d'alerte."])]),
    ("coupure", "Longue coupure de courant", [
        ("Tout de suite", ["Débranche les appareils fragiles. Laisse une lampe allumée pour voir quand ça revient.", "Remplis des bouteilles d'eau tant qu'il y a de la pression.",
                           "Préviens les voisins âgés ou malades."]),
        ("Nourriture", ["Frigo fermé : environ 4 heures. Congélateur plein et fermé : environ 48 heures.", "Mange d'abord le frigo, puis le congélateur, puis les conserves.", "Dans le doute, jette."]),
        ("Lumière et chaleur", ["Lampes plutôt que bougies. Jamais de bougie sans surveillance.", "Pas de barbecue ni de réchaud dedans : voir Monoxyde de carbone."])]),
    ("manger", "Manger dehors : attention", [
        ("La règle", ["On tient des semaines sans manger, mais seulement quelques jours sans boire : occupe-toi d'abord de l'eau, du froid et de l'abri."]),
        ("Ne mange jamais", ["Un champignon, une baie ou une plante que tu ne connais pas à 100 %.", "Le test « j'en goûte un petit bout » peut tuer."]),
        ("Intoxication", ["Appelle le 15 ou le 112, en Suisse le 145. Garde un morceau de ce qui a été mangé. Ne fais pas vomir."])]),
    ("tete", "Rester calme", [
        ("S.T.O.P.", ["Stop : assieds-toi, respire.", "Réfléchis : qu'est-ce qui est vraiment dangereux, là, maintenant ?", "Observe : qui est là, qu'est-ce qu'on a ?",
                      "Prépare un plan simple, et suis-le."]),
        ("Respirer", ["Inspire 4 secondes, expire 6 secondes, pendant 3 minutes."]),
        ("Dans quel ordre", ["Le danger immédiat, les blessés, l'abri et la chaleur, l'eau, se signaler, puis la nourriture."])]),
]
GUIDES = {"avertissement": AVERTISSEMENT, "guides": [{"id": i, "titre": t, "parties": [{"titre": s, "lignes": x} for s, x in p]} for i, t, p in _G]}

SAC = ["Eau : 6 litres par personne", "Nourriture sans cuisson", "Ouvre-boîte", "Lampe et piles", "Radio à piles", "Trousse de secours", "Médicaments et ordonnances",
       "Vêtements chauds et de pluie", "Couverture de survie", "Papiers importants (copies)", "Un peu d'argent liquide", "Doubles des clés", "Chargeur et batterie externe",
       "Briquet ou allumettes", "Sifflet", "Couteau multifonction", "Papier toilette, savon", "Papier et crayon", "De quoi s'occuper", "Nourriture de l'animal"]
