from app.domains.notifications.exceptions import NotificationNotFoundError
from app.domains.notifications.models import Notification
from app.shared.identity import Identity


def ensure_own(identity: Identity, notification: Notification) -> None:
    if (
        identity.employee_id is not None
        and notification.tenant_id == identity.tenant_id
        and notification.recipient_employee_id == identity.employee_id
    ):
        return
    raise NotificationNotFoundError()
