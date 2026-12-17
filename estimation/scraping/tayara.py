"""Point d'entrée du scraper Tayara utilisé pour les exports de vente."""

import argparse
from pathlib import Path

import pandas as pd

from scrapper_immobilier_tunisie import TayaraScraper, post_process, save_source


def main() -> None:
    parser = argparse.ArgumentParser(description="Scraper Tayara — appartements à vendre")
    parser.add_argument("--target-govs", default="Tunis,Ariana,Ben Arous,Manouba")
    parser.add_argument("--pages", type=int, default=0, help="0 = toutes les pages")
    parser.add_argument("--out", default="", help="Chemin du CSV de sortie")
    args = parser.parse_args()
    target_govs = [value.strip() for value in args.target_govs.split(",") if value.strip()]
    raw = TayaraScraper().scrape(n_pages=args.pages, target_govs=target_govs)
    if raw:
        df = post_process(pd.DataFrame(raw))
        if args.out:
            output = Path(args.out)
            output.parent.mkdir(parents=True, exist_ok=True)
            df.to_csv(output, index=False, encoding="utf-8-sig")
            print(f"CSV sauvegardé : {output}")
        else:
            save_source(df, "tayara")


if __name__ == "__main__":
    main()
