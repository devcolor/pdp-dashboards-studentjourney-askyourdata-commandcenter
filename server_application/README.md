# Server Application

The FastAPI back end for the kit; it serves the [Client Application](../client_application/README.md)
and deploys on its own with just this folder and a `DATABASE_URL`.

## Layout

```
app/
├── main.py               # create_app(): middleware, routers, lifespan
├── core/config.py        # Settings, resolved from APP_ENV
├── core/errors.py        # One JSON shape for every error
├── db/base.py            # Base (naming convention), UUIDv7 + timestamp mixins
├── db/session.py         # Async engine, get_session dependency
├── db/types.py           # Embedding: pgvector on PostgreSQL (default), JSON on SQLite
├── models/               # SQLAlchemy models (import each in models/__init__.py)
├── schemas/              # Pydantic request/response models
├── services/             # Business logic; routes stay thin
├── api/dependencies.py   # SessionDep, EmbedderDep: shared by every route module
└── api/v1/routes/        # HTTP endpoints
alembic/                  # Migrations (config in pyproject.toml [tool.alembic])
config/student_journey/   # Settings edited without code: a Student Journey view's rating bands,
                          # labels and switches. Read at start; the API won't start if one's wrong
tests/
```

## How to run it locally

From the repo root:

```bash
mise run db                                  # start the database first
mise run api:install && mise run api:dev     # http://localhost:8000
```

Health check: http://localhost:8000/api/v1/health

![Health check response showing status ok, environment development and database connected](docs/health-response.png)

Every endpoint, ready to try: http://localhost:8000/docs

![Swagger UI showing the health and documents endpoints, the dashboards grouped by app page (Shared, Student Overview, Student Support, Leadership, Student Journey) and the SQL Workspace](docs/swagger-endpoints.png)

### Database migrations

`api:dev` applies pending migrations first, in local development only. There's no deploy pipeline:
when you host it, run `mise run api:migrate` against the target database before starting the API.
To skip them locally once:

```bash
AUTO_MIGRATE=false mise run api:dev
```

To skip them always, add this to a git-ignored `mise.local.toml` at the repo root:

```toml
[env]
AUTO_MIGRATE = "false"
```

### Development: when data is missing

The dashboards, Chart Studio, Insight Builder and SQL Playground all read `ar_cohort_records`, one row
per student per cohort, built from the normalized PDP tables
([`mock_data/cohort_records.py`](app/mock_data/cohort_records.py)). It's a view, so migrations never
make it: `mise run api:seed` builds it with the analyst views, and every API start remakes them once
the PDP data is loaded. `api:dev` migrates first, then seeds an empty database, so a normal start
heals itself.

While the records are missing, those pages say "The dashboard records aren't built yet" (`503`,
`records_not_built`) instead of a database error. To fix it:

```bash
lsof -nP -iTCP -sTCP:LISTEN     # is this repo's API (:8000) and database (:5435) the one running?
mise run api:migrate            # migrations first: they make the analyst schema and role, and the views of the app's own tables
mise run api:seed               # then the data, the records and the analyst views
mise run api:check-records      # the stored records match the tables (--fix refreshes them)
```

### Analyst views of the app's own tables

SQL Playground and Table Explorer list every table, but an analyst never reads a raw one: queries run
as `pdp_analyst`, which can only read views in the `analyst` schema. The PDP views are made by code
(`mock_data/analyst_views.py`) because the pipeline rebuilds their tables on every load. The app's own
tables are never rebuilt, so each has a view made by a migration: `users`, `activity_log`, `insights`,
`insight_categories`, `data_uploads`, `shared_pages`, `access_links`, `college_settings` and `documents`.

| Table | Left out of its view (listed in the schema, marked `hidden`) |
| --- | --- |
| `users` | `deactivation` |
| `access_links` | `token_hash` |
| `shared_pages` | `token` |
| `documents` | `embedding` |
| `data_uploads` | `stored_as` |

