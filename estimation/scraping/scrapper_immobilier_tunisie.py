"""
Scraper Immobilier Tunisie (vente) - Harmonise Tayara + Mubawab
===============================================================
Strategie: collecte zone par zone (24 gouvernorats) pour les deux sites.
Sorties distinctes:
- data_immobilier/tayara_vente_YYYYMMDD_HHMM.csv
- data_immobilier/mubawab_vente_YYYYMMDD_HHMM.csv
"""

from __future__ import annotations

import html
import json
import logging
import random
import re
import time
import unicodedata
import warnings
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import pandas as pd
import requests
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger(__name__)

OUTPUT_DIR = Path("data_immobilier")
OUTPUT_DIR.mkdir(exist_ok=True)

# Sans arguments CLI
SCRAPE_TAYARA = True
SCRAPE_MUBAWAB = True

# 0 = toutes les pages
DEFAULT_PAGES = 0
MAX_AUTO_PAGES = 400

DELAY_REQUEST_MIN = 2.5
DELAY_REQUEST_MAX = 6.0
DELAY_GOV_SWITCH_MIN = 4.0
DELAY_GOV_SWITCH_MAX = 9.0

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/123.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:125.0) Gecko/20100101 Firefox/125.0",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_4) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
]

# Liste officielle des 24 gouvernorats + slugs probables par site.
# L'ordre est identique pour Tayara et Mubawab (coherence geographique).
GOVERNORATES = [
    {"name": "Tunis",       "tayara_slugs": ["tunis"],                 "mubawab_slugs": ["tunis"]},
    {"name": "Ariana",      "tayara_slugs": ["ariana"],                "mubawab_slugs": ["ariana-ville", "ariana"]},
    {"name": "Ben Arous",   "tayara_slugs": ["ben-arous"],             "mubawab_slugs": ["ben-arous"]},
    {"name": "Manouba",     "tayara_slugs": ["la-manouba", "manouba"], "mubawab_slugs": ["la-manouba", "manouba"]},
    {"name": "Nabeul",      "tayara_slugs": ["nabeul"],                "mubawab_slugs": ["nabeul"]},
    {"name": "Zaghouan",    "tayara_slugs": ["zaghouan"],              "mubawab_slugs": ["zaghouan"]},
    {"name": "Bizerte",     "tayara_slugs": ["bizerte"],               "mubawab_slugs": ["bizerte"]},
    {"name": "Beja",        "tayara_slugs": ["béja", "beja"],         "mubawab_slugs": ["béja", "beja"]},
    {"name": "Jendouba",    "tayara_slugs": ["jendouba"],              "mubawab_slugs": ["jendouba-ville", "jendouba"]},
    {"name": "Kef",         "tayara_slugs": ["le-kef", "kef"],        "mubawab_slugs": ["le-kef", "kef"]},
    {"name": "Siliana",     "tayara_slugs": ["siliana"],               "mubawab_slugs": ["siliana"]},
    {"name": "Sousse",      "tayara_slugs": ["sousse"],                "mubawab_slugs": ["sousse-ville", "sousse"]},
    {"name": "Monastir",    "tayara_slugs": ["monastir"],              "mubawab_slugs": ["monastir-ville", "monastir"]},
    {"name": "Mahdia",      "tayara_slugs": ["mahdia"],                "mubawab_slugs": ["mahdia-ville", "mahdia"]},
    {"name": "Sfax",        "tayara_slugs": ["sfax"],                  "mubawab_slugs": ["sfax-ville", "sfax"]},
    {"name": "Kairouan",    "tayara_slugs": ["kairouan"],              "mubawab_slugs": ["kairouan-ville", "kairouan"]},
    {"name": "Kasserine",   "tayara_slugs": ["kasserine"],             "mubawab_slugs": ["kasserine-ville", "kasserine"]},
    {"name": "Sidi Bouzid", "tayara_slugs": ["sidi-bouzid"],           "mubawab_slugs": ["sidi-bouzid"]},
    {"name": "Gabes",       "tayara_slugs": ["gabès", "gabes"],       "mubawab_slugs": ["gabes", "gabès"]},
    {"name": "Medenine",    "tayara_slugs": ["médenine", "medenine"], "mubawab_slugs": ["medenine", "médenine"]},
    {"name": "Tataouine",   "tayara_slugs": ["tataouine"],             "mubawab_slugs": ["tataouine"]},
    {"name": "Gafsa",       "tayara_slugs": ["gafsa"],                 "mubawab_slugs": ["gafsa-ville", "gafsa"]},
    {"name": "Tozeur",      "tayara_slugs": ["tozeur"],                "mubawab_slugs": ["tozeur"]},
    {"name": "Kebili",      "tayara_slugs": ["kébili", "kebili"],     "mubawab_slugs": ["kebili", "kébili"]},
]

STANDARD_KEYS = [
    "source",
    "transaction",
    "titre",
    "nature_bien",
    "prix_tnd",
    "surface_m2",
    "nb_chambres",
    "gouvernorat",
    "delegation",
    "url",
]

