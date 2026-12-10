"""Domain-level API exceptions mapped to structured HTTP error responses."""

from __future__ import annotations


class DomainAPIError(Exception):
    """Base exception for handled API errors."""

    status_code: int = 500
    error_code: str = "internal_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class ResourceNotFoundError(DomainAPIError):
    """Raised when a requested SKU, series, or artifact cannot be located."""

    status_code = 404
    error_code = "resource_not_found"


class InvalidQueryError(DomainAPIError):
    """Raised when query parameters violate domain validation rules."""

    status_code = 400
    error_code = "invalid_query"


class ArtifactUnavailableError(DomainAPIError):
    """Raised when required offline ML inference artifacts have not been generated."""

    status_code = 503
    error_code = "artifact_unavailable"
