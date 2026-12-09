from app.shared.errors import WorkPulseError


class NotificationError(WorkPulseError):
    status_code = 500
    code = "notification_error"


class NotConfiguredError(NotificationError):
    status_code = 503
    code = "notification_channel_not_configured"

    def __init__(self, message: str = "Notification channel is not configured") -> None:
        super().__init__(message)


class NotificationProviderError(NotificationError):
    status_code = 502
    code = "notification_provider_error"


class NotificationNotFoundError(NotificationError):
    status_code = 404
    code = "notification_not_found"

    def __init__(self) -> None:
        super().__init__("Notification not found")
