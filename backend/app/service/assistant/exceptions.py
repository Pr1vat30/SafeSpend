"""Domain exceptions of SS7, turned into APIResponse errors by app.core.exceptions."""

from fastapi import status

from app.core.exceptions import AppException


class ConsentRequiredError(AppException):
    """The user has not given (or has revoked) the consent to the assistant (RNF_PV_2)."""

    status_code = status.HTTP_403_FORBIDDEN
