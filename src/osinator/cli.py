"""CLI entry point."""
from __future__ import annotations

import json
import os
from pathlib import Path

import typer
from rich.console import Console
from rich.table import Table

from . import __version__, adapters, keys
from . import bundle as bundle_mod
from . import case as case_mod
from . import config as config_mod
from . import doctor as doctor_mod
from . import examples as examples_mod
from . import extract as extract_mod
from . import graph as graph_mod
from . import normalize as normalize_mod
from . import provenance as provenance_mod
from . import repo as repo_mod
from . import report as report_mod
from . import timeline as timeline_mod

app = typer.Typer(
    help=f"Single-person CLI for OSINT investigations. v{__version__}",
    no_args_is_help=True,
)
console = Console()


def _version_callback(value: bool):
    if value:
        console.print(f"osinator {__version__}")
        raise typer.Exit()


@app.callback()
def _main(
    version: bool = typer.Option(
        False,
        "--version",
        help="Show the version and exit.",
        callback=_version_callback,
        is_eager=True,
    ),
):
    """Single-person CLI for OSINT investigations."""

config_app = typer.Typer(help="Configuration and ethics gate")
case_app = typer.Typer(help="Case management")
repo_app = typer.Typer(help="Shared cases repo workflow")
app.add_typer(config_app, name="config")
app.add_typer(case_app, name="case")
app.add_typer(repo_app, name="repo")


def _cfg():
    cfg = config_mod.load()
    if cfg.cases_repo is None:
        console.print(
            "[red]No cases_repo configured.[/red] Run `osinator config init`."
        )
        raise typer.Exit(2)
    return cfg


@config_app.command("init")
def config_init(path: Path | None = typer.Option(None, "--path", help="Config file path")):
    """Write a starter config with the ethics gate enabled."""
    p = path or config_mod.default_config_path()
    if p.exists():
        console.print(f"[yellow]Config already exists:[/yellow] {p}")
        raise typer.Exit(1)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(config_mod.EXAMPLE_CONFIG)
    console.print(f"[green]Wrote[/green] {p}")
    console.print("Edit cases_repo and [ethics.sources] before running lookups.")


@config_app.command("show")
def config_show():
    """Print the effective config."""
    cfg = config_mod.load()
    t = Table(title="Effective config")
    t.add_column("key")
    t.add_column("value")
    t.add_row("path", str(cfg.path))
    t.add_row("cases_repo", str(cfg.cases_repo))
    t.add_row("audit_log", str(cfg.audit_log))
    t.add_row("provenance_dir", str(cfg.provenance_dir))
    t.add_row("ethics.enabled", str(cfg.ethics.enabled))
    t.add_row("ethics.sources", json.dumps(cfg.ethics.sources))
    t.add_row("api_keys", json.dumps(cfg.api_keys))
    console.print(t)


@config_app.command("set-key")
def config_set_key(
    name: str = typer.Argument(..., help="Key name (e.g. hibp)"),
    value: str | None = typer.Option(None, "--value", help="Value (omit to be prompted)"),
):
    """Store an API key in the OS keyring (never in the repo or config file)."""
    value = value or typer.prompt(f"API key for '{name}'", hide_input=True)
    if not value:
        console.print("[red]Empty key — nothing stored.[/red]")
        raise typer.Exit(1)
    keys.set_key(name, value)
    console.print(f"[green]Stored[/green] '{name}' in the OS keyring (service: {keys.SERVICE})")


@config_app.command("unset-key")
def config_unset_key(name: str = typer.Argument(..., help="Key name")):
    """Delete a key from the OS keyring."""
    if keys.delete_key(name):
        console.print(f"[green]Deleted[/green] '{name}'")
    else:
        console.print(f"[yellow]No key stored for[/yellow] '{name}'")


@config_app.command("keys")
def config_keys():
    """Show configured key names (never values)."""
    cfg = config_mod.load()
    if not cfg.api_keys:
        console.print("[yellow]No API key entries configured.[/yellow]")
        console.print("Keys stored in the OS keyring are not enumerable; use `osinator config set-key`.")
        return
    for name, env in cfg.api_keys.items():
        console.print(f"{name} -> env:{env}")


