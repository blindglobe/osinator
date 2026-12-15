# osinator

Single-person CLI for OSINT investigations, built to extend to small
coordinated teams. Local-first, JSON-based, ethics-gated, fully audited.

The main audience for this is me.  I have a few ideas for challenges
where this will be very useful in support of "the good girls and
guys". A secondary reason is to up-skill my mediocre python skills.  A
third reason is to justify my OSINT experience.  a fourth reason is
because learning is fun, and fun is important.

## What it does

- **Cases** — named investigations stored as JSON files in a **separate
  configurable git repository** (shared with teammates via git).
- **Adapters** — pluggable, read-only sources (DNS, breach checks, etc.).
  Every adapter is ethics-gated and audited at the boundary.
- **Reports** — render any case as Markdown, HTML, or PDF (evidence + provenance).
- **Audit log** — mandatory, local-only JSONL; every outbound query is logged
  before it fires. Cannot be disabled, only relocated.

## Install

Requires Python 3.14+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync          # creates .venv, installs pinned deps, installs osinator editable
```

The dependency tree is pinned in `uv.lock` — commit it and teammates get
identical environments with `uv sync`.

External packages installed automatically: `typer`, `rich`, `httpx`,
`jinja2`, `jsonschema`, `keyring`. External tools you need: `git` (for the
shared case repo).

## Setup

```bash
osinator config init          # writes ~/.config/osinator/config.toml
```

Edit the config:

```toml
cases_repo = "/path/to/osinator-cases"   # separate git repo for case sharing

[ethics]
enabled = true

[ethics.sources]
dns = true                 # opt in per source
```

Then `osinator repo init` initializes the cases repo as a git repo; add
`--remote <your-shared-repo>` to wire the shared remote. Add `.gitignore`
entries for anything sensitive before committing.

### Shell completion

`osinator` ships tab-completion (Typer built-in) for bash and zsh:

```bash
osinator --install-completion    # install for the current shell
osinator --show-completion       # print the script instead, to customize
```

Restart the terminal afterwards. Completion covers commands, subcommands, and
options — e.g. `osinator case <TAB>` lists the case subcommands.

## Usage

```bash
osinator config show                                  # effective config
osinator case new --title "Acme investigation" --target acme.com
osinator case list
osinator case search --target acme.com            # filter by target/owner/title/id/tag
osinator case search --owner alice --json
osinator case search --tag infra --tag vpn        # case must carry all tags
osinator case notes <case-id>                    # view notes
osinator case notes <case-id> --append "second line"
osinator lookup --source dns --query acme.com --case <case-id>
osinator case report <case-id>                        # Markdown to stdout
osinator case report <case-id> --out report.md
osinator case report <case-id> --format html --out report.html
osinator case report <case-id> --format pdf            # requires the pdf extra
osinator case report <case-id> --format csv            # entities + evidence as CSV
osinator case report <case-id> --template tpl.md.j2    # custom Markdown template
osinator case bundle <case-id>                         # evidence bundle (zip)
```

### Tags & status

Cases carry optional `tags` (free-form labels) and a `status`
(`open` | `closed` | `archived`, default `open`). They are additive to the
schema — case files written before this change (without the fields) still
validate; `search` treats missing tags/status as empty/`open`.

```bash
osinator case new --title "Acme investigation" --target acme.com \
    --tag infra --tag vpn --status open
