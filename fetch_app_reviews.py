#!/usr/bin/env python3
"""
Fetch iOS App Store reviews by parsing the localized App Store webpage.

WHY THIS APPROACH:
Apple's old RSS reviews feed (itunes.apple.com/.../rss/customerreviews/...)
returns 0 entries as of May 2026 — even for WhatsApp. The amp-api endpoint
requires a JWT bearer token that the App Store SPA generates client-side
(401 without it). The reliable remaining path: the localized App Store
webpage embeds 40 most-helpful reviews in a server-rendered JSON blob
(<script id="serialized-server-data">). We fetch the page per country,
parse the JSON, dedupe by review ID, and aggregate.

YIELD: ~40 reviews per country, multiplied across ~50 country storefronts,
deduplicated by review ID. Typical yield for a globally-installed app is
1,500-2,500 unique reviews. For small/regional apps it's lower.

NO DEPENDENCIES: standard library only. Works on macOS default Python 3.

USAGE:
  python3 fetch_app_reviews.py "https://apps.apple.com/us/app/bobby-track-subscriptions/id1059152023"
  python3 fetch_app_reviews.py 1059152023 --slug bobby-track-subscriptions
  python3 fetch_app_reviews.py "<url>" --countries us,gb,de --output custom.csv

OUTPUT:
  CSV with columns: review_id, rating, title, content, country, date, author

REQUIRES URL WITH SLUG:
  Apple's `/{cc}/app/_/id{id}` shortcut does not localize properly.
  Always pass the full URL like `/{cc}/app/{slug}/id{id}`, or pass the id
  plus `--slug <slug>`. If you have only an ID, look it up once on
  apps.apple.com/us/app/_/id{id} (follows redirect to slugged URL).
"""

import argparse
import csv
import json
import re
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

# Top App Store storefronts by volume. Add or remove with --countries.
DEFAULT_COUNTRIES = [
    "us", "gb", "ca", "au", "ie", "nz", "za",
    "de", "fr", "it", "es", "nl", "be", "ch", "at", "pt", "lu",
    "se", "no", "dk", "fi", "is",
    "pl", "cz", "sk", "hu", "ro", "gr", "ee", "lv", "lt",
    "jp", "kr", "tw", "hk", "sg", "my", "th", "id", "ph", "vn", "in",
    "br", "mx", "ar", "cl", "co", "pe",
    "tr", "sa", "ae", "il", "ua", "ru",
]

REQUEST_TIMEOUT = 20
POLITE_SLEEP_SECONDS = 0.2
USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/605.1.15 (KHTML, like Gecko) "
    "Version/17.4 Safari/605.1.15"
)

PAGE_URL = "https://apps.apple.com/{country}/app/{slug}/id{app_id}"
SPA_DATA_RE = re.compile(
    r'<script type="application/json" id="serialized-server-data">(.+?)</script>',
    re.DOTALL,
)


def parse_app_url(url_or_id: str):
    """
    Accept either:
      - a full App Store URL: https://apps.apple.com/{cc}/app/{slug}/id{id}
      - a raw numeric app ID (slug must be provided separately via --slug)

    Returns (app_id: str, slug: str | None).
    """
    candidate = url_or_id.strip()
    if candidate.isdigit():
        return candidate, None

    id_match = re.search(r"/id(\d+)", candidate)
    if not id_match:
        raise ValueError(f"Could not extract app ID from: {url_or_id}")
    app_id = id_match.group(1)

    slug_match = re.search(r"/app/([^/?#]+)/id\d+", candidate)
    slug = slug_match.group(1) if slug_match else None

    if slug and slug == "_":
        slug = None

    return app_id, slug


def fetch_app_page(app_id: str, slug: str, country: str) -> str | None:
    """Fetch the localized App Store page HTML. Returns None on failure."""
    url = PAGE_URL.format(country=country, slug=slug, app_id=app_id)
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-US,en;q=0.7",
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as resp:
            raw = resp.read()
        return raw.decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        # 404 = app not available in this storefront; quiet skip
        if e.code in (403, 404):
            return None
        print(f"  ! HTTP {e.code} on {country}", file=sys.stderr)
        return None
    except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
        print(f"  ! {type(e).__name__} on {country}", file=sys.stderr)
        return None


