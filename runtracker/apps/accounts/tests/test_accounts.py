import io

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from django.urls import reverse
from PIL import Image

from apps.accounts.services import sanitize_image
from apps.accounts.forms import ProfileForm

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
        page = self.client.get(reverse("accounts:profile"))
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, 'bi bi-person"></i> Profile &amp; privacy')
        self.assertNotContains(page, '<span class="profile-name">p</span>')
        self.assertContains(page, 'class="profile-menu dropdown-toggle"')
        self.assertContains(page, 'class="dropdown-menu dropdown-menu-end profile-dropdown-menu"')
        self.assertContains(page, "Manage your account")
        self.assertContains(page, 'name="weekly_goal_km"')
        response = self.client.post(reverse("accounts:profile"), {
            "first_name": "", "last_name": "", "email": "p@x.com",
            "date_of_birth": "", "gender": "", "bio": "", "preferred_unit": "km",
            "height_cm": "170", "weight_kg": "65.5",
            "hide_start_end": "on", "privacy_zone_meters": "200", "weekly_goal_km": "25",
        })
        self.assertRedirects(response, reverse("accounts:profile"))
        u.profile.refresh_from_db()
        self.assertEqual(u.profile.height_cm, 170)
        self.assertEqual(str(u.profile.weight_kg), "65.5")
        self.assertEqual(u.profile.weekly_goal_km, 25)

    def test_profile_saves_height_and_weight(self):
        u = User.objects.create_user("measurements", "m@x.com", "pw-long-enough-1")
        form = ProfileForm(
            data={
                "date_of_birth": "",
                "gender": "",
                "bio": "",
                "preferred_unit": "km",
                "height_cm": "172",
                "weight_kg": "68.5",
                "hide_start_end": "on",
                "privacy_zone_meters": "200",
                "weekly_goal_km": "20",
            },
            instance=u.profile,
        )
        self.assertTrue(form.is_valid(), form.errors)
        profile = form.save()
        self.assertEqual(profile.height_cm, 172)
        self.assertEqual(str(profile.weight_kg), "68.5")

    def test_profile_keeps_goal_when_older_form_omits_it(self):
        user = User.objects.create_user("legacy-profile", "legacy@x.com", "pw-long-enough-1")
        user.profile.weekly_goal_km = 18
        user.profile.save(update_fields=["weekly_goal_km"])
        form = ProfileForm(
            data={
                "date_of_birth": "", "gender": "", "bio": "", "preferred_unit": "km",
                "height_cm": "172", "weight_kg": "68.5", "hide_start_end": "on",
                "privacy_zone_meters": "200",
            },
            instance=user.profile,
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data["weekly_goal_km"], 18)

    def test_profile_rejects_unreasonable_height_and_weight(self):
        u = User.objects.create_user("measurements", "m@x.com", "pw-long-enough-1")
        form = ProfileForm(
            data={
                "date_of_birth": "",
                "gender": "",
                "bio": "",
                "preferred_unit": "km",
                "height_cm": "251",
                "weight_kg": "401",
                "hide_start_end": "on",
                "privacy_zone_meters": "200",
                "weekly_goal_km": "20",
            },
            instance=u.profile,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("height_cm", form.errors)
        self.assertIn("weight_kg", form.errors)

    def test_profile_rejects_weekly_goals_outside_allowed_range(self):
        u = User.objects.create_user("goal-profile", "goal@x.com", "pw-long-enough-1")
        form = ProfileForm(
            data={
                "date_of_birth": "", "gender": "", "bio": "", "preferred_unit": "km",
                "height_cm": "170", "weight_kg": "65", "hide_start_end": "on",
                "privacy_zone_meters": "200", "weekly_goal_km": "301",
            },
            instance=u.profile,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("weekly_goal_km", form.errors)


class ImageTests(TestCase):
    def test_reencodes_to_small_jpeg(self):
        f = sanitize_image(SimpleUploadedFile("x.png", png_bytes(), content_type="image/png"))
        img = Image.open(io.BytesIO(f.read()))
        self.assertEqual(img.format, "JPEG")
        self.assertLessEqual(max(img.size), 512)
        self.assertTrue(f.name.endswith(".jpg"))

    def test_applies_exif_orientation_before_reencoding(self):
        image = Image.new("RGB", (80, 40), "red")
        exif = image.getexif()
        exif[274] = 6
        buf = io.BytesIO()
        image.save(buf, format="JPEG", exif=exif)

        sanitized = sanitize_image(
            SimpleUploadedFile("phone-photo.jpg", buf.getvalue(), content_type="image/jpeg")
        )

        self.assertEqual(Image.open(sanitized).size, (40, 80))

    def test_rejects_non_image(self):
        with self.assertRaises(ValidationError):
            sanitize_image(SimpleUploadedFile("x.png", b"<?php evil ?>", content_type="image/png"))
