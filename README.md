# Braid: PDP dashboards, Student Journey, Ask Your Data and Command Center

**Status: not maintained.** Built during the 2026 Higher Endeavor Datathon and released as-is under the MIT License. We don't accept issues or pull requests. To build on it, fork it.

Braid is a starter kit for colleges that use the Postsecondary Data Partnership (PDP). It's for
institutional research and student-success staff. Load your PDP Analysis-Ready Files and you get
dashboards for credit completion, gateway courses, persistence, retention and time to completion,
broken down by student group. Then upload your college's own records, such as tutoring, attendance,
surveys or wellness-center visits. The kit checks each file against rules you define in
configuration, joins it to PDP through the anonymized student ID, and makes it available to the
Student Journey, SQL, charts and Ask features. It runs on a laptop with SQLite and the bundled mock
data, so you can try it before any real student record is involved.

![Student Overview: enrollment, FTE, credits and first-gen share, then students by enrollment type, gender, race and ethnicity, and enrollment intensity, for the mock college](docs/screenshot.png)

## What you can do

**Bring your own data**

- **Load your own PDP Analysis-Ready Files.** Replace the cohort and course files and reload.
  Every dashboard is rebuilt from them. See [Use your own data](#use-your-own-data).
- **Add your college's own datasets, defined in configuration.** Each kind of file has a
  YAML *dataset rule*. The rule lists its columns, which are required, their types, patterns and
  allowed values, and what makes a row unique. Upload a CSV in **Analyst Workspace › Data Uploads**.
  It's checked row by row and matched against your PDP students, then either loaded or refused with
  a report that says what to fix. Student IDs can be anonymized in the browser before the file is
  sent. The kit ships 11 example datasets: tutoring, class and event attendance, orientation,
  belonging, mindset, graduate and alumni surveys, a needs assessment and wellness-center visits.
  See [Supporting datasets and dataset rules](docs/dataset-rules.md).
- **Analyze what you loaded.** Each uploaded dataset becomes a table, plus a read-only view
  without student IDs, so you can query it in SQL Playground, browse it in Data Table Explorer,
  chart it in Student Insight Builder and answer questions about it in Askme. Tutoring also feeds
  Chart Studio and Askme What-If. Student Journey has views built for tutoring, orientation, class
  attendance and activities. [Which feature reads what](docs/dataset-rules.md#where-a-loaded-dataset-can-be-analyzed).

**See the PDP measures**

- **Student Overview:** enrollment, demographics, first-generation status and age, plus year-1 momentum
  metrics.
- **Student Support:** first-year credit completion and gateway math and English completion,
  by cohort and student group.
- **Leadership:** persistence, retention and time to completion.
- Filter by cohort year, entry term, enrollment type and intensity, gender, race and ethnicity, age
  group and first-generation status, then share a page as a frozen, time-limited link.

**Follow students across PDP and your own records**

- **Student Journey** joins a college's uploads to PDP, student by student. Tutoring compares
  gateway completion for tutored and untutored students. Orientation experience, Class attendance
  and grades, and Activities compare students' experience with retention and pass rates. The
  bands and thresholds for each view are set in YAML
  ([`server_application/config/student_journey/`](server_application/config/student_journey/)).
- **Where Student Journey's data comes from.** The seed uploads a sample tutoring file for each
  college, so Tutoring has data from the start. Orientation experience and Class attendance read
  Example College A's own datasets (`example_a_orientation_survey`, `example_a_class_attendance`),
  and Activities reads Example College B's (`example_b_event_attendance`). These three tabs stay
  empty until you run `mise run api:college-samples`, which writes synthetic files to
  `data/colleges/<college>/samples/`, and upload each file in **Analyst Workspace › Data Uploads**
  under its college and dataset.

**Ask your data**

- **Askme:** ask in plain words, and the kit answers from published Student Insights, run
  against the latest data. AI never writes the answer. With a key, AI can match a differently
  worded question to an existing insight.
- **Askme Analyst** (AI): turns a new question into a chart and a draft Student Insight for an
  analyst to review. The AI writes the recipe, and the database computes every number.
- **Askme What-If** (AI, experimental): measures the gap in an outcome between two groups, such as
  tutored and untutored students, and estimates what moving more students across it could mean.

**Work with the data directly (Analyst Workspace)**

- **Data Uploads**, **SQL Playground** (read-only SQL over the analyst views), **Data Table
  Explorer**, **Chart Studio** (drag-and-drop charts from a catalog of measures and groupings), and
  **Student Insight Builder** (save a question with its chart and takeaway, for Askme to answer).

**Run it for your college (Command Center)**

- Invite people and give them roles (Student Support, Leadership, Analyst, SuperAdmin). Turn AI on
  or off and choose who gets which AI feature. See usage, activity and open share links.

Small groups: dashboards flag groups under 10 students. Chart Studio and Student Insights leave
them out. Student Journey shows every group. Shared pages, which leave the college, hide every group
of 10 or fewer. PDP's own dashboards suppress cells of 10 or fewer on every page, so read
[known issues](docs/known-issues.md) before you show real data to anyone. PDP data isn't
real-time: the kit shows whatever files were last loaded.

**One deployment is for one institution.** Each college runs its own copy of the kit, with its own
database. The demo puts three colleges (MockCollege and Example Colleges A and B) in one database so
you can try the college selector, but it doesn't keep them apart: several places combine them, listed
in [known issues](docs/known-issues.md#one-deployment-is-for-one-institution). Don't host more than
one college on one database.

## Architecture

```mermaid
flowchart LR
    ARF["PDP Analysis-Ready File CSVs<br/>data/raw/"] --> NDM["Normalized data model<br/>map, fix, validate, load"]
    NDM --> DB[("10 tables + views<br/>SQLite or PostgreSQL")]
    UP["College datasets<br/>Data Uploads, checked<br/>against dataset rules"] --> DB
    DB --> API["API<br/>FastAPI: every measure computed here"]
    API --> UI["UI<br/>Next.js"]
```

[docs/architecture.md](docs/architecture.md) shows the full data flow and where each measure is
computed. The mock PDP files are synthetic data from Achieving the Dream
([data/README.md](data/README.md)). The normalized data model comes from the datathon's shared
starter (not public).

| Folder | What it is |
| --- | --- |
| [`data/`](data/README.md) | The mock PDP files, PDP's dictionaries, upload examples, and where each college's uploads land |
| [`normalized-data-model/`](normalized-data-model/README.md) | The pipeline that turns the PDP files into 10 tables, and the dataset rules (`sources/`) |
| [`server_application/`](server_application/README.md) | The API (FastAPI, Python) |
| [`client_application/`](client_application/README.md) | The web app (Next.js, TypeScript) |
| [`docs/`](docs/) | Architecture, dataset rules and known issues |

## Prerequisites

What the kit needs, at the versions it's pinned to and tested with:

| Need | Version | Notes |
| --- | --- | --- |
| Python | 3.14.10 | The API and the data pipeline ([`server_application/.python-version`](server_application/.python-version)) |
| uv | 0.13.7 | Python dependencies, from the committed `uv.lock` |
| bun | 1.4.5 | The web app's package manager and runtime, from the committed `bun.lock`. No Node.js needed |
| Database | SQLite, or PostgreSQL 18 with pgvector | SQLite is a file and needs nothing installed. Some features need PostgreSQL ([below](#alternative-postgresql)) |
| Git, curl | Any recent version | |
| Anthropic API key | Optional | Only for the AI features. Bring your own ([environment variables](#environment-variables-and-keys)) |

No other services are needed. Sign-in is built into the app. Nothing sends email: sign-in links are
printed or copied. Uploaded files are kept on the API's own disk, under `data/colleges/`.

The Quick start uses **[mise](https://mise.jdx.dev) 2026.11.10** to install Python, uv and bun at
the versions pinned in [`mise.toml`](mise.toml) and to run the commands. It's a convenience, not a
requirement: see [Without mise](#without-mise).

```bash
curl https://mise.run | MISE_VERSION=v2026.11.10 sh
export PATH="$HOME/.local/bin:$PATH"   # add this line to your shell's profile too
```

Tested with: macOS 27.2.1 (Apple silicon), Python 3.14.10, bun 1.4.5, uv 0.13.7, mise 2026.11.10, on 2026-11-24.

## Quick start

This runs on the bundled mock data with SQLite, so there's no database to install. Allow 30 minutes
for a first run, mostly downloads. The dashboards, Student Journey, Data Uploads and Command Center
all work on SQLite. Ask, Analyst, What-If, the SQL workspace, charts and the Insight Library need
[PostgreSQL](#alternative-postgresql).

**1. Get the code and the tools**

```bash
git clone https://github.com/devcolor/pdp-dashboards-studentjourney-askyourdata-commandcenter.git
cd pdp-dashboards-studentjourney-askyourdata-commandcenter
mise trust && mise install
mise run db:choose sqlite
```

**2. Start the API.** The first start loads the mock data into a new database. Leave it running.

```bash
mise run api:install && mise run api:dev
```

**3. Start the web app**, in a second terminal in the same folder. Leave it running.

```bash
mise run web:install && mise run web:dev
```

**4. Sign in**, from a third terminal. The data includes made-up SuperAdmins, and this command prints
a one-time link for one of them:

```bash
mise run api:sign-in-link guardian.soul@soul.io
```

Open the link and choose a password. Then sign in at http://localhost:3000/sign-in with
`guardian.soul@soul.io` and that password. Student Overview opens on MockCollege. The college
selector at the top right switches to Example College A or B.

**5. Try an upload.** Go to Analyst Workspace › Data Uploads, choose Example College A and
`tutoring_participation`, and upload a file from
[`data/upload_examples/`](data/upload_examples/). Each of the six files is named for the check it
passes or fails. Student Journey's Orientation experience, Class attendance and Activities tabs stay
empty until you run `mise run api:college-samples` and upload each file it writes, under its
college and dataset ([where they come from](#what-you-can-do)).

**6. Run the tests**

```bash
mise run api:test && mise run web:test && mise run data:check && mise run data:test
```

On SQLite, `api:test` skips about 160 tests, the ones for features that need PostgreSQL.
`mise tasks` lists every other command.

| You see | Fix |
| --- | --- |
| "Server application unreachable" in the sidebar | Start the API: `mise run api:dev` |
| `address already in use` | Something else is using port 8000 or 3000. Stop it |
| "The dashboard records aren't built yet" | `mise run api:seed` |
| `500` errors after changing the code | `mise run api:migrate` |

### Without mise

Each `mise run` task is a plain command, listed in [`mise.toml`](mise.toml). With uv and bun installed
yourself (`uv python install 3.14.10` gets the Python), the Quick start becomes:

```bash
echo 'DATABASE_URL=sqlite:///./pdp_kit_dev.db' > server_application/.env.development.local
cd server_application && uv sync && uv run alembic upgrade head \
  && uv run python -m app.mock_data.seed --if-empty && uv run fastapi dev app/main.py
# second terminal
cd client_application && bun install && bun run --bun dev
```

### Alternative: PostgreSQL

You need PostgreSQL for Ask, Analyst, What-If, the SQL workspace, charts and the Insight Library,
which say "needs PostgreSQL" on SQLite. It also gives you pgvector's indexed similarity search.

You need **PostgreSQL 18 with the pgvector extension**, running anywhere the API can reach: a local
install, a container or a managed host. The migrations run `CREATE EXTENSION vector`, then create
a `pdp_analyst` role and an `analyst` schema for the read-only SQL features. The user in
`DATABASE_URL` therefore needs the rights to do that. Point the API at it in
`server_application/.env.development.local`:

```bash
DATABASE_URL=postgresql://user:password@host:5432/pdp_kit_dev
```

Then carry on from step 2. The first start creates the tables and loads the mock data.

If you have Docker, [`docker-compose.yml`](docker-compose.yml) is one convenient way to get
PostgreSQL locally. It starts `pgvector/pgvector:pg18` on port 5435, and these two commands set
`DATABASE_URL` and start it, replacing `mise run db:choose sqlite` in step 1:

```bash
mise run db:choose postgresql
mise run db           # mise run db:down stops it; your data is kept
```

## Use your own data

### Your PDP Analysis-Ready Files

**Replace `data/raw/pdp_cohort_data.csv` and `data/raw/pdp_course_data.csv`** with your
institution's PDP cohort and course Analysis-Ready Files, then run `mise run api:seed`. These are
the two files there today:

| File | Rows | Columns | What it is |
| --- | ---: | ---: | --- |
| [pdp_cohort_data.csv](data/raw/pdp_cohort_data.csv) | 10,313 | 85 | Mock cohort file: one row per student and cohort. Dictionary: [cohort](data/dictionaries/arf_cohort_data_dictionary.md) |
| [pdp_course_data.csv](data/raw/pdp_course_data.csv) | 100,951 | 35 | Mock course file: one row per student per course per term. Dictionary: [course](data/dictionaries/arf_course_data_dictionary.md) |

> [!CAUTION]
> **Never commit a real PDP export.** It holds student records protected by FERPA (the US student
> privacy law). A pushed commit or a public fork can't be taken back. Hash the student IDs before
> the files reach this folder, and tell git to ignore your copies. The steps are in
> [data/README.md](data/README.md#using-your-own-pdp-export).

Your files need the same columns, in the same order, as the ones they replace. The seed maps,
fixes and validates them through the normalized data model, then rebuilds every table. Every load is
a full refresh. Your students show as MockCollege. There's no upload page for PDP files.

### Your college's supporting datasets

Upload these in **Analyst Workspace › Data Uploads**. The datasets offered, and the checks each file
must pass, come from the dataset rules in
[`normalized-data-model/sources/<dataset>/source.yaml`](normalized-data-model/sources/). Files keep
the same anonymized student ID as your PDP files, so rows join to PDP without anyone seeing a real ID.

- **To change what an existing dataset accepts**, edit its rule and restart the API.
- **To add a dataset**, write a rule, then add its table (a model and a migration).
  [docs/dataset-rules.md](docs/dataset-rules.md) walks through both, describes the check that runs
  on each upload, and shows which features can read the dataset once it's loaded.
- **Accepted and rejected files** land in `data/colleges/<college>/`, which git ignores
  ([data/colleges/README.md](data/colleges/README.md)).

The normalized data model can also take *enrichment files*: extra facts about students or events
that load with the PDP files instead of through Data Uploads
([Load your own enrichment files](normalized-data-model/README.md#load-your-own-enrichment-files)).

To put your institution's name on the app, edit
[`client_application/src/content/brand.ts`](client_application/src/content/brand.ts).

## Environment variables and keys

The Quick start doesn't need any of these. Each app reads its own settings, and the templates list
every one with a comment: [`.env.example`](.env.example) (the local PostgreSQL in
`docker-compose.yml`), [`server_application/.env.example`](server_application/.env.example) and
[`client_application/.env.example`](client_application/.env.example). Put your values in the
git-ignored `server_application/.env.development.local` and `client_application/.env.local`, or in
your host's environment.

| Variable | Read by | Required | What it does |
| --- | --- | --- | --- |
| `DATABASE_URL` | API | Yes (`mise run db:choose` writes it) | A SQLite file (`sqlite:///./name.db`) or a PostgreSQL URL (`postgresql://…`) |
| `ANTHROPIC_API_KEY` | API | No | Your own Anthropic API key, for Ask's question matching, Analyst, What-If and Student Insight review. Ask, Analyst and What-If also need PostgreSQL. Without a key, these features say the server has no key. With one, turn AI on for the college in Command Center › AI Settings |
| `ASK_AI_ENABLED` | API | No (default `true`) | The server's AI switch: `false` stops every AI request |
| `APP_ENV` | API | No (default `development`) | `development`, `staging` or `production`. Picks `.env.<APP_ENV>` |
| `CORS_ORIGINS` | API | Yes when hosted | A JSON list of the web app's addresses |
| `APP_BASE_URL` | API | No (default `http://localhost:3000`) | The web app's address, for printed sign-in links |
| `PROJECT_NAME`, `VERSION` | API | No | The API's name and version in its docs |
| `DATABASE_ECHO`, `DATABASE_POOL_SIZE`, `DATABASE_MAX_OVERFLOW` | API | No | SQL logging and the PostgreSQL connection pool |
| `REFRESH_VIEWS_ON_STARTUP` | API | No (default `true`) | Rebuild the dashboards' views and the analyst views when the API starts |
| `SESSION_MAX_HOURS`, `SESSION_IDLE_MINUTES`, `SESSION_COOKIE_SECURE` | API | No | Sign-in session length and cookie |
| `SIGN_IN_FAILURES_ALLOWED`, `SIGN_IN_FAILURE_WINDOW_MINUTES` | API | No | Failed sign-in limit |
| `SHARED_PAGE_DAYS` | API | No (default `30`) | How long a shared dashboard link works |
| `ASK_ANALYST_MODELS`, `ASK_ANALYST_TIMEOUT_SECONDS`, `ASK_ANALYST_EFFORT`, `WHAT_IF_MODELS`, `WHAT_IF_TIMEOUT_SECONDS`, `INSIGHT_REVIEW_MODEL`, `INSIGHT_REVIEW_TIMEOUT_SECONDS`, `ASK_MATCHING_MODEL`, `ASK_MATCHING_TIMEOUT_SECONDS` | API | No | Which Claude model each AI feature uses, and how long it waits |
| `NEXT_PUBLIC_APP_ENV` | Web app | No | `development`, `staging` or `production` |
| `API_ORIGIN` | Web app | Yes when hosted | Where the web app forwards API calls (default `http://localhost:8000` in development) |
| `NEXT_PUBLIC_API_BASE_URL` | Web app | No (default `/api/v1`) | Send the browser straight to an API somewhere else |
| `NEXT_PUBLIC_SANDBOX_ENABLED` | Web app | No (on in development only) | The `/sandbox` developer pages |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `POSTGRES_PORT` | `docker-compose.yml`, `mise run db:choose` | No | The local PostgreSQL convenience only |
| `PDP_POSTGRES_URL` | Normalized data model | No (the API sets it) | Only when you run the pipeline on its own against PostgreSQL |
| `AUTO_MIGRATE` | `mise run api:dev` | No (default `true`) | `false` skips the migrations and the first data load |
| `TEST_DATABASE_URL`, `TEST_ON_SQLITE` | API tests | No | Which database the tests use |

The only account you might need is an Anthropic one, and only for the AI features. There's no key in
this repository.

## Deploy: bring your own

There's no hosted demo and no deploy pipeline. Host it wherever you like. It needs:

- **API:** Python 3.14 with the locked dependencies (`uv sync --locked --no-dev` in
  `server_application/`), started with `fastapi run app/main.py`. It reads `../normalized-data-model/`
  and `../data/`, so deploy the repository layout, not `server_application/` alone. Set
  `DATABASE_URL` and `CORS_ORIGINS`, plus `ANTHROPIC_API_KEY` if you want AI. Before the first
  start, run the migrations and load the data once:
  `alembic upgrade head && python -m app.mock_data.seed --if-empty`. To keep uploaded files, give
  `data/colleges/` persistent, writable storage. [`server_application/Dockerfile`](server_application/Dockerfile)
  is one ready-made way to build the API, from the repository root:
  `docker build -f server_application/Dockerfile -t pdp-kit-api .`.
- **Web app:** build with `API_ORIGIN` set to your API's address, then serve it with
  `cd client_application && bun run --bun build && bun run --bun start`. Any host that runs bun
  works.
- **Database:** PostgreSQL 18 with pgvector for every feature, or SQLite for the subset listed in the
  [Quick start](#quick-start).

Replace the `example.com` placeholders in `server_application/.env.staging`,
`server_application/.env.production` and `client_application/src/lib/backend-origins.ts` with your
own addresses. The API docs (`/docs`) are off in production.

## Known issues and limitations

- One deployment is for one institution. The demo's three colleges share one database and aren't
  kept apart ([where they're combined](docs/known-issues.md#one-deployment-is-for-one-institution)).
- Inside the app, small groups are flagged or left out, never suppressed the way PDP's own dashboards
  suppress cells of 10 or fewer, and Student Journey shows every group. Shared pages hide groups of
  10 or fewer. Change the live views before you show real data to anyone.
- There's no upload page for PDP files, so you hash student IDs by hand first. Every PDP load is a
  full refresh.
- Adding a supporting dataset means writing a rule, a table model and a migration. A new Student
  Journey view or Chart Studio grouping means writing code.
- The colleges are defined in code. Your PDP rows load as MockCollege, beside two generated example
  colleges.
- The mock data has known bugs, some fixed on load. There's no financial aid file.
- The app sends no email. Sign-in links are printed or copied.
- Hosting, real PDP exports and Windows are untested.

[docs/known-issues.md](docs/known-issues.md) has the full list.

## Credits

Built by Kisha Mavryck Richardson, Farron Rucker, Filmon Habtay and Ope Osunkoya (datathon fellows).

## License

[MIT](LICENSE) for the code. The data's terms are in [data/README.md](data/README.md).

---

## About the 2026 Higher Endeavor Datathon

This repository is one of six built at the 2026 /dev/color Higher Endeavor Datathon, where squads
of fellows built tools for colleges on the Postsecondary Data Partnership, using mock
Analysis-Ready Files from Achieving the Dream. All six are released as-is, unmaintained, under the
MIT License, with the same layout and mock-data files so they can be compared and combined. Find
them under the
[`higher-endeavor-datathon-2026`](https://github.com/topics/higher-endeavor-datathon-2026) topic.