def extract_reviews(html: str, country: str) -> list:
    """Parse the SPA server state and pull every {$kind: Review} block."""
    m = SPA_DATA_RE.search(html)
    if not m:
        return []
    try:
        state = json.loads(m.group(1))
    except json.JSONDecodeError:
        return []

    reviews = []

    def walk(obj):
        if isinstance(obj, dict):
            if obj.get("$kind") == "Review":
                reviews.append(obj)
                return  # don't descend into a Review
            for v in obj.values():
                walk(v)
        elif isinstance(obj, list):
            for v in obj:
                walk(v)

    walk(state)

    # Normalize to our CSV shape
    normalized = []
    for r in reviews:
        rid = r.get("id", "")
        if not rid:
            continue
        normalized.append({
            "review_id": rid,
            "rating": int(r.get("rating", 0) or 0),
            "title": r.get("title", "") or "",
            "content": r.get("contents", "") or "",
            "country": country,
            "date": r.get("date", "") or "",
            "author": r.get("reviewerName", "") or "",
        })
    return normalized


def fetch_all_reviews(app_id: str, slug: str, countries) -> list:
    """Fetch + dedupe reviews across all given countries."""
    seen_ids = set()
    all_reviews = []
    country_failures = 0

    for country in countries:
        html = fetch_app_page(app_id, slug, country)
        if not html:
            country_failures += 1
            continue
        reviews = extract_reviews(html, country)
        new_count = 0
        for r in reviews:
            if r["review_id"] not in seen_ids:
                seen_ids.add(r["review_id"])
                all_reviews.append(r)
                new_count += 1
        if new_count:
            print(f"  {country}: +{new_count} (page had {len(reviews)})", flush=True)
        time.sleep(POLITE_SLEEP_SECONDS)

    if country_failures:
        print(f"\n  (skipped {country_failures} countries — app not available or fetch failed)")

    return all_reviews


def write_csv(reviews, output_path: Path) -> None:
    if not reviews:
        print("No reviews to write.", file=sys.stderr)
        return
    fieldnames = ["review_id", "rating", "title", "content", "country", "date", "author"]
    with output_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        for r in reviews:
            writer.writerow(r)


def print_rating_breakdown(reviews) -> None:
    if not reviews:
        return
    counts = {}
    for r in reviews:
        counts[r["rating"]] = counts.get(r["rating"], 0) + 1
    total = len(reviews)
    print("\nRating distribution:")
    for rating in sorted(counts.keys(), reverse=True):
        c = counts[rating]
        pct = c / total * 100
        print(f"  {rating} star: {c:>5} ({pct:.1f}%)")


def print_country_breakdown(reviews, top_n: int = 10) -> None:
    if not reviews:
        return
    counts = {}
    for r in reviews:
        counts[r["country"]] = counts.get(r["country"], 0) + 1
    top = sorted(counts.items(), key=lambda x: -x[1])[:top_n]
    print(f"\nTop {len(top)} countries by review count:")
    for cc, c in top:
        print(f"  {cc}: {c}")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Fetch iOS App Store reviews by parsing the localized webpage.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    parser.add_argument("app", help="Full App Store URL (preferred) or numeric app ID")
    parser.add_argument("--slug", default=None, help="App slug, required if you pass only an ID")
    parser.add_argument(
        "--countries",
        default=",".join(DEFAULT_COUNTRIES),
        help=f"Comma-separated ISO country codes (default: {len(DEFAULT_COUNTRIES)} storefronts)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output CSV path (default: reviews_<app_id>.csv in current directory)",
    )
    args = parser.parse_args()

    try:
        app_id, url_slug = parse_app_url(args.app)
    except ValueError as e:
        print(f"Error: {e}", file=sys.stderr)
        return 1

    slug = args.slug or url_slug
    if not slug:
        print(
            "Error: this script needs the app slug. Pass a full App Store URL,\n"
            "or run with --slug <slug>. To find the slug, visit\n"
            f"  https://apps.apple.com/us/app/_/id{app_id}\n"
            "and the redirect will reveal the slug part of the URL.",
            file=sys.stderr,
        )
        return 1

    countries = [c.strip().lower() for c in args.countries.split(",") if c.strip()]
    output_path = Path(args.output) if args.output else Path(f"reviews_{app_id}.csv")

    print(f"App ID:    {app_id}")
    print(f"Slug:      {slug}")
    print(f"Countries: {len(countries)} ({', '.join(countries[:8])}{'...' if len(countries) > 8 else ''})")
    print(f"Output:    {output_path}")
    print("\nFetching...\n")

    reviews = fetch_all_reviews(app_id, slug, countries)

    write_csv(reviews, output_path)
    print(f"\nDone. {len(reviews)} unique reviews written to {output_path}")
    print_rating_breakdown(reviews)
    print_country_breakdown(reviews)

    return 0


if __name__ == "__main__":
    sys.exit(main())
