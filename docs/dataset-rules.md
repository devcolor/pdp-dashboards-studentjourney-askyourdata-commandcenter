# Supporting datasets and dataset rules

A college's own data (tutoring, attendance, surveys, wellness visits and so on) comes into the kit
through **Analyst Workspace › Data Uploads**. Each kind of file is a *dataset*. A dataset is defined by
one YAML file, its **dataset rule**. That file sets the columns, which ones are required, what a valid
value is, and what makes a row unique. Every upload is checked against it before anything loads.

The kit ships with 11 example datasets. Their rules are good models to copy:

| Dataset | Who can upload it | Rule |
| --- | --- | --- |
| `tutoring_participation` | Any college | [source.yaml](../normalized-data-model/sources/tutoring_participation/source.yaml) |
| `example_a_class_attendance`, `example_a_needs_assessment`, `example_a_orientation_survey`, `example_a_sense_of_belonging`, `example_a_wellness_center_visit` | Example College A | [`normalized-data-model/sources/example_a_*/`](../normalized-data-model/sources/) |
| `example_b_alumni_survey`, `example_b_belonging_survey`, `example_b_event_attendance`, `example_b_grad_survey`, `example_b_mindset_survey` | Example College B | [`normalized-data-model/sources/example_b_*/`](../normalized-data-model/sources/) |

## Where the rules live

- **`normalized-data-model/sources/<dataset>/source.yaml`** is the original, and the one you edit.
  The folder name, the `dataset:` value and the database table all use the same name.
- **`server_application/app/dataset_rules/<dataset>/source.yaml`** is a copy, for an API deployed
  from `server_application/` alone. `mise run api:sync-dataset-rules` rewrites it from the
  originals. A test fails while the two differ. When the originals are present, the API reads them.

The API reads the rules once, when it starts. Restart it after you change one.

## Who can upload a dataset

This is decided by the name alone:

- A name that starts with a college's code and an underscore (`example_a_`, `example_b_`, `mock_`)
  belongs to that college. Data Uploads offers it only to that college and refuses it from any other.
- Any other name (`tutoring_participation`) is shared, and every college can upload it.

The colleges themselves are defined in code, not in configuration:
`server_application/app/mock_data/ar_cohort_file.py` (`ORGANIZATION_PROFILES`) and
`cohort_records.py` (`INSTITUTION_IDS`). Uploading for a college that isn't there means changing
those files.

## Writing a rule

The upload checks read these keys:

| Key | What it does |
| --- | --- |
| `dataset` | The dataset's name. Must match its folder and its table |
| `description` | Shown on Data Uploads and, for the dataset's view, in SQL Playground and Data Table Explorer |
| `grain` | What one row is, in words ("One row per visit"). Used in the message about repeated rows |
| `unique_key` | The columns that make a row unique. A file that repeats a key fails |
| `columns` | One entry per column, keyed as in the next table. A rule without `columns` isn't offered for upload |

Each entry under `columns` can have these keys:

| Key | Check |
| --- | --- |
| `name` | The header, spelled exactly (case matters). The table stores it in lower case. `Student_GUID` is stored as `student_id` |
| `description` | Shown on the upload page and in error messages |
| `required: true` | The column must be in the file, and no row may leave it blank |
| `type` | `text` (the default), `integer`, `decimal`, `date` (`YYYY-MM-DD`) or `datetime` (`YYYY-MM-DDTHH:MM`, local time). It must be a real date: `2025-02-30` fails |
| `minimum`, `maximum` | Bounds for a number |
| `pattern`, `pattern_description` | A regular expression the whole value must match, and the same rule in words for messages |
| `allowed_values` | The value must be one of these, exactly |
| `separator` | Used with `allowed_values`: a cell may hold several options, split by this character. Each option is checked, and the cell is stored as sent |

Every dataset needs a required `Student_GUID` column with the pattern `^[0-9A-Fa-f]{32}$`. That's
the anonymized student ID, the same one as in the college's PDP files, and uploaded rows join to
PDP through it. For the dataset's analyst view to find each row's cohort, the dataset also needs an
`academic_year` column (like `2024-25`) or a `graduation_year` column.

The other keys in the examples (`owner`, `trust_label`, `sensitivity`, `key_mapping`,
`as_of_date`, `file`, `decisions`, `assumptions`, `open_questions`, `known_quality_notes`) are
documentation for the people who maintain the dataset. The app doesn't read them. The test suite
does require `decisions`, `assumptions` and `open_questions` on every single-college dataset.

## What happens to an upload

The person uploading needs the upload permission (an Analyst or SuperAdmin role) and picks a
college, a dataset and a CSV of up to 10 MB. If the file still holds real student IDs, the form can
anonymize them in the browser with the college's key, before the file is sent. That's the same keyed
hash as [`normalized-data-model/tools/anonymize_ids.py`](../normalized-data-model/tools/anonymize_ids.py).

