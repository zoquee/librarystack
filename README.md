# LibraryStack: Metadata QA & Authority Reconciliation Tool

Finds gaps and inconsistencies in collection records, fixes the ones that only need a new format and leaves the rest for a person. It also looks up creators and subjects in the Library of Congress name and subject files.

## Run it

```bash
pip install -r requirements.txt

python validate.py      # list the problems
python reconcile.py     # look up creators and subjects (a minute or two, needs internet)
python sync.py          # preview the safe fixes
python sync.py --apply  # save a corrected copy and a change log
```

The repository includes 500 Internet Archive records. `python extract.py` downloads a new set and replaces them.

## Use it on a museum's object list

Export the list as CSV and name the columns that every object must have:

```bash
python validate.py --input objects.csv --id object_number --required object_number,object_name,location
python sync.py --input objects.csv --id object_number
```

The date, language, creator and subject checks run if the file has columns called `date`, `language`, `creator` and `subject`.

## What it fixes, and what it does not

| Found | What happens |
|---|---|
| `English`, `en` | Changed to `eng` (ISO 639-2) |
| `2023-06-27T00:00:00Z` | Changed to `2023-06-27` |
| A blank creator or date | Listed for a person, never filled in |
| `03/04/2021` | Listed for a person, since it could be March or April |
| `JANE SMITH`, or `Dr.` in a name | Listed for a person |

A fix is skipped if the value has changed since the check. The source file never changes.

## Results on the 500 records

- 396 records have no creator and 415 have no date.
- 180 safe fixes: 96 language codes and 84 dates.
- 96 creator names checked: 17 match one Library of Congress heading, 6 match several, 18 only found similar names and 55 found nothing.
- The 100 most used subject terms checked: 10 match one heading, 4 match several, 33 only found similar terms and 53 found nothing.

Looked up on 28 December 2026. A match means that a heading's main or alternate name has the same words, ignoring dates and word order. Each search reads up to 20 results, so a match further down is missed. It does not prove that it is the same person, so someone should confirm it before using the link. Many of these records are user uploads with file names or nicknames in the creator field, which explains many of the misses.

## Tests

```bash
python -m unittest
```