EXTRA_FLAG_KEYS = [
    "has_piscine",
    "has_parking",
    "has_garage",
    "has_ascenseur",
    "has_jardin",
    "has_terrasse",
    "has_balcon",
    "has_climatisation",
    "has_chauffage_central",
]

EXTRA_FLAG_PATTERNS = {
    "has_piscine": (
        re.compile(r"\bpiscin(?:e|es)?\b"),
        re.compile(r"\bpool\b"),
    ),
    "has_parking": (
        re.compile(r"\bparking\b"),
        re.compile(r"\bplace(?:s)? (?:de )?parking\b"),
    ),
    "has_garage": (
        re.compile(r"\bgarage\b"),
        re.compile(r"\bbox\b"),
    ),
    "has_ascenseur": (
        re.compile(r"\bascenseur\b"),
        re.compile(r"\belevator\b"),
        re.compile(r"\blift\b"),
    ),
    "has_jardin": (
        re.compile(r"\bjardin\b"),
        re.compile(r"\bgarden\b"),
    ),
    "has_terrasse": (
        re.compile(r"\bterrasse\b"),
    ),
    "has_balcon": (
        re.compile(r"\bbalcon\b"),
    ),
    "has_climatisation": (
        re.compile(r"\bclim(?:atisation|atisee?s?|atises?)\b"),
        re.compile(r"\bclim\b"),
        re.compile(r"\bclimatiseur\b"),
    ),
    "has_chauffage_central": (
        re.compile(r"\bchauffage central\b"),
        re.compile(r"\bcentral heating\b"),
    ),
}

EXTRA_FLAG_NEG_PATTERNS = {
    "has_piscine": (re.compile(r"\bsans\s+piscin(?:e|es)?\b"),),
    "has_parking": (re.compile(r"\bsans\s+parking\b"),),
    "has_garage": (re.compile(r"\bsans\s+garage\b"),),
    "has_ascenseur": (re.compile(r"\bsans\s+ascenseur\b"),),
}

STANDARD_KEYS = STANDARD_KEYS + EXTRA_FLAG_KEYS

STANDARD_COLUMNS = STANDARD_KEYS + ["date_scraping"]


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def normalize_text(value: str) -> str:
    value = unicodedata.normalize("NFKD", str(value or "")).encode("ascii", "ignore").decode("ascii")
    value = value.lower().replace("-", " ")
    value = " ".join(value.split())
    return value


def gov_norm(gov_name: str) -> str:
    return normalize_text(gov_name)


def matches_governorate(target_gov_name: str, raw_text: str) -> bool:
    target = gov_norm(target_gov_name)
    observed = normalize_text(raw_text)
    return bool(target and observed and (target in observed or observed in target))


def extract_gouvernorat(text: str) -> str:
    for gov in GOVERNORATES:
        if matches_governorate(gov["name"], text):
            return gov["name"]
    return ""