osinator case search --tag infra
```

Changing the schema is a breaking change for teammates — see
`src/osinator/schema/case.schema.json`.

### Notes

Cases carry an optional free-text `notes` field (schema-validated, optional —
legacy case files without it still validate). Use `case notes` to view or
edit it: `--set` replaces, `--append` appends a line, `--clear` empties it.

```bash
osinator case notes <case-id>
osinator case notes <case-id> --set "first line"
osinator case notes <case-id> --append "second line"
osinator case notes <case-id> --clear
osinator case attach <case-id> <file>            # content-addressed raw evidence
osinator case attachments <case-id>
osinator case export <case-id>                  # portable bundle (case.json + attachments)
osinator case import <bundle.zip>
osinator example-cases                          # throwaway git cases repo in /tmp (--clean to remove)
osinator doctor                                 # environment/config sanity check
```

### Attachments

Raw evidence files are stored content-addressed in `<cases_repo>/attachments/<sha256>` —
the file's SHA-256 is the storage key, so the same content attached twice is stored once
and recorded once. Each case records `attachments: [{sha256, filename, size, attached_at}]`
(additive, optional in the schema).

```bash
osinator case attach <case-id> ./report.txt
osinator case attachments <case-id>
```

### Export / import

`case export` writes a portable bundle — `case.json` plus the raw attachments
(`attachments/<sha256>`) — as a zip. `case import` extracts it into the
configured cases repo: it validates the case against the schema, verifies
every attachment's SHA-256, and refuses to overwrite an existing case unless
`--force` is given.

```bash
osinator case export <case-id> --out bundle.zip
osinator case import bundle.zip          # or --force to overwrite
```

### Evidence bundle

`case bundle` writes a self-contained investigation artifact — the rendered
reports, the raw attachments, the case JSON, and the audit-log entries tied
to the case:

```bash
osinator case bundle <case-id>                    # writes <case-id>-bundle.zip
osinator case bundle <case-id> --out bundle.zip
```

Zip contents: `report.md`, `report.html`, `case.json`, `attachments/<sha256>`
for every recorded attachment, and `audit.jsonl` with this case's audit
entries. Because it carries `case.json` + attachments, the bundle also
imports cleanly with `case import` (extra members are ignored). The audit
log stays local — bundling it is an explicit act; decide before sharing what
the bundle contains.

### CSV export & custom report templates

`--format csv` exports the case's entities and evidence as CSV — one record
per row (`record_type,source,query,fetched_at,type,value,notes,data`; entity
rows fill type/value/notes, evidence rows fill source/query/fetched_at plus
the raw evidence JSON in `data`).

Markdown reports can use a custom Jinja2 template (context: `case`) — either
per-run or via config:

```bash
osinator case report <case-id> --template my-template.md.j2
```

```toml
[report]
template = "/path/to/my-template.md.j2"
```

Custom templates apply to Markdown only; HTML/PDF always use the built-in
templates so output stays self-contained and predictable.

### API keys

Keys live in the OS keyring (never the repo, never the config file).

```bash
osinator config set-key hibp          # prompts for the key (or --value)
osinator config keys                  # show configured key names (not values)
osinator config unset-key hibp        # delete from the keyring
```

The config may also name an env var per key — `[api_keys] hibp = "HIBP_API_KEY"`
— which takes precedence over the keyring. See [KEYS.md](KEYS.md) for the full
list of key-requiring adapters and step-by-step setup.

### RDAP adapter

`rdap` looks up domain/IP ownership via RDAP (free, read-only; the modern
replacement for WHOIS). Domains and IPs are detected automatically.

```bash
# edit config: [ethics.sources] rdap = true
osinator lookup --source rdap --query example.com --case <case-id>
osinator lookup --source rdap --query 8.8.8.8 --case <case-id>
```

### Subdomain enumeration adapter

`subdomains` enumerates subdomains from certificate-transparency logs via
crt.sh (free, read-only; no API key). Domains are matched case-insensitively,
wildcards included (`*.example.com`), deduplicated and sorted. Note crt.sh can
be slow — this adapter uses a 60s timeout.

```bash
# edit config: [ethics.sources] subdomains = true
osinator lookup --source subdomains --query example.com --case <case-id>
```

Evidence shape:

```json
{
  "query": "example.com",
  "type": "domain",
  "subdomains": ["*.example.com", "example.com", "mail.example.com", "www.example.com"],
  "count": 4
}
```

### ASN/geo lookup adapter

`asn-geo` resolves an IP address to its ASN, organization, and geolocation via
[ipwho.is](https://ipwho.is) (free, read-only; no API key).

```bash
# edit config: [ethics.sources] asn-geo = true
osinator lookup --source asn-geo --query 8.8.8.8 --case <case-id>
```

Requires an IP address (not a hostname). Evidence shape:

```json
{
  "query": "8.8.8.8",
  "type": "ip",
  "asn": 15169,
  "org": "Google LLC",
  "isp": "Google LLC",
  "country": "United States",
  "country_code": "US",
  "region": "California",
  "city": "San Jose",
  "latitude": 37.3393939,
  "longitude": -121.8949553,
  "timezone": "America/Los_Angeles"
}
```

### Threat-intel feeds

Two read-only feeds for URL reputation lookups:

- **`urlhaus`** — abuse.ch's malicious-URL database. Free with a free
  Auth-Key (registration at [abuse.ch](https://abuse.ch/)); the key is stored
  via `osinator config set-key urlhaus` (or an env var named in the config).
- **`otx`** — AlienVault OTX general indicator lookup. No API key required.

```bash
# edit config: [ethics.sources] urlhaus = true / otx = true
osinator lookup --source urlhaus --query https://example.com/malware.exe --case <case-id>
osinator lookup --source otx --query https://example.com --case <case-id>
```

Both require a full URL (`http://` or `https://`). `urlhaus` evidence shape:

