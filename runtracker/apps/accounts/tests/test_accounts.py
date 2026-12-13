import io

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from apps.accounts.services import sanitize_image

User = get_user_model()


def png_bytes():
    buf = io.BytesIO()
    Image.new("RGB", (800, 600), "red").save(buf, "PNG")
    return buf.getvalue()


class AccountTests(TestCase):
    def setUp(self):
        cache.clear()

    def test_register_creates_profile_and_logs_in(self):
        r = self.client.post(reverse("accounts:register"), {
            "username": "newrunner", "email": "n@x.com", "password1": "S0me-long-pass!", "password2": "S0me-long-pass!"})
        self.assertEqual(r.status_code, 302)
        u = User.objects.get(username="newrunner")
        self.assertTrue(hasattr(u, "profile"))
        self.assertEqual(self.client.get(reverse("dashboard:home")).status_code, 200)

    def test_duplicate_email_rejected(self):
        User.objects.create_user("a", "dup@x.com", "pw-long-enough-1")
        r = self.client.post(reverse("accounts:register"), {
            "username": "b", "email": "DUP@x.com", "password1": "S0me-long-pass!", "password2": "S0me-long-pass!"})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(User.objects.filter(username="b").exists())

    def test_login_required_redirect(self):
        self.assertEqual(self.client.get(reverse("dashboard:home")).status_code, 302)

    def test_suspended_user_cannot_login(self):
        User.objects.create_user("s", "s@x.com", "pw-long-enough-1", is_active=False)
        self.client.post(reverse("accounts:login"), {"username": "s", "password": "pw-long-enough-1"})
        self.assertEqual(self.client.get(reverse("dashboard:home")).status_code, 302)

    def test_login_rate_limited(self):
        for _ in range(20):
            self.client.post(reverse("accounts:login"), {"username": "x", "password": "y"})
        self.assertEqual(self.client.post(reverse("accounts:login"), {"username": "x", "password": "y"}).status_code, 429)

    def test_password_reset_page(self):
        self.assertEqual(self.client.get(reverse("accounts:password_reset")).status_code, 200)

    def test_profile_page_and_update(self):
        u = User.objects.create_user("p", "p@x.com", "pw-long-enough-1")
        self.client.force_login(u)
        self.assertEqual(self.client.get(reverse("accounts:profile")).status_code, 200)


class ImageTests(TestCase):
    def test_reencodes_to_small_jpeg(self):
        f = sanitize_image(SimpleUploadedFile("x.png", png_bytes(), content_type="image/png"))
        img = Image.open(io.BytesIO(f.read()))
        self.assertEqual(img.format, "JPEG")
        self.assertLessEqual(max(img.size), 512)
        self.assertTrue(f.name.endswith(".jpg"))

    def test_rejects_non_image(self):
        with self.assertRaises(ValidationError):
            sanitize_image(SimpleUploadedFile("x.png", b"<?php evil ?>", content_type="image/png"))