@case_app.command("new")
def case_new(
    title: str = typer.Option(..., help="Case title"),
    target: str = typer.Option(..., help="Investigation target (domain, person, org, IP...)"),
    owner: str | None = typer.Option(None, help="Owner (default: $USER)"),
    tag: list[str] | None = typer.Option(None, "--tag", help="Tag (repeatable)"),
    status: str = typer.Option("open", "--status", help="open | closed | archived"),
):
    """Create a new case in the shared JSON repo."""
    cfg = _cfg()
    owner = owner or os.environ.get("USER", "unknown")
    try:
        case = case_mod.new_case(title=title, target=target, owner=owner, tags=tag, status=status)
    except ValueError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from None
    p = case_mod.save_case(case, cfg.cases_repo)
    console.print(f"[green]Created case[/green] {case['id']} -> {p}")


@case_app.command("list")
def case_list():
    """List cases in the shared repo."""
    cfg = _cfg()
    cases = case_mod.list_cases(cfg.cases_repo)
    if not cases:
        console.print("[yellow]No cases found.[/yellow]")
        return
    t = Table(title="Cases")
    t.add_column("id")
    t.add_column("title")
    t.add_column("target")
    t.add_column("owner")
    t.add_column("status")
    t.add_column("evidence", justify="right")
    for c in cases:
        t.add_row(c["id"], c["title"], c["target"], c["owner"], c.get("status", "open"), str(len(c["evidence"])))
    console.print(t)


@case_app.command("search")
def case_search(
    target: str | None = typer.Option(None, "--target", help="Substring match on target (case-insensitive)"),
    owner: str | None = typer.Option(None, "--owner", help="Substring match on owner (case-insensitive)"),
    title: str | None = typer.Option(None, "--title", help="Substring match on title (case-insensitive)"),
    case_id: str | None = typer.Option(None, "--id", help="Exact case id"),
    tag: list[str] | None = typer.Option(None, "--tag", help="Require tag (repeatable; AND)"),
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON"),
):
    """Search/filter cases in the shared repo."""
    cfg = _cfg()
    cases = case_mod.list_cases(cfg.cases_repo)
    matches = case_mod.search_cases(
        cases, target=target, owner=owner, title=title, case_id=case_id, tags=tag
    )
    if json_output:
        console.print(json.dumps(matches, indent=2), markup=False)
        return
    if not matches:
        console.print("[yellow]No cases found.[/yellow]")
        return
    t = Table(title="Cases")
    t.add_column("id")
    t.add_column("title")
    t.add_column("target")
    t.add_column("owner")
    t.add_column("status")
    t.add_column("evidence", justify="right")
    for c in matches:
        t.add_row(c["id"], c["title"], c["target"], c["owner"], c.get("status", "open"), str(len(c["evidence"])))
    console.print(t)


@case_app.command("notes")
def case_notes(
    case_id: str,
    set_text: str | None = typer.Option(None, "--set", help="Replace the notes with TEXT"),
    append: str | None = typer.Option(None, "--append", help="Append TEXT to the notes"),
    clear: bool = typer.Option(False, "--clear", help="Clear the notes"),
):
    """View or edit free-text notes on a case."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    if clear and (set_text is not None or append is not None):
        console.print("[red]--clear cannot be combined with --set/--append.[/red]")
        raise typer.Exit(2)
    if set_text is not None and append is not None:
        console.print("[red]--set and --append are mutually exclusive.[/red]")
        raise typer.Exit(2)
    if clear:
        case["notes"] = ""
    elif set_text is not None:
        case["notes"] = set_text
    elif append is not None:
        existing = case.get("notes", "").strip()
        case["notes"] = f"{existing}\n{append}" if existing else append
    else:
        notes = case.get("notes", "")
        if not notes:
            console.print("[yellow]No notes.[/yellow]")
            return
        console.print(notes)
        return
    case["updated_at"] = case_mod.now_iso()
    case_mod.save_case(case, cfg.cases_repo)
    console.print(f"[green]Updated notes[/green] for case {case_id}")


@case_app.command("attach")
def case_attach(
    case_id: str,
    path: Path,
):
    """Attach a raw evidence file to a case (content-addressed)."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    try:
        record = case_mod.attach_file(case, path, cfg.cases_repo)
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    case_mod.save_case(case, cfg.cases_repo)
    console.print(f"[green]Attached[/green] {record['filename']} ({record['sha256'][:12]}…, {record['size']} bytes)")


@case_app.command("attachments")
def case_attachments(case_id: str):
    """List a case's raw attachments."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    attachments = case.get("attachments", [])
    if not attachments:
        console.print("[yellow]No attachments.[/yellow]")
        return
    t = Table(title=f"Attachments — case {case_id}")
    t.add_column("sha256")
    t.add_column("filename")
    t.add_column("size", justify="right")
    t.add_column("attached_at")
    for a in attachments:
        t.add_row(a["sha256"][:12] + "…", a["filename"], str(a["size"]), a["attached_at"])
    console.print(t)


@case_app.command("export")
def case_export(
    case_id: str,
    out: Path | None = typer.Option(None, "--out", help="Write the bundle here (default: <id>.zip)"),
):
    """Export a case (JSON + attachments) as a portable bundle."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    out = out or Path(f"{case_id}.zip")
    try:
        case_mod.export_case(case, cfg.cases_repo, out)
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    console.print(f"[green]Exported[/green] case {case_id} -> {out}")


