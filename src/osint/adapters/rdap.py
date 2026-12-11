"""RDAP adapter — free, read-only registry lookups (domains and IPs).

RDAP (RFC 9082) is the modern, free replacement for WHOIS. Queries go through
https://rdap.org, which redirects to the correct registry; the client follows
redirects (follow_redirects = True).
"""
from __future__ import annotations

import ipaddress
from urllib.parse import quote

from .base import BaseAdapter


def _vcard_name(entity: dict) -> str | None:
    vcard = entity.get("vcardArray")
    if not vcard or len(vcard) < 2:
        return None
    for item in vcard[1]:
        if not item or item[0] != "fn":
            continue
        # 4-element form: ["fn", params, type, value]; 2-element: ["fn", value]
        value = item[3] if len(item) >= 4 else (item[1] if len(item) >= 2 else None)
        if isinstance(value, str) and value:
            return value
    return None


def _parse_entities(entities: list) -> list[dict]:
    out = []
    for e in entities or []:
        out.append(
            {
                "handle": e.get("handle"),
                "roles": e.get("roles", []),
                "name": _vcard_name(e),
            }
        )
    return out


def _parse_events(events: list) -> list[dict]:
    return [
        {"action": ev.get("eventAction"), "date": ev.get("eventDate")}
        for ev in (events or [])
    ]


class RdapAdapter(BaseAdapter):
    name = "rdap"
    category = "passive-rdap"
    follow_redirects = True

    def fetch(self, query: str) -> dict:
        query = query.strip()
        try:
            ipaddress.ip_address(query)
            path = f"/ip/{quote(query, safe='')}"
            obj_type = "ip"
        except ValueError:
            path = f"/domain/{quote(query, safe='')}"
            obj_type = "domain"

        resp = self.client.get(f"https://rdap.org{path}")
        resp.raise_for_status()
        data = resp.json()

        result: dict = {
            "query": query,
            "type": obj_type,
            "entities": _parse_entities(data.get("entities")),
            "events": _parse_events(data.get("events")),
        }

        if obj_type == "domain":
            result["name"] = data.get("ldhName")
            result["status"] = data.get("status", [])
            result["nameservers"] = [
                ns.get("ldhName") for ns in data.get("nameservers", [])
            ]
        else:
            result["name"] = data.get("name") or data.get("handle")
            result["startAddress"] = data.get("startAddress")
            result["endAddress"] = data.get("endAddress")
            result["country"] = data.get("country")

        return result
