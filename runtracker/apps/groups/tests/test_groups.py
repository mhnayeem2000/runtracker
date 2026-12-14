from django.contrib.auth import get_user_model
from django.core import mail
from django.core.exceptions import PermissionDenied, ValidationError
from django.test import TestCase

from apps.groups import services
from apps.groups.models import GroupMembership

User = get_user_model()


class InvitationTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("admin", "admin@x.com", "pw-long-enough-1")
        self.bob = User.objects.create_user("bob", "bob@x.com", "pw-long-enough-1")
        self.eve = User.objects.create_user("eve", "eve@x.com", "pw-long-enough-1")
        self.group = services.create_group(self.admin, "Family")

    def test_creator_is_admin(self):
        self.assertEqual(GroupMembership.objects.get(group=self.group, user=self.admin).role, "admin")

    def test_accept_flow(self):
        token = services.invite_by_email(self.group, self.admin, "bob@x.com")
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn(token, mail.outbox[0].body)
        g = services.respond_to_invitation(token, self.bob, True)
        self.assertEqual(g, self.group)
        notification = self.admin.notifications.get(kind="member_joined")
        self.assertEqual(notification.text, "bob joined “Family”.")
        with self.assertRaises(ValidationError):  # single use
            services.respond_to_invitation(token, self.bob, True)

    def test_wrong_email_cannot_accept(self):
        token = services.invite_by_email(self.group, self.admin, "bob@x.com")
        with self.assertRaises(PermissionDenied):
            services.respond_to_invitation(token, self.eve, True)
        self.assertFalse(GroupMembership.objects.filter(group=self.group, user=self.eve).exists())

    def test_reject(self):
        token = services.invite_by_email(self.group, self.admin, "bob@x.com")
        self.assertIsNone(services.respond_to_invitation(token, self.bob, False))
        self.assertFalse(GroupMembership.objects.filter(group=self.group, user=self.bob).exists())

    def test_token_not_stored_in_clear(self):
        token = services.invite_by_email(self.group, self.admin, "bob@x.com")
        from apps.groups.models import GroupInvitation
        self.assertNotEqual(GroupInvitation.objects.get().token_hash, token)

    def test_last_admin_cannot_leave(self):
        with self.assertRaises(ValidationError):
            services.remove_member(self.group, self.admin, self.admin.pk)

    def test_non_admin_cannot_invite_via_web(self):
        GroupMembership.objects.create(group=self.group, user=self.bob)
        self.client.force_login(self.bob)
        r = self.client.post(f"/groups/{self.group.id}/invite/", {"email": "x@y.com"})
        self.assertEqual(r.status_code, 404)
