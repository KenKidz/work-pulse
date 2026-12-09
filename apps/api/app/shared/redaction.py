import json
from collections.abc import Iterable

MAX_ERROR_CHARS = 300

MAX_ERROR_INPUT_CHARS = MAX_ERROR_CHARS * 8

MIN_REDACT_CHARS = 3


def redaction_needles(values: Iterable[str | None]) -> tuple[str, ...]:
    needles = {
        candidate.strip()
        for value in values
        if value is not None
        for candidate in (value, *value.splitlines())
        if len(candidate.strip()) >= MIN_REDACT_CHARS
    }
    return tuple(sorted(needles, key=len, reverse=True))


def safe_error_text(exc: BaseException, needles: Iterable[str]) -> str:
    text = str(exc)[:MAX_ERROR_INPUT_CHARS]
    for needle in needles:
        if len(needle) < MIN_REDACT_CHARS:
            continue
        escaped = json.dumps(needle)[1:-1]
        text = text.replace(needle, "[redacted]")
        if escaped != needle:
            text = text.replace(escaped, "[redacted]")
    text = " ".join(text.split())

    prefix = type(exc).__name__
    if not text:
        return prefix[:MAX_ERROR_CHARS]
    result = f"{prefix}: {text}"
    if len(result) > MAX_ERROR_CHARS:
        result = result[: MAX_ERROR_CHARS - 1] + "…"
    return result
