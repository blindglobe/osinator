# Issues — GitHub-issue-style backlog

Mirror of `TODO.md` — **keep in sync**. Every issue here must exist in TODO.md
and vice versa; status changes must propagate both ways. See AGENTS.md →
"Backlog sync".

**Last synced**: 2026-12-15

---

## Done (v0.1.0)

### #0 — Baseline release: v0.1.0
**Labels**: epic, release
**Status**: closed
**Description**: Initial release — cases, pluggable adapters (passive DNS, RDAP, HIBP breach-db), Markdown reports, mandatory audit log, keyring key storage, git workflow, local/internet test split (36 local + 3 internet-marked), v0.1.0 tag.
**Acceptance criteria**: all met — ✅

### #42 — Rename osint → osinator
**Labels**: epic, release
**Status**: closed
**Description**: Rename product to avoid name-space clashing. Package, CLI, config dir, keyring service, env var, skill renamed; discipline term "OSINT" kept.
**Acceptance criteria**: all met — ✅ (`2e0f72f`)

## Done (v0.2.0)

### #50 — Example-cases command
**Labels**: epic, ux
**Status**: closed
**Description**: `osinator example-cases` — throwaway git cases repo in /tmp with example cases (`--clean` to remove).
**Acceptance criteria**:
- [x] Command creates the throwaway repo + example cases; `--clean` removes it
- [x] Tests (tests/test_examples.py, CLI tests); documented in README + GUIDE

---

## Epic 1 — Broaden collection

### #1 — RDAP/WHOIS adapter
**Labels**: epic, collection
**Status**: closed
**Description**: Domain/IP ownership lookup via RDAP (free, read-only).
**Acceptance criteria**:
- [x] Adapter subclasses `BaseAdapter`, registered in `ADAPTERS`
- [x] Ethics opt-in (`[ethics.sources] rdap = true`)
- [x] Local tests via `httpx.MockTransport`
- [x] Internet-marked live test

### #2 — Certificate-transparency subdomain enumeration
**Labels**: epic, collection
**Status**: closed
**Description**: Enumerate subdomains from CT logs (free, read-only).
**Acceptance criteria**:
- [x] Adapter registered; ethics opt-in
- [x] Local + internet tests
- [x] Evidence shape documented in README

### #3 — ASN/geo lookup
**Labels**: epic, collection
**Status**: closed
**Description**: ASN/geo for an IP via a free public API.
**Acceptance criteria**:
- [x] Adapter registered; ethics opt-in
- [x] Local + internet tests

### #4 — Threat-intel feeds (URLhaus, AlienVault OTX)
**Labels**: epic, collection
**Status**: closed
**Description**: Free, read-only threat-intel lookups (URLhaus, OTX).
**Acceptance criteria**:
- [x] Adapter registered; ethics opt-in (urlhaus, otx)
- [x] Local + internet tests

### #5 — GitHub/code-search adapter
**Labels**: epic, collection
**Status**: closed
**Description**: Public repo/code search at low volume, no auth.
**Acceptance criteria**:
- [x] Adapter registered; ethics opt-in
- [x] Local + internet tests
- [x] README evidence shape

## Epic 2 — Enrichment & analysis

