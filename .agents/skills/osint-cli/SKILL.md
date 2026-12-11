---
name: osint-cli
description: "Work in the osint CLI project — add adapters, run lookups, manage cases and reports, manage API keys, sync the shared cases repo via git, enforce the ethics gate and audit logging. Use when editing this repository or running osint commands."
license: MIT
metadata:
  author: osint-project
  version: "0.1.0"
---

# osint CLI skill

## Setup check (run first)

```bash
uv sync
```

If the CLI does not respond, stop and fix the environment — do not fall back
to global installs or unpinned dependencies.

## Key commands

```bash
uv run osint config show
uv run osint config set-key <name>   # store API key in the OS keyring
uv run osint case list
uv run osint case new --title "..." --target "..."
uv run osint lookup --source <name> --query <query> --case <id>
uv run osint case report <id>
uv run osint repo status
uv run osint repo pull
uv run osint repo push
```

## Backlog sync

`TODO.md` and `ISSUES.md` are mirrors — update both in the same change and
bump `Last synced` in both files. See AGENTS.md → "Backlog sync".

## Tests

```bash
uv run pytest               # local tests (default)
uv run pytest -m internet   # live API tests
```

## Adding an adapter

1. Create `src/osint/adapters/<name>.py` — subclass `BaseAdapter`, set
   `name` and `category`, implement `fetch(query) -> dict`.
2. Register it in `src/osint/adapters/__init__.py` (`ADAPTERS` dict).
3. Opt in per-machine in the user's config: `[ethics.sources] <name> = true`.
4. Validate a lookup and confirm the audit log entry was written.

Rules:

- **Never bypass `BaseAdapter.run()`** — it enforces the ethics gate and
  writes the mandatory audit entry.
- **No scraping/evasion/stealth** — read-only public APIs only.
- **No secrets in code or repo** — resolve keys via `Config.api_key()`.
- **Case files** must validate against `src/osint/schema/case.schema.json`.

## Git workflow

`osint repo status|pull|push` manages the shared cases repo. Pulls are
fast-forward only; push commits and pushes. Never commit case files into
this repository — they belong in the shared repo.

## Failure modes to watch for

- `Ethics gate:` exit 3 — source not opted in; check `[ethics.sources]`.
- `unknown source` — adapter not registered in `ADAPTERS`.
- Schema validation error — case file drifted from the schema.
- Empty audit log — a query did not go through `BaseAdapter.run()`.
