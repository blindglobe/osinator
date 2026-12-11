# AGENTS.md — instructions for agents working in this repository

## What this project is

`osint` — a single-person CLI for OSINT investigations, designed to extend
to small coordinated teams. Python 3.11+, managed with `uv`.

## Setup

```bash
uv sync            # creates .venv, installs pinned deps, installs osint editable
```

## Commands

```bash
uv run osint --help
uv run osint config show
uv run osint case list
uv run osint case new --title "..." --target "..."
uv run osint lookup --source dns --query example.com --case <id>
uv run osint case report <id>
uv run osint repo status
uv run osint repo pull
uv run osint repo push
```

## Tests

```bash
uv run pytest               # local tests only (default; no network, no keychain)
uv run pytest -m internet   # tests that hit live APIs (need keys where applicable)
```

Local tests use fakes, temp dirs, `httpx.MockTransport`, and local bare git
repos. Never add a test that requires the network without marking it
`internet` — and never make a local test hit the network.

## Architecture

- `src/osint/cli.py` — typer app: `config`, `case`, `repo`, `lookup` commands.
- `src/osint/config.py` — loads `~/.config/osint/config.toml` (or `$OSINT_CONFIG`);
  exposes `Config` with `cases_repo`, `audit_log`, `ethics`, `api_keys`.
  `api_key()` resolves env var first, then the OS keyring.
- `src/osint/keys.py` — API key storage in the OS keyring (service `osint`).
  Keys are never in the repo, the config file, or tests.
- `src/osint/repo.py` — git status/pull/push for the shared cases repo.
  Pulls are fast-forward only; never merges or rebases implicitly.
- `src/osint/adapters/base.py` — `BaseAdapter.run()` is the **only** public entry
  point. It enforces the ethics gate and writes the audit entry before
  `fetch()` runs. Never bypass it.
- `src/osint/adapters/__init__.py` — `ADAPTERS` registry. New sources: subclass
  `BaseAdapter`, implement `fetch()`, register here.
- `src/osint/case.py` — case model; files validated against
  `src/osint/schema/case.schema.json` (draft 2020-12) on load and save.
- `src/osint/report.py` — Jinja2 → Markdown.
- `src/osint/audit.py` — mandatory JSONL audit log (local-only, relocatable,
  never disableable).

## Non-negotiable rules

1. **Ethics gate**: sources run only when `[ethics] enabled = true` AND the
   source is listed `true` under `[ethics.sources]`. Do not weaken this, add
   bypass flags, or hardcode opt-ins.
2. **Audit log**: every outbound query is logged before it fires. Do not log
   to the shared cases repo; it stays local.
3. **API keys**: never stored in the repo, the config file, or tests. Config
   only names the env var (`[api_keys] name = "ENV_VAR"`) or relies on the
   OS keyring (`osint config set-key <name>`). Resolve via `Config.api_key()`.
4. **Cases repo**: separate git repo, configured via `cases_repo`. Never
   commit case files or audit logs into this repository.
5. **Schema**: case files must validate against `schema/case.schema.json`.
   Changing the schema is a breaking change for teammates — document it.

## .gitignore conditions

The repo ignores, and why:

| Pattern | Why ignored |
|---|---|
| `__pycache__/`, `*.py[cod]`, `*.egg-info/`, `.pytest_cache/`, `.ruff_cache/`, `.mypy_cache/`, `.coverage`, `htmlcov/` | Bytecode, build/test caches — not source |
| `dist/`, `build/` | Build artifacts — reproducible from source |
| `.venv/`, `venv/` | Local virtual environments — `uv sync` recreates them |
| `uv.lock` | **Not ignored — commit it** (reproducible team environments) |
| `.env`, `.env.*` | Local secrets — never committed |
| `!.env.example` | Exception: the example template is committed |
| `*.pem`, `*.key` | Private key material — never committed |
| `.DS_Store`, `.idea/`, `.vscode/` | OS/editor noise |

If you add a new generated directory or local file type, add it to
`.gitignore` with a comment explaining why — and keep `uv.lock` tracked.

## Backlog sync

`TODO.md` and `ISSUES.md` are two views of the same backlog. They must stay
in sync:

- Any new issue, status change, or acceptance-criteria change in one must be
  reflected in the other in the same commit.
- New work goes in TODO.md first; mirror it into ISSUES.md (GitHub-issue
  style) with the next available issue number.
- Update the `Last synced` line in both files when you change either.
- Never close an issue in one file without closing it in the other.

## Team workflow

1. One git repo holds `cases/*.json` — clone it per machine.
2. Point each config at their clone (`cases_repo = "~/osint-cases"`).
3. Commit/push cases as you work; one file per case keeps merges clean.
4. Audit logs stay local.
