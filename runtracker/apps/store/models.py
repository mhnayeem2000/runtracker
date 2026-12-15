from django.core.validators import MinValueValidator
from django.db import models


class GearProduct(models.Model):
    title = models.CharField(max_length=120)
    image = models.ImageField(upload_to="shop/products/")
    price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(0.01)])
    description = models.TextField(max_length=4000)
    is_active = models.BooleanField(default=True)
    sort_order = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["sort_order", "-created_at"]
        verbose_name = "gear product"
        verbose_name_plural = "gear products"

    def __str__(self):
        return self.title
