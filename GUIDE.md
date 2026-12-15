# osinator — Instructional Guide

A hands-on walkthrough of the CLI: from setup to a real investigation, using a
throwaway git cases repo you can clean away at any time. Every example below
is exercised by `tests/test_examples.py` against a `git_cases_repo` fixture —
the same structure this guide describes — so what you see is what the tool
does.

## 1. Setup

```bash
uv sync                       # creates .venv, installs pinned deps + osinator editable
uv run osinator --help        # should print help including the version
```

To use the CLI from anywhere (not just inside the repo), install it as a uv
tool:

```bash
uv tool install --editable .  # executable lands in ~/.local/bin (on PATH)
```

Check the environment at any time:

```bash
osinator config show
```

Optional — enable tab-completion for your shell (bash/zsh), then restart the
terminal:

```bash
osinator --install-completion
```

## 2. Config and the ethics gate

osinator reads `~/.config/osinator/config.toml` (or `$OSINATOR_CONFIG`). The
shape:

```toml
cases_repo = "~/osinator-cases"
audit_log = "~/.local/state/osinator/audit.jsonl"

[ethics]
enabled = true

[ethics.sources]
dns = true                   # opt in per source
```

The ethics gate is **not** optional: no adapter runs unless the gate is
enabled *and* the source is opted in. Lookups that fail the gate exit 3.

## 3. A throwaway cases repo (the fixture)

Tests and examples never touch a real repo — they use a fixture that creates
a throwaway git repo in `/tmp` and cleans it up afterwards:

```python
@pytest.fixture
def git_cases_repo(tmp_path):
    repo = tmp_path / "cases"
    repo.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
    subprocess.run(["git", "add", "."], cwd=repo, check=True)
    subprocess.run(
        ["git", "-c", "user.name=Test", "-c", "user.email=test@example.com",
         "commit", "-q", "--allow-empty", "-m", "init"],
        cwd=repo, check=True,
    )
    yield repo
    shutil.rmtree(repo, ignore_errors=True)
```

It leaves a usable, git-initialized repo — `cases/` + `attachments/` +
`.git` — exactly the shape a real cases repo has. Use it for examples,
illustrations, and anything that needs a real cases repo; never a persistent
one.

A config pointed at that repo (`cases_repo = "<tmp>/cases"`) is all the tool
needs.

### Command-line equivalent

The same throwaway repo is available from the CLI:

```bash
osinator example-cases                 # creates /tmp/osinator-examples (git repo, example cases)
OSINATOR_CONFIG=/tmp/osinator-examples.toml osinator case list
osinator example-cases --clean          # removes the repo, config, and audit log
```

`--path` chooses a different location; it refuses to overwrite an existing repo.

## 4. A worked example: "Acme investigation"

Every step below is what `tests/test_examples.py` runs. Use the same flow for
your own cases.

### Create a case

```bash
osinator case new --title "Acme investigation" --target acme.com \
    --tag infra --tag vpn --status open
```

```
Created case a1b2c3d4 -> <repo>/cases/a1b2c3d4.json
```

Cases are schema-validated JSON files — `id`, `title`, `target`, `owner`,
`created_at`/`updated_at`, `tags`, `status`, `notes`, `attachments`,
`entities`, `evidence`. `tags`/`status`/`notes`/`attachments` are additive
and optional, so files written before they existed still validate.

### Attach raw evidence

```bash
osinator case attach a1b2c3d4 ./acme-report.txt
```

Files are stored **content-addressed** in `<repo>/attachments/<sha256>` —
the SHA-256 is the storage key, so attaching the same content twice stores
and records it once.

```bash
osinator case attachments a1b2c3d4      # list them
```

### Notes

```bash
osinator case notes a1b2c3d4 --set "Initial notes"
osinator case notes a1b2c3d4 --append "Follow-up"
osinator case notes a1b2c3d4            # view
```

### Search and filter

```bash
osinator case search --tag infra
osinator case search --target acme --owner alice --json
```

Filters: `--target`/`--owner`/`--title` (substring, case-insensitive),
`--id` (exact), `--tag` (exact, case-insensitive, AND).

### Export and import (portable bundle)

```bash
osinator case export a1b2c3d4 --out bundle.zip
```

The bundle is a zip: `case.json` + `attachments/<sha256>`. Import on another
machine:

