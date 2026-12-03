# Data

**Everything in this folder is synthetic. There are no real students in it**, and nothing built on it
is a finding about a real institution.

## Where it comes from, and the right to share it

The two files in `raw/` are mock PDP Analysis-Ready Files supplied by Achieving the Dream for the 2026
Higher Endeavor Datathon. They're synthetic, made in the shape of the National Student Clearinghouse's
Postsecondary Data Partnership (PDP) files, and released with this kit for anyone to use and
redistribute. The code is under the MIT License ([`../LICENSE`](../LICENSE)); this paragraph is the
data's licence statement.

One change from the files as supplied: in `raw/pdp_course_data.csv`, two course names began with a
real organization's name. We removed that prefix, leaving `BASKETBALL` and `CLASS`. No other value
differs, but the file's checksum won't match other copies of the datathon's mock data.

The dictionaries in `dictionaries/` are PDP's published field definitions, written as JSON
([`dictionaries/README.md`](dictionaries/README.md)).

## The files

Counts measured from the files and checked by `mise run data:check` against
[`manifest.json`](manifest.json), which also holds each file's checksum and column names.

| File | Rows | Columns | What it is |
| --- | ---: | ---: | --- |
| [pdp_cohort_data.csv](raw/pdp_cohort_data.csv) | 10,313 | 85 | One row per student and cohort: 10,311 students in four cohorts, 2021-22 to 2024-25. Dictionary: [cohort](dictionaries/arf_cohort_data_dictionary.md) |
| [pdp_course_data.csv](raw/pdp_course_data.csv) | 100,951 | 35 | One row per student per course per term. Dictionary: [course](dictionaries/arf_course_data_dictionary.md) |

The app shows these rows as **MockCollege**. Example Colleges A and B, also in the app, are generated
by the seed (`server_application/app/mock_data/`) in the same columns; they aren't in these files.

| Folder | What's in it |
| --- | --- |
| `raw/` | The two mock Analysis-Ready Files above |
| `dictionaries/` | PDP's definitions for the Cohort, Course and Financial Aid files: JSON, with Markdown and a CSV lookup made from it |
| `colleges/` | Where each college's own uploads land. Git-ignored apart from READMEs ([`colleges/README.md`](colleges/README.md)) |
| `upload_examples/` | Six small synthetic `tutoring_participation` files for Example College A that pass or fail Data Uploads' checks on purpose, named for the check each one exercises. The checks come from each dataset's rule ([`../docs/dataset-rules.md`](../docs/dataset-rules.md)) |

## Using your own PDP export

> [!CAUTION]
> **Never commit a real PDP export.** It holds student records protected by FERPA (the US student
> privacy law), even with hashed IDs, and a public fork or a pushed commit can't be taken back.

1. **Hash the student IDs first, on your own computer**, with
   [`normalized-data-model/tools/anonymize_ids.py`](../normalized-data-model/tools/anonymize_ids.py)
   (see "Real PDP files: anonymize the IDs first" in the
   [normalized data model's README](../normalized-data-model/README.md)).
2. **Replace `raw/pdp_cohort_data.csv` and `raw/pdp_course_data.csv`** with your hashed cohort and
   course files, under the same names. They need the same columns, in the same order, as the
   files they replace: `manifest.json` lists them.
3. **Tell git to leave them alone**, so `git add -A` can't pick them up:

   ```bash
   git update-index --skip-worktree data/raw/pdp_cohort_data.csv data/raw/pdp_course_data.csv
   ```

4. **Load them:** `mise run api:seed`. Your students show as MockCollege.

`mise run data:check` fails from then on, on purpose: it guards the shared mock files. Put the mock
files back (`git update-index --no-skip-worktree data/raw/*.csv && git checkout data/raw/`) to make it
pass again.
