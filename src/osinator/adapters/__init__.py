"""Adapter registry. Add a new source by subclassing BaseAdapter and
registering it here."""
from __future__ import annotations

from ..config import Config
from .asn_geo import AsnGeoAdapter
from .base import BaseAdapter, EthicsViolation
from .breach_db import BreachDbAdapter
from .example_dns import DnsAdapter
from .github import GithubAdapter
from .otx import OtxAdapter
from .rdap import RdapAdapter
from .subdomains import SubdomainAdapter
from .urlhaus import UrlhausAdapter

ADAPTERS: dict[str, type[BaseAdapter]] = {
    a.name: a
    for a in (
        DnsAdapter,
        BreachDbAdapter,
        RdapAdapter,
        SubdomainAdapter,
        AsnGeoAdapter,
        UrlhausAdapter,
        OtxAdapter,
        GithubAdapter,
    )
}


def get_adapter(name: str, config: Config) -> BaseAdapter:
    cls = ADAPTERS.get(name)
    if cls is None:
        known = ", ".join(sorted(ADAPTERS)) or "(none)"
        raise KeyError(f"unknown source '{name}' — known sources: {known}")
    return cls(config)


__all__ = ["ADAPTERS", "BaseAdapter", "EthicsViolation", "get_adapter"]
