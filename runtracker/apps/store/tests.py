from decimal import Decimal
from io import BytesIO
from urllib.parse import parse_qs, urlparse

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from apps.store.admin import GearProductAdminForm
from apps.store.models import GearProduct


class StoreTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            "shop-customer", password="long-password-123", first_name="Nayeem", last_name="Ahmed",
        )
        self.client.force_login(self.user)

    @override_settings(SHOP_WHATSAPP_NUMBER="+8801846014034")
    def test_shop_shows_active_products_and_prefills_whatsapp_order_details(self):
        product = GearProduct.objects.create(
            title="SpeedX Running Tee", image="shop/products/tee.jpg", price=Decimal("1250.00"),
            description="Lightweight, breathable running shirt.", is_active=True,
        )
        GearProduct.objects.create(
            title="Hidden product", image="shop/products/hidden.jpg", price=Decimal("10.00"),
            description="Not available.", is_active=False,
        )

        response = self.client.get(reverse("store:shop"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, product.title)
        self.assertContains(response, product.description)
        self.assertContains(response, "data-bs-target=\"#productModal\"")
        self.assertContains(response, 'class="modal fade shop-product-modal"')
        self.assertNotContains(response, "Hidden product")
        whatsapp_url = response.context["products"][0].whatsapp_url
        self.assertTrue(whatsapp_url.startswith("https://wa.me/8801846014034?"))
        message = parse_qs(urlparse(whatsapp_url).query)["text"][0]
        self.assertIn("Product: SpeedX Running Tee", message)
        self.assertIn("Price: ৳1,250.00", message)
        self.assertIn("Lightweight, breathable running shirt.", message)
        self.assertIn("Customer name: Nayeem Ahmed", message)

    def test_regular_users_cannot_add_products_through_the_shop(self):
        response = self.client.post(reverse("store:shop"), {
            "title": "User-created product", "price": "1.00",
        })

        self.assertEqual(response.status_code, 405)
        self.assertEqual(self.client.post(reverse("store:add_product")).status_code, 403)
        self.assertFalse(GearProduct.objects.filter(title="User-created product").exists())

    def test_admin_can_open_add_product_popup_and_create_a_product(self):
        admin = get_user_model().objects.create_superuser(
            "shop-popup-admin", "popup-admin@example.com", "long-password-123",
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("store:shop"))

        self.assertContains(response, 'data-bs-target="#addProductModal"')
        self.assertContains(response, "Manage products")

        image_bytes = BytesIO()
        Image.new("RGB", (4, 4), color="blue").save(image_bytes, format="PNG")
        response = self.client.post(reverse("store:add_product"), {
            "title": "Popup running tee",
            "image": SimpleUploadedFile("tee.png", image_bytes.getvalue(), content_type="image/png"),
            "price": "1250.00",
            "description": "Lightweight training gear.",
            "is_active": "on",
        })

        self.assertRedirects(response, reverse("store:shop"))
        product = GearProduct.objects.get(title="Popup running tee")
        self.assertTrue(product.image.name.endswith(".jpg"))

    def test_invalid_product_form_reopens_popup_with_errors(self):
        admin = get_user_model().objects.create_superuser(
            "shop-invalid-admin", "invalid-admin@example.com", "long-password-123",
        )
        self.client.force_login(admin)
        image_bytes = BytesIO()
        Image.new("RGB", (4, 4), color="green").save(image_bytes, format="PNG")

        response = self.client.post(reverse("store:add_product"), {
            "title": "",
            "image": SimpleUploadedFile("tee.png", image_bytes.getvalue(), content_type="image/png"),
            "price": "1250.00",
            "description": "A product.",
            "is_active": "on",
        })

        self.assertEqual(response.status_code, 400)
        self.assertContains(response, 'data-show-modal="true"', status_code=400)
        self.assertContains(response, "This field is required.", status_code=400)
        self.assertFalse(GearProduct.objects.exists())

    def test_only_staff_can_open_product_management(self):
        response = self.client.get(reverse("admin:store_gearproduct_add"))
        self.assertNotEqual(response.status_code, 200)

        admin = get_user_model().objects.create_superuser(
            "shop-admin", "admin@example.com", "long-password-123",
        )
        self.client.force_login(admin)
        response = self.client.get(reverse("admin:store_gearproduct_add"))
        self.assertEqual(response.status_code, 200)

    def test_dashboard_does_not_show_store_product_management(self):
        response = self.client.get(reverse("dashboard:home"))
        self.assertNotContains(response, "Store product management")
        self.assertNotContains(response, "dashboard-store-card")

        admin = get_user_model().objects.create_superuser(
            "dashboard-shop-admin", "dashboard-admin@example.com", "long-password-123",
        )
        self.client.force_login(admin)
        product = GearProduct.objects.create(
            title="Dashboard product", image="shop/products/dashboard.jpg", price=Decimal("25.00"),
            description="A product managed from the dashboard.",
        )

        response = self.client.get(reverse("dashboard:home"))

        self.assertNotContains(response, "Store product management")
        self.assertNotContains(response, "dashboard-store-card")
        self.assertNotContains(response, reverse("admin:store_gearproduct_add"))
        self.assertNotContains(response, reverse("store:delete_product", args=[product.pk]))

    def test_dashboard_shows_active_products_as_a_six_column_slider(self):
        active = GearProduct.objects.create(
            title="Slider product", image="shop/products/slider.jpg", price=Decimal("25.00"),
            description="A product shown on the dashboard.",
        )
        GearProduct.objects.create(
            title="Hidden slider product", image="shop/products/hidden-slider.jpg", price=Decimal("25.00"),
            description="A hidden product.", is_active=False,
        )

        response = self.client.get(reverse("dashboard:home"))

        self.assertContains(response, 'data-product-slider')
        self.assertContains(response, 'class="featured-products-section scroll-reveal"')
        self.assertContains(response, 'data-no-loader data-slider-prev')
        self.assertContains(response, 'data-no-loader data-slider-next')
        self.assertContains(response, 'featured-product-card')
        self.assertLess(
            response.content.index(b'featured-products-section'),
            response.content.index(b'run-hero'),
        )
        self.assertContains(response, active.title)
        self.assertContains(response, 'aria-label="Like Slider product"')
        self.assertContains(response, "View more")
        self.assertNotContains(response, "Hidden slider product")

    def test_product_deletion_requires_permission_and_post(self):
        product = GearProduct.objects.create(
            title="Delete me", image="shop/products/delete.jpg", price=Decimal("25.00"),
            description="A product.",
        )
        delete_url = reverse("store:delete_product", args=[product.pk])

        self.assertEqual(self.client.post(delete_url).status_code, 403)
        self.assertTrue(GearProduct.objects.filter(pk=product.pk).exists())
        self.assertEqual(self.client.get(delete_url).status_code, 403)

        admin = get_user_model().objects.create_superuser(
            "dashboard-delete-admin", "delete-admin@example.com", "long-password-123",
        )
        self.client.force_login(admin)
        self.assertEqual(self.client.get(delete_url).status_code, 405)
        self.assertTrue(GearProduct.objects.filter(pk=product.pk).exists())
        response = self.client.post(delete_url)

        self.assertRedirects(response, reverse("dashboard:home"))
        self.assertFalse(GearProduct.objects.filter(pk=product.pk).exists())

    def test_admin_product_images_are_reencoded_before_saving(self):
        image_bytes = BytesIO()
        Image.new("RGB", (4, 4), color="red").save(image_bytes, format="PNG")
        uploaded_image = SimpleUploadedFile("product.png", image_bytes.getvalue(), content_type="image/png")
        form = GearProductAdminForm(
            data={"title": "Secure image", "price": "25.00", "description": "A product.", "sort_order": 0},
            files={"image": uploaded_image},
        )

        self.assertTrue(form.is_valid(), form.errors)
        self.assertTrue(form.cleaned_data["image"].name.endswith(".jpg"))
