# Client Application

The Next.js front end for the kit; it gets all of its data from the
[Server Application](../server_application/README.md) and deploys on its own.

## Layout

```
src/
├── app/            # Pages: layout.tsx, page.tsx, not-found.tsx, error.tsx, globals.css
│   ├── (app)/      # Every page except / and /share; layout.tsx adds the app shell. The folder name isn't in the address
│   │   ├── [section]/[[...tab]]/   # Every section and tab in src/content/sections.ts
│   │   ├── landing/                # /landing: every section and its pages
│   │   └── sandbox/                # Developer tools; layout.tsx 404s them outside development
│   │       ├── page.tsx                # /sandbox: links to the two tools
│   │       ├── api-requests/           # /sandbox/api-requests: the API explorer
│   │       └── knowledge-library/      # /sandbox/knowledge-library: PDP's data definitions
│   └── share/[token]/  # A page shared by link
├── components/     # Render only. Shared: page header, data table, pager, empty state, load error…
│   ├── app-shell/, app-landing/, section/   # The sidebar, top bar, home page and section tabs
│   ├── dashboard/, charts/, journey/        # Dashboards and the charts they share
│   ├── ask/, insight-builder/, chart-studio/, sql-workspace/, uploads/, process/, share/
│   ├── landing/    # The pulsing status dot
│   ├── sandbox/    # The API explorer and the Knowledge Library
│   └── ui/         # shadcn/ui components
├── content/        # Words and settings shown on pages
│   ├── brand.ts            # Name, logo, home page cover, footer credit
│   ├── sections.ts         # The sections and tabs in the sidebar
│   ├── sandbox-examples.ts # The sandbox links in the left sidebar
│   └── sandbox-requests.ts # The API explorer's preset requests
├── hooks/          # Browser state: use-health-monitor, use-api-resource, use-api-explorer, use-dashboard…
├── lib/            # Logic, with no markup
│   ├── env.ts                # Which environment we're in + its settings
│   ├── api-client.ts         # The single place that calls the API
│   ├── system-status.ts      # Turns a health check into a state and its label
│   ├── connection-styles.ts  # Classes for each state (solid, striped, outlined)
│   ├── charts.ts             # Chart config, formatting, bar widths
│   ├── api-explorer.ts       # Sends a preset request and describes the result
│   ├── pdp-dictionary.ts     # Reads PDP's JSON dictionaries for the Knowledge Library
│   ├── routes.ts             # Page addresses
│   └── errors.ts, timing.ts, theme.ts, utils.ts…
└── services/       # One file per API resource: health.ts, dashboards.ts, ask.ts…
public/brand/       # Logo files (swap the logo in src/content/brand.ts, or set it to null)
docs/               # Screenshots used in the READMEs
```

**Rule of thumb:** `.tsx` files render. Calling the API, reading the environment, formatting, mapping
data and every other decision lives in `.ts` files in `lib/`, `services/`, `hooks/` and `content/`, so
it can be reused and tested without a page.

## How to run it locally

