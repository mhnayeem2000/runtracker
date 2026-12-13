from .models import Notification


def notify(user, kind, **payload):
    return Notification.objects.create(user=user, kind=kind, payload=payload)
