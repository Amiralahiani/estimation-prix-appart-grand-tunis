# Estimation des prix des appartements du Grand Tunis

## Objectif du projet

Ce projet constitue une base de données propre et traçable d'annonces d'appartements **à vendre** dans le Grand Tunis, destinée à la modélisation, au clustering et aux visualisations.

Le périmètre géographique est limité aux quatre gouvernorats suivants :

- Tunis ;
- Ariana ;
- Ben Arous ;
- Manouba.

La version finale de référence est `estimation/data_post_clean/data_clean_2_harmonized.csv`. Elle contient **3 180 annonces** pour l'analyse ; les annonces sans surface restent identifiées comme incomplètes pour la modélisation.

Cette version est dérivée de `estimation/data_post_clean/data_clean_1.csv` : seuls les noms de délégation équivalents y ont été regroupés (étape 11).

## Présentation des données, des sources et du sujet d’analyse

Le sujet d’analyse est l’**estimation du prix des appartements à vendre dans le Grand Tunis**. La base permet d’étudier la relation entre le prix d’une annonce et ses caractéristiques immobilières et géographiques : surface, nombre de chambres, localisation, source et équipements disponibles.

Les annonces proviennent de quatre plateformes immobilières tunisiennes : **Tayara, Mubawab, Afariat et Menzili**. Après contrôle du périmètre, rapprochement des collectes, enrichissement et nettoyage, la base finale rassemble **3 180 annonces**. Ce volume, réparti entre quatre gouvernorats et quatre sources, est adapté aux analyses descriptives, aux visualisations, au clustering et à la modélisation d’estimation de prix.

La description des variables, leur type, leur provenance et leur rôle dans l’analyse est disponible dans `estimation/data_post_clean/FICHE_DONNEES.md`.

## Chronologie de la construction de la base

La base n'a pas été obtenue en une seule collecte. Elle résulte de deux générations de scraping, puis d'un jumelage contrôlé.

### Phase A — Premier scraping général

Le travail a commencé à partir d'un scraping général déjà disponible sur **Tayara, Mubawab et Afariat**. Cette collecte historique constituait une base de départ couvrant plusieurs gouvernorats et plusieurs types de biens immobiliers.

Les fichiers issus de cette phase antérieure sont les trois fichiers historiques `*_vente_initial.csv`. Ils constituent l'ancien scraping réutilisé dans ce projet.

### Phase B — Réduction du périmètre de l'ancien scraping

Cette base générale a été filtrée selon le périmètre du projet : conserver uniquement les **appartements à vendre du Grand Tunis**. Les locations, terrains, villas, immeubles, autres régions et autres types de biens ont été retirés.

Après cette réduction, l'ancien scraping ciblé comptait :

| Site | Annonces historiques retenues |
|---|---:|
| Tayara | 310 |
| Mubawab | 239 |
| Afariat | 409 |

### Phase C — Nouveau scraping ciblé et ajout de Menzili

Une nouvelle collecte a ensuite été développée spécifiquement pour le périmètre final : appartements à vendre dans Tunis, Ariana, Ben Arous et Manouba. Les méthodes de collecte ont été améliorées à partir de l'expérience acquise sur la base générale : ciblage des pages, pilotes de contrôle, vérification des fiches détaillées, gestion des reprises réseau et dédoublonnage pendant la collecte.

Cette seconde collecte a concerné les trois sites historiques, avec des scrapers corrigés et des recherches ciblées. **Menzili a été ajouté à ce stade comme quatrième source** ; il ne possède donc pas de fichier historique à jumeler.

### Phase D — Jumelage et unification

Le rapprochement des données a suivi cet ordre précis :

1. ancien scraping filtré Tayara + nouveau scraping Tayara, puis suppression des doublons entre les deux ;
2. ancien scraping filtré Mubawab + nouveau scraping Mubawab, puis suppression des doublons entre les deux ;
3. ancien scraping filtré Afariat + nouveau scraping Afariat, puis suppression des doublons entre les deux ;
4. ajout de la nouvelle collecte Menzili ;
5. dédoublonnage entre les quatre sites afin de créer une base unique.

Cette chronologie explique la présence de trois fichiers dans `estimation/data regroupe/`, mais d'un seul fichier Menzili dans `estimation/data_initial/`.

## Organisation des dossiers