@case_app.command("import")
def case_import(
    bundle: Path,
    force: bool = typer.Option(False, "--force", help="Overwrite an existing case with the same id"),
):
    """Import a portable bundle into the shared cases repo."""
    cfg = _cfg()
    try:
        case = case_mod.import_case(bundle, cfg.cases_repo, force=force)
    except (FileNotFoundError, FileExistsError) as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    except (ValueError, KeyError, json.JSONDecodeError) as exc:
        console.print(f"[red]Invalid bundle:[/red] {exc}")
        raise typer.Exit(1) from None
    console.print(f"[green]Imported[/green] case {case['id']} -> {case_mod.case_path(cfg.cases_repo, case['id'])}")


@case_app.command("report")
def case_report(
    case_id: str,
    format: str = typer.Option("md", "--format", help="Output format: md, html, pdf, or csv"),
    out: Path | None = typer.Option(None, "--out", help="Write to file instead of stdout"),
    template: Path | None = typer.Option(None, "--template", help="Custom Jinja2 Markdown template (md format only)"),
):
    """Render a case as Markdown, HTML, PDF, or CSV."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    fmt = format.lower()
    if template is not None and fmt != "md":
        console.print("[red]--template applies to Markdown reports only[/red] (not html/pdf/csv).")
        raise typer.Exit(2)
    if fmt == "md":
        tpl = template or cfg.report_template
        try:
            text = report_mod.render(case, template=tpl)
        except FileNotFoundError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from None
        if out:
            out.write_text(text)
            console.print(f"[green]Wrote[/green] {out}")
        else:
            console.print(text)
        return
    if fmt == "csv":
        text = report_mod.render_csv(case)
        if out:
            out.write_text(text)
            console.print(f"[green]Wrote[/green] {out}")
        else:
            console.print(text, markup=False, highlight=False)
        return
    if fmt == "html":
        text = report_mod.render_html(case)
        if out:
            out.write_text(text)
            console.print(f"[green]Wrote[/green] {out}")
        else:
            console.print(text, markup=False, highlight=False)
        return
    if fmt == "pdf":
        out = out or Path(f"{case_id}.pdf")
        try:
            data = report_mod.render_pdf(case)
        except RuntimeError as exc:
            console.print(f"[red]{exc}[/red]")
            raise typer.Exit(1) from None
        out.write_bytes(data)
        console.print(f"[green]Wrote[/green] {out}")
        return
    console.print(f"[red]Unknown format:[/red] {format!r} (expected 'md', 'html', 'pdf', or 'csv')")
    raise typer.Exit(2)


@case_app.command("bundle")
def case_bundle(
    case_id: str,
    out: Path | None = typer.Option(None, "--out", help="Write the bundle here (default: <id>-bundle.zip)"),
):
    """Build an evidence bundle: reports + raw attachments + audit trail."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    out = out or Path(f"{case_id}-bundle.zip")
    try:
        bundle_mod.build_bundle(case, cfg.cases_repo, cfg.audit_log, out)
    except FileNotFoundError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    console.print(f"[green]Bundled[/green] case {case_id} -> {out}")
    console.print("[dim]Includes report.md, report.html, case.json, attachments/, and this case's audit entries.[/dim]")


