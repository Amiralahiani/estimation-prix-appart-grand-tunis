# Fiche de données — base appartements Grand Tunis

## Version figée

- Fichier de référence : `grand_tunis_appartements_clean_harmonise.csv`
- Fichier d'origine, conservé sans modification : `grand_tunis_appartements_clean.csv` (même contenu, avant regroupement des noms de délégation)
- Date de figement : 17 décembre 2026
- Granularité : une annonce immobilière dédoublonnée par ligne
- Périmètre : appartements à vendre dans Tunis, Ariana, Ben Arous et Manouba
- Nombre de lignes : **3 180**
- Empreinte SHA-256 du fichier de référence : `3DD4E24A0D84CED4CDCD4B184805D66CB4675ECAD4C817BE7565802BC94D1E0A`
- Empreinte SHA-256 du fichier d'origine : `4B269A57D3BB8EDD7B1388BBD495E617491D8396423153552063493B800724E1`

Pour contrôler qu'une copie est identique :

```powershell
Get-FileHash .\grand_tunis_appartements_clean_harmonise.csv -Algorithm SHA256
```

## Qualité finale

| Contrôle | Résultat |
|---|---:|
| URL dupliquée | 0 |
| Prix manquant | 0 |
| Surface manquante | 118 |
| Chambres manquantes | 0 |
| Prix au m² manquant | 118 |
| Chambres imputées conservées | 14 |
| Libellés de délégation différents | 158 (192 avant harmonisation) |

La base finale contient uniquement les variables utiles à l'analyse. Les informations techniques créées pendant la reconsultation des URLs, le remplissage des valeurs manquantes et les contrôles de nettoyage restent dans les fichiers intermédiaires enrichis ; elles ne sont pas incluses dans ce fichier.

## Dictionnaire des variables

| Groupe | Colonnes | Description |
|---|---|---|
| Identification | `source`, `url`, `titre` | Site d'origine, lien de l'annonce et intitulé publié. |
| Périmètre | `transaction`, `nature_bien`, `gouvernorat`, `delegation` | Type de transaction, type de bien et localisation normalisée. |
| Variables prix | `prix_tnd`, `prix_m2` | Prix demandé en dinars tunisiens et prix calculé au m². |
| Variables physiques | `surface_m2`, `nb_chambres` | Surface en m² et nombre de chambres/pièces. |
| Équipements | `has_piscine`, `has_parking`, `has_garage`, `has_ascenseur`, `has_jardin`, `has_terrasse`, `has_balcon`, `has_climatisation`, `has_chauffage_central` | Indicateurs binaires : 1 si l'équipement est indiqué, 0 sinon. |
| Date | `date_scraping` | Date de collecte de l'annonce. |

## Règles appliquées

1. Conservation des appartements en vente du Grand Tunis uniquement.
2. Dédoublonnage par URL et rapprochements fiables intra/inter-sites.
3. Reconsultation des URL lorsque surface ou chambres étaient absentes.
4. Les surfaces non trouvées dans les annonces restent manquantes ; elles ne sont pas estimées à partir des autres lignes. Les dernières chambres manquantes sont complétées localement et tracées dans la préparation.
5. Exclusion de la sortie modèle des annonces aux titres incompatibles avec un appartement, des surfaces renseignées hors 20–500 m², des prix hors 30 000–5 000 000 DT et des prix au m² renseignés hors 300–15 000 DT/m².
6. Normalisation des gouvernorats et des localisations ; les localisations inconnues sont libellées `Non renseigné`.
7. Regroupement des noms de délégation équivalents (`cleaning/harmoniser_delegations.py`) dans un nouveau fichier : 520 annonces renommées, 192 → 158 libellés. Seule la colonne `delegation` change. « Ariana Ville » et « Tunis Ville » restent distincts de « Ariana » et « Tunis » (noms de gouvernorats), et les équivalences incertaines ne sont pas regroupées.

## Consigne de remise

La version harmonisée est celle à utiliser pour les analyses, les visualisations et le clustering ; l'ancienne reste disponible pour la traçabilité. Les 118 lignes sans surface restent utilisables pour l'analyse descriptive, mais doivent être retirées du jeu d'entraînement d'un modèle utilisant la surface. Les colonnes `url` et `titre` sont des informations descriptives ou de traçabilité, et non des variables numériques.