```text
repository/
├── README.md            # Documentation complète du projet
└── estimation/
    ├── data_initial/    # Historique filtré et nouvelles collectes brutes normalisées
    ├── data regroupe/   # Ancien + nouveau scraping regroupés par site
    ├── data_unified/    # Base regroupant les quatre sites, après dédoublonnage
    ├── data_enriched/   # Base unifiée enrichie depuis les URLs
    ├── data_post_clean/ # Bases clean 1 et clean 2 harmonisée, prêtes pour l'analyse
    ├── scraping/        # Codes de collecte par site
    ├── analyse/         # Notebook d'analyse descriptive et de clustering, figures
    └── cleaning/        # Scripts de dédoublonnage, enrichissement, nettoyage final et harmonisation
```

Les données brutes et intermédiaires ne sont pas écrasées par les étapes de nettoyage. Chaque étape produit une version explicitement nommée, ce qui permet l'audit du processus.

## Sources des données utilisées

| Site | Type de collecte | Périmètre appliqué |
|---|---|---|
| Tayara | Ancien export filtré + nouvelle collecte | Appartements à vendre, Grand Tunis |
| Mubawab | Ancien export filtré + nouvelle collecte | Appartements à vendre, Grand Tunis |
| Afariat | Ancien export filtré + nouvelle collecte | Appartements à vendre, Grand Tunis |
| Menzili | Nouvelle collecte | Appartements à vendre, Grand Tunis |

Menzili est ciblé avec les quatre pages de recherche géographiques suivantes :

- `https://www.menzili.tn/vente/appartement/tunis`
- `https://www.menzili.tn/vente/appartement/ariana`
- `https://www.menzili.tn/vente/appartement/ben-arous`
- `https://www.menzili.tn/vente/appartement/manouba`

## Préparation des données

La préparation transforme les annonces collectées en une base exploitable pour l’analyse. Elle comprend le filtrage du périmètre, la normalisation des champs, le dédoublonnage, la réconsultation des annonces incomplètes, le remplissage tracé des valeurs manquantes restantes, le contrôle des valeurs extrêmes et le calcul du prix au m². Les règles, les volumes traités et les résultats de chaque étape sont détaillés dans la suite du README.

## Processus suivi de A à Z

### 1. Cadrage du périmètre final

Le périmètre appliqué à la base générale et au nouveau scraping est identique : seules les annonces dont la transaction est une vente et dont le bien est un appartement sont retenues. Les annonces de location, terrains, villas, maisons, immeubles et locaux commerciaux sont exclues.

La collecte est effectuée site par site afin d'éviter de lancer plusieurs scrapers en parallèle et de conserver une traçabilité claire de chaque source.

### 2. Création des scrapers du nouveau scraping ciblé

Les scripts de collecte se trouvent dans `estimation/scraping/` :

- `tayara.py` et `scrapper_immobilier_tunisie.py` pour Tayara ;
- `mubawab.py` et `scrapper_immobilier_tunisie.py` pour Mubawab ;
- `afariat.py` pour Afariat ;
- `menzili.py` pour Menzili.

Les scrapers appliquent les principes suivants :

1. accès à des pages de recherche ciblées par type de bien et localisation lorsque le site le permet ;
2. temporisation entre les requêtes ;
3. tentatives limitées en cas de réponse réseau indisponible ;
4. contrôle de l'URL, du prix, de la localisation et du type de bien ;
5. dédoublonnage des URLs durant la collecte ;
6. consultation de fiches détaillées lorsque la carte de résultat ne fournit pas assez d'informations.

### Méthodes de scraping par site

#### Tayara

Le scraper Tayara interroge séparément les pages de recherche **Immobilier / vente** de Tunis, Ariana, Ben Arous et Manouba. Pour chaque page, il lit les données structurées intégrées dans la page de résultats, rattache chaque annonce à son URL puis vérifie que le gouvernorat extrait correspond bien à la zone parcourue. La pagination est suivie jusqu'à la dernière page disponible. Lorsqu'une information essentielle est absente de la carte d'annonce, la fiche détaillée est consultée pour compléter notamment le prix, la surface, les chambres, la localisation, la description et les équipements.

#### Mubawab

Le scraper Mubawab utilise les URLs de recherche `appartements-a-vendre` propres à chacun des quatre gouvernorats cibles. Les annonces sont d'abord extraites des cartes de résultats, puis la fiche détaillée est consultée pour les informations absentes ou incomplètes, en particulier la surface et le nombre de chambres. La présence d'une page suivante est contrôlée à partir de la pagination native du site ; cela évite de supposer un nombre fixe de pages. Le gouvernorat est fixé par la page de recherche parcourue et les URLs sont dédoublonnées au fil de la collecte.