@case_app.command("entities")
def case_entities(
    case_id: str,
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON"),
):
    """Normalize and dedup entities across a case's evidence (with provenance)."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    entities = normalize_mod.entities_for_case(case)
    if json_output:
        console.print(json.dumps(entities, indent=2), markup=False)
        return
    if not entities:
        console.print("[yellow]No entities found in evidence.[/yellow]")
        return
    t = Table(title=f"Entities — case {case_id}")
    t.add_column("type")
    t.add_column("value")
    t.add_column("variants", justify="right")
    t.add_column("sources")
    for e in entities:
        sources = sorted({p["source"] for p in e["provenance"]})
        t.add_row(e["type"], e["value"], str(len(e["variants"])), ", ".join(sources))
    console.print(t)
    for e in entities:
        console.print(f"[bold]{e['type']}: {e['value']}[/bold]")
        for p in e["provenance"]:
            console.print(
                f"  <- {p['source']} (query: {p['query']}, fetched: {p['fetched_at']}, "
                f"evidence #{p['evidence_index']}, extraction: {p['extraction']})"
            )


@case_app.command("provenance")
def case_provenance(
    case_id: str,
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON"),
):
    """Build, store, and show the provenance model for a case.

    Derived from the case's evidence; stored as a local-only sidecar (never
    in the shared cases repo).
    """
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    entities = provenance_mod.build_provenance(case)
    doc = provenance_mod.build_provenance_doc(case_id, entities)
    stored = provenance_mod.save_provenance(doc, cfg.provenance_dir)
    if json_output:
        console.print(json.dumps(doc, indent=2), markup=False)
        return
    if not doc["entities"]:
        console.print("[yellow]No entities found in evidence.[/yellow]")
        return
    t = Table(title=f"Provenance — case {case_id}")
    t.add_column("type")
    t.add_column("value")
    t.add_column("variants", justify="right")
    t.add_column("sources")
    t.add_column("records", justify="right")
    t.add_column("score", justify="right")
    t.add_column("band")
    for e in doc["entities"]:
        sources = sorted({p["source"] for p in e["provenance"]})
        sc = provenance_mod.score_entity(e)
        t.add_row(
            e["type"],
            e["value"],
            str(len(e["variants"])),
            ", ".join(sources),
            str(len(e["provenance"])),
            f"{sc['score']:.2f}",
            sc["band"],
        )
    console.print(t)
    console.print(f"[dim]Stored[/dim] {stored}")


@case_app.command("timeline")
def case_timeline(
    case_id: str,
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON"),
):
    """Show the case's evidence in chronological order (derived, not stored)."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    entries = timeline_mod.timeline_for_case(case)
    if json_output:
        console.print(json.dumps(entries, indent=2), markup=False)
        return
    if not entries:
        console.print("[yellow]No evidence recorded.[/yellow]")
        return
    t = Table(title=f"Timeline — case {case_id}")
    t.add_column("#", justify="right")
    t.add_column("fetched_at")
    t.add_column("source")
    t.add_column("query")
    for e in entries:
        t.add_row(str(e["index"]), e["fetched_at"], e["source"], e["query"])
    console.print(t)


@case_app.command("graph")
def case_graph(
    case_id: str,
    format: str = typer.Option("dot", "--format", help="Output format: dot or json"),
    output: Path | None = typer.Option(None, "--output", help="Write to a file instead of stdout"),
):
    """Export the case's graph: entities → evidence → sources (derived, not stored)."""
    cfg = _cfg()
    case = case_mod.load_case(case_id, cfg.cases_repo)
    graph = graph_mod.graph_for_case(case)
    fmt = format.lower()
    if fmt == "dot":
        text = graph_mod.to_dot(graph)
    elif fmt == "json":
        text = json.dumps(graph, indent=2)
    else:
        console.print(f"[red]Unknown format:[/red] {format!r} (expected 'dot' or 'json')")
        raise typer.Exit(1)
    if output is not None:
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text)
        console.print(f"[green]Wrote[/green] {output}")
    else:
        console.print(text, markup=False)


@repo_app.command("status")
def repo_status():
    """Show the shared cases repo status (clean or changed files)."""
    cfg = _cfg()
    try:
        result = repo_mod.status(cfg.cases_repo)
    except repo_mod.RepoError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    if result == "clean":
        console.print("[green]clean[/green]")
    else:
        console.print(result)


@repo_app.command("pull")
def repo_pull():
    """Fast-forward pull the shared cases repo."""
    cfg = _cfg()
    try:
        result = repo_mod.pull(cfg.cases_repo)
    except repo_mod.RepoError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    console.print(f"[green]Pulled:[/green] {result}")


@repo_app.command("push")
def repo_push(
    message: str | None = typer.Option(None, "--message", "-m", help="Commit message (default: date)"),
):
    """Commit local changes to the shared cases repo and push."""
    cfg = _cfg()
    try:
        result = repo_mod.commit_and_push(cfg.cases_repo, message)
    except repo_mod.RepoError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    console.print(f"[green]Pushed:[/green] {result}")


@repo_app.command("init")
def repo_init(
    remote: str | None = typer.Option(
        None, "--remote", help="Remote URL to wire as 'origin' (local wiring only; never pushes)"
    ),
    path: Path | None = typer.Option(
        None, "--path", help="Cases repo path (default: cases_repo from config)"
    ),
):
    """Initialize the cases repo as a git repo and optionally wire a remote."""
    repo = path if path is not None else _cfg().cases_repo
    try:
        result = repo_mod.init_repo(repo, remote=remote)
    except repo_mod.RepoError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    console.print(f"[green]{result}[/green]")
    if remote:
        console.print(f"Publish the initial commit with: git -C {repo} push -u origin HEAD")


