"""Regroupe l'ancien et le nouveau scraping d'une même source.

Cette étape ne mélange jamais les sites entre eux et ne supprime pas les données
brutes dans ``data_initial``. Elle traite uniquement les doublons fiables : URL
identique, puis même titre/prix/surface/pièces/localisation normalisés.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
INPUT_DIR = ROOT / "data_initial"
OUTPUT_DIR = ROOT / "data regroupe"
SOURCES = ("tayara", "mubawab", "afariat")


def normalize(value: object) -> str:
    text = "" if pd.isna(value) else str(value)
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    text = text.casefold().replace("la manouba", "manouba")
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


def nonempty(value: object) -> bool:
    return not pd.isna(value) and str(value).strip() != ""


def row_quality(frame: pd.DataFrame) -> pd.Series:
    """Favorise les valeurs réellement renseignées sans changer leur contenu."""
    fields = {
        "prix_tnd": 3,
        "surface_m2": 2,
        "nb_chambres": 1,
        "delegation": 1,
        "url": 5,
    }
    score = pd.Series(0, index=frame.index, dtype="int64")
    for column, weight in fields.items():
        if column in frame:
            score += frame[column].map(nonempty).astype("int64") * weight
    return score


def fallback_key(row: pd.Series) -> str | None:
    required = ("titre", "prix_tnd", "surface_m2", "nb_chambres", "gouvernorat", "delegation")
    if any(not nonempty(row.get(column)) for column in required):
        return None
    values = [normalize(row.get(column)) for column in required]
    return "|".join(values) if all(values) else None


def merge_source(source: str) -> tuple[pd.DataFrame, dict[str, int]]:
    initial_path = INPUT_DIR / f"{source}_vente_initial.csv"
    latest_path = INPUT_DIR / f"{source}_vente_grand_tunis_complet_20261216.csv"
    initial = pd.read_csv(initial_path)
    latest = pd.read_csv(latest_path)
    initial["_batch"] = "initial"
    latest["_batch"] = "nouveau"
    combined = pd.concat([initial, latest], ignore_index=True, sort=False)

    combined["_quality"] = row_quality(combined)
    combined["_date"] = pd.to_datetime(combined.get("date_scraping"), errors="coerce")
    # La collecte récente est privilégiée en dernier critère à qualité égale.
    combined["_is_new"] = combined["_batch"].eq("nouveau").astype(int)
    combined = combined.sort_values(
        ["_quality", "_date", "_is_new"], ascending=[False, False, False], na_position="last"
    )

    before = len(combined)
    valid_url = combined["url"].map(nonempty)
    with_url = combined.loc[valid_url].drop_duplicates(subset=["url"], keep="first")
    without_url = combined.loc[~valid_url]
    url_deduped = pd.concat([with_url, without_url], ignore_index=True)

    url_deduped["_fallback_key"] = url_deduped.apply(fallback_key, axis=1)
    can_match = url_deduped["_fallback_key"].notna()
    matched = url_deduped.loc[can_match].drop_duplicates(subset=["_fallback_key"], keep="first")
    unmatched = url_deduped.loc[~can_match]
    result = pd.concat([matched, unmatched], ignore_index=True)
    result = result.sort_values(["gouvernorat", "delegation", "titre"], na_position="last")

    helper_columns = [column for column in result.columns if column.startswith("_")]
    result = result.drop(columns=helper_columns).reset_index(drop=True)
    stats = {
        "initial": len(initial),
        "nouveau": len(latest),
        "total_avant": before,
        "doublons_url": before - len(url_deduped),
        "doublons_fallback": len(url_deduped) - len(result),
        "final": len(result),
    }
    return result, stats


def main() -> None:
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    for source in SOURCES:
        merged, stats = merge_source(source)
        output = OUTPUT_DIR / f"{source}_appartements_grand_tunis_regroupe.csv"
        merged.to_csv(output, index=False, encoding="utf-8-sig")
        print(source, stats, "->", output)


if __name__ == "__main__":
    main()
