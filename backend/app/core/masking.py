"""Sensitive value masking helpers."""

SENSITIVE_KEYS = {"api_key", "password", "token", "cookie"}


def mask_secret(value: str | None) -> str:
    """Mask a sensitive value for logs or API responses."""
    if not value:
        return ""
    if len(value) <= 12:
        return "***"
    return f"{value[:8]}***{value[-4:]}"


def mask_mapping(values: dict[str, str] | None) -> dict[str, str]:
    """Mask sensitive fields in a mapping."""
    if not values:
        return {}
    masked: dict[str, str] = {}
    for key, value in values.items():
        normalized_key = key.lower()
        if normalized_key == "authorization":
            masked[key] = mask_secret(value)
        elif normalized_key in SENSITIVE_KEYS or any(
            token in normalized_key for token in SENSITIVE_KEYS
        ):
            masked[key] = "***"
        else:
            masked[key] = value
    return masked
