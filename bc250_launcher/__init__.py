"""bc250-launcher : interface manette pour la BC-250 (jeux PS5 via KytyPS5, jeux Steam), style Steam Deck.

Navigation : croix / stick, A = valider, B = retour, Y = jouer, L1/R1 = onglets ou filtres,
Options (Start) = panneau d'accès rapide. Barre latérale : gauche depuis le bord du contenu.
En jeu : PS + Select maintenus 2 s = quitter ; Create (bouton de partage) = capture d'écran.
Réglages : mises à jour (KytyPS5 et dépôts de MastaG), stockage par jeu, veille de l'écran, animations.
Clavier (secours) : flèches, Entrée, Échap, Y, X, Q/E, Tab.
Diagnostic : bc250-launcher --save-info PPSA38500 (textes lus dans les sauvegardes).
Migration depuis kyty-menu (faite au démarrage) : bc250-launcher --migrate.
"""
import os

os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
