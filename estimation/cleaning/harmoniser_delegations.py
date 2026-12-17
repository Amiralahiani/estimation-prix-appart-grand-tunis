"""Regroupe les noms de délégation équivalents dans une COPIE de la base finale.

La base d'origine n'est jamais modifiée. Seule la colonne ``delegation`` change.
Pour annuler : supprimer le fichier ``..._harmonise.csv`` produit et ce script.
"""

import csv
from pathlib import Path

DOSSIER = Path(__file__).resolve().parents[1] / "data_post_clean"
ENTREE = DOSSIER / "grand_tunis_appartements_clean.csv"
SORTIE = DOSSIER / "grand_tunis_appartements_clean_harmonise.csv"

# nom unique retenu : variantes à remplacer
GROUPES = {
    "La Soukra": ["La Soukra Ville"],
    "La Marsa": ["La Marsa Ville"],
    "Ariana Essoghra": ["Ariana Essoughra"],
    "Ezzahra": ["Ezzahra Ville"],
    "La Manouba": ["Manouba Ville"],
    "El Aouina": ["L Aouina"],
    "Ain Zaghouan": ["Ain Zaghouen", "Ain Zagouan"],
    "Les Jardins De Carthage": ["Jardins De Carthage"],
    "Les Jardins D'El Menzah 1": ["Les Jardins El Menzah 1"],
    "Les Jardins D'El Menzah 2": ["Les Jardins El Menzah 2"],
    "Les Berges Du Lac 1": ["Lac 1"],
    "Les Berges Du Lac 2": ["Lac 2"],
    "El Manar 1": ["Manar I"],
    "El Manar 2": ["Manar Ii"],
    "El Menzah 2": ["Menzah Ii"],
    "El Menzah 6": ["Menzah Vi"],
    "El Menzah 7": ["Menzah Vii"],
    "El Menzah 8": ["Menzah Viii"],
    "El Menzah 9": ["Menzah Ix"],
    "Cité El Ghazela": ["Ghazela"],
    "Cité Jaafar": ["Jaafar"],
    "Riadh Al Andalous": ["Riadh Andalous"],
    "Borj Baccouche": ["Borj El Baccouche"],
    "Bou Mhel El Bassatine": ["Bou Mhel Bassatine", "Bou Mhel El-Bassatine", "Boumhel"],
    "El Omrane": ["Omrane"],
    "El Omrane Supérieur": ["Omrane Supérieur"],
    "El Ouardia": ["Ouardia"],
    "El Agba": ["Agba"],
    "El Hrairia": ["Hraïria"],
    "La Médina": ["Médina"],
    "Mnihla": ["M'Nihla"],
    "Mhamdia": ["Mohammedia"],
    "Hammam Chott": ["Hammam Chat"],
    "Sidi El Bechir": ["Sidi El Béchir"],
    "Medina Jedida": ["Nouvelle Medina"],
    "Cité Ennasr 1": ["Cité Nasr I"],
    "Cité Ennasr 2": ["Cité Nasr Ii"],
    "La Fayette": ["Centre Ville Lafayette"],
}
REMPLACEMENTS = {variante: nom for nom, variantes in GROUPES.items() for variante in variantes}


def main() -> None:
    with ENTREE.open(encoding="utf-8-sig", newline="") as f:
        lecteur = csv.DictReader(f)
        colonnes, lignes = lecteur.fieldnames, list(lecteur)
    avant = len({l["delegation"] for l in lignes})
    changees = 0
    for ligne in lignes:
        if ligne["delegation"] in REMPLACEMENTS:
            ligne["delegation"] = REMPLACEMENTS[ligne["delegation"]]
            changees += 1
    with SORTIE.open("w", encoding="utf-8-sig", newline="") as f:
        ecrivain = csv.DictWriter(f, fieldnames=colonnes)
        ecrivain.writeheader()
        ecrivain.writerows(lignes)
    apres = len({l["delegation"] for l in lignes})
    print(f"{len(lignes)} lignes | {changees} modifiées | noms : {avant} -> {apres}")


if __name__ == "__main__":
    main()
