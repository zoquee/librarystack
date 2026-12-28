"""Step 2. List every problem, and suggest a fix only where the answer is certain."""
import argparse
import re
from datetime import date
from pathlib import Path

import pandas as pd

from records import MANUAL, OUT, RAW, load, terms, values

# ISO 639-2/B codes for the spellings seen so far. Anything else goes to a person.
LANGUAGES = {
    "en": "eng", "english": "eng", "english (usa)": "eng", "fr": "fre", "fra": "fre", "french": "fre", "de": "ger",
    "deu": "ger", "german": "ger", "pt": "por", "portuguese": "por", "es": "spa", "spanish": "spa", "it": "ita",
    "italian": "ita", "ru": "rus", "russian": "rus", "cy": "wel", "cym": "wel", "welsh": "wel", "ell": "gre",
    "greek": "gre", "co": "cos", "corsican": "cos", "ak": "aka", "akan": "aka", "hi": "hin", "hindi": "hin",
    "kn": "kan", "kannada": "kan", "ta": "tam", "tamil": "tam", "sa": "san", "sanskrit": "san",
}
TITLE = re.compile(r"\b(?:dr|prof|professor)\b\.?\s+", re.I)


def check_date(text):
    """Return (problem, fix), or None when the date is a valid YYYY, YYYY-MM or YYYY-MM-DD."""
    midnight = re.fullmatch(r"(\d{4}-\d{2}-\d{2})T00:00:00Z?", text)
    plain = midnight.group(1) if midnight else text
    slashes = re.fullmatch(r"(\d{4})/(\d{2})/(\d{2})", plain)
    if slashes:
        plain = "-".join(slashes.groups())
    if re.fullmatch(r"\d{4}(-\d{2}){0,2}", plain):
        try:
            date.fromisoformat((plain + "-01-01")[:10])
        except ValueError:
            return "Date does not exist", MANUAL
        if slashes:
            return "Slashes in date", plain
        return ("Time stored with date", plain) if midnight else None
    # 03/04/2021 could be March or April, so nobody should guess.
    return "Date is not YYYY-MM-DD", MANUAL


def check_record(record, required, id_field):
    found, record_id = [], record.get(id_field, "")

    def add(field, problem, severity, fix=MANUAL):
        found.append({"record_id": record_id, "field": field, "problem": problem, "severity": severity,
                      "current_value": record.get(field, ""), "fix_suggestion": fix})

    for field in required:
        if not values(record.get(field, "")):
            add(field, "Missing required field", "CRITICAL")

    if values(record.get("date", "")):
        result = check_date(record["date"].strip())
        if result:
            add("date", result[0], "HIGH" if result[1] == MANUAL else "LOW", result[1])

    spoken = values(record.get("language", ""))
    if spoken:
        codes = [LANGUAGES.get(v.lower(), v.lower() if re.fullmatch(r"[a-zA-Z]{3}", v) else None) for v in spoken]
        if None in codes:
            add("language", "Unknown language", "MEDIUM")
        elif list(dict.fromkeys(codes)) != spoken:
            add("language", "Non-standard language code", "MEDIUM", "; ".join(dict.fromkeys(codes)))

    for name in values(record.get("creator", "")):
        if TITLE.search(name):
            add("creator", "Title in name (Dr., Prof.)", "MEDIUM")
        # NASA and Nasa are not the same, so case is only reported.
        if name.islower() or (name.isupper() and " " in name):
            add("creator", "Unusual capitals", "LOW")

    subjects = [t.casefold() for t in terms(record.get("subject", ""))]
    if len(subjects) != len(set(subjects)):
        add("subject", "Repeated subject", "LOW")
    return found


def validate(table, required, id_field):
    missing = [f for f in [id_field, *required] if f not in table.columns]
    if missing:
        raise SystemExit(f"These columns are not in the file: {', '.join(missing)}")
    problems = [p for record in table.to_dict("records") for p in check_record(record, required, id_field)]
    copies = table[table[id_field].duplicated(keep=False) & (table[id_field] != "")][id_field].unique()
    problems += [{"record_id": i, "field": id_field, "problem": "Repeated identifier", "severity": "CRITICAL",
                  "current_value": i, "fix_suggestion": MANUAL} for i in copies]
    return pd.DataFrame(problems, columns=["record_id", "field", "problem", "severity", "current_value", "fix_suggestion"])


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--input", type=Path, default=RAW)
    args.add_argument("--required", default="identifier,title,creator,date", help="column names, separated by commas")
    args.add_argument("--id", default="identifier", help="the column that identifies a record")
    options = args.parse_args()
    data = load(options.input)
    report = validate(data, [f.strip() for f in options.required.split(",")], options.id)
    OUT.mkdir(exist_ok=True)
    report.to_csv(OUT / "audit_report.csv", index=False, encoding="utf-8")
    print(f"{len(data)} records, {len(report)} problems, {(report.fix_suggestion != MANUAL).sum()} with a safe fix\n")
    if len(report):
        print(report.groupby(["field", "problem"]).size().to_string())