```json
{
  "query": "https://example.com/malware.exe",
  "type": "url",
  "status": "ok",
  "id": "105821",
  "urlhaus_reference": "https://urlhaus.abuse.ch/url/105821/",
  "url_status": "online",
  "host": "example.com",
  "date_added": "2019-01-19 01:33:26 UTC",
  "last_online": null,
  "threat": "malware_download",
  "blacklists": {"spamhaus_dbl": "abused_legit_malware", "surbl": "listed"},
  "tags": ["emotet", "epoch2"]
}
```

`status` is the API's `query_status` (`ok`, `no_results`, ...). `otx` evidence shape:

```json
{
  "query": "https://example.com",
  "type": "url",
  "domain": "example.com",
  "hostname": "Unavailable",
  "validation": [{"name": "Whitelisted domain", "source": "whitelist", "message": "..."}],
  "pulse_count": 1,
  "pulses": [{"name": "Phishing URL reported by C M", "tags": ["phishing", "dashboard"], "modified": "2026-11-22T23:50:07.527000"}],
  "false_positive_count": 0,
  "alexa": "http://www.alexa.com/siteinfo/example.com",
  "whois": "http://whois.domaintools.com/example.com"
}
```

### GitHub adapter

`github` searches public repositories via the GitHub search API (free,
read-only; no API key at low volume — unauthenticated requests are limited to
10 req/min). Note: this searches repositories, not code — code search requires
an authenticated token.

```bash
# edit config: [ethics.sources] github = true
osinator lookup --source github --query cli --case <case-id>
```

Evidence shape:

```json
{
  "query": "cli",
  "type": "repository",
  "total_count": 2478729,
  "incomplete_results": false,
  "items": [
    {
      "full_name": "cli/cli",
      "description": "GitHub CLI",
      "stargazers_count": 70000,
      "forks_count": 6000,
      "open_issues_count": 800,
      "language": "Go",
      "html_url": "https://github.com/cli/cli",
      "created_at": "2016-10-01T00:00:00Z",
      "updated_at": "2026-11-01T00:00:00Z"
    }
  ]
}
```

### Breach database adapter

`breach-db` checks an account against HaveIBeenPwned's breached-account API.

```bash
osinator config set-key hibp          # store the key
# edit config: [ethics.sources] breach-db = true
osinator lookup --source breach-db --query victim@example.com --case <case-id>
```

Exits with a clear error if the key is missing. Returns the breach list
(name, domain, date, count, data classes) or `{"breached": false}` on a 404.

### Shared repo workflow

```bash
osinator repo init                    # first time: make the cases repo a git repo
osinator repo init --remote <url>     # ...and wire 'origin' (local only; never pushes)
osinator repo status                  # clean, or changed files
osinator repo pull                    # fast-forward pull (never merges implicitly)
osinator repo push                    # commit local changes and push
osinator repo push --message "add evidence"
```

## Entity extraction

