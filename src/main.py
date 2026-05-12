from __future__ import annotations

import argparse
import os
from datetime import datetime
from typing import List

from dotenv import load_dotenv
from playwright.sync_api import sync_playwright

from src.config_loader import load_addresses, load_products
from src.models import ScrapedItem
from src.scrapers.browser import create_context
from src.scrapers.demo import DemoScraper
from src.scrapers.didi_food import DidiFoodScraper
from src.scrapers.rappi import RappiScraper
from src.scrapers.uber_eats import UberEatsScraper
from src.storage.csv_writer import save_results_csv


def build_run_id() -> str:
    return datetime.now().strftime("%Y%m%d_%H%M%S")


def run_demo(run_id: str, limit: int | None) -> List[ScrapedItem]:
    addresses = load_addresses(limit)
    products_config = load_products()
    products = products_config["products"]
    restaurant = products_config["restaurant_target"]
    rows: List[ScrapedItem] = []
    for platform in ["Rappi", "Uber Eats", "DiDi Food"]:
        rows.extend(DemoScraper(platform).collect(run_id, addresses, products, restaurant))
    return rows


def run_auto(run_id: str, mode: str, limit: int | None) -> List[ScrapedItem]:
    addresses = load_addresses(limit)
    products_config = load_products()
    products = products_config["products"]
    restaurant = products_config["restaurant_target"]
    headless = os.getenv("HEADLESS", "false").lower() == "true"
    slow_mo = int(os.getenv("SLOW_MO_MS", "100"))
    max_retries = int(os.getenv("MAX_RETRIES", "3"))

    scraper_classes = {
        "rappi": [RappiScraper],
        "uber": [UberEatsScraper],
        "didi": [DidiFoodScraper],
        "all": [RappiScraper, UberEatsScraper, DidiFoodScraper],
    }[mode]

    rows: List[ScrapedItem] = []
    with sync_playwright() as playwright:
        browser, context = create_context(playwright, headless=headless, slow_mo=slow_mo)
        try:
            for scraper_class in scraper_classes:
                page = context.new_page()
                scraper = scraper_class(page=page, delay_ms=max(900, slow_mo * 6), max_retries=max_retries)
                print(f"[INFO] Iniciando {scraper.platform_name}")
                rows.extend(scraper.collect(run_id, addresses, products, restaurant))
                page.close()
        finally:
            browser.close()
    return rows


def main() -> None:
    load_dotenv()
    parser = argparse.ArgumentParser(description="Competitive Intelligence Scraper")
    parser.add_argument("--mode", choices=["demo", "rappi", "uber", "didi", "all"], default="demo")
    parser.add_argument("--limit", type=int, default=None)
    args = parser.parse_args()

    run_id = build_run_id()
    if args.mode == "demo":
        rows = run_demo(run_id, args.limit)
    else:
        rows = run_auto(run_id, args.mode, args.limit)

    path = save_results_csv(rows, f"data/raw/competitive_scraping_{run_id}.csv")
    print(f"[DONE] registros: {len(rows)}")
    print(f"[DONE] output: {path}")


if __name__ == "__main__":
    main()
