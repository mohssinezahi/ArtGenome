# Tester le catalogue de référence

Pour tester la nouvelle page principale de recherche visuelle, suivre
[le guide d’investigation](../docs/VISUAL_INVESTIGATION.md). Cette page concerne la galerie secondaire.

Ouvrir **http://127.0.0.1:3010/collection**. L’interface utilise le catalogue réel de 600 œuvres.

1. **Rechercher** `Dancing Girl`. Une seule fiche doit apparaître. L’ouvrir : l’artiste, la datation, les dimensions et le lien vers le Met sont visibles. Fermer avec Échap.
2. **Ajouter cette œuvre aux favoris**, recharger la page, puis ouvrir « Ma collection ». L’œuvre est toujours présente. Retirer le favori pour vérifier l’état vide.
3. Dans **Explorer**, sélectionner « Peintures » : 150 résultats. Ouvrir « Filtres » et essayer une culture ou une période. « Réinitialiser » restaure le catalogue complet.
4. **Comparer trois œuvres** à l’aide des boutons sur les images, puis ouvrir la comparaison. Une quatrième sélection est refusée avec un message clair.
5. Sélectionner **Dessins**, puis **Exporter CSV**. Le fichier contient les 150 dessins filtrés, pas tout le catalogue.
6. Dans **Observatoire**, vérifier les quatre catégories de 150 œuvres et les taux de métadonnées présentes. Les valeurs manquantes ne sont pas inventées.
7. Réduire la fenêtre à la largeur d’un téléphone : navigation compacte, galerie sur deux colonnes et aucun débordement horizontal.

## Résultats vérifiés le 21 décembre 2026

- Build de production Next.js et contrôle TypeScript : réussis.
- 14 contrôles navigateur automatisés : réussis ; aucune erreur JavaScript de page.
- Tests Python du moteur existant : 24 réussis ; Ruff : réussi lors de l’audit initial.
- 600 œuvres validées avant construction de l’interface ; empreinte du manifeste inchangée après construction.
- npm : aucune vulnérabilité signalée lors de l’installation.
- Next.js 16.5.3, React 19.3.1, TypeScript et Tailwind CSS 4.3.5 ; dépendances verrouillées.

Preuves : `../reports/frontend/checks.json` et captures dans le même dossier.
Les favoris sont propres au navigateur. La recherche est textuelle et ne constitue
pas un moteur de similarité visuelle ou une recommandation IA.

## Relancer

```powershell
Set-Location 'D:\Projects\artgenome\frontend'
npm.cmd start
```

Après modification du code, exécuter `npm.cmd run build` avant `npm.cmd start`.
Si le port 3010 est déjà utilisé par ArtGenome, ouvrir directement son adresse.
Consulter `README.md` pour installer les dépendances et relancer les tests automatisés.
