"""Nettoyage reproductible des annonces d'appartements du Grand Tunis."""

from __future__ import annotations

from pathlib import Path
from typing import Any
import re
import unicodedata

import pandas as pd

GRAND_TUNIS = {"Tunis", "Ariana", "Ben Arous", "Manouba"}
GOVERNORATE_ALIASES = {
    "tunis": "Tunis",
    "ariana": "Ariana",
    "ben arous": "Ben Arous",
    "manouba": "Manouba",
    "la manouba": "Manouba",
}
AMENITY_COLUMNS = [
    "has_piscine", "has_parking", "has_garage", "has_ascenseur",
    "has_jardin", "has_terrasse", "has_balcon", "has_climatisation",
    "has_chauffage_central",
]
OUTPUT_COLUMNS = [
    "source", "transaction", "titre", "nature_bien", "prix_tnd", "surface_m2",
    "prix_m2", "nb_chambres", "gouvernorat", "delegation", "url",
    *AMENITY_COLUMNS, "date_scraping",
]


def normalize_text(value: Any) -> str:
    """Normalise accents, espaces et casse pour les filtres textuels."""
    value = "" if pd.isna(value) else str(value)
    value = unicodedata.normalize("NFKD", value)
    value = "".join(char for char in value if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", value).strip().lower()


def _read_source(path: Path) -> pd.DataFrame:
    if path.suffix.lower() == ".csv":
        return pd.read_csv(path, encoding="utf-8-sig")
    if path.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(path)
    raise ValueError(f"Format non pris en charge : {path.suffix}")


def clean_source_file(input_path: str | Path, source: str) -> tuple[pd.DataFrame, dict[str, int]]:
    """Filtre une source vers les appartements à vendre du Grand Tunis.

    Les annonces sont dédupliquées par URL et doivent avoir un prix, une surface et
    un prix au m² plausibles afin d'être directement utilisables par un modèle.
    """
    input_path = Path(input_path)
    df = _read_source(input_path).copy()
    report: dict[str, int] = {"lignes_source": len(df)}

    for column in OUTPUT_COLUMNS:
        if column not in df.columns:
            df[column] = pd.NA

    df["source"] = source
    df["transaction"] = df["transaction"].fillna("vente").astype(str).str.strip().str.lower()
    df["nature_bien"] = df["nature_bien"].fillna("").map(normalize_text)
    df["gouvernorat"] = df["gouvernorat"].map(normalize_text).map(GOVERNORATE_ALIASES)

    # La collecte choisie est déjà orientée vente; le test protège les futurs exports.
    df = df[df["transaction"].str.contains(r"vente|vendre", regex=True, na=False)].copy()
    df = df[df["nature_bien"].eq("appartement")].copy()
    df = df[df["gouvernorat"].isin(GRAND_TUNIS)].copy()
    report["apres_filtres_metier"] = len(df)

    for column in ("prix_tnd", "surface_m2", "nb_chambres"):
        df[column] = pd.to_numeric(df[column], errors="coerce")

    df["url"] = df["url"].astype("string").str.strip()
    df = df.drop_duplicates(subset=["url"], keep="first")
    df = df.drop_duplicates(subset=["titre", "prix_tnd", "surface_m2", "gouvernorat"], keep="first")
    report["apres_deduplication"] = len(df)

    # Bornes larges de qualité : elles retirent les annonces manifestement inexploitables,
    # sans éliminer les biens haut de gamme réels.
    df = df[df["prix_tnd"].between(30_000, 5_000_000)]
    df = df[df["surface_m2"].between(20, 1_000)]
    df["prix_m2"] = (df["prix_tnd"] / df["surface_m2"]).round(2)
    df = df[df["prix_m2"].between(300, 30_000)].copy()
    report["lignes_finales"] = len(df)

    for column in AMENITY_COLUMNS:
        df[column] = pd.to_numeric(df[column], errors="coerce").fillna(0).clip(0, 1).astype("int64")

    df["titre"] = df["titre"].fillna("").astype(str).str.strip()
    df["delegation"] = df["delegation"].fillna("").astype(str).str.strip().str.title()
    df["nature_bien"] = "appartement"
    df["date_scraping"] = df["date_scraping"].astype("string")
    df = df[OUTPUT_COLUMNS].sort_values(["gouvernorat", "prix_tnd", "surface_m2"]).reset_index(drop=True)
    return df, report


def clean_and_export(input_path: str | Path, output_path: str | Path, source: str) -> dict[str, int]:
    """Exécute le nettoyage et écrit le CSV en UTF-8 avec BOM pour Excel."""
    cleaned, report = clean_source_file(input_path, source)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cleaned.to_csv(output_path, index=False, encoding="utf-8-sig")
    return report
