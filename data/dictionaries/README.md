# PDP dictionaries

PDP's official definitions (Postsecondary Data Partnership, National Student Clearinghouse) for the
Cohort, Course and Financial Aid files.

## The JSON is the single source of truth

| File | What it is | Edit it? |
| --- | --- | --- |
| `pdp_cohort_dictionary.json`, `pdp_course_dictionary.json`, `pdp_financial_aid_dictionary.json` | **The source.** One entry per field: its name, definition, allowed values, the columns of our data it covers, and whether it identifies a student. | **Yes, only these** |
| `arf_*_data_dictionary.md` | The same definitions as a document to read. | No, they're made from the JSON |
| `column_lookup.csv` | One row per column of our data, for quick lookups. | No, it's made from the JSON |

Everything that uses the definitions reads the JSON, such as the Knowledge Library's **PDP Data
Definitions**. The Markdown and CSV are kept for people reading the repo and for the links that
point at them.

## After you edit the JSON

```bash
mise run data:dictionaries   # rewrites the Markdown and column_lookup.csv
mise run data:check          # confirms they match the JSON (fails if someone edited them by hand)
```

The Knowledge Library page reads the JSON on every load, so it needs nothing: reload the page.

## Keep in mind

- **Definitions are PDP's words.** Change one only to match a newer PDP dictionary, and say which
  version in the commit.
- A field with `"source"` isn't defined by PDP: `column_lookup` means its definition is our note,
  and `our_data` means the column exists only in our synthetic data (like `researchid`).
- Every column of the data files in `data/raw/` must belong to exactly one field.
  `mise run data:dictionaries` stops and names any column that doesn't.