def get_session() -> requests.Session:
    session = requests.Session()
    session.headers.update(
        {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,*/*;q=0.8",
            "Accept-Language": "fr-FR,fr;q=0.9,ar;q=0.8,en-US;q=0.7",
            "Accept-Encoding": "gzip, deflate",
            "DNT": "1",
            "Connection": "keep-alive",
            "Upgrade-Insecure-Requests": "1",
        }
    )
    return session


def rotate_user_agent(session: requests.Session):
    session.headers["User-Agent"] = random.choice(USER_AGENTS)


def pause_between_governorates(session: requests.Session, site_name: str, gov_name: str):
    rotate_user_agent(session)
    wait = random.uniform(DELAY_GOV_SWITCH_MIN, DELAY_GOV_SWITCH_MAX)
    log.info(f"{site_name} - pause anti-blocage {wait:.1f}s avant {gov_name}")
    time.sleep(wait)


def safe_get(session: requests.Session, url: str, retries: int = 3, timeout: int = 20):
    for attempt in range(retries):
        try:
            time.sleep(random.uniform(DELAY_REQUEST_MIN, DELAY_REQUEST_MAX))
            rotate_user_agent(session)
            resp = session.get(url, timeout=timeout, allow_redirects=True)
            if resp.status_code == 200:
                return resp
            if resp.status_code == 404:
                return None
            if resp.status_code == 429:
                wait = 30 * (attempt + 1)
                log.warning(f"429 sur {url} -> pause {wait}s")
                time.sleep(wait)
                continue
            if resp.status_code == 403:
                log.warning(f"403 sur {url}")
                time.sleep(15)
                continue
            log.warning(f"HTTP {resp.status_code} pour {url}")
        except requests.exceptions.Timeout:
            log.warning(f"Timeout ({attempt + 1}/{retries}) pour {url}")
            time.sleep(6)
        except requests.exceptions.ConnectionError as exc:
            log.warning(f"Connexion echouee ({attempt + 1}/{retries}) pour {url}: {exc}")
            time.sleep(8)
    return None


def safe_get_quick(session: requests.Session, url: str, timeout: int = 18):
    try:
        rotate_user_agent(session)
        return session.get(url, timeout=timeout, allow_redirects=True)
    except requests.RequestException:
        return None


def clean_price(raw):
    if raw is None:
        return None
    digits = re.sub(r"[^\d]", "", str(raw))
    if not digits:
        return None
    value = int(digits)
    if 100 <= value <= 50_000_000:
        return value
    return None


def parse_number_token(token):
    text = re.sub(r"[^\d,\.]", "", str(token or "").strip())
    if not text:
        return None

    if "," in text and "." in text:
        if text.rfind(",") > text.rfind("."):
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
    elif "," in text:
        if text.count(",") > 1:
            text = text.replace(",", "")
        else:
            left, right = text.split(",", 1)
            text = left + right if len(right) == 3 else f"{left}.{right}"
    elif "." in text:
        if text.count(".") > 1:
            text = text.replace(".", "")
        else:
            left, right = text.split(".", 1)
            if len(right) == 3:
                text = left + right

    try:
        return float(text)
    except ValueError:
        return None


def clean_surface(raw):
    if raw is None or raw == "":
        return None

    if isinstance(raw, (int, float)):
        value = float(raw)
        return int(round(value)) if 10 <= value <= 5000 else None

    text = normalize_text(str(raw))
    candidates = []

    def add_candidate(score, token):
        value = parse_number_token(token)
        if value is None:
            return
        if 10 <= value <= 5000:
            candidates.append((score, value))

    for match in re.finditer(
        r"(?:superficie|surface|terrain|habitable|couvert(?:e)?|bati(?:e)?|batie|area)\s*[:=-]?\s*(\d{1,4}(?:[.,]\d{1,2})?)",
        text,
    ):
        add_candidate(100, match.group(1))

    for match in re.finditer(
        r"(\d{1,4}(?:[.,]\d{1,2})?)\s*(?:m2|metre(?:s)?\s*carre(?:s)?|metres?\s*carres?)\b",
        text,
    ):
        add_candidate(90, match.group(1))

    for match in re.finditer(
        r"(\d{1,4}(?:[.,]\d{1,2})?)\s*(?:de\s+)?(?:superficie|surface)\b",
        text,
    ):
        add_candidate(80, match.group(1))

    if not candidates and re.fullmatch(r"\s*\d{1,4}(?:[.,]\d{1,2})?\s*", str(raw)):
        add_candidate(70, raw)

    if not candidates:
        return None

    best = max(candidates, key=lambda item: (item[0], item[1]))
    return int(round(best[1]))


def clean_rooms(raw):
    if raw is None or raw == "":
        return None

    if isinstance(raw, (int, float)):
        value = int(raw)
        return value if 0 < value <= 20 else None

    text = normalize_text(str(raw))
    candidates = []

    def add_candidate(score, token):
        value = parse_number_token(token)
        if value is None:
            return
        rooms = int(round(value))
        if 0 < rooms <= 20:
            candidates.append((score, rooms))

    for match in re.finditer(r"\bs\s*[\+\-]\s*(\d{1,2})\b", text):
        add_candidate(100, match.group(1))

    for match in re.finditer(r"\b(\d{1,2})\s*(?:chambres?|ch|bedrooms?|pieces?|piece|rooms?|room)\b", text):
        add_candidate(90, match.group(1))

    for match in re.finditer(r"\b(?:chambres?|bedrooms?|pieces?|piece|rooms?|room)\s*[:=-]?\s*(\d{1,2})\b", text):
        add_candidate(85, match.group(1))

    if re.search(r"\bstudio\b", text):
        candidates.append((80, 1))

    if not candidates and re.fullmatch(r"\s*\d{1,2}\s*", str(raw)):
        add_candidate(70, raw)

    if not candidates:
        return None

    best = max(candidates, key=lambda item: item[0])
    return best[1]


def collect_text_fragments(value, out):
    if value is None:
        return

    if isinstance(value, dict):
        for v in value.values():
            collect_text_fragments(v, out)
        return

    if isinstance(value, (list, tuple, set)):
        for v in value:
            collect_text_fragments(v, out)
        return

    text = str(value).strip()
    if text:
        out.append(text)


NATURE_PATTERNS = [
    ("terrain", (re.compile(r"\bterrain\b"), re.compile(r"\blot(?:s)?\b"), re.compile(r"\bparcelle\b"))),
    (
        "local_commercial",
        (
            re.compile(r"\blocal commercial\b"),
            re.compile(r"\bfonds de commerce\b"),
            re.compile(r"\bcommerce\b"),
            re.compile(r"\bmagasin\b"),
            re.compile(r"\bboutique\b"),
            re.compile(r"\bdepot\b"),
            re.compile(r"\bentrepot\b"),
            re.compile(r"\bhangar\b"),
            re.compile(r"\bshop\b"),
        ),
    ),
    ("bureau", (re.compile(r"\bbureau(?:x)?\b"), re.compile(r"\boffice\b"))),
    ("immeuble", (re.compile(r"\bimmeuble\b"), re.compile(r"\bbuilding\b"))),
    ("ferme", (re.compile(r"\bferme\b"), re.compile(r"\bfarm\b"))),
    ("studio", (re.compile(r"\bstudio\b"), re.compile(r"\bs\s*[\+\-]\s*0\b"), re.compile(r"\bs0\b"))),
    (
        "villa_maison",
        (
            re.compile(r"\bvilla\b"),
            re.compile(r"\bmaison\b"),
            re.compile(r"\bduplex\b"),
            re.compile(r"\btriplex\b"),
            re.compile(r"\bdar\b"),
        ),
    ),
    (
        "appartement",
        (
            re.compile(r"\bappartement(?:s)?\b"),
            re.compile(r"\bappart\b"),
            re.compile(r"\bappt\b"),
            re.compile(r"\bflat\b"),
            re.compile(r"\bs\s*[\+\-]\s*\d{1,2}\b"),
        ),
    ),
]


def infer_nature_bien(*values):
    fragments = []
    for value in values:
        collect_text_fragments(value, fragments)

    if not fragments:
        return "autre"

    text = normalize_text(" ".join(fragments))
    for nature, patterns in NATURE_PATTERNS:
        if any(pattern.search(text) for pattern in patterns):
            return nature
    return "autre"


def extract_extra_flags(*values):
    fragments = []
    for value in values:
        collect_text_fragments(value, fragments)

    if not fragments:
        return {key: 0 for key in EXTRA_FLAG_KEYS}

    text = normalize_text(" ".join(fragments))
    flags = {}
    for key in EXTRA_FLAG_KEYS:
        neg_patterns = EXTRA_FLAG_NEG_PATTERNS.get(key, ())
        if any(pattern.search(text) for pattern in neg_patterns):
            flags[key] = 0
            continue
        flags[key] = 1 if any(pattern.search(text) for pattern in EXTRA_FLAG_PATTERNS[key]) else 0

    return flags


def ad_key(ad: dict) -> str:
    if ad.get("url"):
        return str(ad["url"])
    return f"{ad.get('source','')}|{ad.get('titre','').strip()}|{ad.get('prix_tnd','')}"


def standard_record(
    source: str,
    titre: str,
    prix_tnd,
    surface_m2,
    nb_chambres,
    gouvernorat: str,
    delegation: str,
    url: str,
    extra_texts=None,
    nature_hint=None,
) -> dict | None:
    price = clean_price(prix_tnd)
    if price is None:
        return None

    url_clean = str(url or "").strip()
    nature_bien = infer_nature_bien(nature_hint, titre, extra_texts, url_clean)
    extra_flags = extract_extra_flags(titre, extra_texts)

    return {
        "source": source,
        "transaction": "vente",
        "titre": str(titre or "")[:200],
        "nature_bien": nature_bien,
        "prix_tnd": price,
        "surface_m2": clean_surface(surface_m2),
        "nb_chambres": clean_rooms(nb_chambres),
        "gouvernorat": str(gouvernorat or "").strip().title(),
        "delegation": str(delegation or "").strip().title(),
        "url": url_clean,
        **extra_flags,
    }


def post_process(df: pd.DataFrame) -> pd.DataFrame:
    if df.empty:
        return pd.DataFrame(columns=STANDARD_COLUMNS)

    for key in STANDARD_KEYS:
        if key not in df.columns:
            df[key] = None

    df = df[STANDARD_KEYS].copy()

    if "url" in df.columns:
        df = df.drop_duplicates(subset=["url"], keep="first")
    df = df.drop_duplicates(subset=["titre", "prix_tnd"], keep="first")

    df["date_scraping"] = datetime.now().strftime("%Y-%m-%d")
    return df[STANDARD_COLUMNS]


def ensure_unique_path(path: Path) -> Path:
    if not path.exists():
        return path

    stem = path.stem
    suffix = path.suffix
    counter = 1
    while True:
        candidate = path.with_name(f"{stem}_{counter:02d}{suffix}")
        if not candidate.exists():
            return candidate
        counter += 1


def save_source(df: pd.DataFrame, source_name: str) -> Path:
    ts = datetime.now().strftime("%Y%m%d_%H%M")
    path = ensure_unique_path(OUTPUT_DIR / f"{source_name}_vente_{ts}.csv")
    df.to_csv(path, index=False, encoding="utf-8-sig")
    log.info(f"CSV {source_name} sauvegarde: {path}")
    return path


# ---------------------------------------------------------------------------
# Tayara (vente, gouvernorat par gouvernorat)
# ---------------------------------------------------------------------------


class TayaraScraper:
    BASE_URL = "https://www.tayara.tn"
    SEARCH_TEMPLATE = BASE_URL + "/listing/c/immobilier/k/vente/l/{slug}/?page={page}"

    def __init__(self):
        self.session = get_session()
        safe_get(self.session, self.BASE_URL, retries=1)

    def _enrich_from_detail(self, url: str, fallback: dict) -> dict:
        """Complète les champs manquants depuis la fiche Tayara.

        Le listing ne publie pas toujours la superficie. La fiche détail expose
        ces attributs dans ``adDetails.adParams`` du bloc ``__NEXT_DATA__``.
        """
        if not url:
            return fallback
        resp = safe_get(self.session, url)
        if not resp:
            return fallback
        try:
            soup = BeautifulSoup(resp.text, "lxml")
            script = soup.find("script", {"id": "__NEXT_DATA__"})
            if not script or not script.string:
                return fallback
            details = json.loads(script.string).get("props", {}).get("pageProps", {}).get("adDetails", {})
            if not isinstance(details, dict):
                return fallback
            params = details.get("adParams") or []
            params_text = [
                f"{item.get('label', '')}: {item.get('value', '')}"
                for item in params if isinstance(item, dict)
            ]
            location = details.get("location") if isinstance(details.get("location"), dict) else {}
            record = standard_record(
                source="tayara",
                titre=details.get("title") or fallback.get("titre"),
                prix_tnd=details.get("price") or fallback.get("prix_tnd"),
                surface_m2=next(
                    (item.get("value") for item in params if isinstance(item, dict) and normalize_text(item.get("label")) == "superficie"),
                    fallback.get("surface_m2"),
                ),
                nb_chambres=next(
                    (item.get("value") for item in params if isinstance(item, dict) and normalize_text(item.get("label")) == "chambres"),
                    fallback.get("nb_chambres"),
                ),
                gouvernorat=location.get("governorate") or fallback.get("gouvernorat"),
                delegation=location.get("delegation") or fallback.get("delegation"),
                url=url,
                extra_texts=[details.get("description"), params_text],
                nature_hint=[details.get("category"), details.get("subCategoryId"), url],
            )
            return record if record and record.get("nature_bien") == "appartement" else fallback
        except (ValueError, TypeError, json.JSONDecodeError):
            return fallback

    def _parse_next_data(self, html_text: str):
        soup = BeautifulSoup(html_text, "lxml")
        script = soup.find("script", {"id": "__NEXT_DATA__"})
        if not (script and script.string):
            return None, soup
        try:
            data = json.loads(script.string)
            sa = data.get("props", {}).get("pageProps", {}).get("searchedListingsAction", {})
            if not isinstance(sa, dict):
                return None, soup
            return sa, soup
        except Exception:
            return None, soup

    def _build_item_url_map(self, soup: BeautifulSoup) -> dict:
        mapping = {}
        for link in soup.select("a[href*='/item/']"):
            href = link.get("href", "")
            if not href:
                continue
            full = self.BASE_URL + href if href.startswith("/") else href
            m = re.search(r"/([a-f0-9]{24})/?(?:\?|$)", full, flags=re.IGNORECASE)
            if m:
                mapping[m.group(1)] = full
        return mapping

    def _extract_ads(self, sa: dict, item_url_map: dict, target_gov_name: str) -> list[dict]:
        ads = (sa.get("premiumHits") or []) + (sa.get("newHits") or [])
        results = []

        for ad in ads:
            if not isinstance(ad, dict):
                continue

            metadata = ad.get("metadata") if isinstance(ad.get("metadata"), dict) else {}
            location = ad.get("location") if isinstance(ad.get("location"), dict) else {}

            titre = str(ad.get("title") or ad.get("subject") or "")
            description = str(ad.get("description") or "")

            gov = location.get("governorate") or location.get("city") or extract_gouvernorat(titre + " " + description)
            delegation = location.get("delegation") or location.get("district") or ""

            # Garde-fou: en mode zone, on rejette les annonces hors gouvernorat cible.
            if gov and not matches_governorate(target_gov_name, gov):
                continue

            ad_id = str(ad.get("id") or ad.get("_id") or "")
            url = ""
            if ad_id and ad_id in item_url_map:
                url = item_url_map[ad_id]
            elif ad.get("url"):
                url = str(ad.get("url"))

            rec = standard_record(
                source="tayara",
                titre=titre,
                prix_tnd=ad.get("price") or metadata.get("price"),
                surface_m2=metadata.get("surface") or metadata.get("area") or ad.get("surface") or description,
                nb_chambres=metadata.get("bedrooms") or metadata.get("chambres") or description,
                gouvernorat=gov or target_gov_name,
                delegation=delegation,
                url=url,
                extra_texts=[description, metadata, ad.get("features"), ad.get("attributes"), ad.get("options")],
                nature_hint=[ad.get("category"), ad.get("subCategory"), metadata.get("category"), metadata.get("type"), url],
            )
            if rec and rec.get("nature_bien") == "appartement":
                needs_detail = (
                    rec.get("surface_m2") is None
                    or rec.get("nb_chambres") is None
                    or (rec.get("prix_tnd") is not None and rec["prix_tnd"] < 30_000)
                )
                if needs_detail:
                    rec = self._enrich_from_detail(url, rec)
                results.append(rec)

        unique = []
        seen = set()
        for rec in results:
            k = ad_key(rec)
            if k in seen:
                continue
            seen.add(k)
            unique.append(rec)
        return unique

    def _has_next(self, sa: dict) -> bool:
        total = sa.get("totalHitsCount")
        offset = sa.get("offset")
        new_hits = sa.get("newHits") or []
        if isinstance(total, int) and isinstance(offset, int):
            return (offset + len(new_hits)) < total
        return False

    def _probe_slug(self, gov_name: str, slug: str):
        encoded_slug = quote(slug, safe="-")
        url = self.SEARCH_TEMPLATE.format(slug=encoded_slug, page=1)
        resp = safe_get_quick(self.session, url)
        if not resp or resp.status_code != 200:
            return None

        sa, soup = self._parse_next_data(resp.text)
        if not sa:
            return None

        ads = (sa.get("premiumHits") or []) + (sa.get("newHits") or [])
        if not ads and sa.get("totalHitsCount") in (0, None):
            return {
                "slug": slug,
                "total": 0,
                "ads_count": 0,
                "match_count": 0,
                "match_ratio": 0.0,
            }

        match_count = 0
        for ad in ads:
            loc = ad.get("location") if isinstance(ad.get("location"), dict) else {}
            gov = loc.get("governorate") or ""
            if matches_governorate(gov_name, gov):
                match_count += 1

        ratio = (match_count / len(ads)) if ads else 0.0
        return {
            "slug": slug,
            "total": sa.get("totalHitsCount") if isinstance(sa.get("totalHitsCount"), int) else 0,
            "ads_count": len(ads),
            "match_count": match_count,
            "match_ratio": ratio,
        }

    def _resolve_slug(self, gov: dict):
        best = None
        for slug in gov["tayara_slugs"]:
            probe = self._probe_slug(gov["name"], slug)
            if not probe:
                continue

            # Classement: d'abord ratio de correspondance, puis total le plus petit
            rank = (probe["match_ratio"], -probe["total"], probe["match_count"])
            if best is None or rank > best[0]:
                best = (rank, probe)

        if not best:
            return None

        probe = best[1]
        # Anti faux-positif: pages globales non filtrees (ex: total enorme + faible ratio)
        if probe["total"] > 300 and probe["match_ratio"] < 0.25:
            return None
        return probe["slug"]

    def scrape_governorate(self, gov: dict, n_pages: int):
        gov_name = gov["name"]
        slug = self._resolve_slug(gov)
        if not slug:
            log.info(f"Tayara - {gov_name}: slug non fiable, zone ignoree")
            return []

        all_ads = []
        seen = set()

        auto_mode = n_pages <= 0
        max_pages = MAX_AUTO_PAGES if auto_mode else n_pages
        max_label = "auto" if auto_mode else str(n_pages)

        page = 1
        while page <= max_pages:
            encoded_slug = quote(slug, safe="-")
            url = self.SEARCH_TEMPLATE.format(slug=encoded_slug, page=page)
            log.info(f"Tayara - {gov_name} [{slug}] page {page}/{max_label}: {url}")

            resp = safe_get(self.session, url)
            if not resp:
                break

            sa, soup = self._parse_next_data(resp.text)
            if not sa:
                break

            item_url_map = self._build_item_url_map(soup)
            page_ads = self._extract_ads(sa, item_url_map, gov_name)
            added = 0
            for rec in page_ads:
                k = ad_key(rec)
                if k in seen:
                    continue
                seen.add(k)
                all_ads.append(rec)
                added += 1

            log.info(f"  -> {len(page_ads)} annonces (nouvelles: {added}, total zone: {len(all_ads)})")

            has_next = self._has_next(sa)
            if not auto_mode and page >= max_pages:
                break
            if auto_mode and not has_next:
                break
            if auto_mode and len(page_ads) == 0 and not has_next:
                break
            page += 1

        return all_ads

    def scrape(self, n_pages: int = 0, target_govs: list[str] | None = None):
        all_ads = []
        global_seen = set()
        target_names = {normalize_text(name) for name in target_govs} if target_govs else None
        selected_governorates = [
            gov for gov in GOVERNORATES
            if target_names is None or normalize_text(gov["name"]) in target_names
        ]

        for idx, gov in enumerate(selected_governorates):
            if idx > 0:
                pause_between_governorates(self.session, "Tayara", gov["name"])

            zone_ads = self.scrape_governorate(gov, n_pages)
            for rec in zone_ads:
                k = ad_key(rec)
                if k in global_seen:
                    continue
                global_seen.add(k)
                all_ads.append(rec)

        return all_ads


# ---------------------------------------------------------------------------
# Mubawab (vente, gouvernorat par gouvernorat)
# ---------------------------------------------------------------------------


class MubawabScraper:
    BASE_URL = "https://www.mubawab.tn"
    APARTMENT_PATHS = {
        "Tunis": "scrp/tunis/tunis-et-banlieue-nord",
        "Ariana": "scrp/ariana/ariana",
        "Ben Arous": "scrp/ben-arous/ben-arous",
        "Manouba": "st/la-manouba",
    }
    URL_TEMPLATE = BASE_URL + "/fr/{path}/appartements-a-vendre:p:{page}"
    CARD_SELECTOR = (
        ".listingBox, article.listing, "
        "[class*='listingCard'], [class*='PropertyCard'], "
        "[class*='listing-item'], [data-id]"
    )

    def __init__(self):
        self.session = get_session()
        safe_get(self.session, self.BASE_URL, retries=1)

    def _resolve_slug(self, gov: dict):
        path = self.APARTMENT_PATHS.get(gov["name"])
        if not path:
            return None
        url = self.URL_TEMPLATE.format(path=quote(path, safe="/-"), page=1)
        response = safe_get_quick(self.session, url)
        return path if response and response.status_code == 200 else None

    def _has_next(self, soup: BeautifulSoup, current_url: str):
        m = re.search(r":p:(\d+)", current_url)
        current_page = int(m.group(1)) if m else 1

        page_map = soup.select_one("#pageUrlMap")
        if page_map and page_map.get("value"):
            raw = html.unescape(page_map.get("value"))
            try:
                mapping = json.loads(raw)
                if isinstance(mapping, dict):
                    return str(current_page + 1) in mapping
            except Exception:
                pass

        return bool(soup.select_one("#nextPage:not(.disabled)"))

    def _parse_card(self, card: BeautifulSoup, gov_name: str):
        titre_el = card.select_one("h2, h3, [class*='title'], [class*='listingTit']")
        prix_el = card.select_one(".priceTag, [class*='price'], [class*='Price']")
        loc_el = card.select_one(".listingH3, .contactBar, [class*='location'], [class*='city'], .listingH2")
        link_el = card.select_one("a[href]")

        titre = titre_el.get_text(" ", strip=True) if titre_el else ""
        loc_text = loc_el.get_text(" ", strip=True) if loc_el else ""
        card_text = card.get_text(" ", strip=True)

        # On scrape deja par zone: le gouvernorat de reference est la zone courante.
        # Cela evite de perdre des annonces quand la carte n'affiche que le quartier.
        gouvernorat = gov_name

        delegation = ""
        if "," in loc_text:
            delegation = loc_text.split(",")[0].strip()

        surface = None
        nb_chambres = None
        feature_texts = []
        for el in card.select("[class*='feature'], [class*='Feature'], li, span[class*='spec']"):
            txt = el.get_text(" ", strip=True).lower()
            if txt:
                feature_texts.append(txt)
            if ("m²" in txt or "m2" in txt) and not surface:
                surface = txt
            if ("chambre" in txt or "bedroom" in txt) and not nb_chambres:
                nb_chambres = txt

        if not surface:
            surface_match = re.search(r"(\d{1,5}(?:[.,]\d+)?)\s*m(?:²|2)\b", card_text, re.I)
            surface = surface_match.group(1) if surface_match else None
        if not nb_chambres:
            room_match = re.search(r"(\d{1,2})\s*chambres?\b", card_text, re.I)
            nb_chambres = room_match.group(1) if room_match else None

        price_raw = prix_el.get_text(" ", strip=True) if prix_el else ""
        if not price_raw:
            price_match = re.search(r"([\d\s\u202f.,]+)\s*TND\b", card_text, re.I)
            price_raw = price_match.group(1) if price_match else card.get("data-price", "")

        href = link_el.get("href", "") if link_el else ""
        url_ann = (self.BASE_URL + href) if href.startswith("/") else href

        rec = standard_record(
            source="mubawab",
            titre=titre,
            prix_tnd=price_raw,
            surface_m2=surface or titre,
            nb_chambres=nb_chambres,
            gouvernorat=gouvernorat,
            delegation=delegation,
            url=url_ann,
            extra_texts=[loc_text, feature_texts, card_text],
            nature_hint=[href, card.get("data-type"), card.get("data-category"), loc_text],
        )
        return rec if rec and rec.get("nature_bien") == "appartement" else None

    def _parse_detail(self, url: str, gov_name: str, fallback: dict) -> dict:
        """Complète les données depuis la fiche dédiée de l'appartement."""
        if not url:
            return fallback
        response = safe_get(self.session, url)
        if not response:
            return fallback
        soup = BeautifulSoup(response.text, "lxml")
        title_el = soup.select_one("h1")
        price_el = soup.select_one("h3.orangeTit, [class*='orangeTit'], [class*='price']")
        location_el = soup.select_one("h3.greyTit, [class*='greyTit'], [class*='location']")
        detail_values = [element.get_text(" ", strip=True) for element in soup.select("div.disFlex.adDetails div span")]
        record = standard_record(
            source="mubawab",
            titre=title_el.get_text(" ", strip=True) if title_el else fallback.get("titre"),
            prix_tnd=price_el.get_text(" ", strip=True) if price_el else fallback.get("prix_tnd"),
            surface_m2=detail_values[0] if detail_values else fallback.get("surface_m2"),
            nb_chambres=detail_values[2] if len(detail_values) > 2 else fallback.get("nb_chambres"),
            gouvernorat=gov_name,
            delegation=(location_el.get_text(" ", strip=True).split(",")[0] if location_el else fallback.get("delegation")),
            url=url,
            extra_texts=[soup.get_text(" ", strip=True)],
            nature_hint=["appartement", url],
        )
        return record if record and record.get("nature_bien") == "appartement" else fallback

    def scrape_governorate(self, gov: dict, n_pages: int, start_page: int = 1):
        gov_name = gov["name"]
        slug = self._resolve_slug(gov)
        if not slug:
            log.info(f"Mubawab - {gov_name}: aucun slug valide")
            return []

        all_ads = []
        seen = set()

        auto_mode = n_pages <= 0
        max_pages = MAX_AUTO_PAGES if auto_mode else n_pages
        max_label = "auto" if auto_mode else str(n_pages)

        page = max(1, int(start_page))
        while page <= max_pages:
            encoded_slug = quote(slug, safe="/-")
            url = self.URL_TEMPLATE.format(path=encoded_slug, page=page)
            log.info(f"Mubawab - {gov_name} [{slug}] page {page}/{max_label}: {url}")

            resp = safe_get(self.session, url)
            if not resp:
                break

            soup = BeautifulSoup(resp.text, "lxml")
            cards = soup.select(self.CARD_SELECTOR)
            page_ads = []
            for card in cards:
                rec = self._parse_card(card, gov_name)
                if not rec:
                    continue
                if (
                    rec.get("prix_tnd") is None
                    or rec.get("surface_m2") is None
                    or rec.get("nb_chambres") is None
                ):
                    rec = self._parse_detail(rec.get("url", ""), gov_name, rec)
                page_ads.append(rec)

            added = 0
            for rec in page_ads:
                k = ad_key(rec)
                if k in seen:
                    continue
                seen.add(k)
                all_ads.append(rec)
                added += 1

            log.info(f"  -> {len(page_ads)} annonces (nouvelles: {added}, total zone: {len(all_ads)})")

            has_next = self._has_next(soup, url)
            if not auto_mode and page >= max_pages:
                break
            if auto_mode and not has_next:
                break
            if auto_mode and len(page_ads) == 0 and not has_next:
                break
            page += 1

        return all_ads

    def scrape(
        self,
        n_pages: int = 0,
        target_govs: list[str] | None = None,
        start_pages: dict[str, int] | None = None,
    ):
        all_ads = []
        global_seen = set()
        start_pages = start_pages or {}
        target_names = {normalize_text(name) for name in target_govs} if target_govs else None
        selected_governorates = [
            gov for gov in GOVERNORATES
            if target_names is None or normalize_text(gov["name"]) in target_names
        ]

        for idx, gov in enumerate(selected_governorates):
            if idx > 0:
                pause_between_governorates(self.session, "Mubawab", gov["name"])

            zone_ads = self.scrape_governorate(gov, n_pages, start_pages.get(gov["name"], 1))
            for rec in zone_ads:
                k = ad_key(rec)
                if k in global_seen:
                    continue
                global_seen.add(k)
                all_ads.append(rec)

        return all_ads


# ---------------------------------------------------------------------------
# Runner
# ---------------------------------------------------------------------------


def run_pipeline(scrape_tayara=SCRAPE_TAYARA, scrape_mubawab=SCRAPE_MUBAWAB, n_pages=DEFAULT_PAGES):
    saved = {}

    if scrape_tayara:
        log.info("=" * 50)
        log.info("=== Tayara: scraping vente par gouvernorat ===")
        try:
            raw = TayaraScraper().scrape(n_pages=n_pages)
            log.info(f"Tayara brut: {len(raw)} annonces")
            if raw:
                df = post_process(pd.DataFrame(raw))
                saved["tayara"] = save_source(df, "tayara")
        except Exception as exc:
            log.error(f"Erreur Tayara: {exc}")

    if scrape_mubawab:
        log.info("=" * 50)
        log.info("=== Mubawab: scraping vente par gouvernorat ===")
        try:
            raw = MubawabScraper().scrape(n_pages=n_pages)
            log.info(f"Mubawab brut: {len(raw)} annonces")
            if raw:
                df = post_process(pd.DataFrame(raw))
                saved["mubawab"] = save_source(df, "mubawab")
        except Exception as exc:
            log.error(f"Erreur Mubawab: {exc}")

    if not saved:
        log.error("Aucun CSV genere")
    else:
        for source_name, path in saved.items():
            log.info(f"Export {source_name}: {path}")

    return saved


def main():
    log.info(
        "Demarrage sans arguments | Tayara=%s Mubawab=%s | pages=%s",
        SCRAPE_TAYARA,
        SCRAPE_MUBAWAB,
        "toutes" if DEFAULT_PAGES == 0 else DEFAULT_PAGES,
    )
    run_pipeline()


if __name__ == "__main__":
    main()
