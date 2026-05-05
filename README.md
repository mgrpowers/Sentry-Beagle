# Taxchecker

**100% local** web app to cross-reference your tax source documents (W-2, 1099s, RSU/ESPP supplements) with the federal/state returns your accountant filed. Deterministic numeric checks run in-process; optional **Ollama** models on `127.0.0.1` add a second-opinion pass. **No cloud LLM APIs** are used by this codebase.

## Stack

- **Backend**: Python 3.11+, FastAPI, SQLite (SQLModel), `pdfplumber` / `pymupdf` extraction, reconciliation rules under `backend/app/reconcile/`.
- **Frontend**: Next.js 14 (App Router), TanStack Query, Tailwind.
- **LLM**: Ollama only, default `http://127.0.0.1:11434` (validated at startup).

## Quick start

1. Install [Ollama](https://ollama.com) and pull models (sizes depend on your machine):

   ```bash
   ollama pull qwen2.5vl:7b
   ollama pull qwen2.5:14b-instruct
   ollama pull llama3.1:8b
   ```

2. Install dependencies (uses a project venv — recommended on macOS/Homebrew Python):

   ```bash
   python3 -m venv .venv
   source .venv/bin/activate   # Windows: .venv\\Scripts\\activate
   make install                # pip install -e ".[dev]" + npm install
   ```

3. Run **two terminals** from the repo root:

   ```bash
   make backend    # http://127.0.0.1:8000
   make frontend   # http://127.0.0.1:3000
   ```

   Optional: `make check-ollama` verifies the local Ollama daemon.

4. Open the UI, create a **case**, upload **PDFs** (returns + broker/employer forms), then **Run audit** on the review screen.

### Environment

| Variable | Default | Meaning |
|----------|---------|---------|
| `TAXCHECKER_DATA_DIR` | `./data` | SQLite DB + uploaded files (`data/cases/<id>/`) |
| `TAXCHECKER_OLLAMA_BASE_URL` | `http://127.0.0.1:11434` | Must stay on localhost |
| `TAXCHECKER_STRICT_OFFLINE` | `0` | If `1`, refuse startup if outbound TCP to `example.com:443` succeeds |
| `TAXCHECKER_DEFAULT_STATE_CODE` | `CA` | State rule pack seed |

Frontend:

```bash
# frontend/.env.local (optional)
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

## Troubleshooting

### `ConnectError` / “Could not reach Ollama”

The backend talks to Ollama only at **`http://127.0.0.1:11434`**. That error means nothing accepted the connection (daemon not running or wrong URL).

1. **Start Ollama** — open the **Ollama** app (macOS/Windows), or run `ollama serve` in a terminal and leave it running.
2. **Verify** — `curl -s http://127.0.0.1:11434/api/tags` should return JSON (not “Connection refused”).
3. **Pull models** — at minimum the reasoning model used for the second opinion (default `qwen2.5:14b-instruct`):

   ```bash
   ollama pull qwen2.5:14b-instruct
   ```

   Vision/classify defaults use `qwen2.5vl:7b` and `llama3.1:8b` — pull those if you rely on OCR or weak PDF text layers.

4. **Audits without LLM** — on the Review page, turn **off** “Include Ollama second opinion” to run **rule-based checks only** (no HTTP call to Ollama for that step). Document parsing may still try Ollama for low-quality PDFs unless you adjust settings later.

5. **HTTP 404 on `/api/chat`** — the client now calls **`POST /v1/chat/completions` first**, then `POST /api/chat`, then `POST /api/generate` (with **full URLs**, no `base_url` merging). **Restart the FastAPI backend** after `git pull` so you are not running an older worker. Ensure **port 11434** is the real Ollama app (`curl http://127.0.0.1:11434/v1/models`).

Override the URL only if Ollama listens elsewhere on localhost: `TAXCHECKER_OLLAMA_BASE_URL=http://127.0.0.1:11434`.

## Offline / privacy guarantees

- Backend **refuses** a non-localhost Ollama URL (`app/egress.py`).
- Uploads are written under `data/cases/<case_id>/` with mode `0600` (best-effort); `data/` is gitignored.
- **Strict offline** (`TAXCHECKER_STRICT_OFFLINE=1`): startup fails if the machine can open a TCP connection to `example.com:443` (useful with an unplugged Ethernet / firewall — not a cryptographic guarantee).
- **Verify no leaks**: use macOS Activity Monitor, `lsof -i`, or a firewall (e.g. Little Snitch) set to deny all for `python`/`node` except `127.0.0.1`.

## Tests

```bash
make test
```

Uses **synthetic** PDFs only (no real taxpayer data).

## Limitations

- PDF layout varies widely; parsers use heuristics. Low text-layer confidence triggers **local vision OCR** via Ollama when available.
- This is **not** tax advice and not a substitute for a CPA or enrolled agent.

## License

MIT (add a LICENSE file if you redistribute).
