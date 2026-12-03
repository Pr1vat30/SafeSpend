"""Domain exceptions of SS1, turned into APIResponse errors by app.core.exceptions."""

from http import HTTPStatus

from app.core.exceptions import AppException


class UnauthorizedError(AppException):
    """Missing, invalid, expired or revoked token; wrong credentials."""

    status_code = HTTPStatus.UNAUTHORIZED


class AccountLockedError(AppException):
    """Account locked for 15 minutes after 5 failed logins (RF_AUT_2)."""

    status_code = HTTPStatus.LOCKED
