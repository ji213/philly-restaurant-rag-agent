# Philly Restaurant Agent

A conversational restaurant recommender for Philadelphia, built on retrieval-augmented generation (RAG).
Ask in plain language ("cheap tacos near Rittenhouse", then "any open late?") and get recommendations
grounded in real Yelp reviews, with the restaurants shown as cards you can expand, compare and get directions to.

**Stack:** React 19 · TypeScript · Vite · Tailwind CSS v4 · Radix UI (shadcn/ui) · FastAPI · Pydantic ·
OpenAI (gpt-4o, gpt-4o-mini, text-embedding-3-small) · Pinecone · Vitest

---

## What it does

- **Multi-turn chat.** Follow-ups build on earlier messages: "what about Italian instead?" keeps the neighborhood
  and price you already mentioned.
- **Several conversations at once.** A sidebar keeps every conversation from the current visit. Switch between
  them freely, even while one is still waiting for a reply. Rename or delete them.
- **Grounded answers.** Every recommendation comes from reviews retrieved from a vector database. When nothing
  matches closely enough, the app says so instead of guessing.
- **Location awareness.** Neighborhoods and landmarks ("near the Sixers stadium", "Fishtown") are turned into
  Philadelphia zip codes and used to filter the search, widening to nearby zips and then the whole city if needed.
- **Transparent search.** Each answer shows what was actually searched and which neighborhoods it focused on.
- **Restaurant cards.** Rating, price level, categories, key features, a review snippet, and a Google Maps link.
  The restaurants the answer talks about come first.
- **Desktop and phone layouts.** A docked sidebar on desktop, a slide-in drawer on phones.

---

## Architecture

```mermaid
flowchart LR
    U[Browser<br/>React + TypeScript] -->|POST /api/chat| API[FastAPI]
    U -->|POST /api/title<br/>first message only| API

    subgraph Backend
        API --> H[(Session history<br/>in memory, LRU + TTL)]
        API --> R[Router<br/>gpt-4o-mini]
        R -->|search| E[Embed query<br/>text-embedding-3-small]
        E --> P[(Pinecone<br/>review vectors)]
        P --> G[Group reviews<br/>by restaurant]
        G --> L[Answer<br/>gpt-4o]
    end

    D[Yelp dataset] -->|one-time ingestion| P
```

### One chat turn

1. **Route.** gpt-4o-mini reads the new message and the recent conversation, and returns a structured decision
   (OpenAI structured outputs, validated by Pydantic):
   - `search`, with a standalone query rewritten from the conversation and any zip codes it implies
   - `clarify`, when there is nothing to search yet ("hmm", "food")
   - `off_topic`, for requests that aren't about food
   
   If the router fails or times out, the message is searched exactly as typed, so the router can never block a turn.
2. **Retrieve.** The query is embedded and sent to Pinecone, filtered by zip code when a location applies.
   Review-level matches are grouped into one card per restaurant, and restaurants below a calibrated similarity
   floor (`MIN_MATCH_SCORE`) are dropped.
3. **Answer.** gpt-4o writes the reply from the retrieved reviews and the recent conversation.
4. **Save.** The user message and the reply are saved to the session together, only if every step succeeded.
   A failed turn leaves no half-saved history behind, so retrying it is safe.

### API

| Endpoint | Purpose |
| --- | --- |
| `POST /api/chat` | One conversation turn. Send `message` and an optional `session_id` (UUID v4); the response has `intent`, `reply`, `restaurants`, `search_query` and `postal_codes`. |
| `POST /api/title` | A short sidebar title for a conversation, written from its first message. Stateless. |
| `POST /api/recommend` | The original single-question endpoint, kept for comparison and testing. |

Interactive API docs are at `http://localhost:8000/docs` while the backend runs.

---

## Design decisions

### Backend

| Decision | Why |
| --- | --- |
| **A small router model before retrieval** | Most follow-ups ("any open late?") are meaningless as search queries on their own. Rewriting them with the conversation, and skipping retrieval entirely for clarify and off-topic messages, improves results and saves calls. A cheaper, faster model is enough for classification. |
| **The router fails open** | It's an optimization, not a dependency: on any error the raw message is searched, so a router outage degrades quality but never availability. |
| **Structured outputs + Pydantic validation** | The router returns a typed object, not free text to parse. Invalid zip codes are dropped by a validator rather than trusted. |
| **Retrieval at the review level, results at the restaurant level** | Reviews are what get embedded, so several matches often belong to one restaurant. Grouping them gives distinct recommendations and lets a restaurant's best-matching reviews support it. |
| **A calibrated similarity floor** | Vector search always returns *something*. A threshold, chosen with a calibration script against known good and bad queries, lets the app say "nothing fits" instead of recommending poor matches. |
| **All-or-nothing turn saving** | History only ever contains complete exchanges, so a failure mid-turn can't leave the model seeing a question without its answer. |
| **Errors mapped to honest status codes** | Upstream failures (OpenAI, Pinecone) return 502 with a safe message; bad input returns 422; bugs return 500. Details stay in server logs. |
| **SDK-level retries and explicit timeouts** | Each outside call has its own timeout and retry budget, tuned to how long it normally takes. Only transient failures are retried. |
| **History behind an interface** | Sessions live in memory today (an LRU cache with an idle TTL and a session cap, thread-safe). The store is a small `HistoryStore` interface, so swapping in Redis doesn't touch the endpoint. |
| **Prompt size control** | Only the last few messages and a trimmed snippet of each review are sent to the models, which keeps cost and latency predictable as conversations grow. |

