"""Complète surface et chambres par reconsultation des fiches sources.

Seules les valeurs explicitement visibles sur une URL sont écrites. Le script ne
devine donc ni surface ni nombre de chambres et conserve une trace par ligne des
champs effectivement récupérés depuis la fiche.
"""

from __future__ import annotations

import argparse
import random
import re
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

SCRAPING_DIR = Path(__file__).resolve().parents[1] / "scraping"
if str(SCRAPING_DIR) not in sys.path:
    sys.path.insert(0, str(SCRAPING_DIR))

from scrapper_immobilier_tunisie import clean_rooms, clean_surface, get_session, normalize_text


ROOT = Path(__file__).resolve().parents[1]
INPUT_PATH = ROOT / "data_unified" / "grand_tunis_appartements_unifie_4_sites.csv"
DEFAULT_OUTPUT = ROOT / "data_enriched" / "grand_tunis_appartements_unifie_enrichi_urls.csv"


def fetch(session: requests.Session, url: str, retries: int = 2, timeout: int = 12):
    """Requête polie, bornée et sans interruption de tout le lot en cas d'échec."""
    for attempt in range(retries):
        try:
            time.sleep(random.uniform(0.7, 1.3))
            response = session.get(url, timeout=timeout, allow_redirects=True)
            if response.status_code == 200:
                return response
            if response.status_code == 404:
                return None
            if response.status_code in {403, 429}:
                time.sleep(4 * (attempt + 1))
        except requests.RequestException:
            time.sleep(2 * (attempt + 1))
    return None


def extract_surface(text: str) -> int | None:
    normalized = normalize_text(text)
    patterns = (
        r"(?:surface|superficie|surface habitable|surface totale|area)\s*[:=-]?\s*(\d{2,4}(?:[.,]\d{1,2})?)\s*(?:m2|m)",
        r"(\d{2,4}(?:[.,]\d{1,2})?)\s*(?:m2|metres? carres?)",
    )
    candidates: list[int] = []
    for pattern in patterns:
        for match in re.finditer(pattern, normalized, re.IGNORECASE):
            value = clean_surface(match.group(1))
            if value is not None and 20 <= value <= 1_000:
                candidates.append(value)
    return candidates[0] if candidates else None


def extract_rooms(text: str) -> int | None:
    normalized = normalize_text(text)
    patterns = (
        r"(?:chambres?|pieces?)\s*[:=-]?\s*(\d{1,2})",
        r"\bs\s*[+\-]\s*(\d{1,2})\b",
        r"\b(\d{1,2})\s*(?:chambres?|pieces?)\b",
    )
    for pattern in patterns:
        match = re.search(pattern, normalized, re.IGNORECASE)
        if match:
            value = clean_rooms(match.group(1))
            if value is not None:
                return value
    return None


def enrich(data: pd.DataFrame, limit: int | None = None) -> tuple[pd.DataFrame, dict[str, int]]:
    result = data.copy()
    result["surface_completee_depuis_url"] = False
    result["chambres_completees_depuis_url"] = False
    result["url_reconsultee"] = False

    missing = result["surface_m2"].isna() | result["nb_chambres"].isna()
    indices = result.index[missing].tolist()
    if limit is not None:
        indices = indices[:limit]

    session = get_session()
    stats = {"cibles": len(indices), "urls_accessibles": 0, "surfaces_completees": 0, "chambres_completees": 0}
    for position, index in enumerate(indices, start=1):
        url = str(result.at[index, "url"])
        response = fetch(session, url)
        if response is None:
            print(f"[{position}/{len(indices)}] indisponible : {url}")
            continue
        stats["urls_accessibles"] += 1
        result.at[index, "url_reconsultee"] = True
        text = BeautifulSoup(response.text, "lxml").get_text(" ", strip=True)

        if pd.isna(result.at[index, "surface_m2"]):
            surface = extract_surface(text)
            if surface is not None:
                result.at[index, "surface_m2"] = surface
                result.at[index, "surface_completee_depuis_url"] = True
                stats["surfaces_completees"] += 1

        if pd.isna(result.at[index, "nb_chambres"]):
            rooms = extract_rooms(text)
            if rooms is not None:
                result.at[index, "nb_chambres"] = rooms
                result.at[index, "chambres_completees_depuis_url"] = True
                stats["chambres_completees"] += 1

        print(f"[{position}/{len(indices)}] consultée")

    result["date_reconsultation_url"] = date.today().isoformat()
    return result, stats


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=None, help="Nombre maximal d'URLs à reconsulter.")
    parser.add_argument("--dry-run", action="store_true", help="N'écrit aucun CSV.")
    parser.add_argument("--out", default=str(DEFAULT_OUTPUT))
    args = parser.parse_args()

    data = pd.read_csv(INPUT_PATH)
    before = {"surface_m2": int(data["surface_m2"].isna().sum()), "nb_chambres": int(data["nb_chambres"].isna().sum())}
    enriched, stats = enrich(data, limit=args.limit)
    after = {"surface_m2": int(enriched["surface_m2"].isna().sum()), "nb_chambres": int(enriched["nb_chambres"].isna().sum())}
    print({"manquants_avant": before, **stats, "manquants_apres": after})
    if not args.dry_run:
        output = Path(args.out)
        output.parent.mkdir(parents=True, exist_ok=True)
        enriched.to_csv(output, index=False, encoding="utf-8-sig")
        print(f"CSV sauvegardé : {output}")


if __name__ == "__main__":
    main()
