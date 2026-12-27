"""Explicit errors raised by catalogue search and response handling."""


class CatalogueError(RuntimeError):
    """Base error for a failed Copernicus STAC catalogue operation."""


class CatalogueHTTPError(CatalogueError):
    """An HTTP error returned by the Copernicus STAC API."""

    def __init__(self, status_code: int, reason: str) -> None:
        self.status_code = status_code
        super().__init__(f"STAC API returned HTTP {status_code}: {reason}")


class CatalogueRequestError(CatalogueError):
    """A network-level error while contacting the Copernicus STAC API."""


class CatalogueRedirectError(CatalogueError):
    """Raised when an HTTP redirect attempts to leave the catalogue origin."""


class MalformedCatalogueResponseError(CatalogueError):
    """Raised when a STAC response cannot be normalized safely."""