### Frontend

| Decision | Why |
| --- | --- |
| **TypeScript, with API types mirroring the Pydantic models** | The API contract, the state transitions and component props are checked at build time. |
| **All conversation state in one reducer** | Every rule (a draft isn't listed until its first message; a reply always lands in its own conversation; an AI title never overwrites a rename; one request at a time per conversation) lives in one pure function that is unit-tested without a browser. Shared through React Context. |
| **Conversations keyed by browser-generated session ids** | Each request carries its conversation id, so a reply that arrives after you switched chats still goes to the right place, with no request cancelling needed. |
| **Plain `fetch` behind a typed API module** | One endpoint family and no auth don't need axios. Failures are classified as http, network, timeout or cancelled, so each gets the right message. `fetch` also reads streams natively, which leaves the door open for streaming replies. |
| **No automatic retries on chat requests** | A chat POST isn't idempotent; the user gets a Retry button instead, which is safe because failed turns are never saved. |
| **Tailwind for the look, Radix (via shadcn/ui) for the hard widgets** | Full control over the design, while menus, dialogs, drawers and tooltips get correct keyboard, focus and screen-reader behavior. |
| **Titles from a separate small endpoint** | Generated in parallel with the first reply, so the chat endpoint stays unchanged and a title failure never affects the answer. |
| **Refresh starts clean** | The backend's history is in memory too; keeping conversations in the browser would let the two drift apart. Persistence comes with the Redis step. |

---

## Data ingestion

The Pinecone index was built from the [Yelp Open Dataset](https://www.yelp.com/dataset) by
`backend/scripts/import_yelpreviewdata.py`:

- Filters the business file to Philadelphia restaurants and flattens Yelp's nested attributes into feature
  flags (price level, outdoor seating, takeout and so on) stored as metadata.
- Embeds reviews in batches with `text-embedding-3-small`, in parallel worker threads with a bounded number of
  requests in flight.
- Retries transient API failures with exponential backoff and jitter.
- Splits uploads to stay under Pinecone's request size limit.
- Writes a checkpoint after each batch so an interrupted run resumes where it stopped, and logs failed review
  ids separately for a later re-run.

---

## Project structure

```
backend/
  main.py                 FastAPI app: endpoints, error handlers, request timing
  config.py               Settings from .env (keys, timeouts, retries, limits)
  models/schemas.py       Pydantic request/response models
  services/
    openai_service.py     Router, embeddings, answers, titles
    pinecone_service.py   Vector search, zip code filtering and fallback
    aggregation.py        Groups review matches into restaurant cards
    history_store.py      Session history (in memory; interface ready for Redis)
  scripts/                Data ingestion and calibration scripts
frontend/
  src/
    api/                  Typed fetch client and endpoint functions
    state/                Chat reducer, context provider, useChat hook
    components/           Chat view, sidebar, cards, shadcn/ui widgets
    lib/                  Pure helpers (titles, prices, neighborhoods, matching)
```

---

## Running it locally

**You need:** Python 3.11+, Node.js 20.19+ (or 22.12+), an [OpenAI API key](https://platform.openai.com/api-keys),
and a [Pinecone](https://www.pinecone.io/) API key with an index built by the ingestion script.

**1. Set up** (once), from the repository root in PowerShell:

```powershell
.\setup_backend.bat
```

```powershell
.\setup_frontend.bat
```

The backend setup creates `backend\.env` from `backend\.env.example`. Open it and add your two API keys.

**2. Start** both servers, each in its own terminal:

```powershell
.\start_backend.bat
```

```powershell
.\start_frontend.bat
```

Then open http://localhost:5173. The backend runs on http://localhost:8000.

**Configuration:** every setting in `backend/config.py` (timeouts, retries, the similarity floor, history limits,
allowed origins) can be overridden in `backend/.env`. To point the frontend at a different backend, set
`VITE_API_URL` in `frontend/.env.local`.

### Tests and checks

From `frontend/`:

```powershell
npm test
```

```powershell
npm run build
```

`npm test` runs the Vitest unit tests (the conversation reducer, the API client and the helpers).
`npm run build` type-checks with TypeScript, then builds; `npm run lint` runs ESLint.

---

## Roadmap

- **Redis session store**, so conversations survive backend restarts, then keeping conversations across page
  refreshes, with a signal when the backend no longer has a conversation's history.
- **Streaming replies** with server-sent events, including live progress (understanding, searching, writing).
- **Location accuracy:** stop zip codes from being widened twice, keep place names out of the search text,
  and tell users when a search fell back to city-wide results.
- **Automated test suite in CI:** pytest for the backend, React Testing Library and Playwright for the UI,
  run on every push with GitHub Actions.
- **Docker Compose** for one-command local setup (API, frontend, Redis).
- **Price and other attributes as search filters**, not just display.

---

## Notes

Restaurant data comes from the Yelp Open Dataset and may be out of date. This is a personal project and is not
affiliated with Yelp.
