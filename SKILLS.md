# SKILLS.md — skills for this project

Project skills live in `.agents/skills/<name>/SKILL.md` and are discovered by
the harness from this directory. This index lists what is available and when
to use it.

## osinator-cli

**When**: editing this repository, adding adapters, running lookups, or
managing cases/reports.

**Location**: `.agents/skills/osinator-cli/SKILL.md`

**Covers**: setup (`uv sync`), CLI commands, adding a new source adapter,
API key storage, the shared repo git workflow, the ethics gate + audit
logging, the case schema contract, and the local/internet test split.

**Key rules**: never bypass `BaseAdapter.run()`; never disable the ethics
gate or audit log; never commit secrets, audit logs, or case files.

## Version bumps & releases

**Rule: every version bump must be tagged in the git repository.** A version
bump without a tag is not a release — never skip the tag.

The version is single-sourced in `src/osinator/__init__.py` (`__version__`);
`pyproject.toml` reads it via hatch's dynamic version. The one literal version
to keep in sync is the man page (`man/osinator.1`, `.TH` header) — update it
alongside `__version__` on every bump. To release: bump `__version__` (and the
man page header), run `uv lock && uv sync`, run `uv run pytest`, commit
(`chore: bump version to X.Y.Z`), then tag the bump commit with an annotated
tag `vX.Y.Z`. Never tag without bumping the version; never hand-edit
`uv.lock`. Never push releases or tags — leave all pushes to the project
owner. Full steps in `AGENTS.md` → "Releases".

## Backlog sync

`TODO.md` and `ISSUES.md` are mirrors of each other — keep both updated in
the same change. Full rule in `AGENTS.md` → "Backlog sync".

## How to add a skill

1. Create `.agents/skills/<name>/SKILL.md` with frontmatter
   (`name`, `description`, optional `license`/`metadata`).
2. Put the routing description first — it determines when the harness loads
   the skill.
3. Keep supporting files (scripts, references) alongside the skill and use
   relative paths from the skill directory.
4. Add an entry to this index.

## .gitignore conditions (summary)

Ignored: bytecode/caches, build artifacts, virtual environments, local
secrets (`.env`, `*.pem`, `*.key`), OS/editor noise. **Not ignored**:
`uv.lock` (committed for reproducibility) and `.env.example` (committed
exception). Full table in `AGENTS.md`.
