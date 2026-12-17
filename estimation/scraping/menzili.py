"""Scraper Menzili — ventes d'appartements du Grand Tunis."""

from __future__ import annotations

import argparse
import re
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
from bs4 import BeautifulSoup

from scrapper_immobilier_tunisie import (
    ad_key,
    get_session,
    normalize_text,
    post_process,
    safe_get,
    safe_get_quick,
    standard_record,
)

BASE_URL = "https://www.menzili.tn"
TARGETS = {
    "Tunis": f"{BASE_URL}/vente/appartement/tunis",
    "Ariana": f"{BASE_URL}/vente/appartement/ariana",
    "Ben Arous": f"{BASE_URL}/vente/appartement/ben-arous",
    "Manouba": f"{BASE_URL}/vente/appartement/manouba",
}


def numeric_value(value: str) -> float | None:
    cleaned = re.sub(r"[^\d,.]", "", str(value).replace("\u202f", " ").replace(" ", ""))
    if not cleaned:
        return None
    if cleaned.count(",") == 1 and cleaned.count(".") == 0:
        cleaned = cleaned.replace(",", ".")
    try:
        return float(cleaned)
    except ValueError:
        return None


def after_label(text: str, label: str, pattern: str) -> str:
    match = re.search(rf"{re.escape(label)}\s*{pattern}", text, re.IGNORECASE)
    return match.group(1).strip() if match else ""


def parse_card(card) -> dict | None:
    """Extrait le lien d'une carte à vérifier sur sa fiche détaillée."""
    if "vente" not in normalize_text(card.get_text(" ", strip=True)):
        return None

    anchor = card.select_one('a[href^="/annonces/"]')
    if not anchor:
        return None
    url = urljoin(BASE_URL, anchor.get("href", ""))
    heading = card.find(["h2", "h3", "h4"])
    image = card.select_one("img[alt]")
    title = (
        heading.get_text(" ", strip=True) if heading else ""
    ) or (image.get("alt", "") if image else "") or anchor.get_text(" ", strip=True)
    return {"url": url, "title": title}


def parse_detail(soup: BeautifulSoup, governorate: str, fallback_title: str, url: str) -> dict | None:
    """Utilise le type et la transaction réels de la fiche Menzili."""
    text = soup.get_text(" ", strip=True)
    transaction_match = re.search(r"transaction\s+([^\s]+)", text, re.IGNORECASE)
    transaction = normalize_text(transaction_match.group(1)) if transaction_match else ""
    if transaction != "vente":
        return None

    type_match = re.search(
        r"type\s+de\s+bien\s+(.+?)(?=\s+transaction\b|$)",
        text,
        re.IGNORECASE,
    )
    property_type = normalize_text(type_match.group(1)) if type_match else ""
    if property_type != "appartement":
        return None

    price_raw = after_label(text, "Prix de vente", r"([\d\s\u202f.,]+)\s*DT")
    surface_raw = after_label(text, "Surface", r"([\d\s\u202f.,]+)\s*m")
    rooms_raw = after_label(text, "Chambres", r"(\d{1,2})") or fallback_title
    delegation_match = re.search(
        r"d[ée]l[ée]gation\s+(.+?)(?=\s+quartier\b|\s+[ée]quipements\b|\s+localisation\b|$)",
        text,
        re.IGNORECASE,
    )
    delegation = delegation_match.group(1).strip() if delegation_match else ""
    heading = soup.find("h1")
    title = heading.get_text(" ", strip=True) if heading else fallback_title

    record = standard_record(
        source="menzili",
        titre=title,
        # ``clean_price`` sait déjà extraire les chiffres du format Menzili.
        # Conserver le texte évite qu'un float comme ``298000.0`` devienne
        # artificiellement ``2 980 000`` après normalisation.
        prix_tnd=price_raw,
        surface_m2=numeric_value(surface_raw),
        nb_chambres=rooms_raw,
        gouvernorat=governorate,
        delegation=delegation,
        url=url,
        extra_texts=[text],
        nature_hint=[property_type],
    )
    if record is None:
        return None
    record["nature_bien"] = "appartement"
    return record


class MenziliScraper:
    def __init__(self):
        self.session = get_session()
        self.partial_ads: list[dict] = []

    def scrape(self, target_govs: list[str], n_pages: int = 0) -> list[dict]:
        selected = [gov for gov in target_govs if gov in TARGETS]
        all_ads: list[dict] = []
        seen: set[str] = set()
        self.partial_ads = all_ads

        for governorate in selected:
            page = 1
            while n_pages <= 0 or page <= n_pages:
                url = TARGETS[governorate] if page == 1 else f"{TARGETS[governorate]}?page={page}"
                print(f"[menzili] {governorate} page {page}/{n_pages if n_pages else 'auto'}: {url}")
                response = safe_get(self.session, url)
                if not response:
                    break
                soup = BeautifulSoup(response.text, "lxml")
                cards = soup.select("article")
                if not cards:
                    break

                added = 0
                for card in cards:
                    candidate = parse_card(card)
                    if not candidate:
                        continue
                    # Une fiche lente ne doit pas bloquer toute la pagination.
                    # Les listes restent ciblées ; une annonce sans détail fiable
                    # est simplement ignorée et ne rejoint pas le CSV final.
                    detail_response = safe_get_quick(self.session, candidate["url"], timeout=10)
                    if not detail_response:
                        continue
                    record = parse_detail(
                        BeautifulSoup(detail_response.text, "lxml"),
                        governorate,
                        candidate["title"],
                        candidate["url"],
                    )
                    if not record:
                        continue
                    key = ad_key(record)
                    if key in seen:
                        continue
                    seen.add(key)
                    all_ads.append(record)
                    added += 1
                print(f"  -> {added} nouvelles annonces (total: {len(all_ads)})")

                next_page = soup.select_one(f'a[href*="page={page + 1}"]')
                if n_pages <= 0 and not next_page:
                    break
                page += 1
        return all_ads


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper Menzili — appartements à vendre Grand Tunis")
    parser.add_argument("--target-govs", default="Tunis,Ariana,Ben Arous,Manouba")
    parser.add_argument("--pages", type=int, default=0, help="0 = toutes les pages")
    parser.add_argument("--out", default="", help="Chemin du CSV de sortie")
    args = parser.parse_args()
    targets = [value.strip() for value in args.target_govs.split(",") if value.strip()]
    scraper = MenziliScraper()
    records = scraper.scrape(targets, args.pages)
    if not records:
        raise SystemExit("Aucune annonce Menzili collectée.")
    data = post_process(pd.DataFrame(records))
    output = Path(args.out) if args.out else Path("data_immobilier/menzili_vente.csv")
    output.parent.mkdir(parents=True, exist_ok=True)
    data.to_csv(output, index=False, encoding="utf-8-sig")
    print(f"CSV sauvegardé : {output}")


if __name__ == "__main__":
    main()