`osinator extract` pulls emails, domains, URLs, and IPs out of free text —
local, no network (unless `--file` points at an `http(s)://` URL).

```bash
osinator extract "Contact alice@acme.example.com at https://acme.example.com/login"
osinator extract --file notes.txt
osinator extract --file file:///path/to/notes.txt
osinator extract --file https://example.com/page      # fetches (audited)
osinator extract --file notes.txt --json              # machine-readable
```

- `--file` accepts a plain path, a `file://` URL, or an `http(s)://` URL.
  Use this for a file collected earlier (e.g. downloaded via curl/wget) or a
  source from outside the public internet — plain paths and `file://` URLs
  are local reads, no audit entry.
- `http(s)://` fetches are logged to the audit log (`query` / `query-ok` /
  `query-error`), same discipline as adapters. They are **not** ethics-gated —
  the ethics gate applies to adapter sources, not to analysis.
- The extractor is a regex heuristic: results are candidates for human review,
  not ground truth. Domains are extracted from the full text (including
  domains inside emails and URLs); a filename like `report.pdf` can match as a
  "domain"; a URL containing a nested URL is matched as a single URL.
- Emails are lowercased and deduplicated; domains are lowercased and
  deduplicated; IPs are validated (IPv4 and IPv6); every category is sorted.

## Entity normalization & dedup

`osinator case entities <case_id>` derives a merged entity list from a case's
evidence — the same entity appearing across sources becomes one entity with
full provenance. Nothing is stored back into the case file; the view is
derived.

```bash
osinator case entities <case_id>          # table + provenance
osinator case entities <case_id> --json   # machine-readable
```

Normalization rules:

- **emails**: trimmed, lowercased
- **domains**: lowercased, trailing dot stripped, leading `*.` wildcard prefix
  stripped, leading `www.` stripped
- **urls**: scheme and host lowercased, default ports dropped (80/http,
  443/https), fragment dropped, trailing slash dropped when the path is empty
  (non-empty trailing slashes are kept); path and query are preserved as-is
- **ips**: canonical form via `ipaddress` (IPv6 compressed, IPv4 dotted quad)

Entities merge on (type, normalized value); raw variants and provenance
are kept. Known limitation: extraction and normalization are heuristics —
results are candidates for human review.

## Provenance model

`osinator case provenance <case_id>` builds the provenance model for a case:
the merged entity list with structured provenance records, stored as a
local-only sidecar — never in the shared cases repo, same discipline as the
audit log. The case file itself is unchanged (the schema is not modified).

```bash
osinator case provenance <case_id>          # table + stored path
osinator case provenance <case_id> --json   # machine-readable document
```

Each provenance record is built and validated by
`provenance.structured_record()`:

- `source` — adapter name (as recorded in the case evidence)
- `query` — the query that produced the evidence
- `fetched_at` — ISO-8601, canonicalized to UTC
- `evidence_index` — position of the evidence item in the case file
- `extraction` — `"query"` or `"data"` — which half of the evidence produced
  the entity

