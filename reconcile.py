"""Step 3. Look up creators and subjects in the Library of Congress name and subject files.

EXACT      one heading has the same words
AMBIGUOUS  several headings have the same words, so a person must choose
SIMILAR    the search found headings, but none has the same words
NO_MATCH   the search found nothing
ERROR      the lookup failed, which is not the same as no match
"""
import argparse
import re
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import pandas as pd
import requests

from records import OUT, RAW, key, load, terms, values

FILES = {"creators": "names", "subjects": "subjects"}


def judge(text, hits):
    """Compare what we asked for with what came back. Never trust the first hit just for being first."""
    wanted, same = key(text), {}
    for hit in hits:
        shown = re.sub(r"\s*\(USE .*", "", hit.get("suggestLabel") or "")
        if wanted and wanted in (key(hit.get("aLabel") or ""), key(shown)):
            same[hit.get("uri", "")] = hit.get("aLabel") or shown
    if len(same) == 1:
        uri, label = next(iter(same.items()))
        return {"status": "EXACT", "heading": label, "uri": uri}
    if same:
        return {"status": "AMBIGUOUS", "heading": " | ".join(same.values()), "uri": " | ".join(same)}
    if hits:
        return {"status": "SIMILAR", "heading": hits[0].get("aLabel") or hits[0].get("suggestLabel", ""), "uri": ""}
    return {"status": "NO_MATCH", "heading": "", "uri": ""}


def look_up(text, file):
    url, hits = f"https://id.loc.gov/authorities/{file}/suggest2", []
    try:
        for kind in ("leftanchored", "keyword"):  # keyword also finds "Darwin, Charles" from "Charles Darwin"
            response = requests.get(url, params={"q": text, "count": 20, "searchtype": kind}, timeout=20)
            response.raise_for_status()
            hits += response.json().get("hits") or []
            result = judge(text, hits)
            if result["status"] in ("EXACT", "AMBIGUOUS"):
                break
        return {"original": text, **result}
    except (requests.RequestException, ValueError):
        return {"original": text, "status": "ERROR", "heading": "", "uri": ""}


def collect(table, kind):
    split, column = (values, "creator") if kind == "creators" else (terms, "subject")
    return Counter(t for cell in table[column] for t in split(cell) if len(key(t)) > 2)


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    args.add_argument("--limit", type=int, default=100, help="how many of each to check, most used first")
    limit = args.parse_args().limit
    data = load(RAW)
    OUT.mkdir(exist_ok=True)
    for kind, file in FILES.items():
        found = collect(data, kind)
        chosen = sorted(found, key=lambda t: (-found[t], t))[:limit]
        with ThreadPoolExecutor(3) as pool:  # a gentle pace for a public service
            rows = list(pool.map(lambda t: look_up(t, file), chosen))
        report = pd.DataFrame(rows)
        report.insert(1, "records", [found[t] for t in chosen])
        report.to_csv(OUT / f"reconciled_{kind}.csv", index=False, encoding="utf-8")
        print(f"{kind}: checked {len(rows)} of {len(found)}. {report.status.value_counts().to_dict()}")