`users.password_hash` and `users.password_set_at` are left out and not listed at all. A hidden column
can't be selected, sorted or seen in `SELECT *`; Table Explorer shows it with no values.

People are masked in the view, never in the app: emails keep their first letter and domain
(`j***@example.org`), and names show as initials (`J. S.`), in `users.name` and in the columns that say
who did something (`actor_label`, `created_by`, `updated_by`, `revoked_by`, `created_by_label`,
`updated_by_label`, `uploaded_by`). The labels `Anonymous`, `seed` and `starter` name no one, so they
show as written.

**Changing a table that has a view.** A view lists its columns, so a column added to a table stays
invisible to analysts until a new migration remakes the view with it (`CREATE OR REPLACE VIEW` keeps its
grants). That way a new column is unseen until someone chooses to show it. To list one as `hidden`
instead, leave it out of the view and add it to `HIDDEN_COLUMNS` in `services/sql_workspace.py`, and
to the hidden-column list in `tests/test_sql_workspace.py`.

## Environments

`APP_ENV` picks `development` (default), `staging` or `production`; settings then load from
`.env.<APP_ENV>` (committed defaults), `.env.<APP_ENV>.local` (git-ignored secrets) and real environment
variables, which always win. `postgres://` URLs from hosts are converted to the async driver.

