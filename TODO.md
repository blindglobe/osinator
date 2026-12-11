# TODO — tracked backlog

Status legend: `⬜` not started · `🟡` in progress · `✅` done

Keep this file and `ISSUES.md` in sync — every item added, changed, or
completed in one must be reflected in the other. See AGENTS.md → "Backlog sync".

**Last synced**: 2026-12-11

---

## Current status

- **Shipped**: v0.1.0 (tagged `3e8e3d1`) — cases, adapters (passive DNS, RDAP,
  HIBP breach-db), Markdown reports, audit log, keyring key storage, git
  workflow, tests (36 local + 3 internet-marked)
- **Done since v0.1.0**: RDAP/WHOIS adapter (`bdd31c4`), rename
  osint → osinator (`2e0f72f`), certificate-transparency subdomain
  enumeration (`7f168bc`), ASN/geo lookup (`4e0e653`), threat-intel feeds
  (URLhaus, OTX) (`fcdc64a`), GitHub repo search
- **In progress**: Epic 1 — Broaden collection (5 of 5 done — next: Epic 2 enrichment)
- **Next step**: Epic 2 — entity extraction from free text (first enrichment item)
  (cap at 3–4 adapters before enrichment starts)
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

## Epic 1 — Broaden collection

- ✅ RDAP/WHOIS adapter (domain/IP ownership)
- ✅ Certificate-transparency subdomain enumeration
- ✅ ASN/geo lookup
- ✅ Threat-intel feeds (URLhaus, AlienVault OTX — free, read-only)
- ✅ GitHub/code-search adapter (public repos, no auth needed at low volume)

## Epic 2 — Enrichment & analysis

- ⬜ Entity extraction from free text (emails, domains, URLs, IPs)
- ⬜ Normalization/dedup of evidence (same entity across sources → one entity with provenance)
- ⬜ Confidence/provenance scoring per finding
- ⬜ Timeline view of a case (chronological evidence)
- ⬜ Graph export (JSON/DOT) — entities → evidence → sources

## Epic 3 — Case UX & storage

- ⬜ Case search/filter (`osinator case search --tag`, `--target`)
- ⬜ Notes/annotations per case
- ⬜ Tags, status (open/closed/archived)
- ⬜ Raw evidence attachments (content-addressed, in the cases repo)
- ⬜ `osinator case export` / `import` (portable bundle: JSON + evidence zip)

## Epic 4 — Reporting & output

- ⬜ HTML and PDF reports (Jinja2 → HTML; PDF via weasyprint or wkhtmltopdf)
- ⬜ CSV export of entities/evidence
- ⬜ Custom report templates
- ⬜ Evidence bundle (zip: report + raw evidence + audit trail)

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

- 🟡 Versioned release v0.1.0 (done) — remaining: CI test matrix, lint (ruff), type check (mypy), shell completions, man page, PyPI publishing, `osinator doctor`
- ⬜ CI: test matrix (local + internet-marked), lint, mypy
- ⬜ Shell completions (`osinator --install-completion`)
- ⬜ Man page / richer `--help`
- ⬜ Versioned releases + PyPI publishing
- ⬜ `osinator doctor` — environment/config sanity check

## Epic 8 — Local LLM interface

- ⬜ LLM as a registered adapter (ethics-gated, audited)
- ⬜ Local model via Ollama/MLX — no case data leaves the machine
- ⬜ `osinator ask` / `osinator summarize` / `osinator extract` — read-only analysis
- ⬜ PII discipline: local-only by default; hosted API only when explicitly configured

## Epic 9 — LoRA training pipeline (later)

- ⬜ Dataset prep from verified cases (first-party data, consent/PII rules)
- ⬜ MLX training (Apple Silicon) — out of runtime, in `train/`
- ⬜ Holdout evaluation (verified-case holdout set)
- ⬜ Detection-only decoys (classify synthetic/fabricated records) — **open question**: confirm decoy definition before building

## Open questions

- [ ] How many Epic 1 adapters before enrichment starts? (cap at 3–4)
- [ ] Where does the graph/timeline live? (derived from evidence vs. inside case JSON — propose: derived)
- [ ] What does "decoys" mean for Epic 9? (detection/classification vs. generation — generation is out of scope)
