"""Custom exceptions with actionable guidance for ATMD users."""


class ATMDError(Exception):
    """Base exception for all atmd-data-tools errors."""


class ATMDAuthError(ATMDError):
    """Raised when credentials are missing, invalid, or lack bucket permissions."""


class ATMDConfigError(ATMDError):
    """Raised when storage or client configuration is invalid."""


class ATMDManifestError(ATMDError):
    """Raised when the AQDx manifest cannot be fetched or parsed."""


class ATMDQueryError(ATMDError):
    """Raised when a DuckDB query or export fails."""


class ATMDQueryLimitError(ATMDQueryError):
    """Raised when a query is unfiltered or exceeds the configured max_mb guardrail."""
