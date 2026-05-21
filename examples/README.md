# Examples

## `analyze_reviews.py`

A small companion script that loads a CSV produced by `fetch_app_reviews.py` and prints a summary.

### Usage

```bash
# From the repo root, after running the scraper:
python3 fetch_app_reviews.py "https://apps.apple.com/us/app/bobby-track-subscriptions/id1059152023"

# Then analyze the output:
python3 examples/analyze_reviews.py reviews_1059152023.csv
```

### What it shows

- **Rating distribution** with a simple horizontal bar chart in ASCII
- **Top countries** by review count (a proxy for global reach)
- **Date range** of reviews in the sample
- **Pattern detection** — counts how many 1-2 star reviews match each of seven built-in regex patterns (reminders fail, paywall complaints, sync / data loss, crashes / bugs, manual entry pain, auto-detect unreliable, bank-link breaks)

### Extending the patterns

Edit `PATTERNS` at the top of `analyze_reviews.py`. Each entry is a tuple of `(label, [list of regex alternatives])` — a review matches the pattern if ANY of the alternatives matches anywhere in `title + content`.

The patterns shipped are tuned for personal-finance / subscription / budgeting apps. For different categories you'll want to swap them out — for example, fitness app patterns would probably include "tracking inaccurate", "watch sync broken", "GPS drift", etc.

### Why bother

If you mine 4-5 competitors and the same patterns rank top-3 across all of them, you've found a category-wide failure mode. Reviews tell you what to NOT do; the gaps tell you what to build.
