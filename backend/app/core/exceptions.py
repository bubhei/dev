"""Domain exceptions mapped to HTTP responses by a global handler in main.py.

Services raise these; routers don't need per-call try/except.
"""


class DomainError(Exception):
    status_code: int = 400

    def __init__(self, detail: str):
        self.detail = detail
        super().__init__(detail)


class NotFoundError(DomainError):
    status_code = 404


class ConflictError(DomainError):
    status_code = 409


class ValidationError(DomainError):
    status_code = 422
