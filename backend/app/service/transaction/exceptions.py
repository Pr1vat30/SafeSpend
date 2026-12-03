"""Domain exceptions specific to the transaction module."""

from http import HTTPStatus

from app.core.exceptions import AppException


class ForbiddenError(AppException):
    status_code = HTTPStatus.FORBIDDEN