**Merge key**: `(type, normalized value)` — via `normalize.merge_key()`.
Provenance is a set of distinct records, one per
`(source, query, fetched_at, evidence_index, extraction)`, so distinct
evidence items never collapse into one record. Distinct-source
corroboration is **computed** from the provenance list
(`provenance.corroboration(entity)`), never stored — so the merge key never
has to change when confidence scoring (#8) lands.

Provenance is stored in `$XDG_STATE_HOME/osinator/provenance/<case_id>.json`
(override with the `provenance_dir` config key). The stored document is
rebuilt on demand and can be regenerated at any time; it is never the source
of truth.

Storage is deliberately local-only and derived. A structured record
references the evidence item by index; a content hash (sha256 of the
canonical evidence JSON) is the natural upgrade when integrity work
(Epic 10) lands.

## Confidence scoring

`osinator case provenance <case_id>` scores each finding (a merged entity) by
source trust + consistency — computed live, never stored in the sidecar.

**Source trust tiers** (`provenance.SOURCE_TIERS`; unknown sources → low 0.3):

| Tier | Sources |
|---|---|
| high (0.9) | `rdap`, `asn-geo` — authoritative registries / geo |
| medium (0.6) | `dns`, `subdomains`, `github`, `urlhaus`, `otx`, `breach-db` — passive observation / corroborating signals |
| low (0.3) | anything else (unknown source) |

**Formula** (`provenance.score_entity()`):

```
trust       = max tier across the finding's provenance records
distinct    = distinct source count (corroboration)
data_factor = 1.0 if any record was extracted from evidence data
              0.5 if the entity only appears in query text
score       = min(1.0, trust * data_factor + 0.1 * (distinct - 1))
```

Query-text-only findings are capped by the data factor — the query is often
the case target, not evidence. A finding is as strong as its strongest
supporting source (never an average), and each additional independent source
adds +0.1, capped at 1.0.

**Bands**: high ≥ 0.8 · medium ≥ 0.5 · low < 0.5.

## Timeline view

`osinator case timeline <case_id>` shows the case's evidence in chronological
order — derived from the case file, never stored. Entries are sorted by
`fetched_at` (UTC instant); entries with an unparseable timestamp are kept
at the end, in original order. The original evidence index is preserved.

```bash
osinator case timeline <case_id>          # table
osinator case timeline <case_id> --json   # machine-readable
```

## Graph export

`osinator case graph <case_id>` exports the case's graph — entities →
evidence → sources — derived from the case file, never stored.

```bash
osinator case graph <case_id>                      # DOT to stdout
osinator case graph <case_id> --format json        # JSON to stdout
osinator case graph <case_id> --output graph.dot   # DOT to a file
```

Nodes: `entity:<type>:<value>` (kind: entity), `evidence:<index>` (kind:
evidence), `source:<name>` (kind: source). Edges: entity → evidence
(`found-in`, with the extraction context) and evidence → source
(`produced-by`). Output is deterministic — nodes are sorted (entities by
type/value, evidence by index, sources alphabetically) and edges by
(from, to, kind).

## Audit log

Every outbound query is logged to a local-only JSONL file — mandatory, never
disableable, only relocatable. It is never written to the shared cases repo.

**Where**: `$XDG_STATE_HOME/osinator/audit.jsonl` (falling back to
`~/.local/state/osinator/audit.jsonl` when `XDG_STATE_HOME` is unset). Override
with `audit_log` in the config file:

```toml
audit_log = "/path/to/audit.jsonl"
```

`osinator config show` prints the effective path.

**Format** — one JSON object per line, UTC ISO-8601 timestamp:

```json
{"ts": "2026-12-11T08:16:05+00:00", "action": "query", "source": "dns", "query": "example.com", "detail": "case=abc123"}
```

- `action` — `query` (before the request fires), `query-ok` (after success), or
  `query-error` (after failure; `detail` holds the error message).
- `source` — adapter name (`dns`, `rdap`, `subdomains`, `breach-db`, ...).
- `query` — the raw query string as passed to the adapter.
- `detail` — `case=<id>` when the lookup ran against a case, else empty; on
  error, `case=<id> | <exception message>` when run against a case, else the
  exception message.

**Reading** — it's plain JSONL; any JSON-aware tool works. With `jq`:

```bash
tail -f ~/.local/state/osinator/audit.jsonl                 # live tail
jq -c 'select(.source == "subdomains")' ~/.local/state/osinator/audit.jsonl   # one source
jq -c 'select(.action == "query-error")' ~/.local/state/osinator/audit.jsonl  # failures
```

There is no `osinator audit` command yet — the log is read directly (or via
`jq`). If you need compliance reporting, that's a planned feature (see
TODO.md, Epic 6 — audit retention + `osinator audit export`).

## Adding an adapter

1. Create `src/osinator/adapters/my_source.py`:

```python
from .base import BaseAdapter

class MySourceAdapter(BaseAdapter):
    name = "my-source"
    category = "passive-api"

    def fetch(self, query: str) -> dict:
        return self.client.get("https://example.com/api", params={"q": query}).json()
```

2. Register it in `src/osinator/adapters/__init__.py`:

