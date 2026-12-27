# Frontend

React 19, TypeScript, Vite and Tailwind CSS 4. It talks to the FastAPI backend under `/api/v1`.

## Run it

Needs Node 22.22 or newer (`react-router` 8 requires it) and a running backend
(`docker compose up -d` from the repository root; the API listens on `http://localhost:8010`).

```bash
cd frontend
npm ci            # installs exactly what package-lock.json records
npm run dev       # http://localhost:5173
```

The dev server forwards `/api` to the backend, so the browser only talks to one origin and development
needs no CORS setup. If the backend is somewhere else: `API_TARGET=http://host:port npm run dev`.
If your browser can't reach the dev server from outside WSL, add `-- --host`.

| Command | What it does |
|---|---|
| `npm run dev` | dev server with hot reload |
| `npm run build` | type-checks (`tsc -b`, strict) and builds to `dist/` |
| `npm run lint` | Oxlint |
| `npm test` | Vitest (jsdom) |

## How it is organised

```
src/
  api/         fetch wrapper (token, error mapping), typed calls, response types
  auth/        session state (AuthProvider), route guards, token storage
  components/  shell (header, navigation, theme switch), upload zone, score breakdown, toasts, shared UI pieces
  hooks/       useLoad (data loading with reload) and usePollWhile (refresh while something is processing)
  lib/         pure helpers: formatting, file checks, job search, score and skill helpers
  pages/       one file per screen; pages/candidate/ holds overview, jobs, resumes and applications
  test/        test setup and helpers
```

## Decisions worth knowing

- **Dependencies are locked.** `package-lock.json` is committed and `npm ci` is the install command, so a new
  release of a transitive package can't change what you run (the backend learned this the hard way).
  `.npmrc` sets `engine-strict` so the wrong Node version fails loudly.
- **The access token lives in `sessionStorage`.** It disappears with the tab. Like any storage JavaScript can
  read, it is exposed to cross-site scripting; an HttpOnly cookie would be stronger but needs backend changes
  (CSRF protection). Recorded as a known gap.
- **Route guards are a convenience, not security.** Every backend endpoint enforces its own role check;
  the guards only keep people from landing on pages that would show them an error.
- **Anyone can register as a recruiter** (the backend lets the sign-up form choose the role). Fine for a
  portfolio project; a real deployment needs approval or invitations.
- **System fonts only**: no downloads, no third-party requests. Colours are CSS variables, so dark mode needs
  no per-component variants. Text pairs were measured against WCAG AA (4.5:1) and control outlines against 3:1.
