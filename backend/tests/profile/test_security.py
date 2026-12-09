"""Unit tests of token creation and logout revocation (RNF_SE_1, RF_AUT_3). No database needed."""

from datetime import UTC, datetime, timedelta

from app.service.profile import security


def test_token_roundtrip_keeps_user_and_issue_instant():
    before = datetime.now(UTC).timestamp()
    token, expires_in = security.create_access_token(42)

    claims = security.decode_access_token(token)
    assert claims is not None and claims.id_user == 42
    assert expires_in == 3600
    assert before <= claims.issued_at <= datetime.now(UTC).timestamp()
    assert 3599 < claims.expires_at - claims.issued_at <= 3600  # exp is in whole seconds


def test_tampered_or_garbage_token_is_rejected():
    token, _ = security.create_access_token(1)
    assert security.decode_access_token(token[:-2] + "xx") is None
    assert security.decode_access_token("non-un-token") is None


def test_token_issued_before_logout_is_revoked_and_later_ones_are_not():
    old = security.decode_access_token(security.create_access_token(7)[0])
    logout_at = datetime.now(UTC) + timedelta(microseconds=1)
    new = security.decode_access_token(security.create_access_token(7)[0])

    assert security.is_revoked(old, logout_at)
    assert not security.is_revoked(new, datetime.fromtimestamp(old.issued_at, UTC))
    assert not security.is_revoked(old, None)  # never logged out


def test_issue_instant_keeps_fractions_of_a_second():
    """A login in the same second as the logout must not be rejected."""
    claims = security.decode_access_token(security.create_access_token(3)[0])
    same_second = datetime.fromtimestamp(int(claims.issued_at), UTC)

    assert not security.is_revoked(claims, same_second)