```bash
osinator case import bundle.zip          # refuses to overwrite; --force to overwrite
```

Import validates the case against the schema, verifies every attachment's
SHA-256, and refuses to overwrite an existing case unless `--force` is given.

## 5. Reports

```bash
osinator case report a1b2c3d4                       # Markdown to stdout
osinator case report a1b2c3d4 --out report.md
osinator case report a1b2c3d4 --format html --out report.html
osinator case report a1b2c3d4 --format pdf          # writes <case-id>.pdf
osinator case report a1b2c3d4 --format csv          # entities + evidence as CSV
osinator case report a1b2c3d4 --template tpl.md.j2  # custom Markdown template
osinator case bundle a1b2c3d4                       # evidence bundle (zip)
```

HTML output is self-contained (inline CSS, no external assets) and renders
offline. PDF output requires the optional `weasyprint` dependency — install
with `pip install 'osinator[pdf]'` (or `pip install weasyprint`); without it,
`--format pdf` fails with a clear message.

Custom Markdown templates (Jinja2, context: `case`) can be passed with
`--template` or set once in the config (`[report] template`). They apply to
Markdown only — HTML/PDF keep the built-in templates.

`case bundle` writes a self-contained evidence bundle: `report.md`,
`report.html`, `case.json`, the raw attachments, and the audit-log entries
tied to the case (`audit.jsonl`). The audit log stays local; bundling it is
an explicit act — decide before sharing what the bundle contains.

## 6. Lookups (ethics-gated, audited)

```bash
osinator lookup --source dns --query acme.com --case a1b2c3d4
```

Every outbound query is logged to the audit log **before** it fires. The audit
log is local-only, never in the shared cases repo, and never disableable.

## 7. The shared repo workflow

Cases live in a separate git repo shared with your team. Pulls are
fast-forward only; never merges or rebases implicitly.

### 7.1 Making the cases repo a git repo (first time)

A config that points at a plain directory is not a shared repo yet — it has
no history and no remote. `osinator repo init` does the setup for you:

```bash
osinator repo init                          # git init + initial commit at cases_repo
osinator repo init --remote <your-remote>   # ...and wire it as 'origin'
```

It creates the directory (plus `cases/` and `attachments/`) if missing, runs
`git init`, makes an initial commit, and — with `--remote` — wires `origin`.
It is local-only: wiring a remote never pushes. Publish the initial commit
with `git -C <repo> push -u origin HEAD`; after that, `osinator repo push`
handles everyday changes.

Prefer an existing team repo? Clone it instead of creating one:

```bash
git clone <your-remote> ~/osinator-cases
```

Point `cases_repo` in the config at the clone (`~/osinator-cases`), one clone
per machine, and commit/push cases as you work. One file per case keeps
merges clean. Audit logs never go in this repo — they stay local.

### 7.2 Verifying the setup

Once the repo is a git repo, confirm the whole chain works:

```bash
osinator doctor                    # the "cases repo is a git repository" check must PASS
osinator repo status               # clean (or: your uncommitted changes)
osinator case list                 # your cases appear
```

If `doctor` still fails, the `cases_repo` path in the config does not match
where the repo actually lives — fix the config, not the repo.

### 7.3 Using the repo

```bash
osinator repo status
osinator repo pull
osinator repo push
```

Commit/push cases as you work — one file per case keeps merges clean.

## 7.4 Doctor — sanity check

`osinator doctor` is a local, no-network checklist of your setup: Python
version, git on PATH, config file parses, cases repo exists and is a git
repository, audit log parent writable, ethics gate, source opt-ins, API key
resolution, case files validate, and repo git status. Hard failures exit 1;
soft issues warn. It is the first thing to run when something looks wrong.

```bash
osinator doctor
```

## 8. Testing

```bash
uv run pytest               # local tests (default; no network)
uv run pytest -m internet   # live API tests (need keys where applicable)
```

The local suite is the gate. Tests use fakes, temp dirs, `httpx.MockTransport`,
and the `git_cases_repo` fixture — never the network, never a real repo.

## 9. Versioning

The version is single-sourced in `src/osinator/__init__.py` (`__version__`).
To bump: edit it, `uv lock && uv sync`, `uv run pytest`, commit
(`chore: bump version to X.Y.Z`), tag the bump commit with an annotated tag
`vX.Y.Z`. Never tag without bumping; never push without being asked.
