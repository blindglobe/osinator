"""Adapter tests.

Local tests use httpx.MockTransport — no network. Internet tests are marked
and skipped by default (run with `uv run pytest -m internet`).
"""
from __future__ import annotations

from pathlib import Path

import httpx
import pytest

from osinator import adapters
from osinator.config import Config, Ethics


def _config(tmp_path, sources=None, enabled=True):
    return Config(
        path=tmp_path / "config.toml",
        cases_repo=tmp_path,
        audit_log=tmp_path / "audit.jsonl",
        ethics=Ethics(
            enabled=enabled,
            sources=sources if sources is not None else {"dns": True, "breach-db": True},
        ),
    )


def _mock_client(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_registry_contains_expected_sources():
    assert "dns" in adapters.ADAPTERS
    assert "breach-db" in adapters.ADAPTERS


def test_ethics_gate_blocks_unopted_in(tmp_path):
    cfg = _config(tmp_path, sources={})
    adapter = adapters.get_adapter("dns", cfg)
    with pytest.raises(adapters.EthicsViolation):
        adapter.run("example.com")


def test_ethics_disabled_allows_run(tmp_path):
    cfg = _config(tmp_path, sources={}, enabled=False)
    adapter = adapters.get_adapter("dns", cfg)
    adapter.client = _mock_client(
        lambda request: httpx.Response(200, json={"Status": 0})
    )
    assert adapter.run("example.com")["Status"] == 0


def test_run_writes_audit_entries(tmp_path):
    cfg = _config(tmp_path)
    adapter = adapters.get_adapter("dns", cfg)
    adapter.client = _mock_client(
        lambda request: httpx.Response(200, json={"Status": 0, "Answer": []})
    )
    adapter.run("example.com", case_id="abc123")
    lines = (tmp_path / "audit.jsonl").read_text().strip().splitlines()
    assert len(lines) == 2  # query + query-ok
    assert '"source": "dns"' in lines[0]
    assert '"query": "example.com"' in lines[0]


def test_run_audits_errors(tmp_path):
    cfg = _config(tmp_path)
    adapter = adapters.get_adapter("dns", cfg)

    def handler(request):
        return httpx.Response(500)

    adapter.client = _mock_client(handler)
    with pytest.raises(httpx.HTTPStatusError):
        adapter.run("example.com")
    lines = (tmp_path / "audit.jsonl").read_text().strip().splitlines()
    assert any('"action": "query-error"' in line for line in lines)


def test_breach_db_404_means_not_breached(tmp_path, fake_keyring):
    fake_keyring.set_password("osinator", "hibp", "test-key")
    cfg = _config(tmp_path)
    adapter = adapters.get_adapter("breach-db", cfg)
    adapter.client = _mock_client(lambda request: httpx.Response(404))
    result = adapter.run("user@example.com")
    assert result == {"account": "user@example.com", "breached": False, "breaches": []}


def test_breach_db_200_parses_breaches(tmp_path, fake_keyring):
    fake_keyring.set_password("osinator", "hibp", "test-key")
    cfg = _config(tmp_path)
    adapter = adapters.get_adapter("breach-db", cfg)

    def handler(request):
        assert request.headers["hibp-api-key"] == "test-key"
        return httpx.Response(
            200,
            json=[
                {
                    "Name": "Adobe",
                    "Domain": "adobe.com",
                    "BreachDate": "2013-10-04",
                    "PwnCount": 153,
                    "DataClasses": ["Email"],
                }
            ],
        )

    adapter.client = _mock_client(handler)
    result = adapter.run("user@example.com")
    assert result["breached"] is True
    assert result["breaches"][0]["name"] == "Adobe"
    assert result["breaches"][0]["pwnCount"] == 153


def test_breach_db_missing_key_raises(tmp_path, fake_keyring):
    cfg = _config(tmp_path)
    adapter = adapters.get_adapter("breach-db", cfg)
    with pytest.raises(RuntimeError, match="API key"):
        adapter.run("user@example.com")


def test_unknown_source_raises(tmp_path):
    cfg = _config(tmp_path)
    with pytest.raises(KeyError, match="unknown source"):
        adapters.get_adapter("nonexistent", cfg)


@pytest.mark.internet
def test_dns_live_lookup(tmp_path):
    cfg = _config(tmp_path, sources={}, enabled=False)
    adapter = adapters.get_adapter("dns", cfg)
    result = adapter.run("example.com")
    assert result.get("Status") == 0


@pytest.mark.internet
def test_breach_db_live(tmp_path, monkeypatch):
    """Live HIBP check — only runs when HIBP_API_KEY is set."""
    import os

    if not os.environ.get("HIBP_API_KEY"):
        pytest.skip("HIBP_API_KEY not set")
    cfg = _config(tmp_path, sources={}, enabled=False)
    adapter = adapters.get_adapter("breach-db", cfg)
    result = adapter.run("nonexistent-account-should-not-exist-12345@example.com")
    assert result["breached"] is False


SAMPLE_RDAP_DOMAIN = {
    "ldhName": "EXAMPLE.COM",
    "status": ["clientDeleteProhibited", "clientTransferProhibited"],
    "nameservers": [{"ldhName": "NS1.EXAMPLE.COM"}, {"ldhName": "NS2.EXAMPLE.COM"}],
    "entities": [
        {
            "handle": "1234567",
            "roles": ["registrar"],
            "vcardArray": ["vcard", [["fn", "Test Registrar LLC"], ["org", "Test Registrar LLC"]]],
        }
    ],
    "events": [{"eventAction": "registration", "eventDate": "2026-01-01T00:00:00Z"}],
}

SAMPLE_RDAP_IP = {
    "objectClassName": "ip network",
    "startAddress": "8.8.8.0",
    "endAddress": "8.8.8.255",
    "country": "US",
    "name": "GOOGLE",
    "entities": [],
    "events": [],
}


def test_rdap_domain_parsing(tmp_path):
    cfg = _config(tmp_path, sources={"rdap": True})
    adapter = adapters.get_adapter("rdap", cfg)

    def handler(request):
        assert "/domain/example.com" in str(request.url)
        return httpx.Response(200, json=SAMPLE_RDAP_DOMAIN)

    adapter.client = _mock_client(handler)
    result = adapter.run("example.com")
    assert result["type"] == "domain"
    assert result["name"] == "EXAMPLE.COM"
    assert result["status"] == ["clientDeleteProhibited", "clientTransferProhibited"]
    assert result["nameservers"] == ["NS1.EXAMPLE.COM", "NS2.EXAMPLE.COM"]
    assert result["entities"][0]["roles"] == ["registrar"]
    assert result["entities"][0]["name"] == "Test Registrar LLC"
    assert result["events"] == [{"action": "registration", "date": "2026-01-01T00:00:00Z"}]


def test_rdap_ip_parsing(tmp_path):
    cfg = _config(tmp_path, sources={"rdap": True})
    adapter = adapters.get_adapter("rdap", cfg)

    def handler(request):
        assert "/ip/8.8.8.8" in str(request.url)
        return httpx.Response(200, json=SAMPLE_RDAP_IP)

    adapter.client = _mock_client(handler)
    result = adapter.run("8.8.8.8")
    assert result["type"] == "ip"
    assert result["startAddress"] == "8.8.8.0"
    assert result["endAddress"] == "8.8.8.255"
    assert result["country"] == "US"


@pytest.mark.internet
def test_rdap_live_domain():
    from osinator.config import Config, Ethics

    cfg = Config(
        path=Path("/tmp/x"),
        cases_repo=None,
        audit_log=Path("/tmp/x-audit.jsonl"),
        ethics=Ethics(enabled=False),
    )
    adapter = adapters.get_adapter("rdap", cfg)
    result = adapter.run("example.com")
    assert result["type"] == "domain"
    assert result["name"]


SAMPLE_CT_RESPONSE = [
    {"name_value": "*.example.com\nwww.example.com"},
    {"name_value": "mail.example.com"},
    {"name_value": "other.example.org\nnot.example.com"},
    {"name_value": "EXAMPLE.COM"},
    {"name_value": "www.example.com"},  # duplicate
]


def test_subdomains_parsing(tmp_path):
    cfg = _config(tmp_path, sources={"subdomains": True})
    adapter = adapters.get_adapter("subdomains", cfg)

    def handler(request):
        assert "crt.sh" in str(request.url)
        assert request.url.params["q"] == "%.example.com"
        return httpx.Response(200, json=SAMPLE_CT_RESPONSE)

    adapter.client = _mock_client(handler)
    result = adapter.run("example.com")
    assert result["type"] == "domain"
    assert result["query"] == "example.com"
    assert result["subdomains"] == [
        "*.example.com",
        "example.com",
        "mail.example.com",
        "not.example.com",
        "www.example.com",
    ]
    assert result["count"] == len(result["subdomains"])


@pytest.mark.internet
def test_subdomains_live():
    from osinator.config import Config, Ethics

    cfg = Config(
        path=Path("/tmp/x"),
        cases_repo=None,
        audit_log=Path("/tmp/x-audit.jsonl"),
        ethics=Ethics(enabled=False),
    )
    adapter = adapters.get_adapter("subdomains", cfg)
    result = adapter.run("example.com")
    assert result["type"] == "domain"
    assert isinstance(result["subdomains"], list)


SAMPLE_ASN_GEO_RESPONSE = {
    "ip": "8.8.8.8",
    "success": True,
    "type": "IPv4",
    "country": "United States",
    "country_code": "US",
    "region": "California",
    "city": "San Jose",
    "latitude": 37.3393939,
    "longitude": -121.8949553,
    "connection": {"asn": 15169, "org": "Google LLC", "isp": "Google LLC", "domain": "google.com"},
    "timezone": {"id": "America/Los_Angeles", "abbr": "PST"},
}


def test_asn_geo_parsing(tmp_path):
    cfg = _config(tmp_path, sources={"asn-geo": True})
    adapter = adapters.get_adapter("asn-geo", cfg)

    def handler(request):
        assert "ipwho.is" in str(request.url)
        assert "/8.8.8.8" in str(request.url)
        return httpx.Response(200, json=SAMPLE_ASN_GEO_RESPONSE)

    adapter.client = _mock_client(handler)
    result = adapter.run("8.8.8.8")
    assert result["type"] == "ip"
    assert result["query"] == "8.8.8.8"
    assert result["asn"] == 15169
    assert result["org"] == "Google LLC"
    assert result["isp"] == "Google LLC"
    assert result["country"] == "United States"
    assert result["country_code"] == "US"
    assert result["region"] == "California"
    assert result["city"] == "San Jose"
    assert result["timezone"] == "America/Los_Angeles"


def test_asn_geo_rejects_non_ip(tmp_path):
    cfg = _config(tmp_path, sources={"asn-geo": True})
    adapter = adapters.get_adapter("asn-geo", cfg)
    with pytest.raises(ValueError, match="IP address"):
        adapter.run("not-an-ip")


@pytest.mark.internet
def test_asn_geo_live():
    from osinator.config import Config, Ethics

    cfg = Config(
        path=Path("/tmp/x"),
        cases_repo=None,
        audit_log=Path("/tmp/x-audit.jsonl"),
        ethics=Ethics(enabled=False),
    )
    adapter = adapters.get_adapter("asn-geo", cfg)
    result = adapter.run("8.8.8.8")
    assert result["type"] == "ip"
    assert result["asn"] == 15169


SAMPLE_URLHAUS_RESPONSE = {
    "query_status": "ok",
    "id": "105821",
    "urlhaus_reference": "https://urlhaus.abuse.ch/url/105821/",
    "url": "http://example.com/malware.exe",
    "url_status": "online",
    "host": "example.com",
    "date_added": "2019-01-19 01:33:26 UTC",
    "last_online": None,
    "threat": "malware_download",
    "blacklists": {"spamhaus_dbl": "abused_legit_malware", "surbl": "listed"},
    "reporter": "Cryptolaemus1",
    "larted": "true",
    "tags": ["emotet", "epoch2"],
}


def test_urlhaus_parsing(tmp_path, fake_keyring):
    fake_keyring.set_password("osinator", "urlhaus", "test-key")
    cfg = _config(tmp_path, sources={"urlhaus": True})
    adapter = adapters.get_adapter("urlhaus", cfg)

    def handler(request):
        assert request.method == "POST"
        assert request.headers["auth-key"] == "test-key"
        assert request.url.host == "urlhaus-api.abuse.ch"
        assert "url=https%3A%2F%2Fexample.com%2Fmalware.exe" in request.content.decode()
        return httpx.Response(200, json=SAMPLE_URLHAUS_RESPONSE)

    adapter.client = _mock_client(handler)
    result = adapter.run("https://example.com/malware.exe")
    assert result["type"] == "url"
    assert result["status"] == "ok"
    assert result["id"] == "105821"
    assert result["url_status"] == "online"
    assert result["host"] == "example.com"
    assert result["threat"] == "malware_download"
    assert result["blacklists"] == {"spamhaus_dbl": "abused_legit_malware", "surbl": "listed"}
    assert result["tags"] == ["emotet", "epoch2"]


def test_urlhaus_missing_key_raises(tmp_path, fake_keyring):
    cfg = _config(tmp_path, sources={"urlhaus": True})
    adapter = adapters.get_adapter("urlhaus", cfg)
    with pytest.raises(RuntimeError, match="API key"):
        adapter.run("https://example.com/malware.exe")


def test_urlhaus_rejects_non_url(tmp_path, fake_keyring):
    fake_keyring.set_password("osinator", "urlhaus", "test-key")
    cfg = _config(tmp_path, sources={"urlhaus": True})
    adapter = adapters.get_adapter("urlhaus", cfg)
    with pytest.raises(ValueError, match="URL"):
        adapter.run("example.com")


@pytest.mark.internet
def test_urlhaus_live(tmp_path, fake_keyring):
    """Live URLhaus check — only runs when URLHAUS_AUTH_KEY is set."""
    import os

    if not os.environ.get("URLHAUS_AUTH_KEY"):
        pytest.skip("URLHAUS_AUTH_KEY not set")
    from osinator.config import Config, Ethics

    cfg = Config(
        path=Path("/tmp/x"),
        cases_repo=None,
        audit_log=Path("/tmp/x-audit.jsonl"),
        ethics=Ethics(enabled=False),
        api_keys={"urlhaus": "URLHAUS_AUTH_KEY"},
    )
    adapter = adapters.get_adapter("urlhaus", cfg)
    result = adapter.run("https://example.com/")
    assert result["type"] == "url"
    assert result["status"] in ("ok", "no_results")


SAMPLE_OTX_RESPONSE = {
    "sections": ["general"],
    "indicator": "https://example.com",
    "type": "url",
    "type_title": "URL",
    "validation": [
        {"source": "whitelist", "name": "Whitelisted domain", "message": "Whitelisted domain example.com"},
    ],
    "base_indicator": {"id": 3838702045, "indicator": "https://example.com", "type": "URL"},
    "pulse_info": {
        "count": 1,
        "pulses": [
            {
                "id": "6b037faf92276e8eb6b71a45",
                "name": "Phishing URL reported by C M",
                "modified": "2026-11-22T23:50:07.527000",
                "tags": ["phishing", "dashboard"],
            }
        ],
    },
    "false_positive": [],
    "alexa": "http://www.alexa.com/siteinfo/example.com",
    "whois": "http://whois.domaintools.com/example.com",
    "domain": "example.com",
    "hostname": "Unavailable",
}


def test_otx_parsing(tmp_path):
    cfg = _config(tmp_path, sources={"otx": True})
    adapter = adapters.get_adapter("otx", cfg)

    def handler(request):
        assert "otx.alienvault.com" in str(request.url)
        assert "https%3A%2F%2Fexample.com" in str(request.url)
        return httpx.Response(200, json=SAMPLE_OTX_RESPONSE)

    adapter.client = _mock_client(handler)
    result = adapter.run("https://example.com")
    assert result["type"] == "url"
    assert result["domain"] == "example.com"
    assert result["hostname"] == "Unavailable"
    assert result["validation"][0]["name"] == "Whitelisted domain"
    assert result["pulse_count"] == 1
    assert result["pulses"][0]["name"] == "Phishing URL reported by C M"
    assert result["pulses"][0]["tags"] == ["phishing", "dashboard"]
    assert result["false_positive_count"] == 0


def test_otx_rejects_non_url(tmp_path):
    cfg = _config(tmp_path, sources={"otx": True})
    adapter = adapters.get_adapter("otx", cfg)
    with pytest.raises(ValueError, match="URL"):
        adapter.run("example.com")


@pytest.mark.internet
def test_otx_live():
    from osinator.config import Config, Ethics

    cfg = Config(
        path=Path("/tmp/x"),
        cases_repo=None,
        audit_log=Path("/tmp/x-audit.jsonl"),
        ethics=Ethics(enabled=False),
    )
    adapter = adapters.get_adapter("otx", cfg)
    result = adapter.run("https://example.com")
    assert result["type"] == "url"
    assert isinstance(result["validation"], list)


SAMPLE_GITHUB_RESPONSE = {
    "total_count": 2478729,
    "incomplete_results": False,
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
            "updated_at": "2026-11-01T00:00:00Z",
        }
    ],
}


