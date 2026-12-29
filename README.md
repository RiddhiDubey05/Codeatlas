# CodeAtlas

CodeAtlas explains a public GitHub repository in plain language. Phase 1 downloads a bounded snapshot, extracts ordinary repository facts, and asks Gemini only to turn selected evidence into an explanation.
*Visit*:https://codeatlas-rho-pearl.vercel.app/
## Repository structure

```text
Codeatlas/
├── backend/
│   ├── app/
│   │   ├── main.py       # FastAPI routes and request limiting
│   │   ├── github.py     # Safe GitHub tree/file ingestion
│   │   ├── gemini.py     # Gemini explanation and interview calls
│   │   ├── facts.py      # No-AI factual fallback
│   │   ├── code_map.py   # Python AST import graph
│   │   ├── search.py     # BM25-style source search
│   │   ├── hotspots.py   # Git history and complexity analysis
│   │   ├── security.py   # URL validation and secret redaction
│   │   ├── config.py     # Environment-backed settings
│   │   ├── models.py     # API request/response models
│   │   └── db.py         # SQLite explanation cache
│   ├── tests/            # Backend unit and safety tests
│   ├── requirements.txt
│   ├── Dockerfile
│   └── .env.example
├── frontend/
│   ├── src/main.jsx      # React application and analysis views
│   ├── src/styles.css    # Atlas theme and responsive layout
│   ├── src/tailwind.css
│   ├── package.json
│   ├── vite.config.mjs
│   └── vercel.json
├── render.yaml
└── README.md
```

Generated files such as `.venv`, `node_modules`, `dist`, SQLite runtime data, Python caches, and pytest caches are intentionally ignored and should not be pushed.

## Phase 1 setup

1. Copy `backend/.env.example` to `backend/.env` and add a Gemini API key from Google AI Studio. Keep billing disabled and set `GEMINI_MODEL` if you want another model available to your account's Free Tier.
2. In PowerShell, create a Python environment and install dependencies:

```powershell
cd backend
py -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
```

3. In another terminal:

```powershell
cd frontend
npm install
npm run dev
```

Open `http://localhost:5173`.

The backend never executes repository files. It validates exact `https://github.com/owner/repo` URLs, bounds the download/archive, skips secret-looking paths, redacts secret-looking values, and caches explanations by commit and mode in SQLite. If Gemini is rate limited, it retries three times and then gives a clear message.

## Implemented phases

- Phase 1: repository explanation, Simple/Technical modes, safety limits, secret redaction, Gemini retries, and SQLite commit/mode cache.
- Phase 2: Python `ast` map at `/api/map`, with imports, importers, symbols, line ranges, and unsupported-language messaging.
- Phase 3: lightweight BM25-style code search at `/api/question`; Gemini sees only the ranked snippets and returns file/line evidence.
- Phase 4: interview mode at `/api/interview`, including a two-minute explanation, exactly ten questions, and evidence-based weak points.
- Phase 5: recent GitHub commit counts plus Python structural complexity at `/api/hotspots`. Hotspots are explicitly not proof of bugs.

The UI exposes Overview, Code map, Ask code, Interview, and Hotspots tabs after an analysis.

## Deployment preparation

The repository includes `backend/Dockerfile`, `render.yaml`, and `frontend/vercel.json`.

1. Push the repository to GitHub.
2. In Vercel, import the repository, set Root Directory to `frontend`, and add `VITE_API_URL` pointing to the Render service URL. Deploy.
3. In Render, create the Blueprint from `render.yaml`, set `FRONTEND_ORIGIN` to the Vercel URL, and set `GEMINI_API_KEY` in the private environment settings. Do not commit it.
4. Keep billing disabled in Google AI Studio. Use a model available to the account's Free Tier.
5. Open the Vercel URL and test a small public repository, an invalid URL, a non-public/missing repository, and a second request for the same commit.

## Verification and limitations

Backend tests: `8 passed` locally with Python 3.13. Frontend: `npm run build` passes. A local Uvicorn process starts successfully, but the sandbox loopback HTTP request check hung, so no HTTP smoke-test result is claimed.

The five-repository manual review was not completed in this environment because it requires live repository downloads and a configured Gemini key. No review results are invented. Git commits were attempted but the workspace denied writes to `.git/index.lock`; changes remain in the working tree.