Sign-in and roles protect every feature. `ASK_AI_ENABLED` is the one server switch left: see
[Environment variables and keys](../README.md#environment-variables-and-keys).

## Commands (from the repo root)

| Command | What it does |
|---|---|
| `mise run api:install` | Install dependencies (`uv sync`) |
| `mise run api:dev` | Apply pending migrations, then run with reload on http://localhost:8000 |
| `mise run api:test` | Run tests on the chosen database (`mise run db:choose`; PostgreSQL by default) |
| `mise run api:test-sqlite` | Run tests on SQLite, whichever database is chosen |
| `mise run api:lint` / `api:format` | Ruff lint / auto-fix + format |
| `mise run api:migrate` | Apply migrations |
| `mise run api:migrate-down` | Roll back one migration |
| `mise run api:migration "..."` | Autogenerate a migration from model changes |
| `mise run api:seed` | Add the first SuperAdmins, the sample people and the saved people (once), then replace the synthetic data: the dashboards' records, the analyst views and each college's sample tutoring upload |
| `mise run api:sync-dataset-rules` | Copy each `normalized-data-model/sources/*/source.yaml` into `app/dataset_rules/`. The hosted API is bundled from `server_application/` alone and reads these copies to list Data Uploads' datasets; a test fails until they match |
| `mise run api:save-people <email> …` | Save people from your database, with their passwords, for the seed to add back to a fresh local one |
| `mise run api:check-records` | Check the stored records match the tables (`--fix` refreshes them) |

## Endpoints

All under `/api/v1`; try them at http://localhost:8000/docs.

| Method | Path | What it does |
|---|---|---|
| `GET` | `/health` | Environment, version, database status (`503` if the database is down) |
| `POST` | `/documents` | Store text and its vector embedding |
| `GET` | `/documents` | List documents, newest first (`limit`, `offset`) |
| `GET` | `/documents/{id}` | Fetch one document |
| `DELETE` | `/documents/{id}` | Delete a document |
| `POST` | `/documents/search` | Most similar documents to a query, via pgvector cosine distance |
| `GET` | `/dashboards/filter-options` | What each filter can be set to for one college (`organization`) |
| `GET` | `/dashboards/{name}` | One route per dashboard tab, e.g. `/dashboards/student-profile`, grouped by page in the API docs; filters as query parameters |
| `GET` | `/sql/schema` | The read-only views the Analyst Workspace can query, with their columns; a column an analyst can see but not select is marked `hidden`; `?college=example_a` lists that college's own and the shared ones |
| `POST` | `/sql/query` | Run one read-only query (`SELECT` or `WITH`), for SQL Playground |
| `GET` | `/sql/tables/{name}/rows` | One page of a view's rows as stored, sorted by any column, for Table Explorer; `?college=` opens only a view in that college's list |
| `GET` | `/uploads/options` | The colleges and datasets an upload can be for, with each dataset's columns and rules |
| `POST` | `/uploads` | Upload a college's CSV: checked, and if it passes, loaded into its table (`data/colleges/README.md`); every `/uploads` endpoint is for someone signed in whose roles allow uploading (Analyst, SuperAdmin): `401` without sign-in, `403` for other roles |
| `GET` | `/uploads` | The upload log, newest first (`?limit=`), passed or not |
| `POST` | `/shared-pages` | Share a dashboard page: freeze its picked tabs with its filters, and return the link's token |
| `GET` | `/shared-pages/{token}` | What a share link holds, until it expires (`404` after, or when sharing is off) |
| `POST` | `/shared-pages/{id}/revoke` | Stop a share link at once, by its id (`404` for an unknown one) |
| `GET` | `/charts/options` | The measures, groupings, colleges and chart kinds Chart Studio can use |
| `POST` | `/charts/query` | Build a chart from catalog ids (never SQL) for one college, with small groups left out |
| `GET` | `/askme/insights` | Published insights by category: Askme › Top Insights |
| `POST` | `/askme/ask` | Match natural-language questions to published insights, optionally using Claude; never generates a new analysis |
| `GET` | `/askme-with-ai/status` | Whether each Askme with AI tab (`analyst`, `what_if`) can use AI now, and if not why. Every `/askme-with-ai` endpoint needs the person's Askme with AI switch: `403` without it |
| `POST` | `/askme-with-ai/analyst/similar` | The published Student Insight a question sounds like, by keywords, before AI is asked |
| `POST` | `/askme-with-ai/analyst/stream` | Askme Analyst: AI writes a recipe, the server runs it for the college; NDJSON steps, then the answer and an insight draft |
| `GET` | `/askme-with-ai/what-if/options` | The outcomes and levers a what-if can use (Askme What-If endpoints also need Student Overview) |
| `POST` | `/askme-with-ai/what-if/measure` | One cohort's measured gap in an outcome across a lever, the estimate for students moved, and, for a lever with a plan (tutoring), the work each student took (Askme Planner); no AI |
| `POST` | `/askme-with-ai/what-if/insight-draft` | The what-if's gap as a Student Insight draft, ready for `POST /insights`; nothing saved |
| `POST` | `/askme-with-ai/what-if/understand` | AI reads a question into an outcome, a lever and maybe a number of students; only the question is sent |
| `GET` | `/insights/library` | Every insight, drafts and retired ones too, each with `needs_attention` (Insight Builder) |
| `POST` | `/insights` | Save a new insight as a draft |
| `PATCH` | `/insights/{id}` | Change, move, publish or retire an insight; publishing runs it for every college first (`422` if one can't answer it) |
| `POST` | `/insights/preview` | A recipe's answer for one college, saved nowhere; its chart alone is enough (question, title, keywords and bullets may be empty). Also returns `numbers` (each number a bullet can use, with what it reads as now) and `written_bullets` (how each bullet reads, or why it can't be filled), for the Insight Builder |
| `GET` | `/insight-categories` | Categories in order, with how many insights each holds |
| `POST` | `/insight-categories` | Add a category (`409` if the name is taken) |
| `PATCH` | `/insight-categories/{id}` | Rename or move a category |
| `DELETE` | `/insight-categories/{id}` | Delete a category with nothing in it (`409` while it holds insights, retired ones too) |
| `GET` | `/command-center/access` | The roles, and what each can use in every area (Command Center › Roles & Access) |
| `GET` | `/command-center/people` | One page of the college's people by name (`?q=` in name or email, `?status=`, `?page=`, `?page_size=`), with the active SuperAdmin count |
| `PATCH` | `/command-center/people/{person_id}` | Change a person's name, email or roles (`409` if the email is taken, or it would leave fewer than two active SuperAdmins) |
| `POST` | `/command-center/people/{person_id}/ai-features/{feature}` | Give a person Askme with AI (`askme_with_ai`), or take it from them (`409` when taking it from a SuperAdmin, who always keeps it) |
| `POST` | `/command-center/people/{person_id}/deactivate` | Take a person's access away, with a reason (`409` if it would leave fewer than two active SuperAdmins) |
| `POST` | `/command-center/people/{person_id}/reactivate` | Give a deactivated person their access back, with their roles, and a reason |
| `POST` | `/command-center/people` | Invite someone: they're added pending, with an invite link whose token is in this answer only (`409` if the email is taken) |
| `POST` | `/command-center/people/{person_id}/invite` | A new invite link for a pending person, replacing their open one |
| `POST` | `/command-center/people/{person_id}/reset` | A reset link for an active person, replacing their open one; their password keeps working until they set the new one |
| `GET` | `/command-center/links` | Invite and reset links that still work, newest first, never their tokens |
| `POST` | `/command-center/links/{link_id}/cancel` | Stop a link working at once |
| `GET` | `/command-center/ai-settings` | The college's AI switch, its allowed models, the models it can choose from, and who has Askme with AI, by role (Command Center › AI Settings) |
| `PATCH` | `/command-center/ai-settings` | Turn AI on or off for the whole college, or choose its allowed models (`422` for a model that isn't in the list) |
| `GET` | `/command-center/activity` | One page of the activity log, newest first (`?group=`, `?since=` and `?before=` with a time zone, `?page=`, `?page_size=`), with the groups to filter by (Command Center › Usage & Activity) |
| `GET` | `/command-center/shared-pages` | Share links that still open, newest first, with how often each was opened, never their tokens; revoke with `POST /shared-pages/{id}/revoke` |
| `GET` | `/command-center/questions` | Questions no Top Insight answered, grouped however they were capitalized, most asked first (`?page=`, `?page_size=`) |
| `GET` | `/ai-status` | Public: whether AI answers at this college now (on only when both switches are), and its allowed models, so pages can hide their AI parts |
| `GET` | `/access-links/{token}` | Public: who an invite or reset link is for (`404` if it was used, cancelled or has expired) |
| `POST` | `/access-links/{token}` | Public: set a password with the link, once (`422` if it breaks a rule); a pending person becomes active |
| `POST` | `/auth/sign-in` | Public: start a session and set its cookie (`401` for a wrong email or password, or someone who can't sign in, all alike) |
| `POST` | `/auth/sign-out` | End the session and clear its cookie |
| `GET` | `/me` | Who's signed in: their roles, what those allow, and the AI features given to them (`401` if not signed in) |

People live in `users` (`app/models/user.py`), one college per instance. A person is `pending`
(invited, no password yet), `active` or `deactivated`; the status moves only through the
deactivate and reactivate endpoints, each needing a reason, and every change is in `activity_log`.
The server always keeps at least two active SuperAdmins. `mise run api:seed` adds the first
SuperAdmins and 12 sample people, varied in role, status and AI features
(`app/mock_data/people.py`), once.

Sign-in ([`services/auth.py`](app/services/auth.py)) checks an active person's email and password
and starts a session: one row in `sessions`, found by the SHA-256 hash of the token in an HttpOnly
cookie (`pdp_session`; `__Host-pdp_session` and Secure outside development). A session lasts
`SESSION_MAX_HOURS` (8) at most and `SESSION_IDLE_MINUTES` (60) without a request, ends on
sign-out, and works only while its person stays active: each request reads the person again, so
role and status changes apply at once. Deactivating someone, or a new password set with a link,
ends their sessions. After `SIGN_IN_FAILURES_ALLOWED` (10) failures for one email within
`SIGN_IN_FAILURE_WINDOW_MINUTES` (15), sign-in for that email waits (`429`); it counts by a hash of
the email, whether or not anyone has it, so the pause doesn't reveal accounts. `current_actor()` is
that person, or Anonymous without a working session.

Every endpoint needs a working session (`401` without one), except the public ones listed in
`PUBLIC_ENDPOINTS` in [`app/api/v1/router.py`](app/api/v1/router.py): `/health`, signing in and
out, an invite or reset link (`GET` and `POST /access-links/{token}`), and opening a share link
(`GET /shared-pages/{token}`). For those, nobody is looked up, so the app's regular `/health` checks
don't count as activity and keep a session from timing out. Every request that changes something
(`POST`, `PUT`, `PATCH`, `DELETE`) needs the `X-Requested-By` header, which the app's API client
sends; without it, `403`, signing in included. A form or script on another site can't add the
header, so this guards against requests forged from other sites. Both checks are
`guard_every_request()` in [`app/api/dependencies.py`](app/api/dependencies.py), on the whole API.

What a person's roles allow is enforced with `require(permission)`, in the same file, on a router
or a route: `403` when their roles don't give that permission, checked before the request is read:

| Endpoints | Permission | Who |
| --- | --- | --- |
| `/command-center/*`, `/documents/*` | `command_center` | SuperAdmins |
| `/sql/*`, `POST /charts/query` | `workspace.query` | Analysts, SuperAdmins |
| `/uploads/*` | `workspace.upload` | Analysts, SuperAdmins |
| `/insights/library`, `POST` and `PATCH /insights`, `/insights/preview`, `/insights/review*`, `/insight-categories/*` | `insights.edit` | Analysts, SuperAdmins |
| `/dashboards/student-profile`, `momentum-metrics`, `student-journey-*` | `dashboards.student` | All four roles |
| `/dashboards/student-support*` | `dashboards.student_support` | StudentSupport, Analysts, SuperAdmins |
| `/dashboards/leadership*` | `dashboards.leadership` | Leadership, Analysts, SuperAdmins |
| `POST /shared-pages`, and its revoke | `share.create` | All four roles, with the rules below |

Each dashboard's permission is its page's (`DASHBOARD_PAGE_PERMISSIONS` in
`app/schemas/dashboard.py`), checked before any query, so a forbidden dashboard answers `403`, never
`503 records_not_built`. A share link holds only dashboards the person can open themselves, and
records who made it (`shared_pages.created_by_id`). Only that person or a SuperAdmin can revoke
it; links made before this have no maker, so only a SuperAdmin can revoke those. Opening a link
(`GET /shared-pages/{token}`) needs no sign-in. `/askme/ask` only matches a question to a published
insight, for everyone.

Anyone signed in, whatever their roles, can use `/me`, `/ai-status`, Ask (`POST /ask`), the published insights (`GET /insights`), the charts' field
names (`GET /charts/options`, which every chart reads), the filters' choices
(`/dashboards/filter-options`). The AI review of the published insights
(`/insights/review*`) is Insight Builder's, so Student Insights shows it only to those with
`insights.edit`. `tests/test_permissions.py` fails for any endpoint that's in none of these lists.

Running the app locally, you need to sign in for everything: as one of the saved people below, or
set a password with `mise run api:sign-in-link <email>`. To call the API with curl, sign in first
and send the cookie back, and add `-H 'X-Requested-By: curl'` to anything but a `GET`.

In the tests, `client` is a SuperAdmin without signing in: a test-only header that only the tests'
stand-in for `current_actor()` knows. `anonymous_client` has nobody signed in, and
`client_as(role)` signs in a new person with that role for real, as `analyst_client` does an
Analyst on `anonymous_client`. `tests/test_permissions.py` walks
every endpoint that needs a permission and checks each role's answer.

`sessions` gets no analyst view. The seed adds the first SuperAdmins without a password:
`mise run api:sign-in-link <email>` prints a one-time link to set one (an invite if pending, a
reset if active).

Your team's own test accounts can be kept as saved people. `mise run api:save-people <email> …`
writes each one's name, email, roles, status, AI features and password hash (Argon2, never the
password) to `app/mock_data/saved_people.json`, which the kit ships without. Every time the seed
runs (every `mise run api:dev`), it adds whichever of them are missing, so after
`mise run db:reset` they sign in exactly as before. Run it again to save more, or to save someone
again as they are now. Commit the file only to a private repository: it holds real emails and
password hashes. It's mock data: the seed adds
them only with `APP_ENV=development` and a database server on this computer (localhost), so cloud
dev, which runs as development too, never gets SuperAdmins with these passwords. Deactivated
people and the seed's own people aren't saved.

Invite and reset links live in `access_links` (`app/services/access_links.py`). Each works once,
for 48 hours, and a person has at most one open link: a new one cancels the last. Only a SHA-256
hash of the token is stored, so a lost link can't be shown again, only replaced. There's no email
yet: the SuperAdmin copies the link and sends it. The app opens it at `/welcome/{token}`, where
the person sets a password; the rules (12+ characters, a letter, a number) are checked here, in
`app/services/passwords.py`, and passwords are stored as Argon2 hashes.

AI is governed in [`services/ai_settings.py`](app/services/ai_settings.py), which we own; every
AI use reads it from there. Two switches must both be on for anything to reach a model: the
server's `ASK_AI_ENABLED` (meet the rules below before a real model is behind it) and the college's
`ai_enabled` (Command Center › AI Settings). `ai_is_on(session)` is the one check, made before
every AI request. The college's choices live in `college_settings`, one row at most: until a
SuperAdmin first changes them, AI is on with every model in `app/core/ai.py` (`AI_MODELS`) allowed.
One AI switch is given per person (`AiFeature` in `app/core/access.py`): Askme with AI
(`users.askme_with_ai`), which opens every AI feature: Askme Analyst and Askme What-If. Analysts and SuperAdmins have it by default, SuperAdmins always keep it, and anyone
can be given it. Each AI use (`AI_USES` in
`services/ai_settings.py`) tries its own models in order: the more the AI writes, the stronger the
model. Their endpoints check the switch (`require_ai_feature`); saving a draft still needs a role
that writes insights. Every change is in `activity_log`
(`ai_settings.updated`, `person.ai_feature_changed`).

Command Center › Usage & Activity reads `activity_log` and writes nothing
([`services/usage.py`](app/services/usage.py)). Its groups (People, Invite & reset links, AI
Settings, Insights, Share links, Uploads, Questions) are listed once there, by each action's
subject (`person.*`, `shared_page.*`…), and the page reads them from `/command-center/activity`.
Its Questions for Insight Builder are the `ask.unanswered` rows, and the older `ask_ai.asked` ones
from Askme Predictive AI, before the Ask Your Data refactor folded it into Askme Planner.

### Askme: answers from published insights

`POST /api/v1/askme/ask` retrieves published insights only. Exact questions open directly. Other
wording can use Claude to select a published recipe, not generate an answer. Unmatched or
ambiguous questions return `answer: null` with optional `match` metadata and are logged for
analysts (`ask.unanswered`).

#### AI-assisted saved-insight matching

`POST /ask` uses `ANTHROPIC_API_KEY` with the official SDK for paraphrases.
`ASK_MATCHING_MODEL` defaults to `claude-opus-4-7`, and `ASK_MATCHING_TIMEOUT_SECONDS` to 25 (up to 60).
Both existing AI switches and the model allowlist apply. Set the key on the server hosting
the API as well as locally; local `.env` files are not deployed.

#### AI on real college data: the rules

`/askme/ask` may use Claude for metadata-only recipe selection, never for generated answers. Askme
Analyst and Askme What-If are the AI uses (`AI_USES` in `services/ai_settings.py`).

**Rules the AI must meet before a real model answers, with real data:**

1. **No student identifiers leave the server.** Check the question (and any attachment) for IDs
   before calling a model; send the analyst views' schema, never rows.
2. **Read-only, as the analyst.** Run the AI's query through `fetch_rows` (the analyst role, which
   reads only the analyst views), with a time limit and a row limit, filtered to the college.
3. **Small groups stay hidden.** Values behind fewer than `MIN_GROUP_SIZE` students come back empty,
   as the chart builder does.
4. **Allowed models only.** Only the college's allowed models (`ai_settings.read_status()`), from
   the server-side list in `app/core/ai.py`; the key comes from the environment, never the browser.
5. **Per-person permission.** Only people with `users.askme_with_ai` (Command Center › AI
   Settings) get it: every `/askme-with-ai` endpoint checks it (`require_ai_feature`), `403`
   without it.
6. **Two switches.** `ASK_AI_ENABLED` turns it off everywhere, at once; the college's AI Settings
   turn it off for the college. `ai_settings.ai_is_on()` checks both.
7. **Logged.** Each question goes to `activity_log` in the same transaction, never with rows:
   `askme_analyst.asked` and `what_if.asked` (who, college, `details.question`, the model) when the
   AI takes it, `*.ai_failed` when it fails, and `ask.unanswered` when Askme finds no insight.
8. **Never saved as an insight by itself.** An AI answer worth keeping becomes an insight only as a
   draft with `source: "ai"`, which an analyst checks in the Insight Builder and publishes.

### Claude semantic review for Top Insights

Top Insights offers **Review with AI** to compare the published FAQ across categories. The
Insight Builder's **Check duplicates** compares an edited definition with published insights and
active drafts, excluding itself and retired content. Claude receives question/title/keywords,
bullet templates, chart or query definitions and catalog explanations, not cached answers,
student records, author identities or credentials. Review never executes SQL or changes insights.
Definitions are sent to Anthropic directly.

Install with `uv sync`. On Windows, run `.\scripts\configure-claude.ps1` from this directory and
enter an **Anthropic Console API key** at the hidden prompt. This updates only
`ANTHROPIC_API_KEY` in the git-ignored `.env.development.local`. A Claude Code subscription/login
token is not an API key. Never commit keys or put them in `NEXT_PUBLIC_` variables.
Restart the API after configuring the key.

Settings: `INSIGHT_REVIEW_MODEL` (default `claude-opus-4-7`) and
`INSIGHT_REVIEW_TIMEOUT_SECONDS` (default 150). Both existing AI switches and the allowed-model
list apply. Enable the configured model in
Command Center › AI Settings if a saved allowed-model list predates this feature.
The SDK uses structured output and an ephemeral cache breakpoint on stable library context;
cache hits depend on Anthropic's minimum prefix size and exact matching.

`GET /api/v1/insights/review-status` reports availability without credentials.
`POST /api/v1/insights/review` accepts `{}` for the published library, or
`{"definition": ..., "insight_id": ...}` for a candidate (`insight_id` may be omitted for a new one).
It returns duplicate/related pairs, model-reported confidence, contextual reasons and, for
candidates, a signed review token valid for ten minutes. These are suggestions, not a guarantee
of uniqueness. Analysts decide what to revise or retire.

When the key is configured and review/AI are enabled, publication (and changes to a published
definition) requires a current `review_token` in the insight PATCH. Duplicate suggestions also
require `acknowledge_duplicates: true`; related questions do not. Tokens are bound to the
definition, active library and catalog context. Changed or expired reviews return `409`.
Unavailable credentials/models, malformed output, timeouts and refusals never issue clearance.
Review is bounded to 60 definitions / 120 KB; larger requests fail explicitly with `413` rather
than silently reviewing a sample. Review activity logs contain counts/outcomes, not definitions.
Saving drafts remains possible without AI. With no key or review/AI explicitly disabled, the
existing non-AI publication workflow remains available.

### Share links

Every dashboard page can be shared by link or as a Letter PDF ([`services/shared_pages.py`](app/services/shared_pages.py)).
The server builds each snapshot from the page and filters it's asked for, never from numbers the
browser sends, and keeps it in `shared_pages`: totals only, no student rows, opened by a 43-character
random token until `SHARED_PAGE_DAYS` (30) pass.

- **Who can share:** every role, and only the tabs they can open themselves (`403` otherwise).
- **Who can revoke:** the person who made the link, or a SuperAdmin. A revoked link answers like an
  expired one (`404`). SuperAdmins see every active link in Command Center › Usage & Activity, with
  how often it was opened, and revoke it there.
- **Logged:** shares created, opened and revoked go to `activity_log`, never tokens or student rows.

### Documents: kept for later, not used yet

No page calls the `/documents` endpoints yet. They are the starter kit's pgvector example: store
text with a vector, then find the closest texts to a query. They stay as groundwork for Ask, for
example finding the PDP field definition or FAQ answer that best matches a question once Ask
calls the server. The default `HashingEmbedder` (`app/services/embeddings.py`) matches shared
words, not meaning; plug in a real embedding model before relying on search. They are the only
use of pgvector in the app.

### Errors

Every error has the same JSON shape ([`core/errors.py`](app/core/errors.py)):

```json
{"error": {"status": 404, "code": "not_found", "message": "No endpoint matches GET /api/v1/nope.",
           "path": "/api/v1/nope", "docs": "/docs"}}
```

| Situation | Status | `code` |
|---|---|---|
| Unknown endpoint (points to `/docs` outside production) | 404 | `not_found` |
| Missing resource, e.g. a deleted document | 404 | `not_found` |
| Wrong HTTP method | 405 | `method_not_allowed` |
| Invalid request body or query (lists each field in `details`) | 422 | `validation_error` |
| The dashboards' records aren't built (says to run `mise run api:seed`) | 503 | `records_not_built` |
| Unexpected server error (details stay in the server log) | 500 | `internal_error` |

## Libraries Included

Click a layer to see the libraries.

📦 *Available* = installed, not yet used.\
🔐 *Needs setup* = authentication pieces, intentionally not built.

<details open>
<summary><strong>Back End: Python</strong></summary>

- [FastAPI](https://fastapi.tiangolo.com/): Fast Python API framework.
- [uv](https://github.com/astral-sh/uv): Fast package installer, written in Rust.
- [SQLAlchemy 2.1.5](https://www.sqlalchemy.org/): Typed, async ORM for models and queries.
- [Alembic](https://alembic.sqlalchemy.org/): Versioned database migrations, upgrade or roll back.
- [Pydantic](https://docs.pydantic.dev/): Validates requests and serializes responses.
- [PyJWT](https://pyjwt.readthedocs.io/): 📦 🔐 Issues and verifies JWT tokens (`import jwt`); needs a
  signing key and login endpoints.
- [bcrypt](https://github.com/pyca/bcrypt): 📦 🔐 Salted password hashing (`bcrypt.hashpw` /
  `bcrypt.checkpw`); needs a users table and sign-up/login endpoints.

</details>

<details>
<summary><strong>Data Processing</strong></summary>

- [Polars](https://pola.rs/) / [Pandas](https://pandas.pydata.org/): 📦 Parse, clean and aggregate PDP AR
  files; Polars does the heavy lifting, [pyarrow](https://arrow.apache.org/docs/python/) converts between
  them (`df.to_pandas()`, `pl.from_pandas(df)`).

</details>

<details>
<summary><strong>Data Store</strong></summary>

- [PostgreSQL 18](https://www.postgresql.org/): Relational database with JSONB support.
- [pgvector](https://github.com/pgvector/pgvector): Stores embeddings and finds similar rows fast.

</details>

## Conventions

- **Alembic owns the schema.** The app never calls `create_all`. Review every autogenerated
  migration, then check that it applies, rolls back and applies again:

  ```bash
  mise run api:migrate && mise run api:migrate-down && mise run api:migrate
  ```
- **IDs are UUIDv7:** `uuid.uuid7()` in Python, `uuidv7()` in Postgres. Use `UUIDPrimaryKeyMixin`.
- **Serialization is Pydantic v2:** return schema objects from routes; no custom JSON response class.
- **Embeddings:** `HashingEmbedder` ([`services/embeddings.py`](app/services/embeddings.py)) needs no
  model or key and matches shared words; implement `Embedder` with a real model for semantic search.
- **Tests** use their own `pdp_kit_test` database, created and migrated automatically.
