"""Shared helpers for reading collection records."""
import ast
import re
import unicodedata
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).parent
RAW, OUT = ROOT / "data" / "raw_collections.csv", ROOT / "outputs"
MANUAL = "[Needs manual review]"


def load(path=RAW):
    """Read everything as text, so 0012 stays 0012 and a blank stays blank."""
    return pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")


def values(cell):
    """One cell can hold a value, or a saved list such as "['maps', 'India']"."""
    text = str(cell).strip()
    if text.startswith("[") and text.endswith("]"):
        try:
            found = ast.literal_eval(text)
            if isinstance(found, list):
                return [str(v).strip() for v in found if str(v).strip()]
        except (ValueError, SyntaxError):
            pass
    return [text] if text else []


def terms(cell):
    """Subject terms. Semicolons separate them; commas do only when there are no semicolons."""
    found = []
    for value in values(cell):
        found += re.split(r";" if ";" in value else r",", value)
    return [t.strip() for t in found if t.strip()]


def key(text):
    """Compare names without case, accents, punctuation, life dates or word order."""
    text = unicodedata.normalize("NFKD", str(text)).casefold()
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"\b\d{4}\b\??", " ", text)
    return " ".join(sorted(re.findall(r"[^\W_]+", text)))
