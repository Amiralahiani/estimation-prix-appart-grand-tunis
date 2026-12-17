# Fiche de données — base appartements Grand Tunis

## Version figée

- Fichier de référence : `grand_tunis_appartements_clean.csv`
- Date de figement : 17 décembre 2026
- Granularité : une annonce immobilière dédoublonnée par ligne
- Périmètre : appartements à vendre dans Tunis, Ariana, Ben Arous et Manouba
- Nombre de lignes : **3 180**
- Empreinte SHA-256 : `E2C0AA3D2BFF04A81A85E0850A730FD62694BFDE989F37E2D3E76D6FFF063FF6`

Pour contrôler qu'une copie est identique :

```powershell
Get-FileHash .\grand_tunis_appartements_clean.csv -Algorithm SHA256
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

## Consigne de remise

Cette version est celle à utiliser pour les analyses, les visualisations et le clustering. Les 118 lignes sans surface restent utilisables pour l'analyse descriptive, mais doivent être retirées du jeu d'entraînement d'un modèle utilisant la surface. Les colonnes `url` et `titre` sont des informations descriptives ou de traçabilité, et non des variables numériques.