### #6 — Entity extraction from free text
**Labels**: epic, analysis
**Status**: closed
**Description**: Extract emails, domains, URLs, IPs from notes/evidence text.
**Acceptance criteria**:
- [x] `osinator extract` command (plain path, file:// URL, http(s):// URL)
- [x] Unit tests with golden fixtures

### #7 — Normalization/dedup of evidence
**Labels**: epic, analysis
**Status**: closed
**Description**: Same entity across sources → one entity with provenance.
**Acceptance criteria**:
- [x] Normalization rules documented (README + normalize.py docstring)
- [x] Dedup tested (tests/test_normalize.py, CLI test)

### #8 — Confidence/provenance scoring
**Labels**: epic, analysis
**Status**: closed
**Description**: Score each finding by source trust + consistency.
**Acceptance criteria**:
- [x] Scoring rules documented (README + provenance.py docstring)
- [x] Tests (tests/test_provenance.py — tiers, formula, bands, corroboration)

### #9 — Timeline view
**Labels**: epic, analysis
**Status**: closed
**Description**: Chronological evidence view per case.
**Acceptance criteria**:
- [x] `osinator case timeline <id>` (table + `--json`)
- [x] Derived from evidence (not stored) — tests/test_timeline.py

### #10 — Graph export (JSON/DOT)
**Labels**: epic, analysis
**Status**: closed
**Description**: Entities → evidence → sources graph export.
**Acceptance criteria**:
- [x] JSON and DOT output (`osinator case graph <id> [--format dot|json] [--output PATH]`)
- [x] Tests (tests/test_graph.py)

## Epic 3 — Case UX & storage

### #11 — Case search/filter
**Labels**: epic, ux
**Status**: closed
**Description**: `osinator case search --tag`, `--target`.
**Acceptance criteria**:
- [x] `case search` command with filter flags (`--target`, `--owner`, `--title`, `--id`, `--tag`, `--json`)
- [x] Tests (CLI + unit)

### #12 — Notes/annotations per case
**Labels**: epic, ux
**Status**: closed
**Description**: Free-text notes per case, schema-validated.
**Acceptance criteria**:
- [x] Optional `notes` field in schema (additive, non-breaking; legacy files still validate)
- [x] `case notes` command (`--set` / `--append` / `--clear`)
- [x] Schema change documented (README); tests

### #13 — Tags, status
**Labels**: epic, ux
**Status**: closed
**Description**: Tags + open/closed/archived status.
**Acceptance criteria**:
- [x] Schema extension (additive: optional `tags` + `status`; legacy files still validate)
- [x] `case new --tag`/`--status`; `case search --tag`; status column in list/search
- [x] Schema change documented (README); tests

### #14 — Raw evidence attachments
**Labels**: epic, ux
**Status**: closed
**Description**: Content-addressed raw evidence files in the cases repo.
**Acceptance criteria**:
- [x] `case attach` / `case attachments` commands
- [x] Content-addressed storage (`attachments/<sha256>`), deduped by hash
- [x] Schema extension (additive, optional) documented; tests

### #15 — Case export/import
**Labels**: epic, ux
**Status**: closed
**Description**: Portable bundle (JSON + evidence zip).
**Acceptance criteria**:
- [x] `case export` / `case import` commands (round-trip)
- [x] Schema validation + attachment hash verification on import
- [x] Refuses to overwrite existing case unless `--force`
- [x] Tests

## Epic 4 — Reporting & output

Keep reporting basic, fast, simple, and in character with the CLI's simple
Python nature — no heavy dashboard frameworks here. Interactive dashboarding
is parked in Epic 11 (future).

### #16 — HTML and PDF reports
**Labels**: epic, reporting
**Status**: closed
**Description**: Jinja2 → HTML; PDF via weasyprint/wkhtmltopdf.
**Acceptance criteria**:
- [x] `--format md|html|pdf` (md default, backwards-compatible)
- [x] Tests (HTML render, escaping, self-contained, CLI paths; PDF error path)
**Note**: HTML is self-contained (inline CSS, no external assets). PDF is an
optional extra (`osinator[pdf]` → weasyprint); without it `--format pdf` exits
with a clear message.

### #17 — CSV export
**Labels**: epic, reporting
**Status**: closed
**Description**: CSV export of entities/evidence.
**Acceptance criteria**:
- [x] `--format csv` on `case report` — one record per row (`record_type,source,query,fetched_at,type,value,notes,data`); entity rows fill type/value/notes, evidence rows fill source/query/fetched_at + raw evidence JSON in `data`
- [x] Tests (header, entity/evidence rows, empty case, quoting, CLI stdout + --out)

### #18 — Custom report templates
**Labels**: epic, reporting
**Status**: closed
**Description**: User-configurable report templates.
**Acceptance criteria**:
- [x] Template path config — `[report] template` in config.toml, or `--template` per run (Markdown format only; HTML/PDF keep built-in templates)
- [x] Tests (option + config paths, missing-template error, --template with html/pdf/csv exits 2)

### #19 — Evidence bundle
**Labels**: epic, reporting
**Status**: closed
**Description**: Zip of report + raw evidence + audit trail.
**Acceptance criteria**:
- [x] `osinator case bundle <case-id> [--out]` — zip with report.md, report.html, case.json, attachments/<sha256>, and audit.jsonl (this case's entries); bundle also imports cleanly via `case import`
- [x] Tests (contents, missing attachment exits 1, default out name, audit filtering)

## Epic 5 — Automation & watchlists

### #20 — Watchlists
**Labels**: epic, automation
**Status**: open
**Description**: `osinator watch --domain acme.com --alert breach-db` → re-check + notify.
**Acceptance criteria**: watch config; tests (mocked)

### #21 — Batch lookup
**Labels**: epic, automation
**Status**: open
**Description**: `osinator lookup --file targets.txt`.
**Acceptance criteria**: file input; tests

### #22 — Config-driven pipelines
**Labels**: epic, automation
**Status**: open
**Description**: lookup → enrich → report in one command.
**Acceptance criteria**: pipeline config; tests

### #23 — Scheduled runs
**Labels**: epic, automation
**Status**: open
**Description**: cron/systemd scheduling — tool stays simple.
**Acceptance criteria**: docs; no tool-side scheduler

## Epic 6 — Team hardening

### #24 — Case ownership/assignment
**Labels**: epic, team
**Status**: open
**Description**: Owner/assignment in the schema.
**Acceptance criteria**: schema extension documented; tests

### #25 — `--mine` / `--unassigned` filters
**Labels**: epic, team
**Status**: open
**Description**: Case list filters.
**Acceptance criteria**: flags; tests

### #26 — Merge-conflict-aware workflow
**Labels**: epic, team
**Status**: open
**Description**: Case locking or clearer conflict docs.
**Acceptance criteria**: docs; tests or lock behavior

### #27 — Audit log retention + export
**Labels**: epic, team, compliance
**Status**: open
**Description**: Retention policy + `osinator audit export`.
**Acceptance criteria**: export command; tests

### #28 — PII handling + retention policy docs
**Labels**: epic, team, compliance
**Status**: open
**Description**: Document PII handling and retention.
**Acceptance criteria**: docs

## Epic 7 — Quality & distribution

### #29 — CI test matrix + lint + mypy
**Labels**: epic, quality
**Status**: closed
**Description**: GitHub Actions: local + internet-marked tests, ruff, mypy.
**Acceptance criteria**:
- [x] CI workflow: test matrix (ubuntu + macos, py3.14), ruff lint, mypy typecheck, internet tests (weekly/manual)
- [x] ruff configured (py314, line-length 160) and clean
- [x] mypy configured (python_version 3.14) and clean
- [x] Python 3.14 minimum across repo (pyproject, README, AGENTS.md, doctor)

### #30 — Shell completions
**Labels**: epic, quality
**Status**: closed
**Description**: `osinator --install-completion`.
**Acceptance criteria**:
- [x] works for bash/zsh — Typer built-in; completion protocol tested for both (tests/test_completion.py)
- [x] docs — README + GUIDE

### #31 — Man page / richer help
**Labels**: epic, quality
**Status**: closed
**Description**: Man page or richer `--help`.
**Acceptance criteria**:
- [x] docs — basic roff man page at `man/osinator.1`, references GUIDE.md; renders via `man`

### #32 — PyPI publishing
**Labels**: epic, release
**Status**: on-hold
**Description**: Versioned releases + PyPI.
**Acceptance criteria**: publish workflow; docs
**Note**: On permanent hold until at least v1.0.0 (decision 2026-12-15). Revisit at v1.0.0.

### #33 — `osinator doctor`
**Labels**: epic, quality
**Status**: closed
**Description**: Environment/config sanity check.
**Acceptance criteria**:
- [x] `doctor` command — Python/git/config/repo/audit-log/ethics/API-keys/case-file checks
- [x] Exits 1 on hard failure (missing repo, not a git repo, unparseable config); warns on soft issues
- [x] Tests (fail on missing repo, fail on non-git repo, pass on valid setup, ethics-disabled warning)

### #48 — Automate cases repo setup
**Labels**: epic, quality
**Status**: closed
**Description**: Automate the manual git-init/remote-wiring of the cases repo (see GUIDE.md §7.1) — `osinator repo init` or similar.
**Acceptance criteria**:
- [x] Command/flow that initializes the cases repo as a git repo and wires a remote — `osinator repo init [--remote URL]` (local-only; never pushes)
- [x] `osinator doctor` passes after the command runs (tested)
- [x] Docs updated (README + GUIDE); tests (test_repo.py + test_cli.py)

## Epic 8 — Local LLM interface

### #34 — LLM as registered adapter
**Labels**: epic, llm
**Status**: open
**Description**: LLM as a `BaseAdapter` — ethics-gated, audited.
**Acceptance criteria**: adapter registered; ethics opt-in; audited

### #35 — Local model via Ollama/MLX
**Labels**: epic, llm
**Status**: open
**Description**: No case data leaves the machine.
**Acceptance criteria**: docs; config

### #36 — `osinator ask` / `summarize` / `extract`
**Labels**: epic, llm
**Status**: open
**Description**: Read-only analysis commands.
**Acceptance criteria**: commands; tests (mocked model)

### #37 — PII discipline
**Labels**: epic, llm, compliance
**Status**: open
**Description**: Local-only by default; hosted API only when explicitly configured.
**Acceptance criteria**: config + docs

## Epic 9 — LoRA training pipeline (later)

### #38 — Dataset prep from verified cases
**Labels**: epic, llm, training
**Status**: open
**Description**: First-party data, consent/PII rules.
**Acceptance criteria**: prep script; docs

### #39 — MLX training (out of runtime)
**Labels**: epic, llm, training
**Status**: open
**Description**: Apple Silicon training in `train/`.
**Acceptance criteria**: train/ layout; docs

### #40 — Holdout evaluation
**Labels**: epic, llm, training
**Status**: open
**Description**: Verified-case holdout set.
**Acceptance criteria**: eval script; docs

### #41 — Detection-only decoys
**Labels**: epic, llm, training, compliance
**Status**: open
**Description**: Decoys = false positives and false negatives for training. How they will be used is still to be defined. Generation is out of scope.
**Acceptance criteria**: definition confirmed (decoys = FP/FN for training — done; usage TBD); tests

---

## Epic 10 — Integrity & confidentiality (future)

### #43 — Sign case records on save; verify on load
**Labels**: epic, integrity
**Status**: open
**Description**: Sign case files on save (sidecar `.sig`, no schema change); verify signatures on load.
**Acceptance criteria**: sign on save; verify on load; sidecar format documented; tests

### #44 — Sign audit log entries
**Labels**: epic, integrity
**Status**: open
**Description**: Sign audit log entries (or a periodic digest) for tamper-evidence — pairs with Epic 6 retention/export.
**Acceptance criteria**: signatures on entries; verification tooling; tests

### #45 — Encrypt audit log (optional)
**Labels**: epic, integrity
**Status**: open
**Description**: Optional, opt-in encryption of the audit log (local-only) — protects queries/targets at rest.
**Acceptance criteria**: opt-in config; GPG or age; docs; tests

### #46 — Encrypt case records (optional, team-phase)
**Labels**: epic, integrity
**Status**: open
**Description**: Optional, opt-in encryption of case files (GPG or age) — team-phase; key distribution is the hard part.
**Acceptance criteria**: opt-in config; envelope format documented; team key distribution docs; tests

### #47 — Key management docs
**Labels**: epic, integrity, docs
**Status**: open
**Description**: Document GPG/age key management — home dir, OS keyring integration, team key distribution.
**Acceptance criteria**: docs; key-management commands or examples; tests

## Epic 11 — Interactive Dashboarding (future)

### #49 — Plotly (express) with embedded plotly.js
**Labels**: epic, dashboarding
**Status**: open
**Description**: Self-contained, offline interactive HTML dashboards via Plotly(express) with embedded plotly.js. Parked as future work — separate from Epic 4's basic reporting (which stays light and Pythonic).
**Acceptance criteria**: self-contained HTML (embedded JS, no CDN); opens offline; tests

## Epic 12 — Resilience & rate limiting

### #51 — Retry with backoff for flaky sources
**Labels**: epic, resilience
**Status**: open
**Description**: Retry with backoff + jitter for flaky sources (crt.sh, OTX) — addresses the known crt.sh instability.
**Acceptance criteria**: retry policy per adapter; tests via `httpx.MockTransport`

### #52 — Per-source rate limiting + response cache
**Labels**: epic, resilience
**Status**: open
**Description**: Per-source rate limiting and a local response cache with TTL so re-runs don't re-hit APIs.
**Acceptance criteria**: rate-limit config; cache TTL config; tests

### #53 — Doctor: source health / cache state
**Labels**: epic, resilience, quality
**Status**: open
**Description**: `osinator doctor` check: last-known source health / cache state.
**Acceptance criteria**: doctor check; tests

## Epic 13 — Cross-case intelligence

### #54 — Cross-case pivot view
**Labels**: epic, analysis
**Status**: open
**Description**: Pivot view: entities that appear in multiple cases — `osinator case pivot <entity>`.
**Acceptance criteria**: pivot command; tests

### #55 — Cross-case dedup index
**Labels**: epic, analysis
**Status**: open
**Description**: Cross-case dedup index (content-addressed, rebuildable, local-only) — builds on Epic 2 normalization; no schema change.
**Acceptance criteria**: index build/rebuild; local-only; tests

## Epic 14 — Config & schema hardening

### #56 — Config schema validation
**Labels**: epic, quality, config
**Status**: open
**Description**: Validate `config.toml` against a JSON schema (like case files) with a helpful error message.
**Acceptance criteria**: schema file; validation on load; tests

### #57 — `osinator config check` + migration docs
**Labels**: epic, quality, config
**Status**: open
**Description**: `osinator config check` (or fold into `doctor`); migration path + docs when the config schema evolves (version field).
**Acceptance criteria**: check command; docs; tests

## Epic 15 — Chain-of-custody export

### #58 — Custody bundle export
**Labels**: epic, compliance, reporting
**Status**: open
**Description**: Legal-grade bundle: evidence + audit trail + signatures + hash manifest — `osinator case export --custody`, reusing #19's bundle mechanics.
**Acceptance criteria**: custody export command; manifest; tests

### #59 — Custody bundle verification
**Labels**: epic, compliance
**Status**: open
**Description**: Verify command that checks hashes/signatures of a received bundle.
**Acceptance criteria**: verify command; tests

## Epic 16 — Watchlist notifications

### #60 — Notification targets
**Labels**: epic, automation, notifications
**Status**: open
**Description**: Webhook/email notification targets for Epic 5 watchlist alerts; config-driven destinations.
**Acceptance criteria**: destination config; tests (mocked)

### #61 — Audited, ethics-gated delivery
**Labels**: epic, automation, notifications, compliance
**Status**: open
**Description**: Delivery audited and ethics-gated like lookups (no silent outbound calls); secrets via keyring only.
**Acceptance criteria**: audit entries for deliveries; ethics gate; tests

## Current status

- Shipped: v0.3.0 (tagged `v0.3.0`) — cases, adapters (DNS, RDAP, subdomain
  enumeration, ASN/geo, URLhaus, OTX, GitHub), entity extraction
  (`osinator extract`), normalization/dedup of evidence
  (`osinator case entities`), confidence scoring
  (`osinator case provenance`), timeline view (`osinator case timeline`),
  graph export (`osinator case graph`), Markdown/HTML/PDF/CSV reports, audit log, keyring
  storage, git workflow, case search/filter, notes, tags/status, raw
  evidence attachments, export/import, example-cases command. v0.2.0 adds CI
  (test matrix + ruff + mypy) and a Python 3.14 minimum; v0.2.1 adds HTML/PDF
  reports (#16); v0.3.0 completes Epic 4 — CSV export (#17), custom report
  templates (#18), evidence bundle (#19).
- Tests: 189 local + 8 internet-marked (local tests are the gate)
- In progress: none — Epic 4 complete (#16–#19); Epic 7 complete except on-hold PyPI (#32)
- Next step: Epic 12 (resilience & rate limiting, #51–#53), then Epic 5 (automation); #32 (PyPI) is on hold until v1.0.0.
- Known issue: crt.sh is flaky (intermittent 502s / read timeouts) — the
  internet-marked subdomain test is unreliable; local tests are the gate.

## Open questions

- [x] How many Epic 1 adapters before enrichment starts? — resolved: Epic 1 done with 5 (past the 3–4 cap)
- [x] Where does the graph/timeline live? — resolved: derived from evidence, not stored in case JSON
- [x] What does "decoys" mean for Epic 9? — resolved: false positives and false negatives for training; how they will be used is still to be defined. Generation is out of scope.