The server then checks the file
([`app/services/uploads/checks.py`](../server_application/app/services/uploads/checks.py)):

- **Errors** (the file is refused): not UTF-8, no header or no rows, a duplicate or missing
  required column, a row with more cells than the header, a blank required value, a value that
  breaks its column's type, bounds, pattern or allowed values, a repeated `unique_key`, or fewer
  than 50% of the student IDs belonging to the college's PDP students.
- **Warnings** (the file still loads): a column the rule doesn't list (it's left out), between 50%
  and 95% of the student IDs matched, or no PDP data loaded to match against.

**If it passes**, one transaction replaces that college's rows in the dataset's table, writes an
entry to the upload log (`data_uploads`) and refreshes the dashboards' records. The file is then
kept as `data/colleges/<college>/internal/<dataset>/<dataset>.csv`, replacing the college's
previous one.

**If it fails**, nothing loads. The file and a `.report.json` that explains each problem and how to
fix it go to `data/colleges/<college>/rejected/`. When the student IDs aren't anonymized, only the
report is kept, because the file may hold real IDs. Either way the upload log records the attempt.
`data/colleges/` is git-ignored ([`data/colleges/README.md`](../data/colleges/README.md)).

[`data/upload_examples/`](../data/upload_examples/) has six `tutoring_participation` files for
Example College A, and each one passes or fails a particular check.

## Adding a dataset

A rule is configuration, but the dataset's table is a model and a migration:

1. Write `normalized-data-model/sources/<dataset>/source.yaml`. Copy the example closest to your file.
2. Add a model to
   [`server_application/app/models/college_data.py`](../server_application/app/models/college_data.py)
   with `UploadedRowMixin`. Use one column per rule column, in lower case, typed to match. Make a
   column nullable exactly when it isn't required, and add a unique constraint on `institution_id`
   plus the `unique_key`. Then add the model to `UPLOAD_TABLES`.
3. Make and apply the migration: `mise run api:migration "add <dataset>"`, then `mise run api:migrate`.
4. Copy the rule into the API's package: `mise run api:sync-dataset-rules`.
5. Restart the API. The dataset now appears in Data Uploads. On PostgreSQL it also appears as an
   analyst view with the same name. To keep a column out of that view, add it to `_HIDDEN_BY_VIEW`
   in [`app/mock_data/analyst_views.py`](../server_application/app/mock_data/analyst_views.py).

Some tests are written against the shipped datasets, so update them too. In
`server_application/tests/test_college_datasets.py`, update the dataset count and
`SHARED_DATASETS`. A single-college dataset also needs a sample generator in
[`app/mock_data/college_samples.py`](../server_application/app/mock_data/college_samples.py), which
also gives you a file to try the upload with (`mise run api:college-samples`).

## Where a loaded dataset can be analyzed

| Feature | What it reads from uploaded datasets |
| --- | --- |
| SQL Playground, Data Table Explorer | Every dataset, as a read-only view named after it. The view has no student IDs. It adds the college, a `student_key` for counting and joining students, the student's cohort, and `matched_to_pdp`. The college dropdown lists the chosen college's views and the shared ones. PostgreSQL only |
| Student Insight Builder | In SQL mode, any of those views. In box mode, the Chart Studio catalog (below). Askme answers questions from the Student Insights you publish, so a published insight over a dataset is answerable in Askme |
| Askme Analyst | The shared datasets' views (`tutoring_participation`), but not one college's own. One AI recipe has to serve every college, so it only sees views that every college has |
| Chart Studio, Askme What-If | Tutoring only, as the "Tutored in year 1" grouping and What-If lever. Other datasets need an entry in [`app/services/chart_catalog.py`](../server_application/app/services/chart_catalog.py) |
| Student Journey | One view per dataset, written in code: Tutoring (`tutoring_participation`), Orientation experience (`example_a_orientation_survey`), Class attendance and grades (`example_a_class_attendance`), Activities (`example_b_event_attendance`). Their bands, windows and thresholds are YAML in [`server_application/config/student_journey/`](../server_application/config/student_journey/), and you can change them without touching code. A view for a new dataset is new code (see [`journey_views.py`](../server_application/app/services/journey_views.py)) |
| Student Overview, Student Support, Leadership | None: PDP data only |

Small groups: Chart Studio and Student Insights leave out groups under 10 students, and SQL
Playground warns about counts under 10. **Student Journey shows every group however small.** PDP's
own dashboards suppress cells of 10 or fewer. See [known issues](known-issues.md) before you show
real data to anyone.
