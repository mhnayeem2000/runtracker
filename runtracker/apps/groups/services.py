import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.mail import send_mail
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.notifications.services import notify

from .models import GroupInvitation, GroupMembership, RunningGroup

User = get_user_model()


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


@transaction.atomic
def create_group(user, name, description="", is_private=True):
    g = RunningGroup.objects.create(name=name, description=description, created_by=user, is_private=is_private)
    GroupMembership.objects.create(group=g, user=user, role=GroupMembership.ADMIN)
    return g


def invite_by_email(group, inviter, email):
    email = email.strip().lower()
    if GroupMembership.objects.filter(group=group, user__email__iexact=email, status=GroupMembership.ACTIVE).exists():
        raise ValidationError("That person is already a member.")
    GroupInvitation.objects.filter(group=group, email__iexact=email, status=GroupInvitation.PENDING).update(
        status=GroupInvitation.EXPIRED)
    token = secrets.token_urlsafe(32)
    GroupInvitation.objects.create(
        group=group, invited_by=inviter, email=email, token_hash=_hash(token),
        expires_at=timezone.now() + timedelta(days=settings.INVITATION_TTL_DAYS))
    path = reverse("groups:invitation", args=[token])
    url = f"{settings.SITE_URL}{path}"
    send_mail(
        f"{inviter.get_username()} invited you to “{group.name}” on RunTracker",
        f"Hi!\n\n{inviter.get_username()} invited you to join the running group “{group.name}”.\n\n"
        f"Open this link (log in or register with this email address first):\n{url}\n\n"
        f"The link expires in {settings.INVITATION_TTL_DAYS} days.",
        settings.DEFAULT_FROM_EMAIL, [email], fail_silently=True)
    existing = User.objects.filter(email__iexact=email).first()
    if existing:
        notify(existing, "invitation", by=inviter.get_username(), group=group.name, url=path)
    return token


def get_pending_invitation(token):
    inv = GroupInvitation.objects.select_related("group", "invited_by").filter(token_hash=_hash(token)).first()
    if not inv:
        return None
    if inv.status == GroupInvitation.PENDING and inv.expires_at < timezone.now():
        inv.status = GroupInvitation.EXPIRED
        inv.save(update_fields=["status"])
    return inv


@transaction.atomic
def respond_to_invitation(token, user, accept: bool):
    inv = get_pending_invitation(token)
    if not inv or inv.status != GroupInvitation.PENDING:
        raise ValidationError("This invitation is no longer valid.")
    if (user.email or "").lower() != inv.email.lower():
        raise PermissionDenied("This invitation was sent to a different email address.")
    if not accept:
        inv.status = GroupInvitation.REJECTED
        inv.save(update_fields=["status"])
        return None
    m, created = GroupMembership.objects.get_or_create(group=inv.group, user=user)
    if not created and m.status == GroupMembership.SUSPENDED:
        raise PermissionDenied("Your membership is suspended.")
    m.status = GroupMembership.ACTIVE
    m.save(update_fields=["status"])
    inv.status = GroupInvitation.ACCEPTED
    inv.save(update_fields=["status"])
    notify(inv.invited_by, "member_joined", user=user.get_username(), group=inv.group.name,
           url=reverse("groups:detail", args=[inv.group_id]))
    return inv.group


@transaction.atomic
def remove_member(group, acting_user, target_user_id):
    m = GroupMembership.objects.select_for_update().filter(
        group=group, user_id=target_user_id, status=GroupMembership.ACTIVE).first()
    if not m:
        raise ValidationError("Member not found.")
    if m.role == GroupMembership.ADMIN:
        admins = GroupMembership.objects.filter(group=group, role=GroupMembership.ADMIN, status=GroupMembership.ACTIVE)
        if admins.count() <= 1:
            raise ValidationError("A group needs at least one admin. Promote another admin first.")
    m.status = GroupMembership.REMOVED
    m.save(update_fields=["status"])
    # Activities previously shared with the group stop being visible automatically
    # because visibility requires BOTH users to be active members.


def set_role(group, target_user_id, role):
    GroupMembership.objects.filter(group=group, user_id=target_user_id, status=GroupMembership.ACTIVE).update(role=role)
