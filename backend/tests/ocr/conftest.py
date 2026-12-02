"""Fixtures for OCR tests: reuse the transactional PostgreSQL fixtures."""

from tests.transaction.conftest import (  # noqa: F401
    db_client,
    db_session,
    default_ids,
    make_user,
    other_user_id,
    user_id,
)
