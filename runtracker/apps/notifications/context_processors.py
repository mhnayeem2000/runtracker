from .models import Notification


def unread(request):
    if getattr(request, "user", None) and request.user.is_authenticated:
        return {"unread_count": Notification.objects.filter(user=request.user, is_read=False).count()}
    return {}
