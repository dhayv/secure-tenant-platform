import json
import os
import secrets
from pathlib import Path
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field

from model_runtime import Model


class Document(BaseModel):
    id: str
    tenant_id: str
    title: str
    content: str


DOCUMENTS = (
    Document(id="doc-1", tenant_id="tenant-a", title="Tenant A notes", content="Hello, A."),
    Document(id="doc-2", tenant_id="tenant-b", title="Tenant B notes", content="Hello, B."),
)


def load_api_keys() -> dict[str, str]:
    """Load tenant-to-key mappings; never accept a caller-supplied tenant identity."""
    try:
        keys = json.loads(os.environ.get("TENANT_API_KEYS", "{}"))
        if not isinstance(keys, dict) or any(
            not isinstance(tenant, str)
            or not tenant.strip()
            or not isinstance(key, str)
            or len(key) < 32
            or not key.isascii()
            or any(character.isspace() for character in key)
            for tenant, key in keys.items()
        ):
            raise ValueError
        if len(set(keys.values())) != len(keys):
            raise ValueError
    except (ValueError, TypeError):
        raise RuntimeError(
            "TENANT_API_KEYS must be a JSON object mapping tenants to unique "
            "ASCII keys of at least 32 characters without whitespace."
        ) from None
    return keys


@asynccontextmanager
async def lifespan(app: FastAPI):
    app.state.api_keys = load_api_keys()
    directory = Path(os.environ.get("MODEL_DIRECTORY", "/app/model-bundle"))
    digest = os.environ.get("MODEL_DIGEST", "")
    app.state.model = None
    # A bundled release cannot silently start in document-only mode.
    if digest or directory.exists():
        app.state.model = Model(directory, digest)
    yield


app = FastAPI(lifespan=lifespan)
bearer = HTTPBearer(auto_error=False)


def authenticated_tenant(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> str:
    keys = request.app.state.api_keys
    if not keys:
        raise HTTPException(status_code=503, detail="Authentication is not configured")
    if credentials is not None:
        supplied = credentials.credentials.encode("utf-8")
        for tenant, key in keys.items():
            if secrets.compare_digest(supplied, key.encode("ascii")):
                return tenant
    raise HTTPException(
        status_code=401,
        detail="Invalid or missing credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )


Tenant = Annotated[str, Depends(authenticated_tenant)]


class Classification(BaseModel):
    text: str = Field(min_length=1, max_length=500)


def loaded_model(request: Request) -> Model:
    if request.app.state.model is None:
        raise HTTPException(status_code=503, detail="Model is not configured")
    return request.app.state.model


@app.get("/model")
def model_info(request: Request, tenant: Tenant):
    return loaded_model(request).info()


@app.post("/classify")
def classify(body: Classification, request: Request, tenant: Tenant):
    model = loaded_model(request)
    return {"tenant_id": tenant, "label": model.classify(body.text), "model_digest": model.digest}


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "alive"}


@app.get("/documents", response_model=list[Document])
def get_documents(tenant: Tenant) -> list[Document]:
    return [document for document in DOCUMENTS if document.tenant_id == tenant]


@app.get("/documents/{id}", response_model=Document)
def retrieve_document(id: str, tenant: Tenant) -> Document:
    for document in DOCUMENTS:
        if document.id == id and document.tenant_id == tenant:
            return document
    # Same response for missing and other-tenant IDs to avoid revealing existence.
    raise HTTPException(status_code=404, detail="Document not found")
