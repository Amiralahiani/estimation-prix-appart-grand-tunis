"""Point d'entrée du scraper Mubawab utilisé pour les exports de vente."""

import argparse
from pathlib import Path

import pandas as pd

from scrapper_immobilier_tunisie import MubawabScraper, post_process, save_source


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper Mubawab — appartements à vendre")
    parser.add_argument("--target-govs", default="Tunis,Ariana,Ben Arous,Manouba")
    parser.add_argument("--pages", type=int, default=0, help="0 = toutes les pages")
    parser.add_argument("--out", default="", help="Chemin du CSV de sortie")
    parser.add_argument("--start-pages", default="", help="Reprise par zone, ex. Tunis=35,Ariana=1")
    args = parser.parse_args()
    target_govs = [value.strip() for value in args.target_govs.split(",") if value.strip()]
    start_pages = {}
    for item in args.start_pages.split(","):
        if "=" not in item:
            continue
        name, page = item.rsplit("=", 1)
        try:
            start_pages[name.strip()] = max(1, int(page.strip()))
        except ValueError:
            continue
    raw = MubawabScraper().scrape(
        n_pages=args.pages,
        target_govs=target_govs,
        start_pages=start_pages,
    )
    if raw:
        df = post_process(pd.DataFrame(raw))
        if args.out:
            output = Path(args.out)
            output.parent.mkdir(parents=True, exist_ok=True)
            if output.exists():
                previous = pd.read_csv(output, encoding="utf-8-sig")
                df = post_process(pd.concat([previous, df], ignore_index=True))
            df.to_csv(output, index=False, encoding="utf-8-sig")
            print(f"CSV sauvegardé : {output}")
        else:
            save_source(df, "mubawab")


if __name__ == "__main__":
    main()
