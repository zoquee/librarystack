import unittest

import pandas as pd

from records import MANUAL, RAW, key, load, terms, values
from reconcile import judge
from sync import apply_fixes
from validate import check_date, validate

REQUIRED = ["identifier", "title", "creator", "date"]


def table(**changes):
    row = {"identifier": "a1", "title": "Map", "creator": "Asha Rao", "date": "1901", "subject": "", "language": "eng"}
    return pd.DataFrame([{**row, **changes}])


class ReadTest(unittest.TestCase):
    def test_lists_saved_as_text(self):
        self.assertEqual(values("['maps', 'India']"), ["maps", "India"])
        self.assertEqual(terms("['BIBLES', '2024']"), ["BIBLES", "2024"])
        self.assertEqual(terms("Art, Modern; Maps"), ["Art, Modern", "Maps"])
        self.assertEqual(values("[untitled"), ["[untitled"])

    def test_names_compare_without_order_or_dates(self):
        self.assertEqual(key("Darwin, Charles, 1809-1882"), key("Charles Darwin"))
        self.assertNotEqual(key("Charles Darwin"), key("Charles Galton Darwin"))


class ValidateTest(unittest.TestCase):
    def test_dates(self):
        for good in ("1901", "1901-05", "1901-05-20"):
            self.assertIsNone(check_date(good))
        self.assertEqual(check_date("2023-06-27T00:00:00Z")[1], "2023-06-27")
        self.assertEqual(check_date("2023/06/27")[1], "2023-06-27")
        for unsure in ("03/04/2021", "2021-02-30", "2021-00-10", "c. 1900"):
            self.assertEqual(check_date(unsure)[1], MANUAL)

    def test_blank_is_never_filled(self):
        report = validate(table(creator="", date=" "), REQUIRED, "identifier")
        self.assertEqual(set(report.fix_suggestion), {MANUAL})
        self.assertEqual(len(report), 2)

    def test_language(self):
        fix = lambda v: validate(table(language=v), REQUIRED, "identifier").fix_suggestion.tolist()
        self.assertEqual(fix("English"), ["eng"])
        self.assertEqual(fix("['English', 'English (USA)']"), ["eng"])
        self.assertEqual(fix("eng"), [])
        self.assertEqual(fix("english-handwritten"), [MANUAL])

    def test_museum_columns(self):
        objects = pd.DataFrame([{"object_number": "1998.12.1", "object_name": "Lamp", "location": ""}])
        report = validate(objects, ["object_number", "object_name", "location"], "object_number")
        self.assertEqual(report[["record_id", "field"]].values.tolist(), [["1998.12.1", "location"]])
        with self.assertRaises(SystemExit):
            validate(objects, ["maker"], "object_number")


class ReconcileTest(unittest.TestCase):
    def hit(self, label, uri="u1"):
        return {"aLabel": label, "suggestLabel": label, "uri": uri}

    def test_first_hit_is_not_trusted(self):
        self.assertEqual(judge("Asha Rao", [self.hit("Rao, Asha Devi")])["status"], "SIMILAR")
        self.assertEqual(judge("Asha Rao", [self.hit("Rao, Asha Devi"), self.hit("Rao, Asha", "u2")])["uri"], "u2")

    def test_same_name_twice_needs_a_person(self):
        self.assertEqual(judge("Asha Rao", [self.hit("Rao, Asha, 1950-"), self.hit("Rao, Asha", "u2")])["status"], "AMBIGUOUS")

    def test_nothing_found(self):
        self.assertEqual(judge("zzz", [])["status"], "NO_MATCH")


class SyncTest(unittest.TestCase):
    def test_apply_and_leave_source_alone(self):
        source = table(language="English", date="1901-01-01T00:00:00Z")
        report = validate(source, REQUIRED, "identifier")
        fixed, log = apply_fixes(source, report)
        self.assertEqual(fixed.loc[0, ["language", "date"]].tolist(), ["eng", "1901-01-01"])
        self.assertEqual(source.loc[0, "language"], "English")
        self.assertEqual({c["status"] for c in log}, {"CHANGED"})
        self.assertEqual(len(validate(fixed, REQUIRED, "identifier")), 0)

    def test_stale_report_is_skipped(self):
        report = validate(table(language="English"), REQUIRED, "identifier")
        fixed, log = apply_fixes(table(language="Hindi"), report)
        self.assertEqual(fixed.loc[0, "language"], "Hindi")
        self.assertIn("SKIPPED", log[0]["status"])

    def test_saved_data_only_safe_fields_change(self):
        source = load(RAW)
        fixed, _ = apply_fixes(source, validate(source, REQUIRED, "identifier"))
        for field in ("identifier", "title", "creator", "subject", "collection"):
            self.assertTrue(source[field].equals(fixed[field]))
        self.assertTrue(((source == "") == (fixed == "")).all().all())


if __name__ == "__main__":
    unittest.main()
