"""Sensitive value masking helpers."""


def mask_secret(value: str | None) -> str:
    """Mask a sensitive value for logs or API responses."""
    if not value:
        return ""
    if len(value) <= 12:
        return "***"
    return f"{value[:8]}***{value[-4:]}"
