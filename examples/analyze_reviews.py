#!/usr/bin/env python3
"""
Small example showing how to load a CSV produced by fetch_app_reviews.py and
extract pattern-level insights.

Usage:
  python3 examples/analyze_reviews.py reviews_<app_id>.csv

Prints:
  - Sample size + date range
  - Rating distribution
  - Top countries
  - Bad-review pattern detection (regex-based)

Pattern detection is illustrative — extend PATTERNS with your own regexes
for whatever you're researching.
"""

import argparse
import csv
import re
import sys
from collections import Counter
from pathlib import Path


# Edit these to research your own question. Each pattern is a tuple of
# (label, list of regex alternatives — review matches if ANY hit).
PATTERNS = [
    ("Reminders don't fire",         [r"\b(remind(er)?s?|notification)s?\b.*(don'?t|never|not).*(work|fire|come|appear)", r"no notification", r"missed.*charge"]),
    ("Paywall complaints",           [r"\bpaywall\b", r"\bpaid (for|the).*(still|but).*(can'?t|doesn'?t)", r"\bsubscription\b.*\b(scam|ripoff|greedy)\b", r"premium.*useless"]),
    ("Sync / data loss",             [r"\b(sync|syncing)\b.*(fail|broke|doesn'?t|not work)", r"\b(lost|losing|disappeared|gone)\b.*(data|subscription|info|entr)", r"icloud.*(broken|not work)"]),
    ("Crashes / bugs",               [r"\bcrash(es|ed|ing)?\b", r"\bbug(s|gy)?\b", r"freez(es|ing)", r"app closes"]),
    ("Manual entry pain",            [r"\bmanual\b.*(entry|add|input|type)", r"have to type", r"type (every|each|all)"]),
    ("Auto-detect unreliable",       [r"detects (wrong|different|incorrect)", r"detection.*(wrong|incorrect|fails)", r"finds.*(wrong|nothing|none)"]),
    ("Bank-link breaks",             [r"\b(bank|plaid)\b.*(not (work|sync)|broke|fail)", r"can'?t (connect|link).*(bank|account)", r"reconnect.*(daily|every)"]),
]


def load_csv(path: Path):
    with path.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def rating_distribution(reviews):
    c = Counter(int(r["rating"]) for r in reviews if r.get("rating", "").isdigit())
    total = sum(c.values())
    print(f"\nRating distribution ({total} reviews):")
    for stars in sorted(c.keys(), reverse=True):
        n = c[stars]
        pct = n / total * 100 if total else 0
        bar = "#" * int(pct // 2)
        print(f"  {stars} star  {n:>5} ({pct:5.1f}%)  {bar}")


def country_breakdown(reviews, top=10):
    c = Counter(r["country"] for r in reviews if r.get("country"))
    print(f"\nTop {min(top, len(c))} countries:")
    for country, n in c.most_common(top):
        print(f"  {country}  {n}")


def date_range(reviews):
    dates = sorted(r["date"] for r in reviews if r.get("date"))
    if not dates:
        return
    print(f"\nDate range: {dates[0][:10]} -> {dates[-1][:10]}")


def find_patterns(reviews, ratings_filter=(1, 2)):
    """Find pattern matches in reviews. Defaults to 1-2 star reviews only."""
    bad = [r for r in reviews if r.get("rating", "").isdigit() and int(r["rating"]) in ratings_filter]
    if not bad:
        return
    n_bad = len(bad)
    print(f"\nPattern detection across {n_bad} reviews rated {sorted(ratings_filter)} stars:")
    rows = []
    for label, alternatives in PATTERNS:
        regexes = [re.compile(p, re.IGNORECASE) for p in alternatives]
        hits = 0
        examples = []
        for r in bad:
            text = (r.get("title", "") + " " + r.get("content", "")).lower()
            if any(rx.search(text) for rx in regexes):
                hits += 1
                if len(examples) < 1:
                    snippet = r.get("content", "").replace("\n", " ").strip()
                    examples.append(f"  [{r.get('rating')}* {r.get('country', '')}] \"{snippet[:160]}{'...' if len(snippet) > 160 else ''}\"")
        rows.append((hits, label, examples))

    rows.sort(reverse=True)
    print(f"  {'pattern':<32} {'count':>6} {'% of bad reviews':>16}")
    print(f"  {'-' * 32} {'-' * 6} {'-' * 16}")
    for hits, label, _ in rows:
        pct = hits / n_bad * 100
        print(f"  {label:<32} {hits:>6} {pct:>15.1f}%")

    print("\nSample matches (one per pattern, if any):")
    for hits, label, examples in rows:
        if hits and examples:
            print(f"\n  {label}:")
            for ex in examples:
                print(ex)


def main():
    parser = argparse.ArgumentParser(description="Summarize a reviews CSV produced by fetch_app_reviews.py")
    parser.add_argument("csv_path", help="Path to reviews CSV")
    args = parser.parse_args()

    path = Path(args.csv_path)
    if not path.exists():
        print(f"Error: {path} not found", file=sys.stderr)
        return 1

    reviews = load_csv(path)
    if not reviews:
        print("CSV is empty.", file=sys.stderr)
        return 1

    print(f"Loaded {len(reviews)} reviews from {path.name}")
    rating_distribution(reviews)
    country_breakdown(reviews)
    date_range(reviews)
    find_patterns(reviews)
    return 0


if __name__ == "__main__":
    sys.exit(main())
