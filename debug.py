#!/usr/bin/env python3
"""Quick debug — checks what ScraperAPI returns from eBay."""

import requests
from bs4 import BeautifulSoup
from dotenv import load_dotenv
import os

load_dotenv()
SCRAPER_API_KEY = os.environ["SCRAPER_API_KEY"]

ebay_url = "https://www.ebay.ca/sch/i.html?_nkw=Umbreon+VMax+PSA+10&LH_Sold=1&LH_Complete=1&_ipg=20"
payload = {"api_key": SCRAPER_API_KEY, "url": ebay_url}

print("Fetching via ScraperAPI...")
resp = requests.get("https://api.scraperapi.com/", params=payload, timeout=60)
print(f"Status: {resp.status_code}")
print(f"Final URL: {resp.url}")

soup = BeautifulSoup(resp.text, "html.parser")
title = soup.find("title")
print(f"Page title: {title.get_text() if title else 'N/A'}")

items = soup.select("li[data-listingid]")
print(f"\nItems with data-listingid: {len(items)}")

if len(items) > 1:
    for idx in [1, 2]:
        item = items[idx]
        print(f"\n--- Item {idx} ---")
        for sel in [".s-card__title", "h3", ".s-item__title", "[class*='title']"]:
            found = item.select(sel)
            if found:
                txt = found[0].get_text(strip=True)[:80]
                print(f"  TITLE {sel!r:35s} → {txt}")
        for sel in [".s-card__price", ".s-item__price", "[class*='price']", "[class*='Price']"]:
            found = item.select(sel)
            if found:
                txt = found[0].get_text(strip=True)[:80]
                print(f"  PRICE {sel!r:35s} → {txt}")
        for sel in ["[aria-label='Sold Item']", ".su-styled-text.positive",
                    "[class*='positive']", "[class*='caption']"]:
            found = item.select(sel)
            if found:
                txt = found[0].get_text(strip=True)[:80]
                print(f"  DATE  {sel!r:35s} → {txt}")
elif len(items) == 0:
    print("\nNo items found. Printing first 3000 chars of body:")
    print(resp.text[:3000])
