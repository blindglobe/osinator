# TODO — tracked backlog

Status legend: `⬜` not started · `🟡` in progress · `✅` done · `⏸️` on hold

Keep this file and `ISSUES.md` in sync — every item added, changed, or
completed in one must be reflected in the other. See AGENTS.md → "Backlog sync".

**Last synced**: 2026-12-15

---

## Current status

- **Shipped**: v0.3.0 (tagged `v0.3.0`) — cases, adapters (passive DNS, RDAP,
  subdomain enumeration, ASN/geo, URLhaus, OTX, GitHub), entity extraction
  (`osinator extract`), normalization/dedup of evidence
  (`osinator case entities`), confidence scoring
  (`osinator case provenance`), timeline view (`osinator case timeline`),
  graph export (`osinator case graph`), Markdown/HTML/PDF/CSV reports, audit log, keyring
  key storage, git workflow, case search/filter, notes, tags/status, raw
  evidence attachments, export/import, example-cases command. v0.2.0 adds CI
  (test matrix + ruff + mypy) and a Python 3.14 minimum; v0.2.1 adds HTML/PDF
  reports (#16); v0.3.0 completes Epic 4 — CSV export (#17), custom report
  templates (#18), evidence bundle (#19).
- **Tests**: 189 local + 8 internet-marked (local tests are the gate)
- **In progress**: none — Epic 4 complete (#16–#19); Epic 7 complete except on-hold PyPI (#32)
- **Next step**: Epic 12 (resilience & rate limiting, #51–#53), then Epic 5 (automation); #32 (PyPI) is on hold until v1.0.0.
- **Known issue**: crt.sh is flaky (intermittent 502s / read timeouts) — the
  internet-marked subdomain test is unreliable and must be deselected by
  default; local tests are the gate.

## Done (v0.1.0)

- ✅ Cases — JSON files, schema-validated, shared via separate git repo
- ✅ Adapters — passive DNS, RDAP, HIBP breach-db; ethics-gated, audited, pluggable
- ✅ Markdown reports
- ✅ Audit log (mandatory, local-only)
- ✅ API key storage (OS keyring, env-var fallback)
- ✅ Git status/pull/push workflow for the shared cases repo
- ✅ Tests — 36 local + 3 internet-marked, local/internet split
- ✅ v0.1.0 tagged
- ✅ Rename osint → osinator (avoid name-space clashing)

## Done (v0.2.0)

- ✅ Example-cases command (#50) (`osinator example-cases`) — throwaway git cases repo in /tmp with example cases, `--clean` to remove

## Done (v0.2.1)

- ✅ HTML and PDF reports (#16) — `osinator case report --format md|html|pdf`; HTML self-contained, PDF via optional `osinator[pdf]` extra

## Epic 1 — Broaden collection

- ✅ RDAP/WHOIS adapter (domain/IP ownership)
- ✅ Certificate-transparency subdomain enumeration
- ✅ ASN/geo lookup
- ✅ Threat-intel feeds (URLhaus, AlienVault OTX — free, read-only)
- ✅ GitHub/code-search adapter (public repos, no auth needed at low volume)

## Epic 2 — Enrichment & analysis

- ✅ Entity extraction from free text (emails, domains, URLs, IPs)
- ✅ Normalization/dedup of evidence (same entity across sources → one entity with provenance)
- ✅ Confidence/provenance scoring per finding
- ✅ Timeline view of a case (chronological evidence)
- ✅ Graph export (JSON/DOT) — entities → evidence → sources

## Epic 3 — Case UX & storage

- ✅ Case search/filter (`osinator case search --target`, `--owner`, `--title`, `--id`, `--tag`)
- ✅ Notes/annotations per case
- ✅ Tags, status (open/closed/archived)
- ✅ Raw evidence attachments (content-addressed, in the cases repo)
- ✅ `osinator case export` / `import` (portable bundle: JSON + evidence zip)

## Epic 4 — Reporting & output

Keep reporting basic, fast, simple, and in character with the CLI's simple
Python nature — no heavy dashboard frameworks here. Interactive dashboarding
is parked in Epic 11 (future).

- ✅ HTML and PDF reports (Jinja2 → HTML; PDF via weasyprint or wkhtmltopdf) (#16)
- ✅ CSV export of entities/evidence — `case report --format csv` (#17)
- ✅ Custom report templates — `[report] template` config or `--template` (Markdown only) (#18)
- ✅ Evidence bundle — `case bundle`: reports + raw attachments + case.json + this case's audit entries (#19)

## Epic 5 — Automation & watchlists

- ⬜ Watchlists: `osinator watch --domain acme.com --alert breach-db` → re-check + notify
- ⬜ Batch lookup: `osinator lookup --file targets.txt`
- ⬜ Config-driven pipelines (lookup → enrich → report in one command)
- ⬜ Scheduled runs via cron/systemd (tool stays simple; scheduling stays in the OS)

## Epic 6 — Team hardening

- ⬜ Case ownership/assignment in the schema
- ⬜ `osinator case list --mine`, `--unassigned`
- ⬜ Merge-conflict-aware workflow (case locking or clearer conflict docs)
- ⬜ Audit log retention + `osinator audit export` (compliance reporting)
- ⬜ PII handling notes + retention policy docs

## Epic 7 — Quality & distribution

- ✅ Complete except on-hold PyPI (#32) — done: CI (#29), shell completions (#30), doctor (#33), cases-repo init (#48), man page (#31)
- ✅ CI: test matrix (local + internet-marked), lint, mypy
- ✅ Shell completions (`osinator --install-completion`) — bash/zsh, documented + tested (#30)
- ✅ Man page (`man/osinator.1`) — basic roff, references GUIDE.md (#31)
- ⏸️ Versioned releases + PyPI publishing (#32) — on hold until v1.0.0
- ✅ `osinator doctor` — environment/config sanity check
- ✅ Automate cases repo setup (`osinator repo init`) — git init + remote wiring (#48)

## Epic 8 — Local LLM interface

- ⬜ LLM as a registered adapter (ethics-gated, audited)
- ⬜ Local model via Ollama/MLX — no case data leaves the machine
- ⬜ `osinator ask` / `osinator summarize` / `osinator extract` — read-only analysis
- ⬜ PII discipline: local-only by default; hosted API only when explicitly configured

## Epic 9 — LoRA training pipeline (later)

- ⬜ Dataset prep from verified cases (first-party data, consent/PII rules)
- ⬜ MLX training (Apple Silicon) — out of runtime, in `train/`
- ⬜ Holdout evaluation (verified-case holdout set)
- ⬜ Detection-only decoys — false positives and false negatives for training (usage still to be defined)

## Epic 10 — Integrity & confidentiality (future)

- ⬜ Sign case records on save; verify on load (sidecar `.sig`, no schema change)
- ⬜ Sign audit log entries (tamper-evidence)
- ⬜ Encrypt audit log (optional, opt-in)
- ⬜ Encrypt case records (optional, opt-in, team-phase — GPG or age)
- ⬜ Key management docs (GPG home/keyring, team distribution)

## Epic 11 — Interactive Dashboarding (future)

- ⬜ Plotly (express) charts with embedded plotly.js — self-contained,
  offline interactive HTML dashboards (#49). Parked here, separate from
  Epic 4's basic reporting; reporting stays light and Pythonic.

## Epic 12 — Resilience & rate limiting

- ⬜ Retry with backoff + jitter for flaky sources (crt.sh, OTX) (#51)
- ⬜ Per-source rate limiting + local response cache with TTL (#52)
- ⬜ `osinator doctor` check: last-known source health / cache state (#53)
- ⬜ Tests via `httpx.MockTransport` for retry paths (#51–#53)

## Epic 13 — Cross-case intelligence

- ⬜ Pivot view: entities appearing in multiple cases — `osinator case pivot <entity>` (#54)
- ⬜ Cross-case dedup index (content-addressed, rebuildable, local-only) (#55)

## Epic 14 — Config & schema hardening

- ⬜ Validate `config.toml` against a JSON schema (like case files) with a helpful error message (#56)
- ⬜ `osinator config check` / fold into `doctor`; migration path + docs when the schema evolves (#57)

## Epic 15 — Chain-of-custody export

- ⬜ Legal-grade bundle: evidence + audit trail + signatures + hash manifest — `osinator case export --custody` (#58)
- ⬜ Verify command that checks hashes/signatures of a received bundle (#59)

## Epic 16 — Watchlist notifications

- ⬜ Notification targets for Epic 5 watchlist alerts — webhook/email, config-driven (#60)
- ⬜ Delivery audited and ethics-gated like lookups; secrets via keyring only (#61)

## Open questions

- [x] How many Epic 1 adapters before enrichment starts? — resolved: Epic 1 done with 5 (past the 3–4 cap)
- [x] Where does the graph/timeline live? — resolved: derived from evidence, not stored in case JSON
- [x] What does "decoys" mean for Epic 9? — resolved: false positives and false negatives for training; how they will be used is still to be defined. Generation is out of scope.
