import json

import pytest
from fastapi.testclient import TestClient

from main import app

KEYS = {"tenant-a": "a" * 32, "tenant-b": "b" * 32, "tenant-empty": "c" * 32}


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("TENANT_API_KEYS", json.dumps(KEYS))
    with TestClient(app) as client:
        yield client


def auth(tenant):
    return {"Authorization": f"Bearer {KEYS[tenant]}"}


def test_health_is_public(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "alive"}


@pytest.mark.parametrize("path", ["/documents", "/documents/doc-1"])
@pytest.mark.parametrize("authorization", [None, "Bearer incorrect", "Basic abc", "Bearer"])
def test_authentication_required(client, path, authorization):
    headers = {} if authorization is None else {"Authorization": authorization}
    response = client.get(path, headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


@pytest.mark.parametrize("tenant,own,other", [
    ("tenant-a", "doc-1", "doc-2"),
    ("tenant-b", "doc-2", "doc-1"),
])
def test_tenant_isolation(client, tenant, own, other):
    headers = auth(tenant)
    headers["X-Tenant-ID"] = "tenant-b" if tenant == "tenant-a" else "tenant-a"
    response = client.get("/documents?tenant_id=forged", headers=headers)
    assert response.status_code == 200
    assert [document["id"] for document in response.json()] == [own]
    assert all(document["tenant_id"] == tenant for document in response.json())
    response = client.get(f"/documents/{own}", headers=headers)
    assert response.status_code == 200
    assert response.json()["tenant_id"] == tenant
    denied = client.get(f"/documents/{other}", headers=headers)
    missing = client.get("/documents/missing", headers=headers)
    assert denied.status_code == missing.status_code == 404
    assert denied.json() == missing.json() == {"detail": "Document not found"}


def test_tenant_with_no_documents(client):
    response = client.get("/documents", headers=auth("tenant-empty"))
    assert response.status_code == 200
    assert response.json() == []
    assert client.get("/documents/doc-1", headers=auth("tenant-empty")).status_code == 404


def test_missing_configuration_fails_closed(monkeypatch):
    monkeypatch.delenv("TENANT_API_KEYS", raising=False)
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/documents", headers=auth("tenant-a")).status_code == 503


@pytest.mark.parametrize("value", [
    "not-json", "[]", '{"tenant-a": "short"}',
    json.dumps({"tenant-a": "x" * 32, "tenant-b": "x" * 32}),
    json.dumps({"tenant-a": "é" * 32}),
])
def test_invalid_configuration_rejected(monkeypatch, value):
    monkeypatch.setenv("TENANT_API_KEYS", value)
    with pytest.raises(RuntimeError, match="TENANT_API_KEYS"):
        with TestClient(app):
            pass