```python
ADAPTERS = {a.name: a for a in (DnsAdapter, MySourceAdapter)}
```

3. Opt in in your config: `[ethics.sources] my-source = true`.

The base class enforces the ethics gate and writes the audit entry before
`fetch()` runs — no adapter can bypass either.

## Ethics & compliance

- `[ethics] enabled = true` (default) gates every source.
- A source runs **only** if listed `true` in `[ethics.sources]` — explicit
  per-source opt-in.
- The gate is enforced in `BaseAdapter.run()`, not per-command, so no code
  path can bypass it.
- Audit log is **mandatory**: one JSONL entry per query (`query`,
  `query-ok`, or `query-error`). Location is configurable, disabling is not —
  see [Audit log](#audit-log) for the path and format.
- API keys are never stored in the repo — they live in the OS keyring, or in
  an env var named in the config (`[api_keys] name = "MY_API_KEY"`). The
  config never holds a key value.

## CI

GitHub Actions (`.github/workflows/ci.yml`): test matrix (ubuntu + macOS,
Python 3.14), `ruff check`, `mypy`, plus the internet-marked tests weekly
and on demand. Local tests are the gate on every push/PR.

## Tests

```bash
uv run pytest               # local tests only (default)
uv run pytest -m internet   # tests that hit live APIs (skipped without keys)
```

Local tests use fakes, temp dirs, and `httpx.MockTransport` — no network, no
real keychain, no real git remotes (a local bare repo stands in for one).
Internet tests are marked `internet` and deselected by default.

## JSON schema

Case files are validated against `src/osinator/schema/case.schema.json`
(draft 2020-12) on load and on save. It is the interchange contract for
teammates' case files.

## Team workflow

1. One git repo holds `cases/*.json` — clone it on each machine.
2. Each teammate points their config at their clone:
   `cases_repo = "~/osinator-cases"`.
3. Commit/push cases as you work. Merge conflicts are rare (one file per
   case) but do resolve with `git` as usual.
4. Audit logs stay local — they never go in the shared repo.

## Man page

A basic roff man page lives at `man/osinator.1`:

```bash
man ./man/osinator.1        # view from the repo
```

Copy it onto your `MANPATH` (e.g. `~/.local/share/man/man1/`) to enable
`man osinator`. Its header version is kept in sync with `__version__` on
every bump — see `AGENTS.md` → "Releases". Full walkthrough: `GUIDE.md`.

## Layout

```
src/osinator/
├── cli.py              # typer app: config, case, repo, lookup
├── config.py           # config loading + ethics gate defaults
├── keys.py             # API key storage (OS keyring)
├── repo.py             # git status/pull/push for the shared cases repo
├── audit.py            # mandatory JSONL audit log
├── extract.py          # entity extraction from free text (emails, domains, URLs, IPs)
├── normalize.py        # normalization/dedup of evidence (with provenance)
├── provenance.py       # provenance model storage (local sidecar)
├── timeline.py         # chronological evidence view
├── graph.py            # entities → evidence → sources graph export (JSON/DOT)
├── case.py             # case model, JSON storage, schema validation
├── report.py           # Jinja2 → Markdown / HTML / PDF / CSV (+ custom templates)
├── bundle.py           # evidence bundle: reports + attachments + audit trail
├── adapters/
│   ├── base.py         # BaseAdapter: ethics gate + audit + run()
│   ├── example_dns.py  # example: passive DNS-over-HTTPS
│   ├── rdap.py         # domain/IP ownership via RDAP
│   ├── breach_db.py    # breached-account check (HIBP)
│   ├── subdomains.py   # subdomain enumeration via CT logs (crt.sh)
│   ├── asn_geo.py      # IP geolocation/ASN via ipwho.is
│   ├── urlhaus.py      # malicious-URL lookup (abuse.ch)
│   ├── otx.py          # AlienVault OTX URL indicator lookup
│   ├── github.py       # public repository search (GitHub)
│   └── __init__.py     # registry
└── schema/
    └── case.schema.json
tests/                  # local tests (default) + internet-marked tests
```
