#!/usr/bin/env python3
"""
Pokedash TCG - eBay PSA Slab Price Monitor
Sends a daily email digest of recent eBay sold listings for your inventory.
"""

import os
import re
import time
import smtplib
import requests
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from dotenv import load_dotenv

load_dotenv()

EMAIL_SENDER     = os.environ["EMAIL_SENDER"]
EMAIL_PASSWORD   = os.environ["EMAIL_PASSWORD"]
EMAIL_RECIPIENT  = os.environ.get("EMAIL_RECIPIENT", "pokedash.tcg@gmail.com")
SCRAPER_API_KEY  = os.environ["SCRAPER_API_KEY"]

# ── Product list ──────────────────────────────────────────────────────────────
# "name"   → display name shown in the email
# "search" → eBay search query (tune this if results are wrong/unrelated)
PRODUCTS = [
    {"name": "PSA 10 Simisear VSTAR",                                                             "search": "psa 10 simisear vstar"},
    {"name": "2001 Pokemon JPN Neo 4 #181 Dark Ampharos Holo PSA 9",                              "search": "2001 POKEMON JPN NEO 4 #181 DARK AMPHAROS-HOLO PSA 9"},
    {"name": "2025 Pokemon Japanese SV-P Promo #261 Hiroshima's Pikachu PSA 10",                  "search": "2025 POKEMON JAPANESE SV-P PROMO #261 HIROSHIMA'S PIKACHU PSA 10"},
    {"name": "Umbreon VMax 094 PSA 9",                                                            "search": "Umbreon VMax 094 PSA 9"},
    {"name": "PSA 10 Tohoku's Pikachu 260/SV-P",                                                  "search": "PSA 10 - Tohoku's Pikachu 260/SV-P"},
    {"name": "PSA 10 Tohoku's Pikachu 088/SM-P Pokemon Center Tohoku Promo 2017 Japanese",        "search": "PSA 10 Tohoku's Pikachu 088/SM-P Pokemon Center Tohoku Promo 2017 Japanese"},
    {"name": "Sylveon VMax 092 PSA 10",                                                           "search": "Sylveon VMax 092 PSA 10"},
    {"name": "Surfing Pikachu VMax 022 PSA 10",                                                   "search": "Surfing Pikachu VMax 022 PSA 10"},
    {"name": "Pikachu V 104 Amazing Volt Tackle PSA 10",                                          "search": "Pikachu V 104 Amazing Volt Tackle PSA 10"},
    {"name": "WCS 2023 Pikachu ex 001 PSA 10",                                                    "search": "WCS 2023 Pikachu ex 001 PSA 10"},
    {"name": "PSA 10 Pikachu 323/S-P Precious Collectors Promo Japanese Pokemon Full Art 2022",   "search": "PSA 10 Pikachu 323/S-P Precious Collectors Promo Japanese Pokemon Full Art 2022"},
    {"name": "1998 Ooyama's Pikachu PSA 1",                                                       "search": "1998 Ooyama's Pikachu PSA 1"},
    {"name": "Lucario EX 092 PSA 10",                                                             "search": "Lucario EX 092 PSA 10"},
    {"name": "Leafeon VMax 088 PSA 10",                                                           "search": "Leafeon VMax 088 PSA 10"},
    {"name": "Glaceon VMax 090 PSA 10",                                                           "search": "Glaceon VMax 090 PSA 10"},
    {"name": "Eevee ex 223 SV8a PSA 10",                                                          "search": "Eevee ex 223 SV8a PSA 10"},
    {"name": "Eevee 78 SV5a PSA 10",                                                              "search": "Eevee 78 SV5a PSA 10"},
    {"name": "PSA 10 Detective Pikachu 098/SV-P",                                                 "search": "PSA 10 detective pikachu 098/sv-p"},
    {"name": "Pokemon Japanese Best of XY M Alakazam EX 041 PSA 10",                             "search": "Pokemon Japanese Best of XY M Alakazam EX 041 PSA 10"},
    {"name": "Pokemon Japanese XY Red Flash M Mewtwo EX 028 PSA 10",                             "search": "Pokemon Japanese XY Red Flash M Mewtwo EX 028 PSA 10"},
    {"name": "Pokemon Japanese XY Wild Blaze M Charizard EX 055 PSA 10",                         "search": "Pokemon Japanese XY Wild Blaze M Charizard EX 055 PSA 10"},
]

