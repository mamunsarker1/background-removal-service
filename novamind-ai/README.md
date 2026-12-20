# NovaMind AI

A ChatGPT-style AI chat app for everyone — English UI by default, Bengali supported.
Full stack: **Python backend + SQLite + web frontend**. No pip install needed
(Python 3.9+ standard library only).

## Run

```bash
cd novamind-ai
python3 app.py
```

Open http://localhost:8000

Optional: `PORT=3000 python3 app.py`

## Features

- Sidebar with saved chats (SQLite `data/novamind.db`), new chat, search
- Message bubbles with typing effect, copy / listen / regenerate
- Dark / light mode, mobile responsive
- **Demo mode** (no key): built-in English + Bengali replies, stories, poems, maths
- **Real AI mode**: Settings → add your own OpenAI-compatible API key
  (base URL + model configurable; key stored server-side in `data/settings.json`,
  chmod 600, never returned to the browser). Or set env vars:
  `OPENAI_API_KEY`, `OPENAI_BASE_URL`, `OPENAI_MODEL`
- File/image upload (max 10 MB) → `uploads/`, served at `/uploads/<name>`
- Voice input (Chrome) and voice replies (speech synthesis), Bengali + English
- Python code runner (`POST /api/run`, also in the UI sidebar)

## API

| Method | Path | Description |
|---|---|---|
| GET | `/api/health` | status + mode (demo/ai) |
| GET/POST | `/api/chats` | list / create chats |
| GET/DELETE | `/api/chats/<id>` | chat + messages / delete |
| POST | `/api/chats/<id>/messages` | send message, get reply |
| GET/POST | `/api/settings` | API base/model/key (key write-only) |
| POST | `/api/upload` | multipart file upload |
| POST | `/api/run` | run Python code `{"code": "..."}` |

## Code runner sandbox notes ⚠️

`/api/run` executes Python in a subprocess with a 5-second timeout, a temp
working directory, a minimal environment, and capped output. That is fine for
**local / personal use only**. It is **not** a secure sandbox for untrusted
public users (no network/filesystem isolation). Before exposing NovaMind AI
publicly, run code inside Docker/gVisor/Firecracker with no network, CPU/memory
limits, and a read-only filesystem — or disable `/api/run`.

## Tests

```bash
python3 -m unittest discover -s tests -v
```

## Project layout

```
novamind-ai/
├── app.py            # Python backend (stdlib only)
├── public/index.html # frontend
├── tests/test_api.py
├── data/             # SQLite DB + settings.json (gitignored)
└── uploads/          # uploaded files (gitignored)
```

## Honest limits

- Demo mode is rule-based, not a real AI. Real answers need your own API key
  (which may cost money depending on provider).
- No user accounts/login yet — anyone who can reach the server sees all chats.
  Add auth before public deployment.
- Image understanding needs a vision-capable model via your API key; uploads
  are stored and linked, not analysed in demo mode.

## Upgrade (v2)
- Login/sign-up: local SQLite accounts, PBKDF2-hashed passwords, bearer sessions; chats scoped per user (guest chats separate)
- Memory: add/list/delete (`/api/memories`), or say "remember …" in chat; memories injected into real-AI context
- Plugins/tools menu (+ button): web search, code runner, image/file upload, voice, memory
- Image upload with preview in composer
- Web search: Settings → Search API URL (use `{q}`) + key; without it, `/api/search` returns a clear placeholder note
- Plans/subscription UI: Free/Plus/Pro, demo checkout only — **no real payment charged**; connect Stripe/Paddle/bKash for real billing
- New APIs: `/api/auth/register|login|logout`, `/api/me`, `/api/memories`, `/api/plugins`, `/api/plans`, `/api/subscribe`, `/api/search`
