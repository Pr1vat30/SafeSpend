"""The OpenAPI documentation stays complete and matches the real error format (CLO-01)."""

import pytest

from app.main import app

SCHEMA = app.openapi()
OPERATIONS = [
    (method.upper(), path, op)
    for path, ops in SCHEMA["paths"].items()
    for method, op in ops.items()
]
ERROR_REF = "#/components/schemas/ErrorResponse"


def test_general_description_and_tags():
    assert "Authorize" in SCHEMA["info"]["description"]
    declared = {tag["name"] for tag in SCHEMA["tags"]}
    used = {tag for _, _, op in OPERATIONS for tag in op.get("tags", [])}
    assert used <= declared, f"tag senza descrizione: {used - declared}"


@pytest.mark.parametrize(("method", "path", "op"), OPERATIONS, ids=lambda v: str(v)[:60])
def test_every_operation_is_described(method, path, op):
    assert op.get("description", "").strip(), f"{method} {path}: manca la descrizione (docstring)"


@pytest.mark.parametrize(("method", "path", "op"), OPERATIONS, ids=lambda v: str(v)[:60])
def test_errors_use_the_real_response_format(method, path, op):
    for code, response in op["responses"].items():
        if code.startswith(("4", "5")):
            schema = response["content"]["application/json"]["schema"]
            assert schema == {"$ref": ERROR_REF}, f"{method} {path} {code}: formato errato"


def test_protected_operations_document_401():
    protected = [(m, p, op) for m, p, op in OPERATIONS if op.get("security")]
    assert protected
    for method, path, op in protected:
        assert "401" in op["responses"], f"{method} {path}: manca il 401"


def test_default_fastapi_validation_schema_is_gone():
    schemas = SCHEMA["components"]["schemas"]
    assert "HTTPValidationError" not in schemas
    assert "ErrorResponse" in schemas