Start the database and Server Application first ([root README](../README.md#quick-start)), then:

```bash
mise run web:install && mise run web:dev     # http://localhost:3000
```

### Connection status

The sidebar's footer checks the Server Application and database every 5 seconds: **All systems connected**,
**Server application up, database unreachable** (`mise run db`) or **Server application unreachable**
(`mise run api:dev`). It recovers on its own once both answer again.

### Sandbox: http://localhost:3000/sandbox

Two developer tools, for local development only (override with `NEXT_PUBLIC_SANDBOX_ENABLED`):

- **API Requests** (`/sandbox/api-requests`): send requests to the Server Application, listed by the page
  that makes them. Quick picks live in `src/content/sandbox-requests.ts`.
- **Knowledge Library** (`/sandbox/knowledge-library`): PDP's official definitions, read from
  `data/dictionaries/pdp_*_dictionary.json` on each request.

Every other page is part of the app and shows in every environment.

### 404 and error pages

Unknown addresses and unexpected errors get designed pages ([`not-found.tsx`](src/app/not-found.tsx),
[`error.tsx`](src/app/error.tsx)).

<img src="docs/not-found.png" alt="404 page in dark mode" width="60%">

## Environments

Next.js only knows development and production, so the app reads its own `NEXT_PUBLIC_APP_ENV`; defaults
live in [`src/lib/env.ts`](src/lib/env.ts) and overrides in a git-ignored `.env.local`
(copy [`.env.example`](.env.example)).

The browser calls the API at the app's own address, `/api/v1`, in every environment. Next.js forwards each call,
and Swagger UI at `/docs`, to the environment's API ([`next.config.ts`](next.config.ts)), so the cookies the API sets
belong to the app's domain. `API_ORIGIN` overrides where it forwards to; it's read when the dev server starts or the
app is built.

| Command                       | Environment   | Calls forwarded to (`API_ORIGIN` default)      |
| ----------------------------- | ------------- | ---------------------------------------------- |
| `bun run --bun dev`           | `development` | `http://localhost:8000`                        |
| `bun run --bun build:staging` | `staging`     | placeholder: `https://api.staging.example.com` |
| `bun run --bun build`         | `production`  | placeholder: `https://api.example.com`         |

Defaults live in [`src/lib/backend-origins.ts`](src/lib/backend-origins.ts).

Roles decide who sees each feature. The sandbox is for local development only
(`NEXT_PUBLIC_SANDBOX_ENABLED` in [`.env.example`](.env.example)): see
[Environment variables and keys](../README.md#environment-variables-and-keys).

## Sign-in

Every page needs a session except the cover, `/sign-in`, invite and reset links (`/welcome/…`), share links
(`/share/…`) and Swagger UI ([`src/proxy.ts`](src/proxy.ts), [`src/lib/sign-in.ts`](src/lib/sign-in.ts)). The
proxy only checks that the session cookie is there; the API decides whether it works, and a `401` from it sends
the browser to `/sign-in`, back to the same page afterwards. To set a password locally, run
`mise run api:sign-in-link <email>` and open the link it prints.

Each section, and each Analyst Workspace tool, names what it `needs` in
[`src/content/sections.ts`](src/content/sections.ts): a permission from the person's roles, as `GET /me` lists
them, or an AI feature given to them (`ai_features`). The sidebar and `/landing` show only what the person can
open, and a group with none of theirs doesn't show
([`src/lib/access.ts`](src/lib/access.ts)). A page opened by its address shows "You don't have access" instead
([`src/components/auth/require-permission.tsx`](src/components/auth/require-permission.tsx)). This only shows and
hides pages; it doesn't stop anyone calling the API. Refusing requests is the API's job, with the same permissions
from [`server_application/app/core/access.py`](../server_application/app/core/access.py).

## Commands (from the repo root)

| Command                         | What it does                                                    |
| ------------------------------- | --------------------------------------------------------------- |
| `mise run web:install`          | Install dependencies (`bun install`)                            |
| `mise run web:dev`              | Run with hot reload on http://localhost:3000                    |
| `mise run web:build`            | Production build                                                |
| `mise run web:build-staging`    | Staging build                                                   |
| `mise run web:start`            | Serve the last build                                            |
| `mise run web:lint`             | ESLint + TypeScript type check + Prettier check                 |
| `mise run web:format`           | Format the code with Prettier (`.prettierrc.json`, 120 columns) |
| `mise run web:test`             | Unit tests (`src/` and `tests/`, bun's test runner)             |
| `bunx shadcn@latest add <name>` | Add a shadcn/ui component (then run `web:format`)               |

## Libraries Included

Click a layer to see the libraries.

📦 _Available_ = installed, not yet used.\
🔐 _Needs setup_ = authentication pieces, intentionally not built.

<details open>
<summary><strong>Front End: TypeScript</strong></summary>

- [Next.js](https://nextjs.org/): Server-rendered React framework with route protection via its proxy.
- [Tailwind CSS](https://tailwindcss.com/): Utility-first styling with dark mode.
- [shadcn/ui Charts](https://ui.shadcn.com/charts): Donut, line and bar chart components.
- [Recharts](https://recharts.org/): SVG engine behind shadcn/ui Charts.
- [lucide-react](https://lucide.dev/): Icon set used by shadcn/ui (sun, moon, arrows).
- [next-themes](https://github.com/pacocoursey/next-themes): Light/dark mode that follows the OS, no flash on load.
- [pele](https://pele.run): 📦 Renders Mermaid diagrams as themed SVG.
- [jose](https://github.com/panva/jose): 📦 🔐 Verifies login tokens in the proxy; needs the API's signing key
  and a `proxy.ts`.

</details>

<details>
<summary><strong>Tooling</strong></summary>

- [bun](https://bun.sh): JavaScript runtime and package manager.
- [mise](https://mise.jdx.dev): Installs and pins versions of almost any language or tool (e.g.,
  Python, Rust, Ruby, Go, Java and more). Here it pins bun, and runs the `web:*` commands
  (see 👉🏾 [Commands](#commands-from-the-repo-root)).

</details>