EBAY_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


def fetch_ebay_sold(search_query: str, days_back: int = 30) -> list[dict]:
    """Scrape eBay sold listings for search_query going back days_back days."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=days_back)
    ebay_url = (
        f"https://www.ebay.ca/sch/i.html"
        f"?_nkw={requests.utils.quote(search_query)}"
        f"&LH_Sold=1&_ipg=120&_sop=13"
    )
    payload = {"api_key": SCRAPER_API_KEY, "url": ebay_url}
    try:
        resp = requests.get("https://api.scraperapi.com/", params=payload, timeout=60)
        resp.raise_for_status()
        soup = BeautifulSoup(resp.text, "html.parser")
        results = []

        for item in soup.select("li[data-listingid]"):
            title_el = item.select_one(".s-card__title")
            price_el = item.select_one(".s-card__price")
            link_el  = item.select_one("a.s-card__link")
            date_el  = item.select_one("[aria-label='Sold Item']")

            if not title_el or not price_el:
                continue
            title = title_el.get_text(strip=True)
            if title in ("Shop on eBay", ""):
                continue

            price_text  = price_el.get_text(strip=True)
            price_match = re.search(r'[\d,]+\.?\d*', price_text.replace(',', ''))
            if not price_match:
                continue
            price = float(price_match.group().replace(',', ''))

            sold_date = None
            if date_el:
                raw = date_el.get_text(strip=True)
                # eBay.ca format: "22 Apr 2026"
                m = re.search(r'(\d{1,2})\s+([A-Z][a-z]{2})\s+(\d{4})', raw)
                if m:
                    try:
                        sold_date = datetime.strptime(
                            f"{m.group(1)} {m.group(2)} {m.group(3)}", "%d %b %Y"
                        ).replace(tzinfo=timezone.utc)
                    except ValueError:
                        pass
                if not sold_date:
                    # eBay.com format fallback: "Apr 21, 2026"
                    m = re.search(r'([A-Z][a-z]{2})\s+(\d{1,2}),\s+(\d{4})', raw)
                    if m:
                        try:
                            sold_date = datetime.strptime(
                                f"{m.group(1)} {m.group(2)}, {m.group(3)}", "%b %d, %Y"
                            ).replace(tzinfo=timezone.utc)
                        except ValueError:
                            pass

            if sold_date and sold_date < cutoff:
                continue

            results.append({
                "title":     title,
                "price":     price,
                "currency":  "CAD",
                "sold_date": sold_date,
                "url":       link_el.get("href", "") if link_el else "",
            })

        return results
    except Exception as exc:
        print(f"  [WARN] Fetch failed for '{search_query}': {exc}")
        return []


def compute_stats(sales: list[dict]) -> dict:
    if not sales:
        return {"count": 0, "avg": 0.0, "high": 0.0, "low": 0.0}
    prices = [s["price"] for s in sales]
    return {
        "count": len(prices),
        "avg":   sum(prices) / len(prices),
        "high":  max(prices),
        "low":   min(prices),
    }


def stat_cells(stats: dict) -> str:
    if stats["count"] == 0:
        return "<td colspan='4' style='color:#999;text-align:center;'>No sales found</td>"
    return (
        f"<td style='text-align:center'>{stats['count']}</td>"
        f"<td style='text-align:right'>${stats['avg']:,.2f}</td>"
        f"<td style='text-align:right'>${stats['high']:,.2f}</td>"
        f"<td style='text-align:right'>${stats['low']:,.2f}</td>"
    )


def build_html(report: list[dict]) -> str:
    today = datetime.now().strftime("%B %d, %Y")

    table_head = """
    <thead style="background:#3b4a6b;color:white;">
      <tr>
        <th style="text-align:left;padding:8px;">Product</th>
        <th style="padding:8px;"># Sales</th>
        <th style="padding:8px;">Avg (CAD)</th>
        <th style="padding:8px;">High (CAD)</th>
        <th style="padding:8px;">Low (CAD)</th>
      </tr>
    </thead>"""

    def summary_rows(key):
        rows = ""
        for item in report:
            bg = "background:#f9f9f9;" if report.index(item) % 2 else ""
            rows += f"<tr style='{bg}'><td style='padding:6px 8px'>{item['name']}</td>{stat_cells(item[key])}</tr>"
        return rows

    detail_html = ""
    for item in report:
        name   = item["name"]
        sales  = sorted(item["sales_30d"],
                        key=lambda x: x["sold_date"] or datetime.min.replace(tzinfo=timezone.utc),
                        reverse=True)
        rows = ""
        for s in sales:
            date_str = s["sold_date"].strftime("%Y-%m-%d") if s["sold_date"] else "N/A"
            title    = s["title"][:90] + ("…" if len(s["title"]) > 90 else "")
            rows += (
                f"<tr>"
                f"<td style='padding:5px 8px'>{date_str}</td>"
                f"<td style='padding:5px 8px'><a href='{s['url']}' style='color:#3b4a6b'>{title}</a></td>"
                f"<td style='padding:5px 8px;text-align:right'>${s['price']:,.2f} {s['currency']}</td>"
                f"</tr>"
            )
        if not rows:
            rows = "<tr><td colspan='3' style='color:#999;padding:8px'>No sales in the last 30 days</td></tr>"

        detail_html += f"""
        <h3 style="margin-top:32px;color:#3b4a6b;border-bottom:1px solid #ddd;padding-bottom:4px">{name}</h3>
        <table border="0" cellpadding="0" cellspacing="0"
               style="border-collapse:collapse;width:100%;font-size:12px;border:1px solid #ddd;">
          <thead style="background:#eef0f5">
            <tr>
              <th style="padding:6px 8px;text-align:left;width:100px">Date Sold</th>
              <th style="padding:6px 8px;text-align:left">Listing Title</th>
              <th style="padding:6px 8px;text-align:right;width:140px">Sold Price</th>
            </tr>
          </thead>
          <tbody>{rows}</tbody>
        </table>"""

    return f"""
