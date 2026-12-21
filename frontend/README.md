# ArtGenome — interface d'investigation

La page principale `/` permet d'importer une œuvre ou de choisir un cas anonyme,
de rechercher ses voisins visuels CLIP, de comparer les sources et d'exporter un dossier.
La galerie, les favoris, les filtres textuels et les exports CSV restent dans `/collection`.

## Lancer

Depuis le dossier racine ArtGenome :

```powershell
& '.\.venv\Scripts\python.exe' start_research.py
```

Ouvrir **http://127.0.0.1:3010**. Le lanceur nécessite le build Next.js et l'index CLIP.
Voir [le guide complet](../docs/VISUAL_INVESTIGATION.md) pour les préparer.
Pour reconstruire le frontend : `npm.cmd ci`, puis `npm.cmd run build` dans `frontend/`.
`npm.cmd run dev` lance le développement ; l'API Python doit également être active.

## Architecture

- Next.js App Router, React, TypeScript, Tailwind CSS et Lucide ; versions dans le lock npm.
- `/api/investigation/*` transmet les opérations autorisées à l'API locale FastAPI sur 8011.
- CLIP encode les pixels côté Python ; aucun score simulé ni classement par titre.
- `/api/artworks` et `/api/images/[id]` exposent uniquement le corpus public autorisé.
- `ARTGENOME_ROOT` permet de choisir le dossier de données.
- Les imports restent en mémoire ; les favoris restent dans le navigateur.
- Les sources et les scores soutiennent une investigation, pas une attribution certaine.

## Vérifier

```powershell
npm.cmd run typecheck
npm.cmd run build
# Services actifs, Python avec Playwright et Edge/Chromium :
python tests/investigation_check.py
python tests/browser_check.py
```

Le premier script teste la recherche réelle, les imports, comparaisons, notes, exports,
filtres, erreurs et l'affichage mobile. Le second couvre les fonctions du catalogue.
`ARTGENOME_TEST_OUTPUT` personnalise le répertoire des preuves.
