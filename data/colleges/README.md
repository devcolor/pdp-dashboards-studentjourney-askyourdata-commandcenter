# Colleges' data

Each college's own files, in its own folder. In production each college runs its own,
independent instance of the app, so an instance holds one college folder. This proof of concept
simulates three in one instance:

| Folder | College | App organization code |
|---|---|---|
| `mock/` | MockCollege, the datathon's synthetic college | `MOCK` |
| `example_b/` | Example College B | `EXAMPLE_B` |
| `example_a/` | Example College A | `EXAMPLE_A` |

A folder's name is its organization code in lowercase, so a new college is a new folder with its
code. Everything here except this README and the empty folders' `.gitkeep` files is ignored by git:
these files are student records, even when they're anonymized.

## Inside a college's folder

| Folder | What's in it |
|---|---|
| `internal/<dataset>/` | The college's last accepted upload of a dataset, e.g. `internal/tutoring_participation/` |
| `rejected/` | Uploads that failed the checks, each with a report saying why |
| `samples/` | Synthetic files for the college's own datasets, to upload by hand: `mise run api:college-samples` |

The rules for each dataset (its columns, which are required, how `Student_GUID` is anonymized)
live in git, in `normalized-data-model/sources/<dataset>/source.yaml`: see
[Supporting datasets and dataset rules](../../docs/dataset-rules.md). The data itself never goes
in git.

**A college's own datasets** start with its code: `example_a_class_attendance` is Example College A's, and
`example_b_event_attendance` is Example College B's. Data Uploads offers a college only its own, plus the
datasets any college uploads, such as `tutoring_participation`, and refuses another college's.
Each loads into its own table, and shows in SQL Playground and Table Explorer as a view of the
same name, without student IDs. Both pages have a college dropdown that lists the chosen college's
views and the shared ones. It only narrows the list: a query may still name any view.

**Branch campuses.** When one file covers every campus, the campus is a column in the data, not a
folder: folders split files, and columns split rows. If a campus sends its own files, add a level
for it: `<college>/campuses/<campus>/internal/<dataset>/`, read together with the college's.

## How an upload works

A SuperAdmin or Analyst uploads a CSV in Analyst Workspace › Data Uploads.
Student IDs are anonymized before the file leaves their computer. Then the server:

1. Checks the file against its dataset's `source.yaml`, and its IDs against the college's PDP students.
2. If it passes, replaces the college's rows in the dataset's table, logged in `data_uploads`.
3. Files it here: `internal/<dataset>/` if it passed, `rejected/` with its report if not. These
   folders stand in for an S3 bucket.

The tables show up in the Analyst Workspace: query them in SQL Playground, browse them in Table
Explorer.

`mise run api:seed` makes a synthetic tutoring file for each college and uploads it, as if each
college had, so it lands in `internal/tutoring_participation/`. `mise run api:college-samples` writes
a synthetic file for each college's own datasets to `samples/`, to upload by hand.
