"""PII masking helpers used in notification and application logs."""

from __future__ import annotations


def mask_phone(value: str) -> str:
    digits = "".join(character for character in value if character.isdigit())
    if len(digits) < 4:
        return "***"
    return f"+***{digits[-4:]}"


def mask_email(value: str) -> str:
    local, separator, domain = value.partition("@")
    if not separator:
        return "***"
    return f"{local[:1]}***@{domain}"
