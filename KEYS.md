# API keys

Adapters that need a key are configured via the **OS keyring** (service name
`osinator`) or via an **environment variable named in the config file** — never
in the repo, the config file, or tests. `Config.api_key()` resolves keys with
the following precedence:

1. The env var named in the config (`[api_keys] name = "ENV_VAR"`) — if set,
   its value wins.
2. The OS keyring (`osinator config set-key <name>`).

`osinator config keys` shows which key *names* are configured (never values).
Keys stored in the keyring are not enumerable — the command lists config-named
env vars only.

## Adapters that need a key

| Adapter | Key name | Where to get it | Env var (optional) |
|---|---|---|---|
| `breach-db` | `hibp` | [haveibeenpwned.com/API/Key](https://haveibeenpwned.com/API/Key) — free registration | `HIBP_API_KEY` |
| `urlhaus` | `urlhaus` | [abuse.ch authentication portal](https://abuse.ch/) — free Auth-Key | `URLHAUS_AUTH_KEY` |

Adapters that need **no key**: `dns`, `rdap`, `subdomains`, `asn-geo`, `otx`,
`github`.

## Steps: obtain and add a key

### 1. `breach-db` (HIBP)

1. Go to [haveibeenpwned.com/API/Key](https://haveibeenpwned.com/API/Key) and
   request a free key (email registration).
2. Add it to the OS keyring:

   ```bash
   osinator config set-key hibp
   # prompts (hidden) for the key — or pass --value for non-interactive use
   ```

   Alternatively, name an env var in `~/.config/osinator/config.toml` and
   export it:

   ```toml
   [api_keys]
   hibp = "HIBP_API_KEY"
   ```

   ```bash
   export HIBP_API_KEY=<your-key>
   ```

3. Opt in and run:

   ```bash
   # [ethics.sources] breach-db = true
   osinator lookup --source breach-db --query victim@example.com --case <case-id>
   ```

### 2. `urlhaus` (abuse.ch)

1. Register for a free Auth-Key at the
   [abuse.ch authentication portal](https://abuse.ch/).
2. Add it to the OS keyring:

   ```bash
   osinator config set-key urlhaus
   ```

   Alternatively, name an env var in the config and export it:

   ```toml
   [api_keys]
   urlhaus = "URLHAUS_AUTH_KEY"
   ```

   ```bash
   export URLHAUS_AUTH_KEY=<your-auth-key>
   ```

3. Opt in and run:

   ```bash
   # [ethics.sources] urlhaus = true
   osinator lookup --source urlhaus --query https://example.com/malware.exe --case <case-id>
   ```

## Managing keys

```bash
osinator config keys          # list configured key names (never values)
osinator config set-key <name> [--value <value>]   # store in the OS keyring
osinator config unset-key <name>                   # delete from the OS keyring
osinator config show          # effective config (prints audit_log, ethics, api_keys)
```

## Troubleshooting

- `requires an API key — run 'osinator config set-key <name>' ...` — no key
  resolved for that adapter. Check the env var (`osinator config keys`), or
  store the key with `osinator config set-key <name>`.
- Key set but not picked up — the config-named env var takes precedence over
  the keyring; an unset env var named in the config falls back to the keyring.
  Unset the env var or fix the config.
- Keys never appear in `osinator config keys` output, in the repo, or in
  tests — that is intentional.
