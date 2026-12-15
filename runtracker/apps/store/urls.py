from django.urls import path

from . import views

app_name = "store"
urlpatterns = [
    path("", views.shop, name="shop"),
    path("products/add/", views.add_product, name="add_product"),
    path("products/<int:product_id>/delete/", views.delete_product, name="delete_product"),
]
