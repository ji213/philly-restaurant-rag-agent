# Frontend

The chat UI for Philly Restaurant Agent: React 19, TypeScript, Vite, Tailwind CSS v4 and Radix UI (shadcn/ui).
See the [main README](../README.md) for the architecture and the design decisions.

## Scripts

| Command | What it does |
| --- | --- |
| `npm run dev` | Dev server on http://localhost:5173 |
| `npm test` | Vitest unit tests (once); `npm run test:watch` re-runs on save |
| `npm run typecheck` | TypeScript check only |
| `npm run lint` | ESLint |
| `npm run build` | Type-check, then production build into `dist/` |

## Configuration

The backend URL defaults to `http://localhost:8000`. To change it, copy `.env.example` to `.env.local` and set
`VITE_API_URL`.

## Layout

| Folder | Contents |
| --- | --- |
| `src/api/` | `client.ts` (fetch wrapper: timeouts, cancelling, error kinds), `chat.ts`, `title.ts` |
| `src/state/` | `chatReducer.ts` (every state change, pure and unit-tested), `ChatProvider.tsx` (requests and Context), `useChat.ts` |
| `src/components/chat/` | Chat view, message box, messages, search chips, restaurant cards |
| `src/components/sidebar/` | Conversation list, rename, delete |
| `src/components/ui/` | shadcn/ui widgets on Radix: dropdown menu, alert dialog, sheet, tooltip |
| `src/lib/` | Pure helpers: titles, ids, prices, features, neighborhoods, "mentioned first" matching |
| `src/types.ts` | API types (mirror `backend/models/schemas.py`) and state types |

Tests sit next to the code they test, as `*.test.ts`.
