"""Markdown report generation from a validated case."""
from __future__ import annotations

from jinja2 import Template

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


def render(case: dict) -> str:
    return TEMPLATE.render(case=case)
