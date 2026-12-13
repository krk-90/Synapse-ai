"""Prompt-injection and untrusted-data sanitization helpers."""

import re

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_INJECTION_PATTERNS = re.compile(
    r"(ignore\s+previous\s+instructions|system\s+prompt|you\s+are\s+now|"
    r"disregard\s+all\s+instructions|<\s*/?\s*untrusted_data[^>]*>)",
    re.IGNORECASE,
)


def sanitize_untrusted_text(value: str | None, max_len: int = 400) -> str:
    """Clean untrusted platform text (bios, repo descriptions, articles, messages)."""
    if not value:
        return ""
    cleaned = _CONTROL_CHARS.sub(" ", str(value))
    cleaned = " ".join(cleaned.split())
    cleaned = _INJECTION_PATTERNS.sub("[filtered]", cleaned)
    if len(cleaned) > max_len:
        return cleaned[: max_len - 3] + "..."
    return cleaned


def wrap_untrusted_block(source: str, content: str) -> str:
    """Delimit untrusted external text clearly before passing it to an LLM."""
    safe = sanitize_untrusted_text(content, max_len=1200)
    return f'<untrusted_data source="{source}">\n{safe}\n</untrusted_data>'
