# app-store-review-scraper

Fetch iOS App Store reviews via the live page JSON. No bearer tokens, no headless browser, no third-party libraries.

Drop in any App Store URL, get a CSV across 50+ countries, deduplicated by review ID.

```bash
python3 fetch_app_reviews.py "https://apps.apple.com/us/app/bobby-track-subscriptions/id1059152023"
```

```
App ID:    1059152023
Slug:      bobby-track-subscriptions
Countries: 54
Output:    reviews_1059152023.csv

Fetching...
  us: +8 (page had 24)
  gb: +8 (page had 24)
  ca: +8 (page had 24)
  ...

Done. 325 unique reviews written to reviews_1059152023.csv

Rating distribution:
  5 star:   136 (41.8%)
  4 star:    61 (18.8%)
  3 star:    35 (10.8%)
  2 star:    27 (8.3%)
  1 star:    66 (20.3%)
```

## Why this exists

In May 2026 I tried to mine competitor reviews for a market-research project and discovered:

1. **Apple's RSS reviews feed (`itunes.apple.com/.../rss/customerreviews/`)** silently returns zero entries — even for WhatsApp. It used to be the standard free path for getting app reviews; it's gone.
2. **Apple's internal `amp-api.apps.apple.com`** returns `401 Unauthorized` without a JWT bearer token. The token is generated client-side by the App Store's JavaScript bundle and is no longer extractable from page HTML.
3. **The community Node library `app-store-scraper`** (v0.18.0, by [facundoolano](https://github.com/facundoolano/app-store-scraper)) depends on those endpoints and also returns zero reviews now.

What still works: the localized App Store webpage itself server-side renders 24 "most helpful" reviews into a `<script type="application/json" id="serialized-server-data">` block. Fetch the page per country, parse the JSON, dedupe by review ID across countries.

Typical yield: **~100-350 unique reviews per app** depending on its global reach. Less than the pre-deprecation RSS feed (which could return 500/country), but enough for pattern mining — and importantly, it still works.

## Install

Nothing to install. Python 3 standard library only.

Tested on Python 3.10+, macOS, Linux.

```bash
git clone https://github.com/aivars/app-store-review-scraper.git
cd app-store-review-scraper
python3 fetch_app_reviews.py "<App Store URL>"
```

## Usage

### Basic — drop in a URL

```bash
python3 fetch_app_reviews.py "https://apps.apple.com/us/app/bobby-track-subscriptions/id1059152023"
```

Output: `reviews_1059152023.csv` in the current directory.

### With a numeric ID + slug

If you have only the numeric app ID, find the slug once by visiting `https://apps.apple.com/us/app/_/id<ID>` and noting the redirect target. Then:

```bash
python3 fetch_app_reviews.py 1059152023 --slug bobby-track-subscriptions
```

### Limit to specific countries

```bash
python3 fetch_app_reviews.py "<URL>" --countries us,gb,de,fr
```

### Custom output path

```bash
python3 fetch_app_reviews.py "<URL>" --output ~/Desktop/my_reviews.csv
```

### All options

```bash
python3 fetch_app_reviews.py --help
```

## Output

CSV with these columns:

| Column | Description |
|---|---|
| `review_id` | Apple's unique review ID (for deduplication) |
| `rating` | Integer 1-5 |
| `title` | Review title |
| `content` | Review body |
| `country` | ISO country code where the review was scraped from |
| `date` | ISO 8601 timestamp |
| `author` | Reviewer's display name |

## Examples

See [`examples/`](./examples/) for a small `analyze_reviews.py` that loads a CSV and prints rating distribution, country breakdown, and demonstrates pattern matching across review content.

## Limitations

- **~24 reviews per country per app.** This is what Apple SSR's into the page. Aggregating across countries dedupes to the actual unique set.
- **"Most helpful" only, not "all reviews."** Apple's filter algorithm picks what to show. You don't get every review ever written; you get the ones Apple surfaces.
- **No incremental sync.** Each run starts fresh. If you need delta updates, run periodically and diff the CSV outputs by `review_id`.
- **Apple can change the page structure at any time.** If they do, the regex in `extract_reviews()` may need an update. The current selector is `<script type="application/json" id="serialized-server-data">` — if that's gone, this tool stops working until patched.
- **Slug required.** Apple's `/app/_/idXXX` shortcut returns empty for localized requests. Pass either the full URL with slug, or supply `--slug` separately.
- **Polite rate limit.** Built-in 200ms sleep between requests. Apple is fine with this volume; please don't tune it down.

## How it works (brief)

```
For each country in the list:
    Fetch https://apps.apple.com/{country}/app/{slug}/id{app_id}
    Extract the <script id="serialized-server-data"> JSON blob
    Walk the JSON for objects with {"$kind": "Review"}
    Add to dedupe set by review_id
Write deduplicated reviews to CSV
```

Hat tip to whoever at Apple decided to keep the SSR'd reviews in a single named `<script>` tag instead of obfuscating it. The whole tool is maybe 200 lines of standard-library Python.

## Contributing

Issues and PRs welcome. Two things especially useful:

1. **Country list updates.** The `DEFAULT_COUNTRIES` constant has ~50 storefronts. If you find an app that lives in a country I missed, open a PR adding it.
2. **Parser robustness.** If you find an app where the SPA structure differs and `extract_reviews()` returns zero despite a populated `<script>` block, file an issue with the app's URL and the script's output. I'll patch.

## Related

The original use case was competitive review mining for a new iOS app I'm building. If you're doing the same kind of indie / solo / cohort research, the [`examples/analyze_reviews.py`](./examples/analyze_reviews.py) is roughly the pattern I used to surface "22% of users say reminders fail" across 1,740 Bobby reviews.

## License

MIT. See [LICENSE](./LICENSE).

## Built by

Aivars Meijers — [@aivars on GitHub](https://github.com/aivars). Indie iOS dev, 22 apps shipped, currently in a 60-day Dev Battle racing two friends to first revenue with a new product.
