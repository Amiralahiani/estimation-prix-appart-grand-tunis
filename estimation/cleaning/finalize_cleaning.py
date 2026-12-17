"""Produit la base finale sans estimer les surfaces absentes."""

from __future__ import annotations

import argparse
import re
import unicodedata
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT / "data_post_clean" / "grand_tunis_appartements_unifie_enrichi_urls.csv"
DEFAULT_OUTPUT = ROOT / "data_post_clean" / "grand_tunis_appartements_clean.csv"
TARGET_GOVERNORATES = {"Tunis", "Ariana", "Ben Arous", "Manouba"}
FINAL_COLUMNS = [
    "source", "transaction", "titre", "nature_bien", "prix_tnd", "surface_m2",
    "nb_chambres", "gouvernorat", "delegation", "url",
    "has_piscine", "has_parking", "has_garage", "has_ascenseur", "has_jardin",
    "has_terrasse", "has_balcon", "has_climatisation", "has_chauffage_central",
    "date_scraping", "prix_m2",
]


def norm_text(value: object) -> str:
    text = "" if pd.isna(value) else str(value)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    return re.sub(r"\s+", " ", text).strip().casefold()


def canonical_delegation(value: object) -> str:
    value = "" if pd.isna(value) else str(value).strip()
    if not value or value.casefold() == "nan":
        return "Non renseigné"
    value = re.split(r"\s+à\s+", value, maxsplit=1, flags=re.IGNORECASE)[0].strip()
    return {"Sidi El Bécher": "Sidi El Bechir"}.get(value, value)


def finalize(data: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    clean = data.copy()
    clean["gouvernorat"] = clean["gouvernorat"].replace({"La Manouba": "Manouba"})
    clean["delegation"] = clean["delegation"].fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    for column in ("prix_tnd", "surface_m2", "nb_chambres"):
        clean[column] = pd.to_numeric(clean[column], errors="coerce")

    scope = (
        clean["transaction"].map(norm_text).eq("vente")
        & clean["nature_bien"].map(norm_text).eq("appartement")
        & clean["gouvernorat"].isin(TARGET_GOVERNORATES)
    )
    clean = clean.loc[scope].drop_duplicates(subset=["url"], keep="first").copy()
    clean["delegation"] = clean["delegation"].map(canonical_delegation)

    # Les chambres manquantes restent identifiables dans les fichiers intermédiaires.
    by_delegation = clean.groupby(["gouvernorat", "delegation"])["nb_chambres"].transform("median")
    by_governorate = clean.groupby("gouvernorat")["nb_chambres"].transform("median")
    estimated_rooms = by_delegation.fillna(by_governorate).fillna(clean["nb_chambres"].median())
    rooms_missing = clean["nb_chambres"].isna() & estimated_rooms.notna()
    clean.loc[rooms_missing, "nb_chambres"] = estimated_rooms.loc[rooms_missing].round().clip(1, 20)

    title_key = clean["titre"].fillna("").map(norm_text)
    terrain = title_key.str.contains(r"\bterrain\b", regex=True) & ~title_key.str.contains("appartement", regex=False)
    immeuble = title_key.str.contains(r"\bimmeuble\b", regex=True)
    villa = title_key.str.contains(r"\bvilla\b", regex=True) & (
        title_key.str.startswith("villa")
        | title_key.str.startswith("a vendre villa")
        | title_key.str.startswith("vente villa")
        | (~title_key.str.contains("appartement", regex=False) & ~title_key.str.contains("rez de chaussee|etage", regex=True))
    )
    clean["type_titre_valide"] = ~(terrain | immeuble | villa)
    clean["prix_valide"] = clean["prix_tnd"].between(30_000, 5_000_000)
    clean["surface_renseignee"] = clean["surface_m2"].notna()
    clean["surface_valide"] = clean["surface_m2"].between(20, 500)
    clean["prix_m2"] = clean["prix_tnd"] / clean["surface_m2"]
    clean["prix_m2_valide"] = clean["prix_m2"].between(300, 15_000)
    clean["chambres_valides"] = clean["nb_chambres"].between(1, 20)
    clean["analyse_ready"] = (
        clean["type_titre_valide"]
        & clean["prix_valide"]
        & clean["chambres_valides"]
        & (~clean["surface_renseignee"] | (clean["surface_valide"] & clean["prix_m2_valide"]))
    )

    result = clean.loc[clean["analyse_ready"], FINAL_COLUMNS].copy()
    result = result.sort_values(["gouvernorat", "delegation", "titre"], na_position="last").reset_index(drop=True)
    report = {
        "lignes_source": len(data),
        "lignes_finales": len(result),
        "lignes_hors_seuil": len(clean) - len(result),
        "surfaces_manquantes": int(result["surface_m2"].isna().sum()),
        "prix_m2_manquants": int(result["prix_m2"].isna().sum()),
        "chambres_completees_localement": int(rooms_missing.sum()),
    }
    return result, report


def main() -> None:
    parser = argparse.ArgumentParser(description="Nettoie et exporte la base finale du Grand Tunis.")
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    data = pd.read_csv(args.input)
    result, report = finalize(data)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    result.to_csv(args.out, index=False, encoding="utf-8-sig")
    print({**report, "output": str(args.out)})


if __name__ == "__main__":
    main()