#### Afariat

Afariat ne propose pas une URL stable combinant simultanément catégorie, transaction et gouvernorat. La collecte commence donc par la catégorie native **Appartements**, paginée par le site, puis applique un contrôle sur chaque annonce : vente effective, nature « appartement » et gouvernorat parmi Tunis, Ariana, Ben Arous ou Manouba. Chaque fiche retenue est ouverte afin d'extraire les critères et le texte détaillé : prix, surface, chambres, délégation, description et équipements. Cette double vérification permet d'écarter les annonces de catégorie voisine ou hors périmètre.

#### Menzili

Le scraper Menzili commence uniquement depuis les quatre pages ciblées `vente/appartement` de Tunis, Ariana, Ben Arous et Manouba. Il parcourt leur pagination, collecte les liens des cartes puis ouvre chaque fiche détaillée. La fiche est contrôlée avant enregistrement afin de confirmer le type de bien, la transaction et le prix. Cette vérification était nécessaire car certaines cartes classées comme appartement conduisaient à une fiche d'un autre type de bien. Le prix est lu comme texte puis converti en dinars afin de préserver correctement les séparateurs de milliers.

Pour les quatre sites, les scripts utilisent une session HTTP, des délais aléatoires entre requêtes, un nombre limité de tentatives en cas de délai dépassé ou de réponse temporaire indisponible, et un arrêt de pagination lorsque le site ne fournit plus de résultats. Ces mesures rendent la collecte plus stable et limitent les requêtes inutiles.

### 3. Pilotes avant les nouvelles collectes complètes

Avant une collecte complète, des pages pilotes ont été inspectées pour vérifier :

- la présence d'annonces réellement localisées dans le Grand Tunis ;
- la cohérence des prix et surfaces ;
- l'extraction des chambres et équipements ;
- le comportement de la pagination ;
- l'absence de création de CSV pilote inutile.

Le pilote Menzili a mis en évidence deux difficultés importantes :

- certaines annonces étaient rangées par le site dans la catégorie appartement alors que leur fiche détaillée concernait un autre type de bien ;
- le formatage de certains prix devait être conservé sous forme texte avant conversion, afin d'éviter l'ajout artificiel d'un zéro.

Le scraper Menzili a donc été corrigé pour vérifier sur chaque fiche la transaction réelle, le type réel de bien et le prix détaillé avant d'enregistrer une annonce.

### 4. Nouveau scraping ciblé complet

Les nouvelles collectes complètes ont produit les volumes suivants dans `estimation/data_initial/` :

| Source | Fichier | Annonces après dédoublonnage de source |
|---|---|---:|
| Tayara | `tayara_vente_grand_tunis_complet_20261216.csv` | 268 |
| Mubawab | `mubawab_vente_grand_tunis_complet_20261216.csv` | 2 072 |
| Afariat | `afariat_vente_grand_tunis_complet_20261216.csv` | 407 |
| Menzili | `menzili_vente_grand_tunis_complet_20261216.csv` | 156 |

La collecte Afariat a été corrigée pour utiliser la catégorie native `Appartements` du site, puis filtrer explicitement les ventes et les quatre gouvernorats cibles. Elle a parcouru 284 pages utiles, puis une page finale vide.

### 5. Filtrage et conservation de l'ancien scraping

Les trois exports historiques `*_vente_initial.csv` ont été réduits au même périmètre avant tout rapprochement : appartements à vendre du Grand Tunis uniquement.

| Source historique | Lignes avant filtrage | Lignes conservées |
|---|---:|---:|
| Afariat | 6 496 | 409 |
| Mubawab | 1 339 | 239 |
| Tayara | 1 158 | 310 |

Les fichiers historiques filtrés restent dans `estimation/data_initial/` afin de conserver une trace de l'ancien scraping pertinent.

### 6. Jumelage ancien et nouveau scraping par site

Avant de mélanger les sites, l'ancien et le nouveau scraping de chaque site ont été rapprochés dans `estimation/data regroupe/`.

Le script `estimation/cleaning/merge_same_source.py` retire les doublons selon :

