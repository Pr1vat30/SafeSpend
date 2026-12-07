"""Fixtures of the API tests of recurring rules, planned transactions and alerts.

They reuse the fixtures of the transaction tests (real PostgreSQL, every test rolled back): the
CI service or `docker compose up -d db db-init` is needed, otherwise the tests are skipped.
"""

from tests.transaction.conftest import (  # noqa: F401
    db_client,
    db_session,
    default_ids,
    make_user,
    other_user_id,
    user_id,
)