<html><body style="font-family:Arial,sans-serif;color:#222;max-width:960px;margin:auto;padding:24px">
  <h1 style="color:#3b4a6b;margin-bottom:4px">Pokedash TCG — Daily Price Report</h1>
  <p style="color:#888;margin-top:0">{today} &nbsp;·&nbsp; Source: eBay.ca sold listings &nbsp;·&nbsp; Prices in CAD</p>

  <h2 style="color:#444;margin-top:32px">Last 7 Days — Summary</h2>
  <table border="0" cellpadding="0" cellspacing="0"
         style="border-collapse:collapse;width:100%;font-size:13px;border:1px solid #ddd">
    {table_head}<tbody>{summary_rows("stats_7d")}</tbody>
  </table>

  <h2 style="color:#444;margin-top:40px">Last 30 Days — Summary</h2>
  <table border="0" cellpadding="0" cellspacing="0"
         style="border-collapse:collapse;width:100%;font-size:13px;border:1px solid #ddd">
    {table_head}<tbody>{summary_rows("stats_30d")}</tbody>
  </table>

  <h2 style="color:#444;margin-top:40px">Individual Sales — Last 30 Days</h2>
  {detail_html}

  <p style="margin-top:48px;color:#bbb;font-size:11px">
    Auto-generated by Pokedash TCG Price Monitor · eBay Sold Listings
  </p>
</body></html>"""


def send_email(html_body: str):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Pokedash TCG Price Report — {datetime.now().strftime('%B %d, %Y')}"
    msg["From"]    = EMAIL_SENDER
    msg["To"]      = EMAIL_RECIPIENT
    msg.attach(MIMEText(html_body, "html"))
    with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
        server.login(EMAIL_SENDER, EMAIL_PASSWORD)
        server.sendmail(EMAIL_SENDER, EMAIL_RECIPIENT, msg.as_string())
    print(f"Email sent to {EMAIL_RECIPIENT}")


def main():
    print(f"Pokedash price monitor running — {datetime.now()}")
    now_utc   = datetime.now(timezone.utc)
    cutoff_7d = now_utc - timedelta(days=7)
    report    = []

    for product in PRODUCTS:
        print(f"  Querying: {product['name']}")
        sales_30d = fetch_ebay_sold(product["search"], days_back=30)
        sales_7d  = [s for s in sales_30d if s["sold_date"] and s["sold_date"] >= cutoff_7d]
        report.append({
            "name":      product["name"],
            "stats_7d":  compute_stats(sales_7d),
            "stats_30d": compute_stats(sales_30d),
            "sales_30d": sales_30d,
        })

    html = build_html(report)
    send_email(html)
    print("Done.")


if __name__ == "__main__":
    main()
