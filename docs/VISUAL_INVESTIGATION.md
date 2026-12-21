# ArtGenome — investigation visuelle

ArtGenome aide à chercher des ressemblances pour une œuvre sans auteur connu ou dont
l'histoire reste à documenter. La page principale compare réellement les pixels avec
les images du corpus grâce à CLIP. Le catalogue reste accessible dans `/collection`.

## Lancer sur cet ordinateur

```powershell
Set-Location 'D:\Projects\artgenome'
& '.\.venv\Scripts\python.exe' start_research.py
```

Ouvrir **http://127.0.0.1:3010**. Le lanceur démarre le frontend Next.js sur 3010 et
l'API Python locale sur 8011. Il réutilise les services déjà actifs. Les journaux et
les identifiants des processus démarrés sont dans `reports/visual-search/`.

## Tester une investigation

1. Importer une photographie JPEG, PNG ou WebP de l'œuvre (8 Mio maximum), ou choisir
   un cas de la section « Œuvres sans auteur ». Les 120 cas ont un artiste absent ou
   explicitement anonyme dans les métadonnées ; cela ne prouve pas un mystère historique.
2. Cliquer sur **Rechercher les ressemblances**. Le moteur retourne jusqu'à 12 références
   classées par similarité cosinus entre leurs vecteurs visuels et celui de la requête.
3. Choisir éventuellement une catégorie ou les références avec artiste renseigné,
   puis relancer la recherche. Une œuvre choisie dans le catalogue est exclue de ses
   propres résultats ; une image importée peut retrouver son original présent dans le corpus.
4. Cliquer sur **Examiner le rapprochement** pour comparer les deux images, consulter
   leurs dates et cultures, puis vérifier la fiche source du Metropolitan Museum of Art.
5. Rédiger les notes et **Exporter le dossier**. Le JSON contient la requête, les scores,
   les références, les filtres et les notes, sans enregistrer l'image importée.

## Comment fonctionne la recherche

Le modèle préentraîné `openai/clip-vit-base-patch32` transforme chaque image en un vecteur
normalisé de 512 dimensions. Les 600 vecteurs du corpus sont précalculés. Une image importée
est décodée, orientée selon EXIF, convertie en RGB, puis encodée localement sur CPU. Le
produit scalaire des vecteurs normalisés donne la similarité cosinus. Le titre, le nom
du fichier et le nom de l'artiste ne déterminent pas ce classement.

L'index enregistre le modèle, sa révision, l'ordre des identifiants et l'empreinte du
manifeste. Un manifeste modifié impose de reconstruire l'index. Révision utilisée :
`3d74acf9a28c67741b2f4f2ea7635f0aaf6f0268`.

Les images importées passent uniquement en mémoire dans les services locaux ; elles
ne sont ni conservées par l'application ni envoyées à une API d'IA externe. Le premier
encodage après un redémarrage charge les poids en mémoire et peut être plus lent.

## Limites de recherche

- La similarité **n'est pas une probabilité d'attribution**. ArtGenome ne désigne pas
  l'auteur, n'authentifie pas une œuvre et ne démontre pas sa provenance.
- Les noms affichés appartiennent aux références du musée. Les mentions « attribué à »
  ou « copie de » sont conservées. Un artiste renseigné n'est pas forcément certain.
- Les concordances de dates, cultures et catégories sont des faits du catalogue,
  pas une explication causale du score CLIP.
- Le corpus couvre 600 œuvres d'un seul musée : une œuvre extérieure peut n'avoir aucune
  référence pertinente. Le système retourne néanmoins les voisins disponibles.
- CLIP peut privilégier le sujet, la composition ou la couleur. Son recadrage central
  peut perdre des bords et détails. Ce modèle n'a pas été entraîné ici pour l'attribution.

## Installation reproductible

Après l'installation de base et la collecte décrites dans le README principal :

```powershell
& '.\.venv\Scripts\python.exe' -m pip install torch==2.16.0+cpu --index-url https://download.pytorch.org/whl/cpu
& '.\.venv\Scripts\python.exe' -m pip install -r requirements-similarity.lock
& '.\.venv\Scripts\python.exe' -m artgenome.similarity build
Set-Location frontend
npm.cmd ci
npm.cmd run build
Set-Location ..
& '.\.venv\Scripts\python.exe' start_research.py
```

La construction initiale télécharge les poids publics du modèle dans `.cache/models`.
Ensuite, le lanceur impose le mode hors ligne pour l'inférence. Le manifeste et les
images doivent être présents avant de construire `data/embeddings/clip.npz`.

## Vérifications

- 39 tests Python : collecte existante et moteur/API de similarité, erreurs d'image,
  limites de taille, index périmé, filtres et exclusion de la requête.
- 9 vérifications navigateur avec le **vrai modèle** : corpus anonyme, recherche,
  import, comparaison, export, filtres, erreurs, mobile et accès au catalogue.
- Test de récupération : 12 images du corpus recadrées, assombries et recompressées ;
  leur original apparaît au premier rang dans 12 cas sur 12. Ce test vérifie la
  récupération d'une source connue, **pas l'identification d'un artiste**. Les originaux
  figurent dans l'index ; ce n'est pas une évaluation indépendante d'attribution.

```powershell
& '.\.venv\Scripts\python.exe' -m pytest -q -p no:cacheprovider
& '.\.venv\Scripts\python.exe' scripts/evaluate_visual.py
# Avec Playwright et un navigateur installés, services actifs :
python frontend/tests/investigation_check.py
python frontend/tests/browser_check.py
```

La mesure détaillée est dans `reports/visual-search/evaluation.json`. Le test navigateur
accepte `ARTGENOME_TEST_OUTPUT` pour choisir son répertoire de captures et de résultats.

Références : [documentation CLIP](https://huggingface.co/docs/transformers/model_doc/clip),
[fiche du modèle](https://huggingface.co/openai/clip-vit-base-patch32),
[API du Met](https://metmuseum.github.io/).
