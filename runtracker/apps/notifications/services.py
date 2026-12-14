from .models import Notification


def notify(recipient, kind, **payload):
    return Notification.objects.create(user=recipient, kind=kind, payload=payload)
