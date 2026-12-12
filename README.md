# Visite virtuelle — maquette de démonstration

Le visualiseur charge `public/models/maison_test.glb` dans Three.js. Il propose une vue à la première personne, le regard par clic-glissé, le déplacement ZQSD/WASD, le saut, des collisions calculées à partir des maillages du modèle et des portes interactives. Le bouton **Photos des pièces**, en haut à droite, ouvre cinq illustrations d'ambiance générées à partir de la disposition de la maquette.

Le modèle Blender source amélioré se trouve dans `maison_test_blender.py` à la racine du dépôt. La version exportée pour le site est `public/models/maison_test.glb`. Les illustrations sont rangées dans `public/photos/`. Elles servent de références visuelles; ce ne sont pas des photographies de la maison réelle.

## Lancer sur Windows

1. Installer les dépendances une fois : `npm install`
2. Démarrer le serveur : `npm run dev`
3. Ouvrir l’adresse locale affichée par Vite, généralement `http://127.0.0.1:5173/`
4. Cliquer sur **Commencer la visite**. Maintenir le bouton gauche et glisser pour regarder autour; viser une porte puis appuyer sur **E** (ou cliquer la porte) pour l’ouvrir ou la fermer; Échap met fin à la visite.

Le serveur doit rester ouvert pendant la visite. La maquette actuelle est une scène procédurale de démonstration, pas la reconstruction photogrammétrique d’une maison réelle.

## Publier sur GitHub Pages

Le workflow `.github/workflows/pages.yml` compile le site et le publie à chaque mise à jour de la branche `master` ou `main`. Dans le dépôt GitHub, choisissez **Settings → Pages → Build and deployment → GitHub Actions**. Le modèle GLB est livré avec le dépôt dans `public/models/`.
