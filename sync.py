"""Step 4. Preview the safe fixes, or write a corrected copy with --apply. The source file never changes."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from records import MANUAL, OUT, RAW, load


def apply_fixes(table, report, id_field="identifier"):
    """Return a corrected copy and a log. Skip a fix if the value is no longer the one that was checked."""
    fixed, log = table.copy(), []
    for fix in report[report.fix_suggestion != MANUAL].to_dict("records"):
        rows = fixed.index[fixed[id_field] == fix["record_id"]]
        entry = {"record_id": fix["record_id"], "field": fix["field"], "old_value": fix["current_value"], "new_value": fix["fix_suggestion"]}
        if len(rows) != 1:
            entry["status"] = "SKIPPED: identifier is not unique"
        elif fixed.at[rows[0], fix["field"]] != fix["current_value"]:
            entry["status"] = "SKIPPED: value has changed since the check"
        else:
            fixed.at[rows[0], fix["field"]] = fix["fix_suggestion"]
            entry["status"] = "CHANGED"
        log.append(entry)
    return fixed, log


if __name__ == "__main__":
    args = argparse.ArgumentParser(description=__doc__)
    args.add_argument("--input", type=Path, default=RAW)
    args.add_argument("--id", default="identifier")
    args.add_argument("--apply", action="store_true", help="write the corrected copy and change log")
    options = args.parse_args()
    corrected, changes = apply_fixes(load(options.input), load(OUT / "audit_report.csv"), options.id)
    done = [c for c in changes if c["status"] == "CHANGED"]
    for change in done[:10]:
        print(f"{change['record_id']}  {change['field']}: {change['old_value']} -> {change['new_value']}")
    print(f"\n{len(done)} changes, {len(changes) - len(done)} skipped.")
    if options.apply:
        corrected.to_csv(OUT / "cleaned_collections.csv", index=False, encoding="utf-8")
        record = {"applied_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "changes": changes}
        (OUT / "update_log.json").write_text(json.dumps(record, indent=1, ensure_ascii=False), encoding="utf-8")
        print("Saved outputs/cleaned_collections.csv and outputs/update_log.json")
    else:
        print("This was a preview. Add --apply to save a corrected copy.")
