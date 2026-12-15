"""ASN/geo adapter — free, read-only IP geolocation via ipwho.is.

No API key. crt.sh-style flakiness is not a concern here, but ipwho.is can be
slow, so this adapter uses a longer timeout.
"""
from __future__ import annotations

import ipaddress

from .base import BaseAdapter


class AsnGeoAdapter(BaseAdapter):
    name = "asn-geo"
    category = "passive-geo"
    timeout = 60.0

    def fetch(self, query: str) -> dict:
        query = query.strip()
        try:
            ipaddress.ip_address(query)
        except ValueError:
            raise ValueError(f"asn-geo requires an IP address, got: {query!r}") from None

        resp = self.client.get(f"https://ipwho.is/{query}")
        resp.raise_for_status()
        data = resp.json()
        if not data.get("success"):
            raise RuntimeError(
                f"ipwho.is lookup failed for {query!r}: {data.get('message', 'unknown error')}"
            )

        connection = data.get("connection") or {}
        timezone = data.get("timezone") or {}
        return {
            "query": query,
            "type": "ip",
            "asn": connection.get("asn"),
            "org": connection.get("org"),
            "isp": connection.get("isp"),
            "country": data.get("country"),
            "country_code": data.get("country_code"),
            "region": data.get("region"),
            "city": data.get("city"),
            "latitude": data.get("latitude"),
            "longitude": data.get("longitude"),
            "timezone": timezone.get("id"),
        }