@app.command("example-cases")
def example_cases(
    clean: bool = typer.Option(False, "--clean", help="Remove the example repo and its config"),
    path: Path | None = typer.Option(None, "--path", help="Where to create the repo (default: /tmp/osinator-examples)"),
):
    """Create a throwaway git cases repo in /tmp with example cases."""
    target = path or examples_mod.DEFAULT_REPO
    if clean:
        if examples_mod.clean_example_repo(target):
            console.print(f"[green]Removed[/green] {target}")
        else:
            console.print(f"[yellow]No example repo at[/yellow] {target}")
        return
    try:
        examples_mod.create_example_repo(target)
    except FileExistsError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(1) from None
    cfg = examples_mod.example_config_path(target)
    console.print(f"[green]Created[/green] example cases repo at {target}")
    console.print(f"Config: {cfg}")
    console.print(f"Use it with: OSINATOR_CONFIG={cfg} osinator case list")
    console.print("Clean up with: osinator example-cases --clean")


@app.command("doctor")
def doctor():
    """Environment/config sanity check — local, no network."""
    checks, ok = doctor_mod.run()
    table = Table(title="osinator doctor")
    table.add_column("check", style="bold")
    table.add_column("status")
    table.add_column("detail")
    for c in checks:
        if c.ok:
            status = "[green]PASS[/green]"
        elif c.hard:
            status = "[red]FAIL[/red]"
        else:
            status = "[yellow]WARN[/yellow]"
        table.add_row(c.name, status, c.detail)
    console.print(table)
    if ok:
        console.print("[green]All checks passed.[/green]")
    else:
        console.print("[red]Hard checks failed — see FAIL rows above.[/red]")
        raise typer.Exit(1)


@app.command("version")
def version():
    """Print the installed version."""
    console.print(f"osinator {__version__}")


@app.command("lookup")
def lookup(
    source: str = typer.Option(..., help="Adapter name (e.g. dns)"),
    query: str = typer.Option(..., help="Query to run"),
    case_id: str | None = typer.Option(None, "--case", help="Attach evidence to this case"),
):
    """Run an adapter lookup (ethics-gated, audited)."""
    cfg = _cfg()
    try:
        adapter = adapters.get_adapter(source, cfg)
    except KeyError as exc:
        console.print(f"[red]{exc}[/red]")
        raise typer.Exit(2) from None

    try:
        result = adapter.run(query, case_id=case_id)
    except adapters.EthicsViolation as exc:
        console.print(f"[red]Ethics gate:[/red] {exc}")
        raise typer.Exit(3) from None
    except Exception as exc:  # noqa: BLE001 — any adapter failure is a failed lookup
        console.print(f"[red]Lookup failed:[/red] {exc}")
        raise typer.Exit(1) from None

    if case_id:
        case = case_mod.load_case(case_id, cfg.cases_repo)
        case_mod.append_evidence(case, source=source, query=query, data=result)
        case_mod.save_case(case, cfg.cases_repo)
        console.print(f"[green]Evidence attached to case[/green] {case_id}")

    console.print(json.dumps(result, indent=2), markup=False)


@app.command("extract")
def extract(
    text: str | None = typer.Argument(None, help="Free text to extract entities from"),
    file: str | None = typer.Option(
        None,
        "--file",
        "-f",
        help="Read text from a file (plain path, file:// URL, or http(s):// URL)",
    ),
    json_output: bool = typer.Option(False, "--json", help="Print machine-readable JSON"),
):
    """Extract emails, domains, URLs, and IPs from free text."""
    cfg = config_mod.load()
    if file:
        try:
            text = extract_mod.read_source(file, audit_log=cfg.audit_log)
        except Exception as exc:  # noqa: BLE001 — any read failure is a failed extraction
            console.print(f"[red]Could not read source:[/red] {exc}")
            raise typer.Exit(1) from None
    elif text is None:
        console.print("[red]Provide TEXT or --file.[/red]")
        raise typer.Exit(2)

    result = extract_mod.extract_entities(text)
    if json_output:
        console.print(json.dumps(result, indent=2), markup=False)
        return
    for key in ("emails", "domains", "urls", "ips"):
        items = result[key]
        console.print(f"[bold]{key}[/bold] ({len(items)})")
        for item in items:
            console.print(f"  {item}")


if __name__ == "__main__":
    app()
