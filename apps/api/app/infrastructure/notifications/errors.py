from collections.abc import Iterable

from app.domains.notifications.exceptions import NotificationProviderError
from app.shared.redaction import redaction_needles, safe_error_text


def provider_error(
    exc: BaseException, *, sensitive: Iterable[str | None]
) -> NotificationProviderError:
    return NotificationProviderError(safe_error_text(exc, redaction_needles(sensitive)))
