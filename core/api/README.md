# Chat API (`core/api`) and chat interface (`frontend/`)

The Fanoos chat. The API stores sessions and history and asks the central RAG
service (`core/rag`) for every answer; the page shows the answer with its
sources. There is no RAG logic in this folder.

```
browser (frontend/) -> Nginx -> chat API (core/api) --HTTP--> RAG service (core/rag)
                                                               Retrieval -> Reranking -> Generation
```

## Status

| Part | State |
|------|-------|
| Chat API: sessions, history (SQLite), one error format, `/api/health` | Done, tested |
| Chat page: RTL, responsive, loading, errors with retry, sources, citations | Done, checked end to end with a simulated browser |
| Connection to `core/rag` (`API_RAG_MODE=http`) | Done and tested against a local server that answers exactly like the contract in `core/rag/README.md` (success, `insufficient_info`, all error codes). Not yet run against a real `core/rag` instance from this repository |
| Retrieval, reranking, generation | Live in `core/rag`, not here |
| Resume upload | Not included |

`GET /api/health` shows the mode in use and whether the RAG service answers its
`/health` check (`"reachable": true`).

## Run

1. Start the RAG service (see `core/rag/README.md` for its settings and keys):

   ```
   RAG_RETRIEVER=retrieval uvicorn core.rag.server:app --host 127.0.0.1 --port 9000
   ```

2. Start the chat API from the repository root:

   ```
   pip install -r core/api/requirements.txt
   API_RAG_MODE=http API_RAG_BASE_URL=http://127.0.0.1:9000 uvicorn core.api.asgi:app --port 8000
   ```

   `http` and `http://127.0.0.1:9000` are the defaults, so the two variables
   can be left out.

3. Open `http://127.0.0.1:8000` (the API also serves `frontend/`).

For development without the RAG service, `API_RAG_MODE=mock` answers from a
few built-in ads (the answer says it is a test answer).

## Settings

Put them in `/core/.env` (never commit it) or in real environment variables.
See `core/api/.env.example`.

| Variable | Meaning | Default |
|----------|---------|---------|
| `API_RAG_MODE` | `http` (the RAG service) or `mock` (development only) | `http` |
| `API_RAG_BASE_URL` | Base URL of the RAG service | `http://127.0.0.1:9000` |
| `API_RAG_ENDPOINT` | Path of the answer endpoint | `/answer` |
| `API_RAG_API_KEY` | Optional bearer token for the RAG service | none |
| `API_RAG_TIMEOUT` | Seconds to wait for the RAG service | `60` |
| `API_HISTORY_TURNS` | Previous messages sent to the RAG service | `6` |
| `API_MAX_MESSAGE_CHARS` | Longest accepted message | `2000` |
| `API_DB_PATH` | SQLite file for sessions | `chat_sessions.sqlite3` |
| `API_SESSION_TTL_DAYS` | Sessions older than this are deleted at startup | `7` |
| `API_CORS_ORIGINS` | Allowed origins, comma-separated (empty = none) | empty |
| `API_FRONTEND_DIR` | Folder served at `/` | `<repo>/frontend` |

The RAG service can take several seconds, and it retries its own model calls.
If answers often end with "took too long", raise `API_RAG_TIMEOUT` (and the
Nginx `proxy_read_timeout`; the page itself gives up after 90 seconds).

## Contract with `core/rag`

The API calls `POST {API_RAG_BASE_URL}{API_RAG_ENDPOINT}`:

```json
{"query": "user question", "session_id": "3f2c...",
 "history": [{"role": "user", "content": "..."}, {"role": "assistant", "content": "..."}],
 "top_k": 5}
```

and reads:

```json
{"answer": "text with [job_123] citations", "status": "success",
 "sources": [{"id": "job_123", "title": "...", "organization": "...", "location": "...",
              "snippet": "...", "score": 0.91, "url": null}]}
```

- `status` is `success` or `insufficient_info` (an answer without sources).
- Citations are ad ids in square brackets (`[job_123]`, also `[job_1, job_2]`).
  The page replaces each id that matches a source with a numbered button that
  opens and highlights that source card; other text in brackets is left alone.
- `url` is passed on only when it starts with `http://` or `https://`; the
  source card then has a "view ad" link.
- Errors of `core/rag` (HTTP 504 or `llm_timeout` -> `rag_timeout`; `llm_bad_response`
  and `context_too_large` -> `rag_bad_response`; anything else, including
  `retrieval_failed` and `llm_unavailable` -> `rag_unavailable`) are shown to the
  user with a retry button, and nothing is stored for a failed question.

## API

All routes are under `/api`; errors always look like
`{"error": {"code": "...", "message": "..."}}`.

| Method and path | Purpose |
|-----------------|---------|
| `GET /api/health` | Liveness check, mode and RAG reachability |
| `POST /api/sessions` | Create an empty session |
| `GET /api/sessions/{id}/messages` | Conversation history (with sources) |
| `DELETE /api/sessions/{id}` | Delete a session |
| `POST /api/chat` | Ask a question |

`POST /api/chat` takes `{"message": "...", "session_id": null}` (`session_id` is
optional) and returns `session_id`, `message_id`, `answer`, `sources` (same
fields as above, `url` included) and `latency_ms`.

| Status | `code` | Meaning |
|--------|--------|---------|
| 404 | `session_not_found` | Unknown session id (the page starts a new session) |
| 422 | `invalid_request`, `message_too_long` | Bad request body |
| 504 | `rag_timeout` | The RAG service did not answer in time |
| 502 | `rag_unavailable`, `rag_bad_response` | The RAG service is down or answered badly |
| 500 | `internal_error` | Unexpected error |

## Deployment on the server (Ubuntu, 4 GB RAM, 2 cores)

1. Run `core/rag` as a service on `127.0.0.1:9000`.
2. `pip install -r core/api/requirements.txt`, then
   `uvicorn core.api.asgi:app --host 127.0.0.1 --port 8000 --workers 2`
   (about 120 MB in total in our test) and keep it alive with systemd.
3. Serve `frontend/` with Nginx and proxy `/api/` to the API
   (`frontend/nginx.conf.example`).

The chat API itself does almost no work; no model runs in it.

## Known limits

- `core/rag` accepts `session_id` and `history` but does not use them yet, so
  follow-up questions are answered without conversation memory (the history is
  still stored and shown).
- No user accounts: a session is identified only by its random id.
- No rate limiting; use `limit_req` in Nginx before opening the site.
- Resume upload is not implemented.
- SQLite files must stay out of Git (`*.sqlite3`, `*.sqlite3-wal`, `*.sqlite3-shm` are in `.gitignore`).

## Tests

```
pip install httpx
python -m unittest core.api.tests.test_api -v
```

No network and no key are needed.