def test_github_parsing(tmp_path):
    cfg = _config(tmp_path, sources={"github": True})
    adapter = adapters.get_adapter("github", cfg)

    def handler(request):
        assert "api.github.com" in str(request.url)
        assert request.url.params["q"] == "cli"
        return httpx.Response(200, json=SAMPLE_GITHUB_RESPONSE)

    adapter.client = _mock_client(handler)
    result = adapter.run("cli")
    assert result["type"] == "repository"
    assert result["query"] == "cli"
    assert result["total_count"] == 2478729
    assert result["incomplete_results"] is False
    assert result["items"][0]["full_name"] == "cli/cli"
    assert result["items"][0]["stargazers_count"] == 70000
    assert result["items"][0]["language"] == "Go"


def test_github_rejects_empty_query(tmp_path):
    cfg = _config(tmp_path, sources={"github": True})
    adapter = adapters.get_adapter("github", cfg)
    with pytest.raises(ValueError, match="non-empty"):
        adapter.run("   ")


@pytest.mark.internet
def test_github_live():
    from osinator.config import Config, Ethics

    cfg = Config(
        path=Path("/tmp/x"),
        cases_repo=None,
        audit_log=Path("/tmp/x-audit.jsonl"),
        ethics=Ethics(enabled=False),
    )
    adapter = adapters.get_adapter("github", cfg)
    result = adapter.run("cli")
    assert result["type"] == "repository"
    assert result["total_count"] > 0
    assert isinstance(result["items"], list)