1. URL identique ;
2. à défaut, titre, prix, surface, chambres et localisation normalisés identiques ;
3. conservation de la ligne la plus complète, puis de la plus récente à qualité égale.

| Site | Lignes avant rapprochement | Doublons retirés | Lignes regroupées |
|---|---:|---:|---:|
| Tayara | 578 | 20 | 558 |
| Mubawab | 2 311 | 51 | 2 260 |
| Afariat | 816 | 379 | 437 |

Les fichiers créés sont :

- `estimation/data regroupe/tayara_appartements_grand_tunis_regroupe.csv` ;
- `estimation/data regroupe/mubawab_appartements_grand_tunis_regroupe.csv` ;
- `estimation/data regroupe/afariat_appartements_grand_tunis_regroupe.csv`.

### 7. Unification des sources et dédoublonnage inter-sites

Les trois fichiers regroupés et la collecte Menzili ont ensuite été réunis avec `estimation/cleaning/unify_cross_source.py`.

Le rapprochement inter-sites est volontairement prudent : une simple égalité de prix ou de surface ne suffit pas. Une annonce est considérée comme un doublon inter-site seulement si sa localisation, son prix, sa surface, son nombre de chambres et son titre sont fortement concordants.

| Étape | Nombre de lignes |
|---|---:|
| Avant unification | 3 411 |
| Doublons stricts retirés | 26 |
| Doublons inter-sites retirés | 54 |
| Base unifiée | 3 331 |

La base obtenue est `estimation/data_unified/grand_tunis_appartements_unifie_4_sites.csv`.

### 8. Reconsultation des URLs incomplètes

Dans la base unifiée, 223 surfaces et 175 nombres de chambres étaient absents. Ces champs se chevauchaient : **318 URLs uniques** devaient être reconsultées.

Le script `estimation/cleaning/enrich_missing_from_urls.py` a rouvert chaque fiche source de manière séquentielle. Il ne complète une valeur que lorsqu'elle est explicitement présente dans la fiche consultée.

| Résultat de la reconsultation | Volume |
|---|---:|
| URLs ciblées | 318 |
| URLs accessibles | 317 |
| Surfaces récupérées depuis URL | 96 |
| Chambres récupérées depuis URL | 161 |
| Surfaces encore absentes | 127 |
| Chambres encore absentes | 14 |

Cette étape est tracée dans `estimation/data_enriched/grand_tunis_appartements_unifie_enrichi_urls.csv` grâce aux colonnes `surface_completee_depuis_url`, `chambres_completees_depuis_url`, `url_reconsultee` et `date_reconsultation_url`.

### 9. Conservation des surfaces encore absentes

Après la reconsultation des fiches, les surfaces qui ne sont pas présentes dans la source restent manquantes. Aucune surface n'est prédite ou déduite à partir des autres annonces. Par conséquent, le prix au m² est également laissé manquant pour ces annonces.

### 10. Nettoyage final pour le modèle

Le script `estimation/cleaning/finalize_cleaning.py` applique les règles finales suivantes :

1. vérification du périmètre : vente, appartement et Grand Tunis ;
2. dédoublonnage final par URL ;
3. normalisation du gouvernorat `La Manouba` vers `Manouba` ;
4. normalisation des localisations, notamment la suppression des suffixes administratifs redondants tels que `à La Soukra` ;
5. remplacement des 38 localisations non disponibles par `Non renseigné` ;
6. imputation locale et tracée des dernières chambres manquantes ;
7. exclusion des titres indiquant clairement terrain, immeuble ou villa ;
8. conservation des surfaces renseignées comprises entre 20 et 500 m² ;
9. conservation des prix compris entre 30 000 et 5 000 000 DT ;
10. conservation des prix au m² renseignés compris entre 300 et 15 000 DT/m².

Les lignes qui ne passent pas ces contrôles restent disponibles dans la base enrichie pour audit. Les annonces sans surface sont conservées dans la base finale pour l'analyse descriptive, mais sont exclues du jeu de données d'un modèle nécessitant cette variable.

### 11. Harmonisation des libellés de délégation

L'analyse descriptive a montré qu'une même zone apparaissait sous plusieurs noms selon le site ou la collecte (« La Soukra » et « La Soukra Ville », « L Aouina » et « El Aouina », « Menzah Vii » et « El Menzah 7 », « Nouvelle Medina » et « Medina Jedida », qui est son nom en arabe…).

