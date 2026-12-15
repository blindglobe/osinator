# AGENTS.md — instructions for agents working in this repository

## What this project is

`osinator` — a single-person CLI for OSINT investigations, designed to extend
to small coordinated teams. Python 3.14+, managed with `uv`.

## Setup

```bash
uv sync            # creates .venv, installs pinned deps, installs osinator editable
```

## Commands

```bash
uv run osinator --help
uv run osinator config show
uv run osinator case list
uv run osinator case new --title "..." --target "..."
uv run osinator lookup --source dns --query example.com --case <id>
uv run osinator extract --file notes.txt
uv run osinator case report <id>
uv run osinator repo status
uv run osinator repo pull
uv run osinator repo push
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

- `src/osinator/cli.py` — typer app: `config`, `case`, `repo`, `lookup` commands.
- `src/osinator/config.py` — loads `~/.config/osinator/config.toml` (or `$OSINATOR_CONFIG`);
  exposes `Config` with `cases_repo`, `audit_log`, `ethics`, `api_keys`.
  `api_key()` resolves env var first, then the OS keyring.
- `src/osinator/keys.py` — API key storage in the OS keyring (service `osinator`).
  Keys are never in the repo, the config file, or tests.
- `src/osinator/repo.py` — git status/pull/push for the shared cases repo.
  Pulls are fast-forward only; never merges or rebases implicitly.
- `src/osinator/adapters/base.py` — `BaseAdapter.run()` is the **only** public entry
  point. It enforces the ethics gate and writes the audit entry before
  `fetch()` runs. Never bypass it.
- `src/osinator/adapters/__init__.py` — `ADAPTERS` registry. New sources: subclass
  `BaseAdapter`, implement `fetch()`, register here.
- `src/osinator/case.py` — case model; files validated against
  `src/osinator/schema/case.schema.json` (draft 2020-12) on load and save.
- `src/osinator/report.py` — Jinja2 → Markdown.
- `src/osinator/audit.py` — mandatory JSONL audit log (local-only, relocatable,
  never disableable).

## Non-negotiable rules

1. **Ethics gate**: sources run only when `[ethics] enabled = true` AND the
   source is listed `true` under `[ethics.sources]`. Do not weaken this, add
   bypass flags, or hardcode opt-ins.
2. **Audit log**: every outbound query is logged before it fires. Do not log
   to the shared cases repo; it stays local.
3. **API keys**: never stored in the repo, the config file, or tests. Config
   only names the env var (`[api_keys] name = "ENV_VAR"`) or relies on the
   OS keyring (`osinator config set-key <name>`). Resolve via `Config.api_key()`.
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

## Releases

**Rule: every version bump must be tagged in the git repository.** A version
bump without a tag is not a release — never skip the tag.

The version is single-sourced in
`src/osinator/__init__.py` (`__version__`) — `pyproject.toml` reads it via
hatch's dynamic version. The one literal version to keep in sync is the man
page (`man/osinator.1`, `.TH` header) — update it alongside `__version__` on
every bump.

To bump:

1. Edit `__version__` in `src/osinator/__init__.py` (e.g. 0.1.5 → 0.1.6).
2. Update the version in the `man/osinator.1` `.TH` header to match.
3. Run `uv lock` and `uv sync` to refresh `uv.lock`.
4. Run `uv run pytest` and confirm green.
5. Commit the bump (e.g. `chore: bump version to 0.1.6`).
6. Create an annotated tag `vX.Y.Z` on the bump commit, with a short message
   (e.g. `v0.1.1 — subdomain enumeration adapter`).

Never tag without bumping the version. Do not edit `uv.lock` by hand.
**Never push** releases, tags, or commits yourself — leave all pushes to the
project owner.

## Team workflow

1. One git repo holds `cases/*.json` — clone it per machine.
2. Point each config at their clone (`cases_repo = "~/osinator-cases"`).
3. Commit/push cases as you work; one file per case keeps merges clean.
4. Audit logs stay local.
