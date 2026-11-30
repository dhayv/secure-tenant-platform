# Tenant document API

A small FastAPI lab with in-memory sample documents and server-configured bearer API keys. No database or external identity provider is required.

| Endpoint | Behavior |
| --- | --- |
| `GET /health` | Public liveness check; returns `{"status":"alive"}` |
| `GET /documents` | Lists only the authenticated tenant's documents |
| `GET /documents/{id}` | Returns a matching document owned by that tenant, otherwise 404 |

Use `/health` for container and Kubernetes liveness checks. This endpoint reports process liveness, not authentication readiness.

## Run locally

From this directory, install locked dependencies and generate two random lab credentials:

```sh
uv sync --locked
export TENANT_API_KEYS="$(uv run python -c 'import json,secrets; print(json.dumps({"tenant-a": secrets.token_urlsafe(32), "tenant-b": secrets.token_urlsafe(32)}))')"
uv run fastapi dev main.py &
API_PID=$!
```

Keep the environment variable in the shell; do not commit or bake credentials into an image. Each tenant maps to a unique ASCII key of at least 32 characters, without whitespace. Restart the server after changing keys. Invalid configuration prevents startup. Missing or empty configuration leaves `/health` available but returns 503 for document requests.

The server runs in the background. Once startup completes, run these requests in the same shell:

```sh
curl --fail http://127.0.0.1:8000/health
TOKEN_A=$(uv run python -c 'import json,os; print(json.loads(os.environ["TENANT_API_KEYS"])["tenant-a"])')
curl -H "Authorization: Bearer $TOKEN_A" http://127.0.0.1:8000/documents
curl -H "Authorization: Bearer $TOKEN_A" http://127.0.0.1:8000/documents/doc-1
curl -i -H "Authorization: Bearer $TOKEN_A" http://127.0.0.1:8000/documents/doc-2
```

Stop the background server with `kill "$API_PID"` when finished.

Tenant A sees `doc-1`; the last request returns 404 because `doc-2` belongs to tenant B. Missing or invalid credentials return 401. Query parameters and tenant headers do not select a tenant; the verified API key determines it.

## Run in Docker

From the repository root, with `TENANT_API_KEYS` exported:

```sh
docker build -t lab-api:local ./app
docker run --rm -p 127.0.0.1:8000:8000 -e TENANT_API_KEYS lab-api:local
```

Use HTTPS when exposing authenticated endpoints beyond localhost. These are static tenant API keys for the lab, not user login sessions or JWTs; they have no automatic expiry. Replace the authentication dependency with a verified identity-provider integration when user authentication is needed. The sample documents are read-only and held in memory.

## Verify

```sh
uv run python -m pytest -q
```

Tests cover public health, missing/invalid credentials, both directions of tenant isolation, forged tenant selectors, missing documents, tenants with no documents, and missing or invalid server configuration.
## Model inference

Released images include a model verified during packaging. Set `MODEL_DIGEST` to
the approved OCI model digest; the Helm release supplies it automatically.
Startup fails if the bundle is missing, changed or belongs to another digest.
`GET /model` returns the loaded digest, weights hash and source commit.
`POST /classify` accepts `{"text":"refund invoice"}` (1–500 characters) and returns
the label, authenticated tenant and loaded model digest. Both require the same
Bearer token as document access. Input text is neither stored nor used for training.

Local images without a bundle retain document-only mode; model routes return 503.
The classifier is shared synthetic data, not a tenant-specific trained model.
