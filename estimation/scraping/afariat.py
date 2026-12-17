from __future__ import annotations
import argparse
import logging
import re
import sys
import time
import random
from urllib.parse import urljoin
import pandas as pd
import requests
from bs4 import BeautifulSoup
from scrapper_immobilier_tunisie import (
    GOVERNORATES,
    DELAY_REQUEST_MIN,
    DELAY_REQUEST_MAX,
    USER_AGENTS,
    standard_record,
    post_process,
    save_source,
    get_session,
    matches_governorate,
    ad_key,
    clean_price,
    clean_surface,
    clean_rooms,
    normalize_text,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

AFARIAT_BASE = "https://afariat.com"
LIST_URL = AFARIAT_BASE + "/immobilier/{page}/modifiedAt/desc"
# La pagination native de la catégorie « Appartements ».  Le filtre est appliqué
# côté Afariat avant que le scraper ne vérifie la vente et le gouvernorat.
APARTMENTS_LIST_URL = (
    AFARIAT_BASE + "/categorie/Immobilier/Appartements/{page}?category=28"
)
TARGET_GOVERNORATE_SLUGS = {
    "Tunis": "tunis",
    "Ariana": "ariana",
    "Ben Arous": "ben-arous",
    "Manouba": "la-manouba",
}

DEFAULT_PAGES = 0
MAX_AUTO_PAGES = 1200
FAST_DELAY_MIN = 0.6
FAST_DELAY_MAX = 1.6

VENTE_MIN_PRICE = 15_000

_VENTE_KW = re.compile(r"\b(vendre|vente|a\s+vendre|cession)\b", re.I)
_LOCATION_KW = re.compile(r"\b(louer|location|loue|mensuel|mois|pour\s+etranger)\b", re.I)

def _rotate_ua(session: requests.Session) -> None:
    session.headers["User-Agent"] = random.choice(USER_AGENTS)

def _is_vente_card(abstract: str, prix_raw: str) -> bool:
    text = normalize_text(abstract + " " + prix_raw)
    if _LOCATION_KW.search(text):
        return False
    if _VENTE_KW.search(text):
        return True
    val = clean_price(prix_raw)
    if val is not None:
        return val >= VENTE_MIN_PRICE
    return True

def _parse_cards(soup: BeautifulSoup) -> list[dict]:
    cards = []
    seen_urls: set[str] = set()

    for div in soup.select("div.details"):
        title_a = div.select_one("a.advert-title")
        if not title_a:
            continue

        href = title_a.get("href", "")
        url = urljoin(AFARIAT_BASE, href) if href.startswith("/") else href
        if url in seen_urls:
            continue
        seen_urls.add(url)

        titre = title_a.get_text(" ", strip=True)

        prix_raw = ""
        price_el = div.select_one(".price strong")
        if price_el:
            prix_raw = price_el.get_text(" ", strip=True)

        delegation = ""
        gouvernorat = ""
        loc_div = div.select_one("div.d-flex.flex-row.w-100")
        if loc_div:
            for a in loc_div.find_all("a"):
                a_href = a.get("href", "")
                txt = a.get_text(strip=True)
                if "/ville/" in a_href:
                    delegation = txt
                elif "/annonces-" in a_href:
                    gouvernorat = txt

        abstract_el = div.select_one(".abstract")
        abstract = abstract_el.get_text(" ", strip=True) if abstract_el else ""

        cards.append({
            "url": url,
            "titre": titre,
            "prix_raw": prix_raw,
            "delegation": delegation,
            "gouvernorat": gouvernorat,
            "abstract": abstract,
        })

    return cards

def _match_gov(raw_text: str) -> str:
    for gov in GOVERNORATES:
        if matches_governorate(gov["name"], raw_text):
            return gov["name"]
    return ""


def _extract_criteria_data(soup: BeautifulSoup) -> tuple[dict[str, str], str]:
    criteria: dict[str, str] = {}
    lines: list[str] = []

    container = soup.select_one("#advert_options")
    if not container:
        return criteria, ""

    for item in container.select(":scope > div"):
        label_el = item.select_one("p small")
        label = label_el.get_text(" ", strip=True) if label_el else ""
        if not label:
            continue

        values = [
            el.get_text(" ", strip=True)
            for el in item.select(".chip small.fw-bold")
            if el.get_text(" ", strip=True)
        ]
        if not values:
            values = [
                el.get_text(" ", strip=True)
                for el in item.select("small.fw-bold")
                if el.get_text(" ", strip=True)
            ]

        if not values:
            value_container = item.select_one(".col-10")
            if value_container:
                raw = value_container.get_text(" ", strip=True)
                if raw and raw.lower().startswith(label.lower()):
                    raw = raw[len(label):].strip(" :-|")
                if raw:
                    values = [raw]

        if not values:
            continue

        value = " | ".join(dict.fromkeys(values))
        key = normalize_text(label)
        criteria[key] = value
        lines.append(f"{label}: {value}")

    return criteria, " ; ".join(lines)


def _extract_description_text(soup: BeautifulSoup) -> str:
    heading = soup.find(
        lambda tag: tag.name in {"h2", "h3", "h4", "h5"}
        and normalize_text(tag.get_text(" ", strip=True)) == "description"
    )
    if not heading:
        return ""

    for sibling in heading.find_next_siblings():
        if sibling.name in {"h2", "h3", "h4", "h5"}:
            break
        text = sibling.get_text(" ", strip=True)
        if text:
            return text

    return ""


def _criteria_lookup(criteria: dict[str, str], *labels: str) -> str:
    targets = [normalize_text(label) for label in labels if label]
    if not targets:
        return ""

    for target in targets:
        if target in criteria:
            return criteria[target]

    for key, value in criteria.items():
        for target in targets:
            if target in key or key in target:
                return value

    return ""


def _extract_int(raw: str | None) -> int | None:
    if not raw:
        return None
    match = re.search(r"\d+", str(raw))
    if not match:
        return None
    try:
        return int(match.group(0))
    except ValueError:
        return None


def _parse_yes_no(raw: str | None) -> int | None:
    if not raw:
        return None
    text = normalize_text(str(raw))
    if re.search(r"\b(oui|yes|true|1|disponible|avec)\b", text):
        return 1
    if re.search(r"\b(non|no|false|0|aucun|aucune|sans|indisponible)\b", text):
        return 0
    return None


def _parse_detail(
    soup: BeautifulSoup,
    url: str,
    card: dict,
) -> dict | None:
    criteria_map, criteria_text = _extract_criteria_data(soup)
    description_text = _extract_description_text(soup)
    full_text = soup.get_text(" ", strip=True)

    detail_text = " ".join(
        part for part in [card.get("abstract", ""), criteria_text, description_text] if part
    ).strip()
    if not detail_text:
        detail_text = full_text

    norm = normalize_text(detail_text)
    operation = normalize_text(_criteria_lookup(criteria_map, "Nature de l'opération", "Nature de l operation"))

    if "location" in operation and "vente" not in operation:
        return None
    if _LOCATION_KW.search(norm) and not _VENTE_KW.search(norm):
        return None
    if re.search(r"nature\s+de\s+l.operation\s+location", norm):
        return None

    prix = None
    for tag in soup.find_all("h3"):
        txt = tag.get_text(" ", strip=True)
        if "DT" in txt:
            prix = clean_price(txt)
            if prix:
                break
    if not prix:
        before_ref = detail_text.split("Référence")[0] if "Référence" in detail_text else detail_text[:900]
        m = re.search(r"(\d[\d\s]{2,})\s*DT", before_ref)
        if m:
            prix = clean_price(m.group(0))
    if not prix:
        before_ref = full_text.split("Référence")[0] if "Référence" in full_text else full_text[:900]
        m = re.search(r"(\d[\d\s]{2,})\s*DT", before_ref)
        if m:
            prix = clean_price(m.group(0))
    if not prix:
        return None

    # Extraction des informations de localisation via breadcrumb
    crumbs = [
        a.get_text(strip=True)
        for a in soup.select("ol.breadcrumb li a")
        if a.get_text(strip=True).lower() not in ("accueil", "immobilier", "home")
    ]
    gouvernorat = card["gouvernorat"]
    delegation = card["delegation"]
    if len(crumbs) >= 2:
        gov_candidate = crumbs[-2]
        gov_matched = _match_gov(gov_candidate)
        if gov_matched:
            gouvernorat = gov_matched
            delegation = crumbs[-1]
        else:
            gov_matched = _match_gov(crumbs[-1])
            if gov_matched:
                gouvernorat = gov_matched
                delegation = ""
    if not gouvernorat:
        gouvernorat = _match_gov(card["gouvernorat"])
    if not delegation:
        delegation = _criteria_lookup(criteria_map, "Adresse")

    # Extraction de la surface et du nombre de chambres (priorité aux Critères)
    surface = clean_surface(
        _criteria_lookup(criteria_map, "Surface habitable", "Surface totale", "Surface")
    )
    if surface is None:
        surface_m = re.search(
            r"surface\s+(?:habitable|totale|terrain)?\s*(\d{2,5}(?:[.,]\d{1,2})?)\s*m[²2]",
            normalize_text(detail_text),
        )
        surface = clean_surface(surface_m.group(1)) if surface_m else None
    if surface is None:
        m2 = re.search(r"(\d{2,5}(?:[.,]\d{1,2})?)\s*m[²2]", detail_text, re.I)
        surface = clean_surface(m2.group(1)) if m2 else None

    rooms = clean_rooms(_criteria_lookup(criteria_map, "Pièces", "Pieces", "Chambres"))
    rooms_m = re.search(r"\bpieces?\s*(\d{1,2})\b", normalize_text(detail_text))
    if rooms is None:
        rooms = clean_rooms(rooms_m.group(1)) if rooms_m else None
    if rooms is None:
        sn = re.search(r"s\s*[\+\-]\s*(\d{1,2})", detail_text, re.I)
        rooms = clean_rooms(sn.group(1)) if sn else None
    if rooms is None:
        ch = re.search(r"(\d{1,2})\s*chambres?", detail_text, re.I)
        rooms = clean_rooms(ch.group(1)) if ch else None

    titre = card["titre"] or (soup.find("h1") and soup.find("h1").get_text(" ", strip=True)) or ""

    rec = standard_record(
        source="afariat",
        titre=titre,
        prix_tnd=prix,
        surface_m2=surface,
        nb_chambres=rooms,
        gouvernorat=gouvernorat,
        delegation=delegation,
        url=url,
        extra_texts=[criteria_text, description_text, card.get("abstract", "")],
        nature_hint=[titre, url, _criteria_lookup(criteria_map, "Catégorie")],
    )
    if rec is None:
        return None

    # Surcharges explicites à partir des Critères pour fiabiliser les flags.
    parking_count = _extract_int(_criteria_lookup(criteria_map, "Places de parking"))
    if parking_count is not None:
        rec["has_parking"] = 1 if parking_count > 0 else 0

    ascenseur_flag = _parse_yes_no(_criteria_lookup(criteria_map, "Ascenseur", "Ascenceur"))
    if ascenseur_flag is not None:
        rec["has_ascenseur"] = ascenseur_flag

    clim_flag = _parse_yes_no(_criteria_lookup(criteria_map, "Climatisation"))
    if clim_flag is not None:
        rec["has_climatisation"] = clim_flag

    chauffage_flag = _parse_yes_no(_criteria_lookup(criteria_map, "Chauffage central"))
    if chauffage_flag is not None:
        rec["has_chauffage_central"] = chauffage_flag

    ext_value = _criteria_lookup(criteria_map, "Extérieur", "Exterieur")
    if ext_value:
        ext_norm = normalize_text(ext_value)
        rec["has_balcon"] = 1 if "balcon" in ext_norm else 0
        rec["has_terrasse"] = 1 if "terrasse" in ext_norm else 0
        rec["has_jardin"] = 1 if "jardin" in ext_norm else 0

    return rec

class AfiariatScraper:
    def __init__(
        self,
        delay_min: float = DELAY_REQUEST_MIN,
        delay_max: float = DELAY_REQUEST_MAX,
        retries: int = 3,
        timeout: int = 20,
    ):
        self.session = get_session()
        self.partial_ads: list[dict] = []
        self.delay_min = max(0.0, float(delay_min))
        self.delay_max = max(0.0, float(delay_max))
        if self.delay_max < self.delay_min:
            self.delay_min, self.delay_max = self.delay_max, self.delay_min
        self.retries = max(1, int(retries))
        self.timeout = max(5, int(timeout))
        try:
            self._safe_get(AFARIAT_BASE, retries=1)
        except Exception:
            pass

    def _safe_get(self, url: str, retries: int | None = None):
        tries = self.retries if retries is None else max(1, int(retries))
        for attempt in range(tries):
            try:
                time.sleep(random.uniform(self.delay_min, self.delay_max))
                _rotate_ua(self.session)
                resp = self.session.get(url, timeout=self.timeout, allow_redirects=True)
                if resp.status_code == 200:
                    return resp
                if resp.status_code == 404:
                    return None
                if resp.status_code == 429:
                    wait = max(5.0, self.delay_max * 3.0) * (attempt + 1)
                    log.warning("429 sur %s -> pause %.1fs", url, wait)
                    time.sleep(wait)
                    continue
                if resp.status_code == 403:
                    wait = max(4.0, self.delay_max * 2.0)
                    log.warning("403 sur %s -> pause %.1fs", url, wait)
                    time.sleep(wait)
                    continue
                log.warning("HTTP %s pour %s", resp.status_code, url)
            except requests.exceptions.Timeout:
                wait = max(2.0, self.delay_max)
                log.warning("Timeout (%d/%d) pour %s", attempt + 1, tries, url)
                time.sleep(wait)
            except requests.exceptions.ConnectionError as exc:
                wait = max(2.5, self.delay_max + 1.0)
                log.warning("Connexion echouee (%d/%d) pour %s: %s", attempt + 1, tries, url, exc)
                time.sleep(wait)
        return None

    def _scrape_targeted(self, target_govs: list[str], n_pages: int) -> list[dict]:
        """Collecte la catégorie native Appartements, puis limite au Grand Tunis.

        Afariat ne fournit pas une URL stable combinant catégorie, opération et
        gouvernorat. La catégorie ``Appartements`` est donc filtrée côté site ;
        les contrôles explicites de vente et de gouvernorat restent nécessaires
        avant de télécharger une fiche détaillée.
        """
        selected_govs = []
        for name in target_govs:
            canonical = _match_gov(name)
            if canonical in TARGET_GOVERNORATE_SLUGS and canonical not in selected_govs:
                selected_govs.append(canonical)

        all_ads: list[dict] = []
        all_ad_keys: set[str] = set()
        global_seen: set[str] = set()
        self.partial_ads = all_ads
        auto_mode = n_pages <= 0
        max_pages = MAX_AUTO_PAGES if auto_mode else n_pages

        page = 1
        consecutive_empty = 0
        while page <= max_pages:
            list_url = APARTMENTS_LIST_URL.format(page=page)
            log.info("[afariat] Appartements page %d/%s: %s", page, "auto" if auto_mode else n_pages, list_url)
            resp = self._safe_get(list_url)
            if not resp:
                break
            cards = _parse_cards(BeautifulSoup(resp.text, "lxml"))
            log.info("  -> %d cards trouvées", len(cards))
            if not cards:
                consecutive_empty += 1
                if consecutive_empty >= 2:
                    break
                page += 1
                continue
            consecutive_empty = 0

            added = 0
            for card in cards:
                card_url = card["url"]
                if card_url in global_seen:
                    continue
                card_gov = _match_gov(card.get("gouvernorat", ""))
                if card_gov not in selected_govs:
                    global_seen.add(card_url)
                    continue
                if not _is_vente_card(card["abstract"], card["prix_raw"]):
                    global_seen.add(card_url)
                    continue

                global_seen.add(card_url)
                detail_resp = self._safe_get(card_url)
                if not detail_resp:
                    continue
                rec = _parse_detail(BeautifulSoup(detail_resp.text, "lxml"), card_url, card)
                if not rec:
                    continue
                apartment_hint = normalize_text(
                    " ".join([rec.get("titre", ""), card.get("titre", ""), card_url])
                )
                if rec.get("nature_bien") != "appartement" and not re.search(r"\bappart", apartment_hint):
                    continue
                rec["nature_bien"] = "appartement"
                if normalize_text(rec.get("gouvernorat")) not in {
                    normalize_text(name) for name in selected_govs
                }:
                    continue
                key = ad_key(rec)
                if key in all_ad_keys:
                    continue
                all_ad_keys.add(key)
                all_ads.append(rec)
                added += 1
            log.info("  -> %d nouvelles retenues (total: %d)", added, len(all_ads))
            if not auto_mode and page >= max_pages:
                break
            page += 1
        return all_ads

    def scrape(self, target_govs: list[str] | None = None, n_pages: int = DEFAULT_PAGES) -> list[dict]:
        target_norms: set[str] | None = None
        if target_govs:
            target_norms = {normalize_text(g) for g in target_govs}
            log.info("Afariat - mode ciblé: %s", target_govs)
            return self._scrape_targeted(target_govs, n_pages)
        else:
            log.info("Afariat - mode complet (tous gouvernorats)")
        log.info(
            "Afariat - delai %.2fs..%.2fs | retries=%d | timeout=%ds",
            self.delay_min,
            self.delay_max,
            self.retries,
            self.timeout,
        )

        all_ads: list[dict] = []
        self.partial_ads = all_ads
        all_ad_keys: set[str] = set()
        global_seen: set[str] = set()

        auto_mode = n_pages <= 0
        max_pages = MAX_AUTO_PAGES if auto_mode else n_pages
        max_label = "auto" if auto_mode else str(n_pages)

        page = 1
        consecutive_empty = 0

        try:
            while page <= max_pages:
                list_url = LIST_URL.format(page=page)
                log.info("[afariat] page %d/%s: %s", page, max_label, list_url)
                resp = self._safe_get(list_url)
                if not resp:
                    log.warning("[afariat] page %d: pas de réponse, arrêt", page)
                    break

                soup = BeautifulSoup(resp.text, "lxml")
                cards = _parse_cards(soup)
                log.info("  -> %d cards trouvées", len(cards))

                if len(cards) == 0:
                    consecutive_empty += 1
                    if consecutive_empty >= 2:
                        log.info("[afariat] 2 pages vides consécutives, fin de pagination")
                        break
                    page += 1
                    continue
                else:
                    consecutive_empty = 0

                added = 0
                for card in cards:
                    card_url = card["url"]
                    if card_url in global_seen:
                        continue

                    if not _is_vente_card(card["abstract"], card["prix_raw"]):
                        global_seen.add(card_url)
                        continue

                    if target_norms is not None:
                        gov_card = _match_gov(card["gouvernorat"])
                        if gov_card and normalize_text(gov_card) not in target_norms:
                            global_seen.add(card_url)
                            continue

                    global_seen.add(card_url)

                    detail_resp = self._safe_get(card_url)
                    if not detail_resp:
                        log.debug("  [skip] %s: pas de réponse", card_url)
                        continue

                    detail_soup = BeautifulSoup(detail_resp.text, "lxml")
                    rec = _parse_detail(detail_soup, card_url, card)
                    if rec is None:
                        log.debug("  [skip] %s: filtré ou prix non extrait", card_url)
                        continue
                    if rec.get("nature_bien") != "appartement":
                        log.debug("  [skip] %s: bien non appartement", card_url)
                        continue

                    k = ad_key(rec)
                    if k in all_ad_keys:
                        continue
                    all_ad_keys.add(k)
                    all_ads.append(rec)
                    added += 1

                log.info("  -> %d nouvelles retenues (total: %d)", added, len(all_ads))
                page += 1
        except KeyboardInterrupt:
            log.info("[afariat] Interruption detectee. Retour partiel: %d annonces", len(all_ads))

        return all_ads

def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper afariat.com vers CSV vente immobilier Tunisie")
    parser.add_argument("--target-govs", default="", help="Gouvernorats cibles séparés par virgule (ex: Medenine,Gabes,Kairouan,Sfax).")
    parser.add_argument("--pages", type=int, default=DEFAULT_PAGES, help="Nombre de pages de listing (0 = toutes).")
    parser.add_argument("--out", default="", help="Chemin CSV de sortie (défaut: data_immobilier/afariat_vente_YYYYMMDD_HHMM.csv).")
    parser.add_argument("--fast", action="store_true", help="Mode rapide: baisse les pauses entre requêtes (plus de risque 429/403).")
    parser.add_argument("--delay-min", type=float, default=None, help="Pause minimale entre requêtes en secondes.")
    parser.add_argument("--delay-max", type=float, default=None, help="Pause maximale entre requêtes en secondes.")
    parser.add_argument("--retries", type=int, default=3, help="Nombre de tentatives HTTP par URL.")
    parser.add_argument("--timeout", type=int, default=20, help="Timeout HTTP en secondes.")
    args = parser.parse_args()

    target_govs: list[str] | None = None
    if args.target_govs.strip():
        target_govs = [g.strip() for g in args.target_govs.split(",") if g.strip()]

    log.info("=" * 55)
    log.info("=== Afariat: scraping vente immobilier ===")
    log.info("Gouvernorats: %s | Pages: %s", target_govs or "tous", "toutes" if args.pages == 0 else args.pages)

    delay_min = FAST_DELAY_MIN if args.fast else DELAY_REQUEST_MIN
    delay_max = FAST_DELAY_MAX if args.fast else DELAY_REQUEST_MAX
    if args.delay_min is not None:
        delay_min = args.delay_min
    if args.delay_max is not None:
        delay_max = args.delay_max

    scraper = AfiariatScraper(
        delay_min=delay_min,
        delay_max=delay_max,
        retries=args.retries,
        timeout=args.timeout,
    )
    raw = []
    try:
        raw = scraper.scrape(target_govs=target_govs, n_pages=args.pages)
    except KeyboardInterrupt:
        raw = scraper.partial_ads
        log.info("Interruption — sauvegarde des données collectées (%d annonces)...", len(raw))

    log.info("Afariat brut: %d annonces", len(raw))

    if not raw:
        log.error("Aucune annonce collectée.")
        sys.exit(1)

    df = post_process(pd.DataFrame(raw))
    log.info("Après déduplication: %d lignes", len(df))

    if args.out:
        from pathlib import Path
        path = Path(args.out)
        df.to_csv(path, index=False, encoding="utf-8-sig")
        log.info("CSV sauvegardé: %s", path)
    else:
        save_source(df, "afariat")

if __name__ == "__main__":
    main()
