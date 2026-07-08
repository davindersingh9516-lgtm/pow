class DomainError(Exception):
    """Base for business-rule violations; create_app maps these to HTTP responses."""

    status_code = 400


class NotFoundError(DomainError):
    status_code = 404


class ForbiddenError(DomainError):
    status_code = 403


class InvalidStateError(DomainError):
    status_code = 409


class InsufficientFundsError(DomainError):
    status_code = 409
