"""Report generation from a validated case: Markdown, HTML, PDF, CSV.

Markdown rendering can use a custom Jinja2 template (config ``[report]
template`` or ``--template``); HTML/PDF always use the built-in template so
output stays self-contained and predictable.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, Template, select_autoescape

TEMPLATE = Template("""\
# {{ case.title }}

- **Target**: {{ case.target }}
- **Owner**: {{ case.owner }}
- **Created**: {{ case.created_at }}
- **Updated**: {{ case.updated_at }}

## Entities

{% if case.entities %}
| Type | Value | Notes |
|---|---|---|
{% for e in case.entities %}
| {{ e.type }} | {{ e.value }} | {{ e.notes or '' }} |
{% endfor %}
{% else %}
_none recorded_
{% endif %}

## Evidence

{% if case.evidence %}
{% for ev in case.evidence %}
### {{ loop.index }}. {{ ev.source }} — {{ ev.query }}

- **Fetched**: {{ ev.fetched_at }}

```json
{{ ev.data | tojson(indent=2) }}
```

{% endfor %}
{% else %}
_no evidence recorded_
{% endif %}
""")


def render(case: dict, template: Path | None = None) -> str:
    """Render a case as Markdown.

    With ``template``, render that Jinja2 file instead of the built-in one
    (context: ``case``). Missing template files raise ``FileNotFoundError``.
    """
    if template is not None:
        template = Path(template)
        if not template.is_file():
            raise FileNotFoundError(f"no such report template: {template}")
        env = Environment(
            # Markdown templates need no escaping; HTML/XML templates do.
            autoescape=select_autoescape(default_for_string=False, default=False),
            loader=FileSystemLoader(str(template.parent)),
            trim_blocks=True,
            lstrip_blocks=True,
        )
        return env.get_template(template.name).render(case=case)
    return TEMPLATE.render(case=case)


def render_csv(case: dict) -> str:
    """Render a case's entities and evidence as CSV — one record per row.

    Columns: ``record_type,source,query,fetched_at,type,value,notes,data``.
    Entity rows fill type/value/notes; evidence rows fill source/query/
    fetched_at plus the raw evidence JSON in ``data``.
    """
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["record_type", "source", "query", "fetched_at", "type", "value", "notes", "data"])
    for e in case.get("entities", []):
        writer.writerow(
            ["entity", "", "", "", e.get("type", ""), e.get("value", ""), e.get("notes") or "", ""]
        )
    for ev in case.get("evidence", []):
        writer.writerow(
            [
                "evidence",
                ev.get("source", ""),
                ev.get("query", ""),
                ev.get("fetched_at", ""),
                "",
                "",
                "",
                json.dumps(ev.get("data", {})),
            ]
        )
    return buf.getvalue()

HTML_TEMPLATE = Environment(autoescape=True).from_string("""\
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{{ case.title }} — osinator</title>
<style>
  :root { color-scheme: light dark; }
  * { box-sizing: border-box; }
  body { font-family: Georgia, "Times New Roman", serif; max-width: 52rem; margin: 2rem auto; padding: 0 1rem; line-height: 1.55; color: #1a1a1a; }
  h1 { font-size: 1.7rem; margin-bottom: 0.25rem; }
  h2 { font-size: 1.15rem; border-bottom: 1px solid #ccc; padding-bottom: 0.2rem; margin-top: 2rem; }
  .meta { color: #555; font-size: 0.95rem; }
  .meta dt { float: left; clear: left; font-weight: bold; width: 7.5rem; }
  .meta dd { margin: 0 0 0.35rem 8rem; }
  table { width: 100%; border-collapse: collapse; font-size: 0.9rem; }
  th, td { border: 1px solid #ddd; padding: 0.35rem 0.5rem; text-align: left; vertical-align: top; }
  th { background: #f4f4f4; }
  pre { background: #f6f6f6; border: 1px solid #e2e2e2; border-radius: 6px; padding: 0.75rem; overflow-x: auto; font-size: 0.8rem; }
  .evidence-item { margin-bottom: 1.5rem; }
  .evidence-item h3 { font-size: 1rem; margin: 0 0 0.25rem; }
  .tag { display: inline-block; background: #e8eefc; color: #234; border-radius: 0.3rem; padding: 0 0.35rem; font-size: 0.8rem; margin-right: 0.25rem; }
  .status { display: inline-block; background: #e6f4ea; color: #14532d; border-radius: 0.3rem; padding: 0 0.4rem; font-size: 0.8rem; }
</style>
</head>
<body>
<h1>{{ case.title }}</h1>
<div class="meta">
<dl>
<dt>Target</dt><dd>{{ case.target }}</dd>
<dt>Owner</dt><dd>{{ case.owner }}</dd>
<dt>Status</dt><dd><span class="status">{{ case.status or 'open' }}</span>{% for t in case.tags or [] %}<span class="tag">{{ t }}</span>{% endfor %}</dd>
<dt>Created</dt><dd>{{ case.created_at }}</dd>
<dt>Updated</dt><dd>{{ case.updated_at }}</dd>
{% if case.notes %}<dt>Notes</dt><dd><pre>{{ case.notes }}</pre></dd>{% endif %}
</dl>
</div>

<h2>Entities</h2>
{% if case.entities %}
<table>
<thead><tr><th>Type</th><th>Value</th><th>Notes</th></tr></thead>
<tbody>
{% for e in case.entities %}
<tr><td>{{ e.type }}</td><td>{{ e.value }}</td><td>{{ e.notes or '' }}</td></tr>
{% endfor %}
</tbody>
</table>
{% else %}
<p><em>none recorded</em></p>
{% endif %}

<h2>Evidence</h2>
{% if case.evidence %}
{% for ev in case.evidence %}
<div class="evidence-item">
<h3>{{ loop.index }}. {{ ev.source }} — {{ ev.query }}</h3>
<p class="meta">Fetched: {{ ev.fetched_at }}</p>
<pre>{{ ev.data | tojson(indent=2) }}</pre>
</div>
{% endfor %}
{% else %}
<p><em>no evidence recorded</em></p>
{% endif %}
</body>
</html>
""")


def render_html(case: dict) -> str:
    """Render a case as a self-contained, offline HTML document."""
    return HTML_TEMPLATE.render(case=case)


def render_pdf(case: dict) -> bytes:
    """Render a case as a PDF.

    Requires the optional ``weasyprint`` dependency (install with the ``pdf``
    extra: ``pip install osinator[pdf]``). Returns PDF bytes.
    """
    try:
        from weasyprint import HTML
    except ImportError as exc:
        raise RuntimeError(
            "PDF output requires the optional 'weasyprint' dependency. "
            "Install it with: pip install 'osinator[pdf]' (or: pip install weasyprint)"
        ) from exc
    return HTML(string=render_html(case)).write_pdf()
