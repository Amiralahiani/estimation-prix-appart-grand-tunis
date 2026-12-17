"""Unifie les sources déjà regroupées et retire les doublons inter-sites fiables."""

from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

from merge_same_source import normalize, row_quality


ROOT = Path(__file__).resolve().parents[1]
OUTPUT_DIR = ROOT / "data_unified"
GROUPED_DIR = ROOT / "data regroupe"
MENZILI_PATH = ROOT / "data_initial" / "menzili_vente_grand_tunis_complet_20261216.csv"
OUTPUT_PATH = OUTPUT_DIR / "grand_tunis_appartements_unifie_4_sites.csv"
INPUTS = (
    GROUPED_DIR / "tayara_appartements_grand_tunis_regroupe.csv",
    GROUPED_DIR / "mubawab_appartements_grand_tunis_regroupe.csv",
    GROUPED_DIR / "afariat_appartements_grand_tunis_regroupe.csv",
    MENZILI_PATH,
)


def nonempty(value: object) -> bool:
    return not pd.isna(value) and str(value).strip() != ""


def tokens(value: object) -> set[str]:
    return {token for token in normalize(value).split() if len(token) > 1}


def title_similarity(left: object, right: object) -> float:
    left_tokens, right_tokens = tokens(left), tokens(right)
    if not left_tokens or not right_tokens:
        return 0.0
    return len(left_tokens & right_tokens) / len(left_tokens | right_tokens)


def exact_key(row: pd.Series) -> str | None:
    required = ("titre", "prix_tnd", "surface_m2", "nb_chambres", "gouvernorat")
    if any(not nonempty(row.get(column)) for column in required):
        return None
    values = [normalize(row.get(column)) for column in required]
    return "|".join(values) if all(values) else None


def candidate_key(row: pd.Series) -> str | None:
    """Clé de blocage pour les rapprochements multi-sites.

    Le titre n'est pas dans la clé car il peut varier entre sites, mais les
    quatre caractéristiques numériques/localisation doivent être identiques.
    """
    required = ("prix_tnd", "surface_m2", "nb_chambres", "gouvernorat", "delegation")
    if any(not nonempty(row.get(column)) for column in required):
        return None
    values = [normalize(row.get(column)) for column in required]
    return "|".join(values) if all(values) else None


def main() -> None:
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    frames = [pd.read_csv(path) for path in INPUTS]
    data = pd.concat(frames, ignore_index=True, sort=False)
    before = len(data)

    data["_quality"] = row_quality(data)
    data["_date"] = pd.to_datetime(data.get("date_scraping"), errors="coerce")
    data = data.sort_values(["_quality", "_date"], ascending=[False, False], na_position="last")

    # Doublons stricts : même libellé, prix, surface, pièces et gouvernorat.
    data["_exact_key"] = data.apply(exact_key, axis=1)
    strict_mask = data["_exact_key"].notna()
    strict = data.loc[strict_mask].drop_duplicates(subset=["_exact_key"], keep="first")
    remainder = data.loc[~strict_mask]
    data = pd.concat([strict, remainder], ignore_index=True)
    strict_removed = before - len(data)

    # Doublons inter-sites avec titres proches. Une simple égalité prix/surface
    # ne suffit pas, afin de préserver les unités différentes d'un programme.
    data["_candidate_key"] = data.apply(candidate_key, axis=1)
    drop_indices: set[int] = set()
    for _, group in data.loc[data["_candidate_key"].notna()].groupby("_candidate_key", sort=False):
        kept: list[int] = []
        for index, row in group.iterrows():
            if any(title_similarity(row["titre"], data.at[kept_index, "titre"]) >= 0.60 for kept_index in kept):
                drop_indices.add(index)
            else:
                kept.append(index)
    data = data.drop(index=list(drop_indices))
    fuzzy_removed = len(drop_indices)

    data = data.sort_values(["gouvernorat", "delegation", "titre"], na_position="last")
    data = data.drop(columns=[column for column in data.columns if column.startswith("_")])
    data = data.reset_index(drop=True)
    data.to_csv(OUTPUT_PATH, index=False, encoding="utf-8-sig")

    print(
        {
            "avant": before,
            "doublons_stricts": strict_removed,
            "doublons_inter_sites": fuzzy_removed,
            "final": len(data),
            "output": str(OUTPUT_PATH),
        }
    )


if __name__ == "__main__":
    main()
