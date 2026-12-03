"""Errors a service raises on purpose, each carrying the status it answers with.

A route lets them through: `register_exception_handlers` turns any `ServiceError` into the API's
one error shape, using its message. This module imports nothing, so any service can use it.
"""


class ServiceError(Exception):
    """A request the server can't carry out as asked; the message is for whoever made it. `code`
    names the case when a page acts on it (else it's the status's name), and `details` carries
    what it needs to, like the insight a duplicate repeats."""

    status_code = 422
    code: str | None = None
    details: list | None = None


class BadRequest(ServiceError):
    status_code = 400


class Forbidden(ServiceError):
    """Signed in, but their roles don't allow it."""

    status_code = 403


class NeedsPostgreSQL(ServiceError):
    status_code = 501
