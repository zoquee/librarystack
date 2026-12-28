"""Step 1. Save records from the Internet Archive as CSV."""
import argparse

import pandas as pd
import requests

from records import RAW

FIELDS = ["identifier", "title", "creator", "date", "subject", "language", "collection"]


def extract(query, rows, path):
    response = requests.get(
        "https://archive.org/advancedsearch.php",
        params={"q": query, "fl[]": FIELDS, "rows": rows, "output": "json"},
        timeout=60,
    )
    response.raise_for_status()
    table = pd.DataFrame(response.json()["response"]["docs"]).reindex(columns=FIELDS)
    path.parent.mkdir(exist_ok=True)
    table.to_csv(path, index=False, encoding="utf-8")
    print(f"Saved {len(table)} records to {path}")


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--query", default="collection:opensource AND mediatype:texts")
    args.add_argument("--rows", type=int, default=500)
    options = args.parse_args()
    extract(options.query, options.rows, RAW)