Le script `estimation/cleaning/harmoniser_delegations.py` lit `data_clean_1.csv` **sans le modifier** et écrit une nouvelle version, `data_clean_2_harmonized.csv`, où ces libellés sont regroupés sous un seul nom.

| Indicateur | Avant | Après |
|---|---:|---:|
| Annonces | 3 180 | 3 180 |
| Libellés de délégation différents | 192 | 154 |
| Annonces renommées | — | 564 |

Seule la colonne `delegation` change ; les 20 autres colonnes sont identiques. Règles de prudence :

- « Ariana Ville » et « Tunis Ville » restent distincts de « Ariana » et « Tunis », qui sont aussi des noms de gouvernorats : le suffixe « Ville » précise qu'il s'agit de la ville elle-même ;
- les libellés dont l'équivalence n'est pas certaine (par exemple « Ennasr » et « Cité Ennasr 1 ») restent séparés.

La liste complète des regroupements figure dans le script. Pour revenir en arrière, il suffit d'utiliser à nouveau `data_clean_1.csv`.

## Base finale

Le fichier final est :

```text
estimation/data_post_clean/data_clean_2_harmonized.csv
```

Il reprend `data_clean_1.csv` avec les libellés de délégation harmonisés. Les contrôles ci-dessous sont identiques pour les deux fichiers.

Contrôles de cette version :

| Indicateur | Valeur |
|---|---:|
| Annonces finales pour l'analyse | 3 180 |
| URL dupliquée | 0 |
| Prix manquant | 0 |
| Surface manquante | 118 |
| Chambres manquantes | 0 |
| Prix au m² manquant | 118 |
| Localisation manquante | 0 |
| Chambres imputées présentes dans la version finale | 14 |
| Libellés de délégation différents | 154 (192 avant harmonisation) |

Répartition finale :

| Source | Annonces | Gouvernorat | Annonces |
|---|---:|---|---:|
| Mubawab | 2 200 | Tunis | 1 668 |
| Tayara | 477 | Ariana | 1 121 |
| Afariat | 368 | Ben Arous | 302 |
| Menzili | 135 | Manouba | 89 |

Les valeurs numériques finales respectent les bornes suivantes :

- surface renseignée : 22 à 441 m² ;
- prix au m² renseigné : 650,00 à 14 090,91 DT/m².

## Fiche de données et intégrité

La description détaillée des 21 variables de la base finale et des règles de nettoyage est disponible dans :

```text
estimation/data_post_clean/FICHE_DONNEES.md
```

Empreintes SHA-256 :

| Fichier | SHA-256 |
|---|---|
| `data_clean_2_harmonized.csv` (référence) | `B5B287601891159AF05557238887EC84E7957083C9FC61502DC2F0F29DFB9CF3` |
| `data_clean_1.csv` (version avant harmonisation) | `4B269A57D3BB8EDD7B1388BBD495E617491D8396423153552063493B800724E1` |

Sous PowerShell, elles peuvent être vérifiées avec :

```powershell
Get-FileHash .\estimation\data_post_clean\data_clean_2_harmonized.csv -Algorithm SHA256
```

## Reproduire le pipeline

Installer d'abord les dépendances dans un environnement Python dédié :

```powershell
python -m pip install -r .\estimation\requirements.txt
```

Puis exécuter les scripts de rapprochement et de préparation dans cet ordre :

```powershell
python .\estimation\cleaning\merge_same_source.py
python .\estimation\cleaning\unify_cross_source.py
python .\estimation\cleaning\enrich_missing_from_urls.py
python .\estimation\cleaning\finalize_cleaning.py
python .\estimation\cleaning\harmoniser_delegations.py
```

`finalize_cleaning.py` produit `data_clean_1.csv`, sans estimer les surfaces absentes. `harmoniser_delegations.py` en dérive la version de référence `data_clean_2_harmonized.csv`, sans modifier le fichier lu.

## Utilisation recommandée

Pour le clustering, les graphiques et les analyses, utiliser uniquement :

```text
estimation/data_post_clean/data_clean_2_harmonized.csv
```

Le notebook `estimation/analyse/eda.ipynb` lit ce fichier. Les bases des étapes précédentes restent disponibles dans `estimation/data_unified/` et `estimation/data_enriched/`.

Cette base contient uniquement les variables descriptives et analytiques. Les traces techniques de préparation sont conservées séparément dans les fichiers intermédiaires enrichis.
